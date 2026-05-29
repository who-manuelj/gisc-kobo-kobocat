from django.apps import AppConfig


class EmailServiceConfig(AppConfig):
    name = "onadata.apps.emailservice"
    verbose_name = "Email Service"
    default_auto_field = "django.db.models.AutoField"

    def ready(self):
        # Wire signal receivers. Import-time side-effect is intentional.
        from . import signals  # noqa: F401
