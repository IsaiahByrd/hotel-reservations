from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import serializers

from .models import User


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
