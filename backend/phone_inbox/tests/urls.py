from django.urls import include, path

urlpatterns = [path("phone/", include("phone_inbox.urls"))]
