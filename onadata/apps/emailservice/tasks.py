import base64
import logging
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from onadata.apps.emailservice.models import EmailDispatchLog
from onadata.apps.emailservice.types import EmailSpec, EmailAttachment


logger = logging.getLogger(__name__)


def _deserialize_spec(d: dict) -> EmailSpec:
    """Inverse of dispatch._serialize_spec — restores attachment bytes from base64."""
    attachments = [
        EmailAttachment(
            filename=a["filename"],
            content=base64.b64decode(a["content_b64"]),
            mimetype=a["mimetype"],
        )
        for a in d.get("attachments", [])
    ]
    base = {k: v for k, v in d.items() if k != "attachments"}
    return EmailSpec(**base, attachments=attachments)


@shared_task(
    bind=True,
    max_retries=3,
    autoretry_for=(SMTPException, OSError),
    default_retry_delay=120,
    retry_backoff=True,
)
def send_email_task(self, spec_dict, log_id):
    spec = _deserialize_spec(spec_dict)
    try:
        log = EmailDispatchLog.objects.get(pk=log_id)
    except EmailDispatchLog.DoesNotExist:
        logger.error("send_email_task: missing EmailDispatchLog id=%s", log_id)
        return

    try:
        msg = EmailMultiAlternatives(
            subject=spec.subject,
            body=spec.body,
            from_email=settings.EMAILSERVICE_FROM_ADDRESS,
            to=spec.to,
            cc=spec.cc,
            bcc=spec.bcc,
            reply_to=spec.reply_to,
        )
        if spec.html_body:
            msg.attach_alternative(spec.html_body, "text/html")
        for att in spec.attachments:
            msg.attach(att.filename, att.content, att.mimetype)
        msg.send(fail_silently=False)
        log.outcome = EmailDispatchLog.Outcome.SENT
        log.sent_at = timezone.now()
        log.save(update_fields=["outcome", "sent_at"])
    except Exception as exc:
        log.outcome = EmailDispatchLog.Outcome.FAILED
        log.error = repr(exc)[:1000]
        log.attempts = self.request.retries + 1
        log.save(update_fields=["outcome", "error", "attempts"])
        raise  # autoretry_for handles retries; final failure surfaces here
