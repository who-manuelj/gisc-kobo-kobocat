from django.core.management.base import BaseCommand, CommandError

from onadata.apps.logger.models import Instance
from onadata.apps.emailservice import dispatch


class Command(BaseCommand):
    help = (
        "Simulate a dispatch for a given instance — useful for "
        "validating SMTP config in staging without creating a real submission."
    )

    def add_arguments(self, parser):
        parser.add_argument("instance_id", type=int)
        parser.add_argument(
            "--edit", action="store_true",
            help="Simulate an edit save (is_edit=True) rather than a new submission.",
        )

    def handle(self, *args, **opts):
        try:
            instance = Instance.objects.get(pk=opts["instance_id"])
        except Instance.DoesNotExist:
            raise CommandError(f"Instance {opts['instance_id']} not found")
        is_edit = opts["edit"]
        self.stdout.write(
            f"Dispatching for Instance {instance.pk} "
            f"(asset_uid={instance.xform.kpi_asset_uid}, is_edit={is_edit})"
        )
        dispatch.handle(instance=instance, is_edit=is_edit)
        self.stdout.write(self.style.SUCCESS("Done. Check EmailDispatchLog for outcomes."))
