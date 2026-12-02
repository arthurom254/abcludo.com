import asyncio
import logging
import random
import secrets
import time

from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer
from django.conf import settings

from ledger import services as ledger

from . import store
from .chat import Chat

log = logging.getLogger(__name__)
CFG = settings.LUDO
SEATS = {2: [0, 2], 3: [0, 1, 2], 4: [0, 1, 2, 3]}  # 0 green, 1 red, 2 blue, 3 yellow
START = [0, 13, 26, 39]  # first loop cell per colour on the 52-cell loop
SAFE = {0, 8, 13, 21, 26, 34, 39, 47}  # start cells and star cells
TICK = 0.25
PERSIST = ("id", "code", "quick_seconds", "mode", "size", "stake", "private", "status", "pieces", "turn", "phase", "dice", "rolls", "legal",
           "sixes", "winners", "note", "stats", "played", "paid_out", "count", "turn_left", "version", "players")
ROOMS, WHERE, restoring = {}, {}, asyncio.Lock()
restored = False


class JoinError(Exception):
    pass


class Seated(JoinError):
    """The user already holds a seat in a live game."""


class Room:
    """One match. A piece is -1 in the yard, 0..50 on the loop, 51..55 in the home column, 56 home."""

    def __init__(self, mode, size, stake, private=False, id=None, quick_seconds=None):
        self.id, self.mode, self.size, self.stake, self.private = id or secrets.token_hex(4), mode, size, stake, private
        self.quick_seconds = quick_seconds or CFG["QUICK_SECONDS"]
        self.code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6)) if private else None
        self.players, self.status, self.count, self.winners, self.version = [], "waiting", None, [], 0
        self.pieces = [[-1] * 4 for _ in range(size)]
        self.stats = [[0] * 6 for _ in range(size)]
        self.turn = self.sixes = self.rolls = 0
        self.phase, self.dice, self.legal, self.note = "roll", 0, [], ""
        self.played = self.paused = self.gone = self.over_for = 0.0
        self.turn_left, self.hold, self.saved = CFG["TURN_SECONDS"], 0.0, 0.0
        self.paid_out = self.dirty = self.is_paused = False
        self.last = self.last_push = 0.0
        self.chat = Chat()
        ROOMS[self.id] = self
        self.task = asyncio.create_task(self.run())

    def snapshot(self):
        return {**{k: getattr(self, k) for k in PERSIST}, "chat": self.chat.log}

    @classmethod
    def restore(cls, state):
        room = cls(state["mode"], state["size"], state["stake"], state["private"], state["id"])
        for key in PERSIST:
            if key in state:
                setattr(room, key, state[key])
        room.chat = Chat(state.get("chat"))
        for p in room.players:  # nobody is connected after a restart; the usual grace period applies
            p.update(online=False, off=0.0, conns=0, away=False)
            WHERE[p["uid"]] = room.id
        room.dirty = True
        return room

    def pct(self, p):
        """Progress. Never 100 while a piece is still a step away: that only shows once all four are home."""
        row = self.pieces[p]
        return 100 if all(x == 56 for x in row) else min(99, round(sum(max(0, x) for x in row) * 100 / 224))

    def view(self):
        grace = CFG["DISCONNECT_GRACE"]
        return {
            "type": "state", "id": self.id, "code": self.code, "mode": self.mode, "size": self.size, "stake": self.stake,
            "status": self.status, "count": self.count, "turn": self.turn, "phase": self.phase, "dice": self.dice,
            "rolls": self.rolls, "legal": self.legal, "winners": self.winners, "note": self.note, "pieces": self.pieces,
            "stats": self.stats, "played": round(self.played, 1), "paused": self.is_paused, "grace": grace,
            "left": max(0, self.quick_seconds - self.played) if self.mode == "quick" else None,
            "turn_left": round(self.turn_left, 1), "turn_total": CFG["TURN_SECONDS"], "wait": round(max(0.0, self.hold - time.monotonic()), 2),
            "players": [{
                "name": p["name"], "seat": SEATS[self.size][i], "online": p["online"] or p["bot"], "away": p["away"] or p["bot"],
                "drop": max(0, grace - p["off"]) if not p["online"] and not p["bot"] and p["off"] < grace else None, "pct": self.pct(i),
            } for i, p in enumerate(self.players)],
        }

    async def push(self):
        await get_channel_layer().group_send(self.id, {"type": "state", "data": self.view()})

    async def emit(self, event, only=None):
        await get_channel_layer().group_send(self.id, {"type": "event", "event": event, "only": only})

    def act(self, kind, piece=None):
        """The current player rolls, or moves one of the pieces the last roll made legal."""
        mine, seat, name = self.pieces[self.turn], SEATS[self.size][self.turn], self.players[self.turn]["name"]
        if kind == "roll" and self.phase == "roll":
            self.dice, self.note, self.rolls = random.randint(1, 6), "", self.rolls + 1
            self.stats[self.turn][self.dice - 1] += 1
            self.sixes = self.sixes + 1 if self.dice == 6 else 0
            self.legal = [] if self.sixes == 3 else [
                i for i, x in enumerate(mine) if (x < 0 and self.dice == 6) or 0 <= x and x + self.dice <= 56
            ]
            self.note = "Three sixes, turn lost" if self.sixes == 3 else "" if self.legal else "No move possible"
            self.phase, self.hold = ("move" if self.legal else "pass"), time.monotonic() + CFG["DICE_HOLD"]
        elif kind == "move" and self.phase == "move" and piece in self.legal:
            steps = 1 if mine[piece] < 0 else self.dice
            mine[piece] = 0 if mine[piece] < 0 else mine[piece] + self.dice
            bonus, cut = self.dice == 6 or mine[piece] == 56, False
            self.note = f"{name} got a piece home" if mine[piece] == 56 else ""
            cell = (START[seat] + mine[piece]) % 52
            if mine[piece] <= 50 and cell not in SAFE:
                for j, row in enumerate(self.pieces):
                    for k, x in enumerate(row):
                        if j != self.turn and 0 <= x <= 50 and (START[SEATS[self.size][j]] + x) % 52 == cell:
                            row[k], bonus, cut, self.note = -1, True, True, f"{name} captured {self.players[j]['name']}"
            self.phase, self.legal = ("roll" if bonus else "pass"), []
            self.hold = time.monotonic() + steps * 0.14 + 0.4 + (CFG["CUT_HOLD"] if cut else 0)
            if all(x == 56 for x in mine):
                self.finish([self.turn])
        else:
            return
        self.turn_left, self.dirty = CFG["TURN_SECONDS"], True

    def finish(self, winners):
        self.status, self.winners, self.over_for, self.dirty = "over", winners, 0.0, True

    async def pay(self, p, kind, moves):
        await sync_to_async(ledger.post)(f"{kind}:{self.id}:{p['uid']}" if p else f"{kind}:{self.id}", kind, moves)

    async def refund(self, p):
        if self.stake and p["paid"] and not p["refunded"]:
            await self.pay(p, "refund", {f"escrow:{self.id}": -self.stake, f"user:{p['uid']}": self.stake})  # idempotent, so safe to retry
            p["refunded"] = True

    async def leave(self, p):
        WHERE.pop(p["uid"], None)
        await store.unseat([p["uid"]])
        if self.status == "waiting":
            self.players.remove(p)
            self.count = None
            await self.refund(p)
        elif self.status == "playing":
            p["bot"] = True  # leaving mid-game forfeits the stake; the seat becomes a bot for good
        self.dirty = True

    async def cancel(self):
        self.status, self.dirty = "cancelled", True

    async def payout(self):
        pot = self.stake * len(self.players)
        rake = pot * CFG["RAKE_PERCENT"] // 100
        share = (pot - rake) // len(self.winners)
        moves = {f"escrow:{self.id}": -pot, **({"house": rake} if rake else {})}
        for n, w in enumerate(self.winners):  # a quick-match tie splits the pot; the first winner takes the remainder
            moves[f"user:{self.players[w]['uid']}"] = share + ((pot - rake) - share * len(self.winners) if n == 0 else 0)
        await self.pay(None, "payout", moves)
        self.paid_out, self.dirty = True, True

    async def run(self):
        self.last = self.last_push = time.monotonic()
        try:
            while True:
                await asyncio.sleep(TICK)
                try:
                    if await self.tick():
                        break
                except Exception:  # a locked database or a failed payout must never end the match: log it, retry next tick
                    log.exception("room %s: tick failed, will retry", self.id)
        finally:
            ROOMS.pop(self.id, None)
            for p in self.players:
                WHERE.pop(p["uid"], None)
            try:
                await store.unseat([p["uid"] for p in self.players])
                if self.status in ("over", "cancelled"):
                    await store.save(self)
                await store.drop(self)
            except Exception:
                log.exception("room %s: cleanup failed", self.id)

    async def tick(self):
        """One step of the match. Returns True when the room is finished and can be removed."""
        now = time.monotonic()
        dt, self.last = now - self.last, now
        if self.status == "cancelled":  # refunds are retried every tick until they have all gone through
            for p in self.players:
                await self.refund(p)
            await self.push()
            return all(p["refunded"] or not p["paid"] or not self.stake for p in self.players)
        real = [p for p in self.players if not p["bot"]]
        live = [p for p in real if p["online"]]
        for p in real:
            p["off"] = 0.0 if p["online"] else p["off"] + dt
            p["away"] = not p["online"] and p["off"] >= CFG["DISCONNECT_GRACE"]
        changed, before = False, self.status
        if self.status == "waiting":
            self.gone = 0.0 if live else self.gone + dt
            for p in [p for p in real if p["off"] > 30]:
                await self.leave(p)
            full = len(self.players) == self.size and all(p["paid"] for p in self.players) and len(live) == self.size
            if self.gone > (5 if not self.players else 120):
                await self.cancel()
            elif full and self.count is None:
                self.count = float(CFG["START_COUNT"])
            elif self.count is not None:
                self.count = self.count - dt if full else None
                if self.count is not None and self.count <= 0:
                    self.status, self.count, self.turn_left, self.dirty = "playing", None, CFG["TURN_SECONDS"], True
        elif self.status == "playing":
            self.is_paused = not live  # a bot covers dropped players, so the game only waits when nobody is here
            if not real:
                await self.cancel()
            elif len(real) == 1:
                self.finish([self.players.index(real[0])])  # everyone else left the match
            elif self.is_paused:
                self.paused += dt
                if self.paused > CFG["ABANDON"]:
                    await self.cancel()
            else:
                self.paused, self.played = 0.0, self.played + dt
                who, mine = self.players[self.turn], self.pieces[self.turn]
                auto = who["bot"] or who["away"]
                if self.mode == "quick" and self.played >= self.quick_seconds:
                    scores = [sum(max(0, x) for x in row) for row in self.pieces]  # exact progress, not the rounded percentage
                    leaders = [i for i, s in enumerate(scores) if s == max(scores)]
                    if len(leaders) > 1:  # a draw: play on until somebody is ahead
                        self.quick_seconds += CFG["QUICK_OVERTIME"]
                        self.note, self.dirty, changed = "Draw! Extra time until someone leads", True, True
                    else:
                        self.finish(leaders)
                elif self.phase == "pass" and now >= self.hold:
                    self.turn, self.phase, self.turn_left = (self.turn + 1) % self.size, "roll", CFG["TURN_SECONDS"]
                    self.hold, self.sixes, changed = now + CFG["PASS_HOLD"], 0, True
                elif self.phase in ("roll", "move") and now >= self.hold:
                    self.turn_left -= dt
                    if self.phase == "roll" and (auto or self.turn_left <= 0):
                        self.act("roll")
                    elif self.phase == "move" and (auto or self.turn_left <= 0 or len({mine[i] for i in self.legal}) == 1):
                        self.act("move", max(self.legal, key=lambda i: (mine[i] < 0, mine[i])))  # also the only-move autoplay
                    changed = True
        elif self.status == "over":
            if self.stake and not self.paid_out:
                await self.payout()
                changed = True
            self.over_for += dt
            if self.over_for > CFG["OVER_KEEP"]:
                return True
        changed = changed or self.status != before
        if self.dirty and (now - self.saved >= 1 or self.status in ("over", "cancelled")):
            self.saved = now  # retries are throttled to one a second; `dirty` stays set until a save really worked
            await store.save(self)
            self.dirty = False
        if changed or now - self.last_push >= 1:
            self.last_push = now
            await self.push()
        return False


