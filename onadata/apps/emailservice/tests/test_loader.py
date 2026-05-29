from unittest import mock
from django.test import TestCase

from onadata.apps.emailservice import loader


TEST_PKG = "onadata.apps.emailservice.tests._test_rules"


class LoaderTest(TestCase):
    def setUp(self):
        # Each test starts with a fresh cache to avoid bleed-through.
        loader.get_rules.cache_clear()

    @mock.patch.object(loader, "_RULES_PACKAGE", TEST_PKG)
    def test_loads_existing_rule(self):
        mod = loader.get_rules("aLOADER_TEST_ok")
        assert mod is not None
        assert callable(getattr(mod, "evaluate", None))

    @mock.patch.object(loader, "_RULES_PACKAGE", TEST_PKG)
    def test_returns_none_for_missing(self):
        assert loader.get_rules("aDOES_NOT_EXIST") is None

    def test_returns_none_for_malformed_asset_uid(self):
        # No regex-allowed characters
        assert loader.get_rules("../etc/passwd") is None
        assert loader.get_rules("evil.name") is None
        assert loader.get_rules("") is None

    @mock.patch.object(loader, "_RULES_PACKAGE", TEST_PKG)
    def test_cache_hit_does_not_reimport(self):
        with mock.patch.object(loader.importlib, "import_module",
                               wraps=loader.importlib.import_module) as spy:
            loader.get_rules("aLOADER_TEST_ok")
            loader.get_rules("aLOADER_TEST_ok")
            loader.get_rules("aLOADER_TEST_ok")
        assert spy.call_count == 1
