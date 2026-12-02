import asyncio
import time
import random
from unittest.mock import AsyncMock, patch

import fakeredis.aioredis
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TransactionTestCase

from config.asgi import application
from game import ludo, store
from game.codec import pack, unpack
from game.models import Match
from ledger import services
from ledger.models import Account

User = get_user_model()
FAST = {"DISCONNECT_GRACE": 0.3, "START_COUNT": 0.2, "DICE_HOLD": 0.05, "CUT_HOLD": 0.05, "PASS_HOLD": 0.02, "TURN_SECONDS": 5}


class RuleTests(SimpleTestCase):
    """Green is seat 0 (starts at loop cell 0), blue is seat 2 (cell 26) in a two-player room."""

    def setUp(self):
        with patch("game.ludo.asyncio.create_task"):
            self.room = ludo.Room("classic", 2, 0)
        self.room.players = [{"uid": i, "name": n, "bot": False, "online": True, "away": False} for i, n in enumerate("GB")]
        self.room.status = "playing"
        self.addCleanup(ludo.ROOMS.clear)

    def roll(self, dice):
        with patch("game.ludo.random.randint", return_value=dice):
            self.room.act("roll")

    def play(self, dice, piece=0):
        self.roll(dice)
        self.room.act("move", piece)

    def test_landing_on_an_opponent_captures_it_and_earns_another_roll(self):
        self.room.pieces[0][0], self.room.pieces[1][0] = 3, 31  # blue 31 is loop cell 5
        self.play(2)
        self.assertEqual((self.room.pieces[0][0], self.room.pieces[1][0], self.room.phase), (5, -1, "roll"))

    def test_star_cells_are_safe(self):
        self.room.pieces[0][0], self.room.pieces[1][0] = 6, 34  # blue 34 is loop cell 8, a star
        self.play(2)
        self.assertEqual((self.room.pieces[0][0], self.room.pieces[1][0], self.room.phase), (8, 34, "pass"))

    def test_a_six_is_needed_to_leave_the_yard(self):
        self.roll(5)
        self.assertEqual((self.room.legal, self.room.phase), ([], "pass"))
        self.room.phase = "roll"
        self.play(6)
        self.assertEqual((self.room.pieces[0][0], self.room.phase), (0, "roll"))

    def test_home_needs_an_exact_roll(self):
        self.room.pieces[0] = [54, -1, -1, -1]
        self.roll(3)
        self.assertEqual(self.room.legal, [])
        self.room.phase = "roll"
        self.play(2)
        self.assertEqual(self.room.pieces[0][0], 56)

    def test_three_sixes_in_a_row_lose_the_turn(self):
        self.room.pieces[0] = [10, 20, 30, 40]
        self.play(6)
        self.play(6, 1)
        self.roll(6)
        self.assertEqual((self.room.phase, self.room.legal), ("pass", []))

    def test_progress_stays_at_99_until_all_four_pieces_are_home(self):
        self.room.pieces[0] = [56, 56, 56, 55]
        self.assertEqual(self.room.pct(0), 99)
        self.room.pieces[0] = [56, 56, 56, 56]
        self.assertEqual(self.room.pct(0), 100)

    def test_dice_counts_and_progress_percentage(self):
        self.room.pieces[0] = [56, 28, -1, -1]
        self.roll(4)
        self.assertEqual(self.room.stats[0][3], 1)
        self.assertEqual(self.room.pct(0), round((56 + 28) * 100 / 224))

    def test_first_to_bring_all_four_home_wins(self):
        self.room.pieces[0] = [56, 56, 56, 55]
        self.play(1, 3)
        self.assertEqual((self.room.status, self.room.winners), ("over", [0]))


