
from django.contrib import admin
from .models import Match, Seat


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "status",
        "size",
        "stake",
        "winners",
        "mode",
        "created",
        "updated",
    ]


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ["user_id", "match_id"]
