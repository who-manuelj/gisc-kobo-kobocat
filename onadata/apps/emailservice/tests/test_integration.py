import os
from unittest import mock

from django.core import mail
from django.test import override_settings

from onadata.apps.main.tests.test_base import TestBase
from onadata.apps.logger.models import Instance

from onadata.apps.emailservice import loader
from onadata.apps.emailservice.models import EmailDispatchLog


@override_settings(
    EMAILSERVICE_ENABLED=True,
    EMAILSERVICE_FROM_ADDRESS="noreply@example.org",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
@mock.patch.object(loader, "_RULES_PACKAGE",
                   "onadata.apps.emailservice.tests._test_rules")
class EndToEndSubmissionEmailTest(TestBase):
    def setUp(self):
        super().setUp()
        loader.get_rules.cache_clear()
        mail.outbox = []
        xls = os.path.join(
            self.this_directory, "fixtures", "transportation", "transportation.xls"
        )
        self._publish_xls_file_and_set_xform(xls)
        self.xform.kpi_asset_uid = "aE2E_TEST"
        self.xform.save(update_fields=["kpi_asset_uid"])

    def test_new_submission_sends_one_email_and_logs_sent(self):
        self._submit_transport_instance(survey_at=0)

        assert len(mail.outbox) == 1
        msg = mail.outbox[0]
        assert msg.to == ["program@example.org"]
        assert "transport submission" in msg.subject.lower()

        log = EmailDispatchLog.objects.get()
        assert log.outcome == EmailDispatchLog.Outcome.SENT
        assert log.asset_uid == "aE2E_TEST"
        assert log.instance_id == Instance.objects.order_by("-pk").first().pk
