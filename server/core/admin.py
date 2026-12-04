from django.contrib import admin

from core.models import UserMeta


@admin.register(UserMeta)
class UserMetaAdmin(admin.ModelAdmin):
    list_display = ("user", "email_verified", "free_access", "daily_word_goal")
    list_editable = ("email_verified", "free_access")
    search_fields = ("user__email", "user__username")
