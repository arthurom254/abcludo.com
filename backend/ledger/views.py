from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST

from accounts.views import body

from . import services
from .models import BuyRequest, WithdrawRequest


def _buy(r):
    return {"id": r.pk, "coins": r.coins, "price_kes": r.price_kes, "priceKes": r.price_kes, "status": r.status,
            "transactionId": r.payment_ref, "created": r.created.isoformat()}


def _withdrawal(r):
    return {"id": r.pk, "coins": r.coins, "fee": r.fee, "payoutKes": r.payout_kes, "status": r.status, "created": r.created.isoformat()}


def _buys(user):
    return [_buy(r) for r in BuyRequest.objects.filter(user=user).order_by("-id")[:20]]


def _withdrawals(user):
    t = services.terms()
    return {
        "requests": [_withdrawal(r) for r in WithdrawRequest.objects.filter(user=user).order_by("-id")[:20]],
        "limits": t["withdraw"], "coinPriceKes": t["coinPriceKes"],
        "available": services.balance(f"user:{user.pk}"), "awaiting": services.awaiting(user.pk),
    }


@require_http_methods(["GET", "POST"])
def buy(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in first"}, status=401)
    created = None
    if request.method == "POST":
        data = body(request)
        try:
            created = services.request_buy(request.user, data.get("coins"), data.get("payment_ref", ""))
        except services.BuyRefused as e:
            return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"requests": _buys(request.user), **({"request": _buy(created)} if created else {})},
                        status=201 if request.method == "POST" else 200)


@require_POST
def buy_confirm(request):
    """The player submits the M-Pesa code of the payment they made for one of their pending purchases."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in first"}, status=401)
    data = body(request)
    try:
        req = services.confirm_buy(request.user, data.get("id"), data.get("transactionId"))
    except services.BuyRefused as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"requests": _buys(request.user), "request": _buy(req)})


@require_http_methods(["GET", "POST"])
def withdraw(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in first"}, status=401)
    if request.method == "POST":
        try:
            services.request_withdraw(request.user, body(request).get("coins"))
        except services.WithdrawRefused as e:
            return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse(_withdrawals(request.user), status=201 if request.method == "POST" else 200)


@require_http_methods(["GET"])
def terms(request):
    """Public: the terms page reads its numbers from here, which reads them from settings."""
    return JsonResponse(services.terms())