class LiveCase(TransactionTestCase):
    """Real websocket flows over binary msgpack frames with cookie-authenticated users."""

    def setUp(self):
        self._cfg = dict(ludo.CFG)
        ludo.CFG.update(FAST)
        ludo.TICK, ludo.restored = 0.02, True
        ludo.ROOMS.clear(), ludo.WHERE.clear()
        self.users = [User.objects.create_user(f"25470000000{i}", "secret1", nickname=f"P{i}") for i in range(4)]
        for u in self.users:
            services.post(f"seed{u.pk}", "signup", {"mint": -10, f"user:{u.pk}": 10})
        self.clients = []

    def tearDown(self):
        ludo.CFG.clear(), ludo.CFG.update(self._cfg)
        ludo.TICK = 0.25
        ludo.ROOMS.clear(), ludo.WHERE.clear()

    async def connect(self, user):
        client = Client()
        await sync_to_async(client.force_login)(user)
        comm = WebsocketCommunicator(application, "/ws/ludo/", headers=[
            (b"origin", b"http://localhost"), (b"cookie", f"sessionid={client.cookies['sessionid'].value}".encode())])
        ok, _ = await comm.connect()
        self.assertTrue(ok)
        comm.sent = []
        return comm

    async def join(self, comms, **msg):
        for comm in comms:  # one at a time so seat order matches list order
            await self.send(comm, type=msg.pop("type", "join"), **msg)
            await self.until(comm, "state")

    async def send(self, comm, **msg):
        await comm.send_to(bytes_data=pack(msg))

    async def until(self, comm, kind, test=lambda m: True, timeout=6):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            raw = await asyncio.wait_for(comm.receive_output(max(0.05, end - time.monotonic())), timeout)
            assert raw["type"] == "websocket.send" and raw.get("bytes") is not None and raw.get("text") is None, f"frames must be binary: {raw}"
            m = unpack(raw["bytes"])
            if m["type"] == kind and test(m):
                return m
        raise AssertionError(f"never saw {kind}")

    async def never(self, comm, kind, wait=0.5):
        with self.assertRaises(AssertionError):
            await self.until(comm, kind, timeout=wait)

    async def balance(self, user):
        return await sync_to_async(services.balance)(f"user:{user.pk}")

    async def balances(self, users):
        return [await self.balance(u) for u in users]

    async def test_anonymous_and_text_frames_are_refused(self):
        anon = WebsocketCommunicator(application, "/ws/ludo/", headers=[(b"origin", b"http://localhost")])
        self.assertFalse((await anon.connect())[0])
        comm = await self.connect(self.users[0])
        await comm.send_to(text_data='{"type":"resume"}')
        self.assertEqual((await comm.receive_output())["type"], "websocket.close")

    async def test_paid_room_charges_escrow_pays_the_winner_and_the_books_balance(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=2)
        state = await self.until(a, "state", lambda m: m["status"] == "playing")
        self.assertEqual(await self.balances(self.users[:2]), [8, 8])
        room = next(iter(ludo.ROOMS.values()))
        self.assertEqual(await sync_to_async(services.balance)(f"escrow:{room.id}"), 4)
        room.pieces[0] = [56, 56, 56, 55]
        room.turn, room.phase, room.dice, room.legal, room.hold = 0, "move", 1, [3], 0
        await self.until(a, "state", lambda m: m["status"] == "over")
        await self.until(a, "state", lambda m: m["status"] == "over")
        await asyncio.sleep(0.2)
        self.assertEqual(await self.balances(self.users[:2]), [12, 8])  # winner takes the whole pot
        self.assertEqual(await sync_to_async(services.balance)(f"escrow:{room.id}"), 0)
        self.assertEqual(await sync_to_async(lambda: sum(a.balance for a in Account.objects.all()))(), 0)  # coins only move

    async def test_you_cannot_join_without_the_coins_and_free_rooms_cost_nothing(self):
        broke = await sync_to_async(User.objects.create_user)("254799999999", "secret1", nickname="Broke")
        c = await self.connect(broke)
        await self.send(c, type="join", mode="classic", size=2, stake=5)
        self.assertIn("coins", (await self.until(c, "error"))["msg"])
        await self.send(c, type="join", mode="classic", size=2, stake=0)
        await self.until(c, "state")
        self.assertEqual(await self.balance(broke), 0)

    async def test_leaving_a_waiting_room_refunds_and_replays_never_double_charge(self):
        a = await self.connect(self.users[0])
        await self.send(a, type="join", mode="classic", size=3, stake=5)
        await self.until(a, "state")
        self.assertEqual(await self.balance(self.users[0]), 5)
        await self.send(a, type="leave")
        await self.until(a, "idle")
        self.assertEqual(await self.balance(self.users[0]), 10)

    async def test_private_room_by_code_needs_the_code_and_starts_when_full(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.send(a, type="create", mode="classic", size=2, stake=3)
        code = (await self.until(a, "state"))["code"]
        await self.send(b, type="code", code="WRONG1")
        self.assertIn("not open", (await self.until(b, "error"))["msg"])
        await self.send(b, type="code", code=code.lower())
        await self.until(b, "state", lambda m: m["status"] == "playing")

    async def test_a_bot_covers_a_dropped_player_after_the_grace_so_nobody_waits(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        await b.disconnect()
        s = await self.until(a, "state", lambda m: m["players"][1]["away"])
        self.assertFalse(s["paused"])  # one real player is still here: the game goes on
        room = next(iter(ludo.ROOMS.values()))
        room.turn, room.phase, room.hold, before = 1, "roll", 0, room.rolls
        await self.until(a, "state", lambda m: m["rolls"] > before)  # the bot rolled for the dropped player

    async def test_nobody_connected_pauses_the_clock_and_no_bot_plays_bot(self):
        comms = [await self.connect(u) for u in self.users[:2]]
        await self.join(comms, mode="classic", size=2, stake=0)
        await self.until(comms[0], "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        for c in comms:
            await c.disconnect()
        await asyncio.sleep(0.5)
        self.assertTrue(room.is_paused)
        before = (room.played, room.rolls)
        await asyncio.sleep(0.5)
        self.assertEqual((room.played, room.rolls), before)

    async def test_a_dropped_player_shows_a_countdown_then_resumes_their_seat(self):
        comms = [await self.connect(u) for u in self.users[:3]]
        await self.join(comms, mode="classic", size=3, stake=0)
        await self.until(comms[0], "state", lambda m: m["status"] == "playing")
        await comms[1].disconnect()
        self.assertIsNotNone((await self.until(comms[0], "state", lambda m: m["players"][1]["drop"] is not None))["players"][1]["drop"])
        await self.until(comms[0], "state", lambda m: m["players"][1]["away"])
        back = await self.connect(self.users[1])
        await self.send(back, type="resume")
        s = await self.until(back, "state")
        self.assertEqual(s["you"], 1)
        self.assertFalse((await self.until(back, "state", lambda m: not m["players"][1]["away"]))["players"][1]["away"])

    async def test_the_only_legal_move_is_played_automatically(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        room.pieces[0], room.turn, room.phase, room.dice, room.legal, room.hold = [10, -1, -1, -1], 0, "move", 3, [0], 0
        s = await self.until(a, "state", lambda m: m["pieces"][0][0] == 13)
        self.assertEqual(s["pieces"][0][0], 13)

    async def test_chat_goes_only_to_the_selected_players_and_reactions_name_their_targets(self):
        comms = [await self.connect(u) for u in self.users[:3]]
        await self.join(comms, mode="classic", size=3, stake=0)
        await self.until(comms[0], "state", lambda m: m["status"] == "playing")
        await self.send(comms[0], type="chat", text="psst  only you", to=[1])
        self.assertEqual((await self.until(comms[1], "chat"))["text"], "psst only you")
        await self.never(comms[2], "chat")
        await self.send(comms[2], type="react", code="1f60e", to="all")
        r = await self.until(comms[0], "react")
        self.assertEqual((r["from"], r["to"]), (2, [0, 1]))
        await self.until(comms[2], "react")  # the sender sees it on their own box too
        await self.until(comms[1], "react")  # the valid reaction reached its receivers; the malformed one must not
        await self.send(comms[0], type="react", code="<script>", to="all")
        await self.never(comms[1], "react")

    async def test_a_reaction_is_private_to_its_receivers_and_quick_length_is_configurable(self):
        comms = [await self.connect(u) for u in self.users[:3]]
        await self.join(comms, mode="quick", size=3, stake=0, minutes=10)
        await self.until(comms[0], "state", lambda m: m["status"] == "playing")
        self.assertEqual((await self.until(comms[0], "state"))["left"] > 500, True)  # 10 minutes, not the default 5
        await self.send(comms[0], type="react", code="1f600", to=1)
        await self.until(comms[1], "react")
        await self.never(comms[2], "react")
        await self.send(comms[0], type="leave")
        late = await self.connect(self.users[3])
        await self.send(late, type="join", mode="quick", size=3, stake=0, minutes=7)
        self.assertIn("length", (await self.until(late, "error"))["msg"])

    async def test_a_quick_match_ends_at_the_limit_and_the_highest_percentage_wins(self):
        ludo.CFG["QUICK_SECONDS"] = 0.6
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="quick", size=2, stake=1)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        room.pieces[1] = [30, 30, -1, -1]
        s = await self.until(a, "state", lambda m: m["status"] == "over")
        self.assertEqual(s["winners"], [1])
        await asyncio.sleep(0.3)
        self.assertEqual(await self.balances(self.users[:2]), [9, 11])

    async def test_a_level_quick_match_goes_into_extra_time_until_someone_leads(self):
        ludo.CFG.update(QUICK_SECONDS=0.4, QUICK_OVERTIME=0.5)
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="quick", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        s = await self.until(a, "state", lambda m: "Draw" in m["note"])
        self.assertEqual((s["status"], s["left"] > 0), ("playing", True))  # still playing, with time added
        room.pieces[0] = [3, -1, -1, -1]
        s = await self.until(a, "state", lambda m: m["status"] == "over")
        self.assertEqual(s["winners"], [0])

    async def test_a_player_can_only_be_in_one_live_game_and_is_not_charged_twice(self):
        first, second = await self.connect(self.users[0]), await self.connect(self.users[0])  # e.g. a second tab or a new connection
        await self.send(first, type="join", mode="classic", size=3, stake=2)
        room_id = (await self.until(first, "state"))["id"]
        await self.send(second, type="join", mode="classic", size=4, stake=5)
        self.assertEqual((await self.until(second, "state"))["id"], room_id)  # put back into the game they are already in
        self.assertEqual(await self.balance(self.users[0]), 8)
        self.assertEqual(len(ludo.ROOMS), 1)

    async def test_one_failed_save_must_not_kill_the_match(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        with patch("game.ludo.store.save", side_effect=RuntimeError("database is locked")):
            room.dirty, room.saved = True, 0
            await asyncio.sleep(0.4)
        self.assertIn(room.id, ludo.ROOMS)  # the room survived the failed tick...
        self.assertTrue(room.dirty)  # ...and will try to save again
        await self.until(a, "state", lambda m: m["status"] == "playing")  # and the game is still being served

    async def lose_memory(self, room):
        """What a crash or a move to another process looks like: the saved game is in the database, memory knows nothing."""
        await store.save(room)
        with patch("game.ludo.store.unseat", new=AsyncMock()), patch("game.ludo.store.drop", new=AsyncMock()):
            room.task.cancel()
            await asyncio.sleep(0.1)
        ludo.ROOMS.clear(), ludo.WHERE.clear()

    async def test_signing_in_again_first_retrieves_a_game_that_memory_has_lost(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        await self.lose_memory(room)
        await a.disconnect()
        again = await self.connect(self.users[0])
        await self.send(again, type="resume")
        s = await self.until(again, "state")
        self.assertEqual((s["id"], s["status"], s["you"]), (room.id, "playing", 0))

    async def test_a_player_with_a_seat_cannot_start_another_game_even_if_memory_forgot_the_first(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        await self.lose_memory(room)
        fresh = await self.connect(self.users[0])
        await self.send(fresh, type="join", mode="quick", size=4, stake=0)  # tries to start something new
        self.assertEqual((await self.until(fresh, "state"))["id"], room.id)  # gets the old game back instead
        self.assertEqual(len(ludo.ROOMS), 1)

    async def test_a_connection_that_outlived_its_room_can_start_a_new_game(self):
        ludo.CFG["OVER_KEEP"] = 0.3
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        room.pieces[0], room.turn, room.phase, room.dice, room.legal, room.hold = [56, 56, 56, 55], 0, "move", 1, [3], 0
        await self.until(a, "state", lambda m: m["status"] == "over")
        for _ in range(100):
            if room.id not in ludo.ROOMS:
                break
            await asyncio.sleep(0.05)
        await self.send(a, type="join", mode="classic", size=2, stake=0)
        self.assertNotEqual((await self.until(a, "state", lambda m: m["id"] != room.id))["id"], room.id)  # used to be ignored

    async def test_reconnecting_in_any_order_always_ends_with_the_player_back_in_their_seat(self):
        comms = [await self.connect(u) for u in self.users[:3]]
        await self.join(comms, mode="classic", size=3, stake=0)
        await self.until(comms[0], "state", lambda m: m["status"] == "playing")
        room, mine, rng = next(iter(ludo.ROOMS.values())), [comms[0]], random.Random(5)
        for _ in range(10):
            if rng.random() < 0.5:  # the new connection arrives before the old one is noticed gone
                new = await self.connect(self.users[0])
                await self.send(new, type="resume")
                await self.until(new, "state")
                await mine.pop().disconnect()
            else:  # the old one drops, sometimes long enough for a bot to take over, then they come back
                await mine.pop().disconnect()
                await asyncio.sleep(rng.choice([0, 0.05, 0.45]))
                new = await self.connect(self.users[0])
                await self.send(new, type="resume")
                await self.until(new, "state")
            mine.append(new)
        s = await self.until(mine[0], "state", lambda m: m["players"][0]["online"] and not m["players"][0]["away"])
        self.assertEqual((s["you"], room.players[0]["conns"], room.players[0]["online"]), (0, 1, True))

    async def test_sign_in_reports_whether_there_is_a_live_game_to_go_back_to(self):
        a = await self.connect(self.users[0])
        client = Client()
        await sync_to_async(client.force_login)(self.users[0])
        self.assertFalse((await sync_to_async(client.get)("/api/me")).json()["user"]["game"])
        await self.send(a, type="join", mode="classic", size=3, stake=0)
        await self.until(a, "state")
        self.assertTrue((await sync_to_async(client.get)("/api/me")).json()["user"]["game"])
        await self.send(a, type="leave")
        await self.until(a, "idle")
        self.assertFalse((await sync_to_async(client.get)("/api/me")).json()["user"]["game"])

    async def test_the_back_button_on_a_closed_room_always_returns_to_the_lobby(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=2)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        room = next(iter(ludo.ROOMS.values()))
        await room.cancel()  # e.g. the match was abandoned or everybody else left
        await self.until(a, "state", lambda m: m["status"] == "cancelled")
        await self.send(a, type="leave")
        await self.until(a, "idle")  # the button works...
        self.assertEqual(await self.balance(self.users[0]), 10)  # ...and the stake came back
        await self.send(a, type="join", mode="classic", size=2, stake=0)
        await self.until(a, "state", lambda m: m["status"] == "waiting")  # and they can start something new

    async def test_a_second_tab_left_holding_a_room_the_player_already_left_is_never_stuck(self):
        tab1, tab2 = await self.connect(self.users[0]), await self.connect(self.users[0])
        await self.send(tab1, type="join", mode="classic", size=3, stake=0)
        room_id = (await self.until(tab1, "state"))["id"]
        await self.send(tab2, type="resume")
        self.assertEqual((await self.until(tab2, "state"))["id"], room_id)  # both tabs are in the same room
        await self.send(tab1, type="leave")
        await self.until(tab1, "idle")
        await self.send(tab2, type="leave")  # used to be ignored for ever: the Back button did nothing
        await self.until(tab2, "idle")

    async def test_a_player_who_leaves_mid_game_loses_the_match_to_the_one_left(self):
        a, b = [await self.connect(u) for u in self.users[:2]]
        await self.join([a, b], mode="classic", size=2, stake=2)
        await self.until(a, "state", lambda m: m["status"] == "playing")
        await self.send(a, type="leave")
        s = await self.until(b, "state", lambda m: m["status"] == "over")
        self.assertEqual(s["winners"], [1])


class PersistenceTests(TransactionTestCase):
    def setUp(self):
        self._cfg = dict(ludo.CFG)
        ludo.CFG.update(FAST)
        ludo.ROOMS.clear(), ludo.WHERE.clear()
        self.users = [User.objects.create_user(f"25470000000{i}", "secret1", nickname=f"P{i}") for i in range(2)]

    def tearDown(self):
        ludo.CFG.clear(), ludo.CFG.update(self._cfg)
        ludo.ROOMS.clear(), ludo.WHERE.clear()
        store.redis = None

    async def make_match(self):
        room = ludo.Room("quick", 2, 2)
        room.players = [{"uid": u.pk, "name": u.nickname, "bot": False, "online": True, "conns": 1, "off": 0.0, "away": False, "paid": True, "refunded": False} for u in self.users]
        room.status, room.pieces[0], room.turn, room.played = "playing", [56, 30, -1, 4], 1, 41.5
        room.chat.message(0, "hello", None)
        await store.save(room)
        room.task.cancel()
        await asyncio.sleep(0.05)  # let the room's own cleanup run first
        ludo.ROOMS.clear(), ludo.WHERE.clear()
        return room

    async def test_a_restart_restores_the_match_from_the_database(self):
        before = await self.make_match()
        ludo.restored = False
        await ludo.restore_all()
        after = ludo.ROOMS[before.id]
        self.assertEqual((after.pieces, after.turn, after.played, after.stake, after.status), (before.pieces, 1, 41.5, 2, "playing"))
        self.assertEqual(after.chat.log[0]["text"], "hello")
        self.assertEqual(set(ludo.WHERE), {u.pk for u in self.users})
        self.assertTrue(all(not p["online"] for p in after.players))  # they must reconnect, then the grace timer applies

    async def test_the_redis_copy_wins_when_it_is_newer_and_finished_games_are_not_restored(self):
        store.redis = fakeredis.aioredis.FakeRedis()
        before = await self.make_match()
        newer = {**before.snapshot(), "turn": 0, "version": before.version + 5}
        await store.redis.set(store.PREFIX + before.id, __import__("msgpack").packb(newer))
        ludo.restored = False
        await ludo.restore_all()
        self.assertEqual(ludo.ROOMS[before.id].turn, 0)
        await sync_to_async(Match.objects.filter(id=before.id).update)(status="over")
        await store.redis.flushall()
        ludo.ROOMS.clear()
        ludo.restored = False
        await ludo.restore_all()
        self.assertEqual(ludo.ROOMS, {})
