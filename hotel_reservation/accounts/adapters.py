from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .services import get_guest_group


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    """ gives Google sign-ups the Guest role, since they skip our register endpoint """

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        user.groups.add(get_guest_group())
        return user
