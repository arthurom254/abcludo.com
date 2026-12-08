from django.contrib import admin, messages

from . import services
from .models import Account, BuyRequest, Entry, MpesaSendMoneyCallback, Transaction, WithdrawRequest


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BuyRequest)
class BuyRequestAdmin(ReadOnly):
    list_display = ("id", "user", "coins", "price_kes", "payment_ref", "status", "callback", "created", "decided_at")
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


@admin.register(WithdrawRequest)
class WithdrawRequestAdmin(ReadOnly):
    list_display = ("id", "user", "coins", "fee", "payout_kes", "phone", "status", "callback", "created", "decided_at")
    list_filter = ("status",)
    search_fields = ("user__phone", "phone", "callback__transaction_id")
    actions = ["paid", "return_coins"]

    @admin.action(description="Mark selected awaiting withdrawals as paid (without an SMS: you sent the money yourself)")
    def paid(self, request, queryset):
        done = sum(services.decide_withdraw(pk, True) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} marked paid, {queryset.count() - done} already decided", messages.SUCCESS)

    @admin.action(description="Return the coins of selected awaiting withdrawals to the players")
    def return_coins(self, request, queryset):
        done = sum(services.decide_withdraw(pk, False) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} returned, {queryset.count() - done} already decided", messages.SUCCESS)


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
    list_display = ("transaction_id", "direction", "name", "phone_number", "amount", "balance", "is_grok", "transaction_at")
    list_filter = ("direction", "is_grok")
    search_fields = ("transaction_id", "name", "phone_number")
