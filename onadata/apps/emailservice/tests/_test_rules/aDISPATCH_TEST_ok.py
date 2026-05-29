from onadata.apps.emailservice.types import EmailSpec

def evaluate(instance, is_edit, previous_json):
    return [EmailSpec(to=["a@x.org"], subject=f"hi {instance.pk}", body="ok")]
