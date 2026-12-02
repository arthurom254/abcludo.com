import time

from channels.generic.websocket import AsyncWebsocketConsumer

from . import ludo
from .codec import pack, unpack
from .ludo import JoinError, Seated


class LudoConsumer(AsyncWebsocketConsumer):
    """Binary msgpack frames only. Requires a signed-in session (the cookie set at login)."""

    async def connect(self):
        self.user, self.room, self.me = self.scope["user"], None, None
        if not self.user.is_authenticated:
            return await self.close(code=4401)
        await self.accept()
        await ludo.restore_all()

    async def disconnect(self, code):
        if self.room:
            await self.channel_layer.group_discard(self.room.id, self.channel_name)
            self.me["conns"] -= 1
            self.me["online"] = self.me["conns"] > 0  # the grace timer starts, then a bot covers the seat
            self.room.dirty = True
            await self.room.push()

    async def send_msg(self, message):
        await self.send(bytes_data=pack(message))

    async def attach(self, room, me):
        self.room, self.me = room, me
        me.update(conns=me["conns"] + 1, online=True, off=0.0, away=False)
        await self.channel_layer.group_add(room.id, self.channel_name)
        await self.send_msg({"type": "history", "log": room.chat.visible(room.players.index(me))})
        await room.push()

    async def receive(self, text_data=None, bytes_data=None):
        try:
            m = unpack(bytes_data)
            kind = m["type"]
        except Exception:
            return await self.close(code=4400)  # text frames and malformed binary are refused
        room, me = self.room, self.me
        if room and (ludo.ROOMS.get(room.id) is not room or me not in room.players):  # the room ended, or this player is no longer in it (left from another tab): forget it
            await self.channel_layer.group_discard(room.id, self.channel_name)
            room = me = self.room = self.me = None
            if kind not in ("resume", "join", "create", "code"):
                return await self.send_msg({"type": "idle"})
        idx = room.players.index(me) if room and me in room.players else -1
        if kind in ("resume", "join", "create", "code") and not room:
            try:
                existing = await ludo.rejoin(self.user)  # first: is this player already in a live game? then put them back in it
                if not existing and kind != "resume":
                    try:
                        return await self.attach(*await ludo.join_room(self.user, m.get("mode"), m.get("size"), m.get("stake"), m.get("code") if kind == "code" else None, kind == "create", m.get("minutes")))
                    except Seated:
                        existing = await ludo.rejoin(self.user)
                if existing:
                    return await self.attach(existing, next(p for p in existing.players if p["uid"] == self.user.pk))
                await self.send_msg({"type": "idle"})
            except JoinError as e:
                await self.send_msg({"type": "error", "msg": str(e)})
        elif kind == "leave" and not room:
            await self.send_msg({"type": "idle"})
        elif not room or idx < 0:
            return
        elif kind == "leave":
            await self.channel_layer.group_discard(room.id, self.channel_name)
            self.room = None
            await room.leave(me)
            me["conns"] = max(0, me["conns"] - 1)
            await room.push()
            await self.send_msg({"type": "idle"})
        elif kind in ("roll", "move") and room.status == "playing" and room.turn == idx and not room.is_paused and (kind == "move" or time.monotonic() >= room.hold):
            room.act(kind, m.get("piece"))
            await room.push()
        elif kind == "chat":
            to = [i for i in m.get("to") or [] if isinstance(i, int) and 0 <= i < len(room.players)] if m.get("to") else None
            msg = room.chat.message(idx, m.get("text", ""), to)
            if msg:
                await room.emit({"type": "chat", **msg}, None if to is None else sorted({*to, idx}))
        elif kind == "typing" and room.chat.allow("typing", idx, 1.5):
            to = [i for i in m.get("to") or [] if isinstance(i, int) and 0 <= i < len(room.players)] if m.get("to") else None
            await room.emit({"type": "typing", "from": idx}, None if to is None else sorted({*to, idx}))
        elif kind == "react":
            code = room.chat.reaction(idx, m.get("code"))
            target = m.get("to")
            targets = [i for i in range(len(room.players)) if i != idx] if target in (None, "all") else [target] if isinstance(target, int) and 0 <= target < len(room.players) and target != idx else []
            if code and targets:
                await room.emit({"type": "react", "from": idx, "to": targets, "code": code}, sorted({*targets, idx}))  # only receivers see it

    async def state(self, event):
        if self.room:
            you = self.room.players.index(self.me) if self.me in self.room.players else -1
            await self.send_msg({**event["data"], "you": you})

    async def event(self, event):
        only = event["only"]
        if self.room and (only is None or (self.me in self.room.players and self.room.players.index(self.me) in only)):
            await self.send_msg(event["event"])
