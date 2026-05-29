import os
from unittest import mock

from django.test import override_settings
from django.core import mail

from onadata.apps.main.tests.test_base import TestBase
from onadata.apps.logger.models import Instance
from onadata.apps.logger.models.instance import InstanceHistory

from onadata.apps.emailservice import dispatch, loader
from onadata.apps.emailservice.models import EmailDispatchLog


TEST_PKG = "onadata.apps.emailservice.tests._test_rules"


class FetchPreviousJsonTest(TestBase):
    """Uses the existing transportation fixture for a real XForm + submission."""

    def setUp(self):
        super().setUp()
        xls = os.path.join(
            self.this_directory, "fixtures", "transportation", "transportation.xls"
        )
        self._publish_xls_file_and_set_xform(xls)
        # Submit one instance so we have an Instance row to work with.
        self._submit_transport_instance(survey_at=0)
        self.instance = Instance.objects.order_by("-pk").first()

    def test_returns_none_when_no_history(self):
        # No InstanceHistory rows yet; this is a "new submission" scenario.
        assert dispatch._fetch_previous_json(self.instance) is None

    def test_returns_parsed_dict_from_latest_history(self):
        # Synthesize an InstanceHistory row with arbitrary prior XML.
        prior_xml = self.instance.xml  # reuse current XML as "previous"
        InstanceHistory.objects.create(
            xform_instance=self.instance,
            xml=prior_xml,
            uuid=self.instance.uuid,
        )
        result = dispatch._fetch_previous_json(self.instance)
        assert isinstance(result, dict)
        # The transportation form has this question; xpath/key shape may vary
        # by parser. Accept either nested xpath or leaf-only key.
        assert "transport/available_transportation_types_to_referral_facility" in {
            *result.keys()
        } or "available_transportation_types_to_referral_facility" in {*result.keys()}

    def test_returns_none_on_parse_error(self):
        InstanceHistory.objects.create(
            xform_instance=self.instance, xml="<not valid xml", uuid="x",
        )
        assert dispatch._fetch_previous_json(self.instance) is None


@override_settings(
    EMAILSERVICE_ENABLED=True,
    EMAILSERVICE_FROM_ADDRESS="noreply@example.org",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
@mock.patch.object(loader, "_RULES_PACKAGE", TEST_PKG)
class DispatchHandleTest(TestBase):
    def setUp(self):
        super().setUp()
        loader.get_rules.cache_clear()
        mail.outbox = []
        xls = os.path.join(
            self.this_directory, "fixtures", "transportation", "transportation.xls"
        )
        self._publish_xls_file_and_set_xform(xls)
        self._submit_transport_instance(survey_at=0)
        self.instance = Instance.objects.order_by("-pk").first()

    def _set_asset_uid(self, asset_uid):
        self.xform.kpi_asset_uid = asset_uid
        self.xform.save(update_fields=["kpi_asset_uid"])
        self.instance.refresh_from_db()

    @override_settings(EMAILSERVICE_ENABLED=False)
    def test_skips_when_disabled(self):
        self._set_asset_uid("aDISPATCH_TEST_ok")
        dispatch.handle(instance=self.instance, is_edit=False)
        assert EmailDispatchLog.objects.count() == 0
        assert mail.outbox == []

    def test_skips_when_no_asset_uid(self):
        self.xform.kpi_asset_uid = None
        self.xform.save(update_fields=["kpi_asset_uid"])
        self.instance.refresh_from_db()
        dispatch.handle(instance=self.instance, is_edit=False)
        assert EmailDispatchLog.objects.count() == 0

    def test_skips_when_no_rule_module(self):
        self._set_asset_uid("aHAS_NO_RULES_MODULE")
        dispatch.handle(instance=self.instance, is_edit=False)
        assert EmailDispatchLog.objects.count() == 0

    def test_runs_rule_and_enqueues_send(self):
        self._set_asset_uid("aDISPATCH_TEST_ok")
        dispatch.handle(instance=self.instance, is_edit=False)

        assert EmailDispatchLog.objects.count() == 1
        log = EmailDispatchLog.objects.get()
        assert log.asset_uid == "aDISPATCH_TEST_ok"
        # With CELERY_TASK_ALWAYS_EAGER=True the task ran inline → outcome=sent
        assert log.outcome == EmailDispatchLog.Outcome.SENT
        assert len(mail.outbox) == 1
        assert mail.outbox[0].subject == f"hi {self.instance.pk}"

    def test_rule_exception_logged_as_rule_error_and_isolated(self):
        self._set_asset_uid("aDISPATCH_TEST_raises")
        dispatch.handle(instance=self.instance, is_edit=False)
        log = EmailDispatchLog.objects.get()
        assert log.outcome == EmailDispatchLog.Outcome.RULE_ERROR
        assert "boom" in log.error
        assert mail.outbox == []

    def test_invalid_spec_logged_skipped_valid_spec_proceeds(self):
        self._set_asset_uid("aDISPATCH_TEST_invalid")
        dispatch.handle(instance=self.instance, is_edit=False)
        logs = EmailDispatchLog.objects.order_by("id")
        outcomes = [l.outcome for l in logs]
        assert EmailDispatchLog.Outcome.INVALID in outcomes
        assert EmailDispatchLog.Outcome.SENT in outcomes
        # Only the valid spec produced an email
        assert len(mail.outbox) == 1

    def test_edit_passes_is_edit_true_and_previous_json(self):
        self._set_asset_uid("aDISPATCH_TEST_ok")
        # Synthesize prior history so _fetch_previous_json returns a dict
        InstanceHistory.objects.create(
            xform_instance=self.instance, xml=self.instance.xml, uuid=self.instance.uuid,
        )

        captured = []
        import sys
        real_module = sys.modules.get(
            "onadata.apps.emailservice.tests._test_rules.aDISPATCH_TEST_ok"
        )
        if real_module is None:
            import importlib
            real_module = importlib.import_module(
                "onadata.apps.emailservice.tests._test_rules.aDISPATCH_TEST_ok"
            )
        real_eval = real_module.evaluate

        def capturing(instance, is_edit, previous_json):
            captured.append((is_edit, previous_json))
            return real_eval(instance, is_edit, previous_json)

        with mock.patch.object(real_module, "evaluate", side_effect=capturing):
            dispatch.handle(instance=self.instance, is_edit=True)

        assert len(captured) == 1
        is_edit, prev = captured[0]
        assert is_edit is True
        assert isinstance(prev, dict)
