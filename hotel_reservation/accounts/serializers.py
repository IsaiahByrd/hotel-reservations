from datetime import date

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import User, UserPreferences, UserProfile


class UserSerializer(serializers.ModelSerializer):
    """ reads, registers and updates users; username/name rules come from the model fields """

    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "last_name", "password",
                  "is_active", "is_staff", "is_superuser", "created_at"]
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

    def create(self, validated_data):
        """ creates the user through create_user so the password is hashed """
        try:
            return User.objects.create_user(**validated_data)
        except IntegrityError as exc:
            # a concurrent request can claim the username/email after validation passed
            raise serializers.ValidationError(
                f"Could not create user '{validated_data.get('username')}': username or email already exists."
            ) from exc

    def update(self, instance, validated_data):
        """ updates fields, hashing the password instead of storing it raw """
        new_password = validated_data.pop("password", None)
        try:
            updated_user = super().update(instance, validated_data)
            if new_password is not None:
                # hash the password and save it
                updated_user.set_password(new_password)
                updated_user.save(update_fields=["password"])
        except IntegrityError as exc:
            raise serializers.ValidationError(
                f"Could not update user '{instance.username}': username or email already exists."
            ) from exc
        return updated_user


class UserProfileSerializer(serializers.ModelSerializer):
    """ reads and writes a user's profile; the owner is passed in via save(user=request.user) """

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

    def create(self, validated_data):
        """ creates the profile, turning a duplicate for the same user into a validation error """
        try:
            # savepoint so the failed insert doesn't break an enclosing transaction
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                f"User '{validated_data['user'].username}' already has a profile."
            ) from exc


class UserPreferencesSerializer(serializers.ModelSerializer):
    """ reads and writes a user's preferences; the owner is passed in via save(user=request.user) """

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

    def create(self, validated_data):
        """ creates the preferences, turning a duplicate for the same user into a validation error """
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                f"User '{validated_data['user'].username}' already has preferences."
            ) from exc
