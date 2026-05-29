from unittest import mock
from django.core import mail
from django.test import TestCase, override_settings

from onadata.apps.emailservice import tasks, dispatch
from onadata.apps.emailservice.models import EmailDispatchLog
from onadata.apps.emailservice.types import EmailSpec, EmailAttachment


@override_settings(
    EMAILSERVICE_FROM_ADDRESS="noreply@example.org",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class SendEmailTaskTest(TestCase):
    def setUp(self):
        mail.outbox = []
        self.log = EmailDispatchLog.objects.create(
            asset_uid="aTEST", rule_name="r", recipients=["a@x.org"],
            subject="Hi", outcome=EmailDispatchLog.Outcome.QUEUED,
        )

    def test_sends_simple_email_and_marks_log_sent(self):
        spec = EmailSpec(to=["a@x.org"], subject="Hi", body="hello")
        tasks.send_email_task.apply(
            kwargs={"spec_dict": dispatch._serialize_spec(spec), "log_id": self.log.id}
        )

        assert len(mail.outbox) == 1
        msg = mail.outbox[0]
        assert msg.to == ["a@x.org"]
        assert msg.subject == "Hi"
        assert msg.body == "hello"
        assert msg.from_email == "noreply@example.org"

        self.log.refresh_from_db()
        assert self.log.outcome == EmailDispatchLog.Outcome.SENT
        assert self.log.sent_at is not None

    def test_sends_html_alternative_when_provided(self):
        spec = EmailSpec(to=["a@x.org"], subject="Hi", body="text",
                         html_body="<p>html</p>")
        tasks.send_email_task.apply(
            kwargs={"spec_dict": dispatch._serialize_spec(spec), "log_id": self.log.id}
        )
        msg = mail.outbox[0]
        assert ("<p>html</p>", "text/html") in msg.alternatives

    def test_sends_attachment_decoded_from_base64(self):
        att = EmailAttachment(filename="r.pdf", content=b"\x00\x01\xff",
                              mimetype="application/pdf")
        spec = EmailSpec(to=["a@x.org"], subject="Hi", body="b", attachments=[att])
        tasks.send_email_task.apply(
            kwargs={"spec_dict": dispatch._serialize_spec(spec), "log_id": self.log.id}
        )
        msg = mail.outbox[0]
        assert len(msg.attachments) == 1
        fn, content, mt = msg.attachments[0]
        assert fn == "r.pdf"
        assert content == b"\x00\x01\xff"
        assert mt == "application/pdf"

    def test_failure_marks_log_failed_and_raises(self):
        spec = EmailSpec(to=["a@x.org"], subject="Hi", body="hello")
        with mock.patch(
            "onadata.apps.emailservice.tasks.EmailMultiAlternatives.send",
            side_effect=OSError("smtp down"),
        ):
            result = tasks.send_email_task.apply(
                kwargs={"spec_dict": dispatch._serialize_spec(spec), "log_id": self.log.id}
            )
        # apply() with autoretry returns a result whose .successful() is False after
        # all retries are exhausted.
        assert not result.successful()

        self.log.refresh_from_db()
        assert self.log.outcome == EmailDispatchLog.Outcome.FAILED
        assert "smtp down" in self.log.error
        assert self.log.attempts >= 1
