import os

from onadata.apps.main.tests.test_base import TestBase
from onadata.apps.logger.models import Instance
from onadata.apps.logger.models.instance import InstanceHistory

from onadata.apps.emailservice import dispatch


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
