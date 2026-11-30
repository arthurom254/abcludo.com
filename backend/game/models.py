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
