from django.test import TestCase

from onadata.apps.emailservice.models import EmailDispatchLog


class EmailDispatchLogTest(TestCase):
    def test_outcome_choices_present(self):
        choices = dict(EmailDispatchLog.Outcome.choices)
        assert "queued" in choices
        assert "sent" in choices
        assert "failed" in choices
        assert "invalid" in choices
        assert "rule_error" in choices

    def test_create_minimal_row(self):
        log = EmailDispatchLog.objects.create(
            asset_uid="aTEST",
            rule_name="onadata.apps.emailservice.rules.aTEST",
            recipients=["a@x.org"],
            subject="hi",
            outcome=EmailDispatchLog.Outcome.QUEUED,
        )
        assert log.pk is not None
        assert log.instance is None
        assert log.attempts == 0
        assert log.error == ""
        assert log.sent_at is None
        assert log.created_at is not None

    def test_str_contains_asset_uid_and_outcome(self):
        log = EmailDispatchLog.objects.create(
            asset_uid="aTEST", subject="Subject line here",
            outcome=EmailDispatchLog.Outcome.SENT, recipients=[],
        )
        s = str(log)
        assert "aTEST" in s
        assert "sent" in s
