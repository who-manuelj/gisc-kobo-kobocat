from onadata.apps.emailservice.types import EmailSpec

def evaluate(instance, is_edit, previous_json):
    return [
        EmailSpec(to=[], subject="bad", body="b"),       # invalid: empty to
        EmailSpec(to=["a@x.org"], subject="ok", body="b"),  # valid
    ]
