import msgpack
from asgiref.sync import sync_to_async
from django.conf import settings

from .models import Match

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
