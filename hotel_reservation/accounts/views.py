from django.contrib.auth import logout, update_session_auth_hash
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsAdministrator
from .serializers import (
    UserPreferencesSerializer,
    UserProfileSerializer,
    UserRoleSerializer,
    UserSearchSerializer,
    UserSerializer,
)
from .services import (
    create_user_with_profile_and_preferences,
    delete_user_with_profile_and_preferences,
    get_user_with_profile_and_preferences,
    search_users,
    set_user_role,
    update_user_with_profile_and_preferences,
)


def ensure_can_access_user(request, user_id, action):
    """ raises 403 unless the requester is that user or a staff/superuser; action is a string for the error message """
    # checked before any lookup so other users can't probe which ids exist (403 vs 404)
    if request.user.pk != user_id and not (request.user.is_staff or request.user.is_superuser):
        raise PermissionDenied(f"You do not have permission to {action} user {user_id}.")


def build_user_response_data(user, profile, preferences):
    """ serializes a user with their profile and preferences (null when missing) """
    return {
        "user": UserSerializer(user).data,
        "profile": UserProfileSerializer(profile).data if profile else None,
        "preferences": UserPreferencesSerializer(preferences).data if preferences else None,
    }


class UserCreateView(APIView):
    """ registers a new user; validation errors from the serializer or service come back as 400s """

    # people registering aren't logged in yet, so use AllowAny instead of IsAuthenticated
    permission_classes = [AllowAny]

    def post(self, request):
        user_serializer = UserSerializer(data=request.data)
        user_serializer.is_valid(raise_exception=True)
        created_user = create_user_with_profile_and_preferences(user_serializer.validated_data)
        return Response(UserSerializer(created_user).data, status=status.HTTP_201_CREATED)


class UserDetailView(APIView):
    """ GET returns a user with their profile and preferences, PATCH updates any of them,
    DELETE removes the user; only the user themself or staff may do any of these """

    permission_classes = [IsAuthenticated]

    def get(self, request, user_id):
        ensure_can_access_user(request, user_id, "view")
        return Response(build_user_response_data(*get_user_with_profile_and_preferences(user_id)))

    def patch(self, request, user_id):
        ensure_can_access_user(request, user_id, "update")
        # a JSON array body would make the .get calls below crash with a 500
        if not isinstance(request.data, dict):
            raise ValidationError("Request body must be a JSON object with 'user', 'profile' and/or 'preferences'.")
        user, profile, preferences = get_user_with_profile_and_preferences(user_id)

        # partial=True: each section only needs the fields being changed
        user_serializer = UserSerializer(user, data=request.data.get("user", {}), partial=True)
        user_serializer.is_valid(raise_exception=True)
        profile_serializer = UserProfileSerializer(profile, data=request.data.get("profile", {}), partial=True)
        profile_serializer.is_valid(raise_exception=True)
        preferences_serializer = UserPreferencesSerializer(
            preferences, data=request.data.get("preferences", {}), partial=True
        )
        preferences_serializer.is_valid(raise_exception=True)

        updated_user = update_user_with_profile_and_preferences(
            user,
            user_data=user_serializer.validated_data,
            profile_data=profile_serializer.validated_data,
            preferences_data=preferences_serializer.validated_data,
        )

        # changing your own password invalidates your session; this keeps you logged in
        if "password" in user_serializer.validated_data and request.user.pk == updated_user.pk:
            update_session_auth_hash(request, updated_user)

        # return the updated user with their profile and preferences (null when missing)
        return Response(build_user_response_data(*get_user_with_profile_and_preferences(user_id)))

    def delete(self, request, user_id):
        ensure_can_access_user(request, user_id, "delete")
        user, _, _ = get_user_with_profile_and_preferences(user_id)
        # stops a staff account from removing an admin
        if user.is_superuser and not request.user.is_superuser:
            raise PermissionDenied(f"Only superusers can delete superuser {user_id}.")
        is_deleting_self = (request.user.pk == user.pk)
        # profile and preferences cascade; users with bookings come back as a 400
        delete_user_with_profile_and_preferences(user)
        if is_deleting_self:
            logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserListView(APIView):
    """ GET lists users with their roles, filtered by ?search=; administrators only """

    permission_classes = [IsAdministrator]

    def get(self, request):
        query = UserSearchSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        users = search_users(query.validated_data.get("search", ""))
        return Response(UserSerializer(users, many=True).data)


class UserRoleView(APIView):
    """ PUT {"role": ...} makes that the user's only role; administrators only """

    permission_classes = [IsAdministrator]

    def put(self, request, user_id):
        serializer = UserRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, _, _ = get_user_with_profile_and_preferences(user_id)
        set_user_role(user, serializer.validated_data["role"], changed_by=request.user)
        # role checks read the groups on every request, so the change applies to their next one
        return Response(UserSerializer(user).data)
