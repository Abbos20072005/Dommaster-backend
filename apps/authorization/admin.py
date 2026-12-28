from django.contrib import admin
from .models import Customer, OTP, FcmToken, CustomerAddresses, PasswordResetToken, StaffProfile, TelegramLink, \
    TelegramLinkToken, CustomerRoleChange, CustomerProfessionChange, Profession, ProfessionCategory
from django.contrib.auth.hashers import make_password
from unfold.admin import ModelAdmin, TabularInline
from apps.base.admin_actions import mark_verified, mark_unverified, mark_default, get_model_fields


@admin.register(Customer)
class CustomerAdmin(ModelAdmin):
    list_display = get_model_fields(Customer, exclude=("password",))
    list_display_links = ('id', 'full_name')
    search_fields = ('full_name', 'phone_number', 'email')
    list_filter = ('verified', 'role', 'created_at')
    # role prorab = PRO: granted / revoked only through the admin API, which keeps the history
    readonly_fields = ('role', 'profession', 'profession_source', 'profession_platform', 'profession_set_at',
                       'profession_skips', 'profession_skipped_at')
    date_hierarchy = "created_at"
    actions = [mark_verified, mark_unverified]

    def save_model(self, request, obj, form, change):
        password = form.cleaned_data.get('password')
        if password and not change or form.initial['password'] != password:
            obj.password = make_password(password)
        super().save_model(request, obj, form, change)


@admin.register(OTP)
class OTPAdmin(ModelAdmin):
    list_display = get_model_fields(OTP)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "otp_code")
    list_filter = ("resend", "channel", "created_at")
    date_hierarchy = "created_at"
    list_per_page = 25


@admin.register(FcmToken)
class FcmTokenAdmin(ModelAdmin):
    list_display = get_model_fields(FcmToken)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "device_id", "fcm_token")
    list_filter = ("created_at",)
    autocomplete_fields = ("customer",)
    date_hierarchy = "created_at"


@admin.register(CustomerAddresses)
class CustomerAddressesAdmin(ModelAdmin):
    list_display = get_model_fields(CustomerAddresses)
    list_display_links = ("id", "customer")
    search_fields = ("name", "location_name", "customer__full_name", "customer__phone_number")
    list_filter = ("is_default", "created_at")
    autocomplete_fields = ("customer",)
    date_hierarchy = "created_at"
    actions = [mark_default]


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(ModelAdmin):
    list_display = get_model_fields(PasswordResetToken)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "token")
    list_filter = ("is_used", "expires_at")
    autocomplete_fields = ("customer",)


@admin.register(TelegramLink)
class TelegramLinkAdmin(ModelAdmin):
    list_display = get_model_fields(TelegramLink)
    list_display_links = ("id", "phone_number")
    search_fields = ("phone_number", "username", "first_name", "chat_id")
    date_hierarchy = "created_at"


@admin.register(TelegramLinkToken)
class TelegramLinkTokenAdmin(ModelAdmin):
    list_display = ("id", "customer", "chat_id", "is_used", "expires_at", "created_at")
    list_display_links = ("id", "customer")
    search_fields = ("customer__phone_number",)
    list_filter = ("is_used", "created_at")
    autocomplete_fields = ("customer", "otp")
    date_hierarchy = "created_at"


@admin.register(StaffProfile)
class StaffProfileAdmin(ModelAdmin):
    list_display = ("id", "user", "full_name", "position", "must_change_password", "failed_login_attempts",
                    "created_by", "created_at")
    list_display_links = ("id", "user")
    search_fields = ("full_name", "position", "user__username")
    list_filter = ("must_change_password", "created_at")
    autocomplete_fields = ("user", "created_by")


class ProfessionCategoryInline(TabularInline):
    model = ProfessionCategory
    extra = 0


@admin.register(Profession)
class ProfessionAdmin(ModelAdmin):
    list_display = ("id", "code", "name", "position", "is_active")
    list_display_links = ("id", "code")
    search_fields = ("code", "name_ru", "name_uz")
    inlines = [ProfessionCategoryInline]

    def get_readonly_fields(self, request, obj=None):
        return ("code",) if obj else ()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CustomerRoleChange)
class CustomerRoleChangeAdmin(ModelAdmin):
    list_display = get_model_fields(CustomerRoleChange)
    list_display_links = ("id", "customer")
    search_fields = ("customer__full_name", "customer__phone_number", "reason")
    list_filter = ("new_value", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CustomerProfessionChange)
class CustomerProfessionChangeAdmin(CustomerRoleChangeAdmin):
    list_display = get_model_fields(CustomerProfessionChange)
    search_fields = ("customer__full_name", "customer__phone_number")
    list_filter = ("new_profession", "source", "created_at")
