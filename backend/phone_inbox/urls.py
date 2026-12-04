"""Include under any prefix:  path("phone/", include("phone_inbox.urls"))

    <prefix>/            POST  signed SMS   (give the phone this base URL)
    <prefix>/sms/        POST  same as above
    <prefix>/heartbeat/  POST  phone heartbeat
"""
from django.urls import path

from . import views

app_name = "phone_inbox"

urlpatterns = [
    path("", views.receive, name="receive"),
    path("sms/", views.receive, name="receive-sms"),
    path("heartbeat/", views.heartbeat, name="heartbeat"),
]
