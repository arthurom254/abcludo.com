from django.contrib import admin, messages

from . import services
from .models import Account, BuyRequest, Entry, Transaction, MpesaSendMoneyCallback


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BuyRequest)
class BuyRequestAdmin(ReadOnly):
    list_display = ("id", "user", "coins", "price_kes", "payment_ref", "status", "created", "decided_at")
    list_filter = ("status",)
    search_fields = ("user__phone", "payment_ref")
    actions = ["complete", "reject"]

    @admin.action(description="Mark selected pending purchases as complete (credit coins)")
    def complete(self, request, queryset):
        done = sum(services.decide_buy(pk, True) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} completed, {queryset.count() - done} already decided", messages.SUCCESS)

    @admin.action(description="Reject selected pending purchases")
    def reject(self, request, queryset):
        done = sum(services.decide_buy(pk, False) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} rejected", messages.SUCCESS)


class EntryInline(admin.TabularInline):
    model, extra, can_delete = Entry, 0, False
    readonly_fields = ("account", "amount")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Transaction)
class TransactionAdmin(ReadOnly):
    list_display = ("ref", "kind", "status", "created")
    list_filter = ("kind", "status")
    search_fields = ("ref",)
    inlines = [EntryInline]


@admin.register(Account)
class AccountAdmin(ReadOnly):
    list_display = ("code", "balance", "allow_negative")
    search_fields = ("code",)


@admin.register(MpesaSendMoneyCallback)
class MpesaSendMoneyCallbackAdmin(ReadOnly):
    list_display = ("transaction_id", "name", "amount", "balance", "is_grok")
    search_fields = ("transaction_id","name", "phone_number")
