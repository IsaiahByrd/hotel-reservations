from datetime import date

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User, UserPreferences, UserProfile
from .services import ROLE_NAMES


class UserSerializer(serializers.ModelSerializer):
    """ validates user input; username/name rules come from the model fields, saving is done in services.py """

    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    # role names, so the client can show the right pages; roles are changed elsewhere
    groups = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "password",
                  "is_active", "is_staff", "is_superuser", "groups", "created_at"]
        read_only_fields = ["is_active", "is_staff", "is_superuser", "created_at"]

    def validate_email(self, value):
        """ lowercases the email and rejects it if another user has it in any letter case """
        normalized_email = value.strip().lower()
        # the auto-generated UniqueValidator is case-sensitive, so check case-insensitively here
        matching_users = User.objects.filter(email__iexact=normalized_email)
        # if this is an update, exclude the user being updated from the check
        if self.instance is not None:
            matching_users = matching_users.exclude(pk=self.instance.pk)
        if matching_users.exists():
            raise serializers.ValidationError(f"Email '{normalized_email}' is already in use.")
        return normalized_email

    def validate(self, attrs):
        """ runs Django's AUTH_PASSWORD_VALIDATORS against the new password """
        password = attrs.get("password")
        if password is None:
            return attrs
        # an unsaved user lets the similarity validator compare the password to username/email/names
        candidate_user = self.instance or User(
            **{field: value for field, value in attrs.items() if field != "password"}
        )
        try:
            validate_password(password, user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs



class UserProfileSerializer(serializers.ModelSerializer):
    """ validates profile input; the owner comes from the request and saving is done in services.py """

    class Meta:
        model = UserProfile
        fields = ["user", "phone_number", "date_of_birth", "address",
                  "city", "state", "postal_code", "country"]
        # read-only so a client can't attach a profile to someone else's account
        read_only_fields = ["user"]

    def validate_date_of_birth(self, value):
        """ rejects birth dates in the future """
        if value is not None and value > date.today():
            raise serializers.ValidationError(f"Date of birth {value} cannot be in the future.")
        return value



class UserPreferencesSerializer(serializers.ModelSerializer):
    """ validates preferences input; the owner comes from the request and saving is done in services.py """

    class Meta:
        model = UserPreferences
        fields = ["user", "preferences"]
        read_only_fields = ["user"]

    def validate_preferences(self, value):
        """ only accepts a JSON object (or null), so preferences can be looked up by key """
        if value is not None and not isinstance(value, dict):
            raise serializers.ValidationError(
                f"Preferences must be a JSON object, got {type(value).__name__}."
            )
        return value



class UserSearchSerializer(serializers.Serializer):
    """ validates the user list's query string """

    search = serializers.CharField(required=False, allow_blank=True, max_length=150)



class UserRoleSerializer(serializers.Serializer):
    """ validates a role change """

    role = serializers.ChoiceField(choices=ROLE_NAMES)
