from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.validators import MinLengthValidator
from django.db import models


class User(AbstractUser):
    # restores the character rules AbstractUser.username had, plus a minimum length
    username = models.CharField(
        max_length=50,
        validators=[UnicodeUsernameValidator(), MinLengthValidator(3)],
    )
    email = models.EmailField()
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                name="unique_username",
                fields=["username"],
                violation_error_message="Username must be unique."
            ),
            models.UniqueConstraint(
                name="unique_email",
                fields=["email"],
                violation_error_message="Email must be unique."
            )
        ]


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)

    phone_number = models.CharField(max_length=20, null=True)
    date_of_birth = models.DateField(null=True)
    address = models.CharField(max_length=200, null=True)
    city = models.CharField(max_length=200, null=True)
    state = models.CharField(max_length=20, null=True)
    postal_code = models.CharField(max_length=20, null=True)
    country = models.CharField(max_length=50, null=True)

    def __str__(self):
        return f"{self.user.username}'s profile"


class UserPreferences(models.Model):
    """ Store user preferences like preferred room types and language. """

    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    preferences = models.JSONField(null=True)

    def __str__(self):
        return f"{self.user.username}'s preferences"