async def restore_all():
    """Called by the first websocket after a server start: bring unfinished matches back."""
    global restored
    async with restoring:
        if not restored:
            restored = True
            for state in await store.load_all():
                if state["id"] not in ROOMS:
                    Room.restore(state)


async def rejoin(user):
    """The live room this user is in: from memory, otherwise retrieved from the database (after a crash or a restart)."""
    room = ROOMS.get(WHERE.get(user.pk))
    if not room:
        state = await store.live_state(user.pk)
        if state and state["id"] not in ROOMS:
            Room.restore(state)
        room = ROOMS.get(WHERE.get(user.pk))
        if not room:
            await store.unseat([user.pk])  # the seat pointed at a game that is gone
    return room


async def join_room(user, mode, size, stake, code=None, create=False, minutes=None):
    """Seat a user in a public match, a private room (create or by code) and charge their stake."""
    if await rejoin(user):
        raise Seated("You are already in a game")
    if code:
        room = next((r for r in ROOMS.values() if r.code == str(code).upper().strip()), None)
        if not room or room.status != "waiting" or room.count is not None or len(room.players) >= room.size:
            raise JoinError("That room is not open any more")
    else:
        if mode not in ("classic", "quick") or size not in (2, 3, 4) or not isinstance(stake, int) or isinstance(stake, bool):
            raise JoinError("Pick a game mode, number of players and stake")
        if not 0 <= stake <= CFG["MAX_STAKE"] or (not create and stake and stake not in CFG["STAKES"]):
            raise JoinError("That stake is not available")
        if mode == "quick" and minutes is not None and (
            not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= CFG["MAX_QUICK_MINUTES"]
            or (not create and minutes not in CFG["QUICK_MINUTES"])
        ):
            raise JoinError("That quick match length is not available")
        seconds = minutes * 60 if mode == "quick" and minutes else CFG["QUICK_SECONDS"]
        room = None if create else next((r for r in ROOMS.values() if not r.private and r.status == "waiting" and r.count is None
                                         and len(r.players) < r.size and (r.mode, r.size, r.stake, r.quick_seconds) == (mode, size, stake, seconds)), None)
        room = room or Room(mode, size, stake, private=create, quick_seconds=seconds)
    me = {"uid": user.pk, "name": user.nickname, "bot": False, "online": True, "conns": 0, "off": 0.0, "away": False, "paid": False, "refunded": False}
    room.players.append(me)
    WHERE[user.pk] = room.id
    if not await store.seat(user.pk, room.id):  # another tab or process got there first: the database allows one seat
        room.players.remove(me)
        WHERE.pop(user.pk, None)
        raise Seated("You are already in a game")
    if room.stake:
        try:
            await sync_to_async(ledger.post)(f"stake:{room.id}:{user.pk}", "stake", {f"user:{user.pk}": -room.stake, f"escrow:{room.id}": room.stake})
        except ledger.InsufficientFunds:
            room.players.remove(me)
            WHERE.pop(user.pk, None)
            await store.unseat([user.pk])
            raise JoinError("Not enough coins for that game") from None
    me["paid"], room.dirty = True, True
    return room, me
