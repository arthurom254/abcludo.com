from django.contrib import admin

from .models import Heartbeat, Message


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("sender", "short_body", "received_at", "created_at")
    list_filter = ("sender",)
    search_fields = ("sender", "body")
    readonly_fields = ("digest", "created_at")

    @admin.display(description="Message")
    def short_body(self, obj: Message) -> str:
        return obj.body[:60]


@admin.register(Heartbeat)
class HeartbeatAdmin(admin.ModelAdmin):
    list_display = ("last_seen", "payload")
