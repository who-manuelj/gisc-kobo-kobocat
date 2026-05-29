import pytest
from django.test import TestCase

from onadata.apps.emailservice import dispatch
from onadata.apps.emailservice.types import EmailSpec, EmailAttachment


class ValidateSpecTest(TestCase):
    def test_valid_minimal_spec_passes(self):
        spec = EmailSpec(to=["a@x.org"], subject="hi", body="hello")
        dispatch._validate_spec(spec)  # does not raise

    def test_missing_to_raises(self):
        spec = EmailSpec(to=[], subject="hi", body="hello")
        with pytest.raises(dispatch.SpecValidationError):
            dispatch._validate_spec(spec)

    def test_empty_subject_raises(self):
        spec = EmailSpec(to=["a@x.org"], subject="", body="hello")
        with pytest.raises(dispatch.SpecValidationError):
            dispatch._validate_spec(spec)

    def test_invalid_email_in_to_raises(self):
        spec = EmailSpec(to=["not-an-email"], subject="hi", body="hello")
        with pytest.raises(dispatch.SpecValidationError):
            dispatch._validate_spec(spec)

    def test_invalid_email_in_cc_raises(self):
        spec = EmailSpec(to=["a@x.org"], cc=["bad"], subject="hi", body="hello")
        with pytest.raises(dispatch.SpecValidationError):
            dispatch._validate_spec(spec)


class SerializeSpecTest(TestCase):
    def test_round_trip_minimal(self):
        spec = EmailSpec(to=["a@x.org"], subject="hi", body="hello")
        d = dispatch._serialize_spec(spec)
        # JSON-serializable: every leaf is str/list/None
        assert d["to"] == ["a@x.org"]
        assert d["subject"] == "hi"
        assert d["body"] == "hello"
        assert d["attachments"] == []

    def test_round_trip_with_attachment_uses_base64(self):
        att = EmailAttachment(filename="r.pdf", content=b"\x00\x01\x02\xff",
                              mimetype="application/pdf")
        spec = EmailSpec(to=["a@x.org"], subject="hi", body="b", attachments=[att])
        d = dispatch._serialize_spec(spec)
        a = d["attachments"][0]
        assert a["filename"] == "r.pdf"
        assert a["mimetype"] == "application/pdf"
        # base64 string, never raw bytes
        assert isinstance(a["content_b64"], str)
        assert "content" not in a
