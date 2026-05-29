# Email Rules

Each form's email rules live in a single Python module at:

```
onadata/apps/emailservice/rules/<kpi_asset_uid>.py
```

`<kpi_asset_uid>` is the `XForm.kpi_asset_uid` value — the stable identifier KPI
assigns to a deployed form. Find it in the kobocat admin or via
`XForm.objects.get(id=<id>).kpi_asset_uid`.

## The contract

Each rule module exports one function:

```python
from onadata.apps.emailservice.types import EmailSpec

def evaluate(instance, is_edit, previous_json):
    """
    instance:      the freshly saved logger.Instance
    is_edit:       True if this save replaced a prior submission
    previous_json: parsed JSON of the latest InstanceHistory row, or None

    Return a list of EmailSpec (possibly empty). Each spec becomes one email.
    """
    ...
```

- `instance.json` is a `{xpath: value}` dict of the submitted answers.
- `instance.xform.data_dictionary()` exposes the form schema if you need it.
- Return `[]` to send nothing.

## EmailSpec fields

| Field | Required | Default | Notes |
|---|---|---|---|
| `to` | yes | — | non-empty list of valid email addresses |
| `subject` | yes | — | non-empty string |
| `body` | yes | — | plaintext |
| `cc`, `bcc`, `reply_to` | no | `[]` | each entry must be a valid email |
| `html_body` | no | `None` | sent as multipart alternative when set |
| `attachments` | no | `[]` | list of `EmailAttachment(filename, content: bytes, mimetype)` |

The framework validates these and skips invalid specs (logged with
`outcome=invalid` in `EmailDispatchLog`).

## Edit handling

`evaluate()` is called on every save, including edits. Use `is_edit` and
`previous_json` to decide what (if anything) to send on modifications:

```python
if is_edit and previous_json:
    if previous_json.get("status") != "approved" and instance.json.get("status") == "approved":
        return [EmailSpec(to=["approver@x.org"], subject="Approved!", body="...")]
return []
```

The framework does NOT deduplicate. If your rule returns the same spec on
multiple saves, multiple emails will go out. That's intentional — your rule has
the context to decide.

## Errors

If `evaluate()` raises, the framework catches it, logs an `EmailDispatchLog`
row with `outcome=rule_error`, and does not affect submissions to other forms.

## Testing your rule

Write tests under `onadata/apps/emailservice/tests/` using the existing
`TestBase` helpers. Set `xform.kpi_asset_uid` to a value that matches a rule
module under `tests/_test_rules/` (NOT under this `rules/` directory) and use
the `_RULES_PACKAGE` mock — see `test_dispatch.py` for the pattern.

## Auditing dispatch

`EmailDispatchLog` has one row per attempted send. Query it from the Django
admin or via the ORM:

```python
EmailDispatchLog.objects.filter(asset_uid="aXYZ123", outcome="failed")
```
