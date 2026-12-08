from django.contrib import admin
from django.urls import include, path, re_path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("ledger.urls")),
    path("api/phone/254/", include("phone_inbox.urls")),
    # last: everything else (/, /profile, /terms, /join/ABC123 ...) is the single-page app
    re_path(r"^(?!(?:api|admin|static|ws)(?:/|$))(?P<path>.*)$", views.frontend),
]
