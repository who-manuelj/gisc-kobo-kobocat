"""Rule used by the end-to-end integration test."""
from onadata.apps.emailservice.types import EmailSpec


def evaluate(instance, is_edit, previous_json):
    # The transportation fixture has this xpath at submission time.
    xpath = "transportation/transport/available_transportation_types_to_referral_facility"
    flat = instance.json or {}
    value = flat.get(xpath) or flat.get(
        "transport/available_transportation_types_to_referral_facility"
    )

    if not is_edit:
        return [EmailSpec(
            to=["program@example.org"],
            subject=f"New transport submission ({value or 'unknown'})",
            body=f"Instance {instance.uuid}",
        )]

    # On edit, alert if the value changed.
    if previous_json:
        prior = previous_json.get(xpath) or previous_json.get(
            "transport/available_transportation_types_to_referral_facility"
        )
        if prior != value:
            return [EmailSpec(
                to=["audit@example.org"],
                subject=f"Transport changed: {prior} → {value}",
                body=f"Instance {instance.uuid} was edited.",
            )]
    return []
