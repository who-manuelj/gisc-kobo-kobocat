import importlib
import re
from functools import lru_cache

_RULES_PACKAGE = "onadata.apps.emailservice.rules"
_ASSET_UID_RE = re.compile(r"[a-zA-Z0-9_]+")


@lru_cache(maxsize=None)
def get_rules(asset_uid):
    """Return the rule module for `asset_uid`, or None if not present/invalid."""
    if not asset_uid or not _ASSET_UID_RE.fullmatch(asset_uid):
        return None
    try:
        return importlib.import_module(f"{_RULES_PACKAGE}.{asset_uid}")
    except ModuleNotFoundError:
        return None
