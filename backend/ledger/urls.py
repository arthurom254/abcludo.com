from django.urls import path

from . import views

urlpatterns = [
    path("buy", views.buy), path("buy/confirm", views.buy_confirm),
    path("withdraw", views.withdraw), path("terms", views.terms),
]
