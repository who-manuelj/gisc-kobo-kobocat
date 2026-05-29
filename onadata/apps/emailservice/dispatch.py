import base64
import re
from dataclasses import asdict

from onadata.apps.emailservice.types import EmailSpec


class SpecValidationError(ValueError):
    pass


# Reasonable email syntactic check; not RFC5322 perfect, intentionally simple.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_spec(spec: EmailSpec) -> None:
    if not spec.to:
        raise SpecValidationError("`to` must be non-empty")
    if not spec.subject:
        raise SpecValidationError("`subject` must be non-empty")
    for field, addresses in (
        ("to", spec.to), ("cc", spec.cc), ("bcc", spec.bcc), ("reply_to", spec.reply_to),
    ):
        for addr in addresses:
            if not _EMAIL_RE.match(addr or ""):
                raise SpecValidationError(f"Invalid email address in {field}: {addr!r}")


def _serialize_spec(spec: EmailSpec) -> dict:
    """Convert an EmailSpec into a JSON-safe dict for Celery transport.

    Attachment bytes are base64-encoded under `content_b64`.
    """
    d = asdict(spec)
    d["attachments"] = [
        {
            "filename": a["filename"],
            "content_b64": base64.b64encode(a["content"]).decode("ascii"),
            "mimetype": a["mimetype"],
        }
        for a in d["attachments"]
    ]
    return d
