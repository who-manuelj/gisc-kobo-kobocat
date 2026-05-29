import os
from unittest import mock
from django.test import override_settings

from onadata.apps.main.tests.test_base import TestBase
from onadata.apps.logger.models import Instance

from onadata.apps.emailservice import dispatch, loader


@override_settings(EMAILSERVICE_ENABLED=True)
@mock.patch.object(loader, "_RULES_PACKAGE",
                   "onadata.apps.emailservice.tests._test_rules")
class ParsedInstanceHookTest(TestBase):
    def setUp(self):
        super().setUp()
        loader.get_rules.cache_clear()
        xls = os.path.join(
            self.this_directory, "fixtures", "transportation", "transportation.xls"
        )
        self._publish_xls_file_and_set_xform(xls)
        self.xform.kpi_asset_uid = "aDISPATCH_TEST_ok"
        self.xform.save(update_fields=["kpi_asset_uid"])

    def test_new_submission_triggers_dispatch_handle(self):
        with mock.patch.object(dispatch, "handle") as spy:
            self._submit_transport_instance(survey_at=0)
        assert spy.called, "dispatch.handle was not called from ParsedInstance.save()"
        kwargs = spy.call_args.kwargs
        assert isinstance(kwargs["instance"], Instance)
        assert kwargs["is_edit"] is False

    def test_dispatch_handle_called_exactly_once_per_submission(self):
        with mock.patch.object(dispatch, "handle") as spy:
            self._submit_transport_instance(survey_at=0)
        assert spy.call_count == 1, (
            f"dispatch.handle should fire once per submission; was called {spy.call_count} times"
        )
