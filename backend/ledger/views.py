from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from accounts.views import body

from . import services
from .models import BuyRequest
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework import status, response

class BuyCoins(APIView):
    permission_classes = [IsAuthenticated]
    def get(self):
        return response.Response(status=status.HTTP_200_OK)
    
    def post(self):
        return response.Response(status=status.HTTP_200_OK)
    

@require_http_methods(["GET", "POST"])
def buy(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in first"}, status=401)
    if request.method == "POST":
        data = body(request)
        try:
            services.request_buy(request.user, data.get("coins"), data.get("payment_ref", ""))
        except services.BuyRefused as e:
            return JsonResponse({"error": str(e)}, status=400)
    rows = BuyRequest.objects.filter(user=request.user).order_by("-id")[:20]
    return JsonResponse({"requests": [
        {"id": r.pk, "coins": r.coins, "price_kes": r.price_kes, "status": r.status, "created": r.created.isoformat()} for r in rows
    ]}, status=201 if request.method == "POST" else 200)
