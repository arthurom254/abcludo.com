import json

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods, require_POST
from django.conf import settings

from ledger import services as ledger

from .models import User
from .phone import normalize

LOCK_AFTER, LOCK_SECONDS = 5, 300


def body(request):
    try:
        data = json.loads(request.body or b"{}")
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def me_json(user):
    from game.models import Seat  # checked first at sign-in: does this player have a live game to go back to?

    return {"id": user.pk, "nickname": user.nickname, "phone": user.phone, "coins": ledger.balance(f"user:{user.pk}"),
            "awaiting": ledger.awaiting(user.pk), "game": Seat.objects.filter(user_id=user.pk).exists()}


@require_http_methods(["GET"])
@ensure_csrf_cookie
def me(request):
    if not request.user.is_authenticated:
        return JsonResponse({"user": None})
    return JsonResponse({"user": me_json(request.user)})


@require_POST
def register(request):
    data = body(request)
    phone, nickname, password = normalize(data.get("phone")), str(data.get("nickname", "")).strip()[:14], str(data.get("password", ""))
    if not phone or not nickname:
        return JsonResponse({"error": "Enter a valid Kenyan phone number and a nickname"}, status=400)
    try:
        validate_password(password)
    except ValidationError as e:
        return JsonResponse({"error": " ".join(e.messages)}, status=400)
    try:
        user = User.objects.create_user(phone, password, nickname=nickname)
    except IntegrityError:
        return JsonResponse({"error": "That phone number is already registered"}, status=409)
    if settings.SIGNUP_COINS:
        ledger.post(f"signup:{user.pk}", "signup", {"mint": -settings.SIGNUP_COINS, f"user:{user.pk}": settings.SIGNUP_COINS})
    login(request, user)
    return JsonResponse({"user": me_json(user)}, status=201)


@require_POST
def login_view(request):
    data = body(request)
    phone = normalize(data.get("phone"))
    key = f"login-fail:{phone}:{request.META.get('REMOTE_ADDR')}"
    if cache.get(key, 0) >= LOCK_AFTER:
        return JsonResponse({"error": "Too many attempts, try again in a few minutes"}, status=429)
    user = authenticate(request, username=phone, password=str(data.get("password", ""))) if phone else None
    if not user:
        cache.set(key, cache.get(key, 0) + 1, LOCK_SECONDS)
        return JsonResponse({"error": "Wrong phone number or password"}, status=401)
    cache.delete(key)
    login(request, user)
    return JsonResponse({"user": me_json(user)})


@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({"user": None})
