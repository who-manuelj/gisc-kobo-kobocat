import pytest
from dataclasses import FrozenInstanceError

from onadata.apps.emailservice.types import EmailSpec, EmailAttachment


def test_email_spec_minimal_construction():
    spec = EmailSpec(to=["a@x.org"], subject="Hi", body="hello")
    assert spec.to == ["a@x.org"]
    assert spec.subject == "Hi"
    assert spec.body == "hello"
    assert spec.cc == []
    assert spec.bcc == []
    assert spec.reply_to == []
    assert spec.html_body is None
    assert spec.attachments == []


def test_email_spec_full_construction():
    att = EmailAttachment(filename="r.pdf", content=b"%PDF-1.4", mimetype="application/pdf")
    spec = EmailSpec(
        to=["a@x.org"],
        subject="Hi",
        body="hello",
        cc=["c@x.org"],
        bcc=["b@x.org"],
        reply_to=["r@x.org"],
        html_body="<p>hi</p>",
        attachments=[att],
    )
    assert spec.cc == ["c@x.org"]
    assert spec.bcc == ["b@x.org"]
    assert spec.reply_to == ["r@x.org"]
    assert spec.html_body == "<p>hi</p>"
    assert spec.attachments[0] is att


def test_email_spec_is_frozen():
    spec = EmailSpec(to=["a@x.org"], subject="Hi", body="hello")
    with pytest.raises(FrozenInstanceError):
        spec.subject = "X"


def test_email_attachment_is_frozen():
    att = EmailAttachment(filename="x.txt", content=b"x", mimetype="text/plain")
    with pytest.raises(FrozenInstanceError):
        att.filename = "y.txt"
