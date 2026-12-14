from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = 'accounts'

    def ready(self):
        """ works around a django-allauth 65.23.1 lazy-import bug that breaks JWT signing """
        # allauth reaches cryptography.hazmat.primitives.serialization through a lazy proxy that
        # never imports that submodule, so JWT login fails with AttributeError unless it's loaded here.
        # shortcut: remove once a fixed django-allauth release is installed (re-run the JWT tests to check)
        try:
            import cryptography.hazmat.primitives.serialization  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "JWT auth needs the 'cryptography' package; run: uv add \"django-allauth[headless]\""
            ) from exc
