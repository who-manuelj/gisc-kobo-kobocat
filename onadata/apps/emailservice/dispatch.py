import base64
import logging
import re
from dataclasses import asdict

from onadata.apps.emailservice.types import EmailSpec
from onadata.apps.logger.xform_instance_parser import XFormInstanceParser

logger = logging.getLogger(__name__)


class SpecValidationError(ValueError):
    pass


# Reasonable email syntactic check; not RFC5322 perfect, intentionally simple.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_spec(spec: EmailSpec) -> None:
    if not spec.to:
        raise SpecValidationError("`to` must be non-empty")
    if not spec.subject:
        raise SpecValidationError("`subject` must be non-empty")
    for field, addresses in (
        ("to", spec.to), ("cc", spec.cc), ("bcc", spec.bcc), ("reply_to", spec.reply_to),
    ):
        for addr in addresses:
            if not _EMAIL_RE.match(addr or ""):
                raise SpecValidationError(f"Invalid email address in {field}: {addr!r}")


def _serialize_spec(spec: EmailSpec) -> dict:
    """Convert an EmailSpec into a JSON-safe dict for Celery transport.

    Attachment bytes are base64-encoded under `content_b64`.
    """
    d = asdict(spec)
    d["attachments"] = [
        {
            "filename": a["filename"],
            "content_b64": base64.b64encode(a["content"]).decode("ascii"),
            "mimetype": a["mimetype"],
        }
        for a in d["attachments"]
    ]
    return d


def _fetch_previous_json(instance):
    """Return the parsed JSON dict of the most recent InstanceHistory row, or None."""
    prior = instance.submission_history.order_by("-id").first()
    if prior is None:
        return None
    try:
        parser = XFormInstanceParser(prior.xml, instance.xform.data_dictionary())
        return parser.get_flat_dict_with_attributes()
    except Exception:
        logger.warning(
            "Could not parse prior InstanceHistory XML for instance %s",
            instance.pk, exc_info=True,
        )
        return None


from django.conf import settings

from onadata.apps.emailservice import loader, tasks
from onadata.apps.emailservice.models import EmailDispatchLog


def _log_invalid_spec(instance, asset_uid, rule_name, spec, reason):
    EmailDispatchLog.objects.create(
        instance=instance,
        asset_uid=asset_uid,
        rule_name=rule_name,
        recipients=list(spec.to) + list(spec.cc) + list(spec.bcc),
        subject=spec.subject or "",
        outcome=EmailDispatchLog.Outcome.INVALID,
        error=reason[:1000],
    )


def _log_rule_error(instance, asset_uid, rule_name, exc):
    EmailDispatchLog.objects.create(
        instance=instance,
        asset_uid=asset_uid,
        rule_name=rule_name,
        recipients=[],
        subject="",
        outcome=EmailDispatchLog.Outcome.RULE_ERROR,
        error=repr(exc)[:1000],
    )


def handle(instance, is_edit):
    """Entry point called from ParsedInstance.save() after update_mongo() succeeds."""
    if not getattr(settings, "EMAILSERVICE_ENABLED", False):
        return

    xform = instance.xform
    asset_uid = getattr(xform, "kpi_asset_uid", None)
    if not asset_uid:
        return

    module = loader.get_rules(asset_uid)
    if module is None:
        return
    rule_name = module.__name__

    previous_json = _fetch_previous_json(instance) if is_edit else None

    try:
        specs = module.evaluate(instance, is_edit, previous_json)
    except Exception as exc:
        logger.exception("Rule %s raised during evaluate()", rule_name)
        _log_rule_error(instance, asset_uid, rule_name, exc)
        return

    for spec in specs or []:
        try:
            _validate_spec(spec)
        except SpecValidationError as exc:
            _log_invalid_spec(instance, asset_uid, rule_name, spec, str(exc))
            continue

        log = EmailDispatchLog.objects.create(
            instance=instance,
            asset_uid=asset_uid,
            rule_name=rule_name,
            recipients=list(spec.to) + list(spec.cc) + list(spec.bcc),
            subject=spec.subject,
            outcome=EmailDispatchLog.Outcome.QUEUED,
        )
        tasks.send_email_task.delay(
            spec_dict=_serialize_spec(spec),
            log_id=log.id,
        )
