from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("phone", "nickname", "is_staff", "date_joined")
    search_fields = ("phone", "nickname")
    readonly_fields = ("password", "last_login", "date_joined")
