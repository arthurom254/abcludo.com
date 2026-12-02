import msgpack
from asgiref.sync import sync_to_async
from django.conf import settings

from django.db import IntegrityError

from .models import Match, Seat

redis = None
if settings.REDIS_URL:
    import redis.asyncio as aioredis

    redis = aioredis.from_url(settings.REDIS_URL)

PREFIX = "ludo:room:"


async def save(room):
    """Write-through: the database is the record, Redis is the hot copy. The higher version wins on load."""
    room.version += 1
    state = room.snapshot()
    await sync_to_async(Match.objects.update_or_create)(id=room.id, defaults={
        "status": room.status, "mode": room.mode, "stake": room.stake, "size": room.size,
        "winners": [room.players[i]["uid"] for i in room.winners], "state": state, "version": room.version,
    })
    if redis:
        await redis.set(PREFIX + room.id, msgpack.packb(state), ex=86400)


async def drop(room):
    if redis:
        await redis.delete(PREFIX + room.id)


async def load_all():
    rows = await sync_to_async(list)(Match.objects.filter(status__in=["waiting", "playing"]).values_list("state", flat=True))
    states = {s["id"]: s for s in rows}
    if redis:
        async for key in redis.scan_iter(PREFIX + "*"):
            raw = await redis.get(key)
            state = msgpack.unpackb(raw, raw=False) if raw else None
            if state and state["status"] in ("waiting", "playing") and state["version"] >= states.get(state["id"], {"version": -1})["version"]:
                states[state["id"]] = state
    return list(states.values())


async def seat(uid, match_id):
    """Take the user's one seat. False if they already hold one (a live game elsewhere)."""
    try:
        await sync_to_async(Seat.objects.create)(user_id=uid, match_id=match_id)
        return True
    except IntegrityError:
        return False


async def unseat(uids):
    await sync_to_async(Seat.objects.filter(user_id__in=uids).delete)()


@sync_to_async
def live_state(uid):
    """The saved state of the live match this user has a seat in, or None (a seat with nothing behind it is cleared)."""
    held = Seat.objects.filter(user_id=uid).first()
    if not held:
        return None
    state = Match.objects.filter(id=held.match_id, status__in=["waiting", "playing"]).values_list("state", flat=True).first()
    if not state:
        held.delete()
    return state


@sync_to_async
def has_live_game(uid):
    return Seat.objects.filter(user_id=uid).exists()
