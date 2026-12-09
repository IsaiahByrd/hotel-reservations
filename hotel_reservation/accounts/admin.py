from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


class CustomUserAdmin(UserAdmin):
    model = User

    list_display = ["username", "email", "first_name", "last_name", "is_staff"]

    # # custom fields for editing user
    # fieldsets = UserAdmin.fieldsets + (
    #     ('Extra Info', {'fields': ('first_name', 'last_name')}),
    # )
    
    # custom fields for adding user
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Guest Info", {"fields": ("first_name", "last_name", "email")}),
    )


admin.site.register(User, CustomUserAdmin)