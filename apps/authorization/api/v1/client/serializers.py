from apps.authorization.models import Customer, CustomerAddresses, FcmToken, Profession
from apps.authorization import professions
from rest_framework import serializers
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.authorization.utils import validate_number, normalize_uz_phone
from django.contrib.auth.hashers import make_password
from django.utils import timezone

class FCMTokenDeleteSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=300, required=True)

class FCMTokenRequestSerializer(serializers.Serializer):
    fcm_token = serializers.CharField(max_length=300, required=True)
    device_id = serializers.CharField(max_length=300, required=True)
    platform = serializers.ChoiceField(choices=FcmToken.PLATFORM_CHOICES, required=False,
                                       help_text="Needed for notifications sent to one platform only")

class FCMTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = FcmToken
        fields = (
            "id",
            "customer",
            "device_id",
            "fcm_token",
            "platform",
        )

class ForgotPasswordSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=True, validators=[validate_number])


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)
    confirm_new_password = serializers.CharField(required=True)


class OTPResendSerializer(serializers.Serializer):
    otp_key = serializers.UUIDField()


class TelegramOTPSerializer(serializers.Serializer):
    otp_key = serializers.UUIDField(help_text="otp_key of the latest OTP (from auth/phone/, otp/resend/ ...)")


class OTPVerifySerializer(serializers.Serializer):
    otp_key = serializers.UUIDField()
    otp_code = serializers.IntegerField()
    platform = serializers.ChoiceField(choices=Customer.Platform.choices, required=False, allow_blank=True,
                                       help_text="site / ios / android - where the customer signs in (admin panel)")


class ResetPasswordSerializer(serializers.Serializer):
    reset_token = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)
    confirm_new_password = serializers.CharField(required=True)

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    phone_number = serializers.CharField(max_length=14, required=False, validators=[validate_number])
    password = serializers.CharField(max_length=30, required=True)


class PhoneAuthSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20, help_text="998XXXXXXXXX (12 digits)")
    device_id = serializers.CharField(max_length=300, required=False, allow_blank=True)
    platform = serializers.ChoiceField(choices=Customer.Platform.choices, required=False, allow_blank=True,
                                       help_text="site / ios / android - where the customer signs in (admin panel)")

    def validate_phone_number(self, value):
        try:
            return normalize_uz_phone(value)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages)


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        # no `role`: prorab (PRO) is given only by staff (admin `customers/<id>/role/`); a sent one is ignored
        fields = ("id", "full_name", "email", "phone_number", "password")
        extra_kwargs = {
            "password": {"write_only": True},
            "email": {"required": False, "allow_blank": True, "allow_null": True},
        }

    def create(self, validated_data):
        validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)



class CustomerSerializer(serializers.ModelSerializer):

    class Meta:
        model = Customer
        fields = (
            "id",
            "full_name",
            "phone_number",
            "email",
            "role",
            "avatar",
        )
        # role prorab = PRO: changed by `auth/customer/role/` (kept in the history), a profile update can't set it
        read_only_fields = ("role",)


class ProfessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profession
        fields = ("code", "name", "icon")


class ProfileSerializer(CustomerSerializer):
    """The signed-in customer's own profile; `CustomerSerializer` alone also goes out with public reviews."""
    profession = ProfessionSerializer(read_only=True, allow_null=True)
    ask_profession = serializers.SerializerMethodField(help_text='true = show the "Siz kimsiz?" question now')
    marketing_consent = serializers.BooleanField(required=False, help_text="Consent to advertising pushes")

    class Meta(CustomerSerializer.Meta):
        fields = CustomerSerializer.Meta.fields + ("profession", "ask_profession", "marketing_consent")

    def get_ask_profession(self, obj) -> bool:
        return professions.ask_profession(obj)

    def update(self, instance, validated_data):
        consent = validated_data.get("marketing_consent")
        if consent is not None and consent != instance.marketing_consent:
            instance.marketing_consent_at = timezone.now() if consent else None
        return super().update(instance, validated_data)


class ProfessionChooseSerializer(serializers.Serializer):
    SOURCES = [c for c in Customer.ProfessionSource.choices if c[0] != Customer.ProfessionSource.ADMIN]

    profession = serializers.SlugRelatedField(slug_field="code", queryset=professions.active_professions(),
                                              help_text="`code` from `auth/professions/`")
    source = serializers.ChoiceField(choices=SOURCES, help_text="login / after_order / profile")
    platform = serializers.CharField(required=False, allow_blank=True,
                                     help_text="site / ios / android; without it the `X-Platform` header")


class RoleSwitchSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Customer.Role.choices, help_text="user = oddiy, prorab = PRO")
    platform = serializers.CharField(required=False, allow_blank=True,
                                     help_text="site / ios / android; without it the `X-Platform` header")


class CustomerAddressesSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddresses
        fields = (
            "id",
            "customer",
            "name",
            "location_name",
            "latitude",
            "longitude",
            "is_default",
            *CustomerAddresses.DETAIL_FIELDS,
            *CustomerAddresses.RECIPIENT_FIELDS,
        )

class CustomerAddressesCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddresses
        fields = (
            "id",
            "customer",
            "name",
            "location_name",
            "latitude",
            "longitude",
            *CustomerAddresses.DETAIL_FIELDS,
            *CustomerAddresses.RECIPIENT_FIELDS,
        )

class TokenRefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=True)


class CustomerAddressesUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddresses
        fields = (
            "id",
            "name",
            "location_name",
            "latitude",
            "longitude",
            "is_default",
            *CustomerAddresses.DETAIL_FIELDS,
            *CustomerAddresses.RECIPIENT_FIELDS,
        )