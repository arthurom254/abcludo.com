from django.db import models


class Match(models.Model):
    """Durable copy of a room. The engine writes it as the game moves, so a restart can pick the match back up."""

    id = models.CharField(max_length=16, primary_key=True)
    status = models.CharField(max_length=10, db_index=True)  # waiting, playing, over, cancelled
    mode = models.CharField(max_length=8)
    stake = models.PositiveIntegerField(default=0)
    size = models.PositiveSmallIntegerField()
    winners = models.JSONField(default=list)  # user ids
    state = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)


class Seat(models.Model):
    """Which live match a user is in. The unique user makes "one game at a time" a rule of the database, so it holds
    across tabs, devices and processes, and a returning player's game can be found even if memory lost it."""

    user_id = models.BigIntegerField(unique=True)
    match_id = models.CharField(max_length=16, db_index=True)
