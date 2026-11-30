from django.urls import path

from .consumers import LudoConsumer

websocket_urlpatterns = [path("ws/ludo/", LudoConsumer.as_asgi())]
