from django.db import models

from onadata.apps.logger.models import Instance


class EmailDispatchLog(models.Model):
    class Outcome(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed (terminal)"
        INVALID = "invalid", "Invalid spec (skipped)"
        RULE_ERROR = "rule_error", "Rule raised exception"

    instance = models.ForeignKey(
        Instance,
        on_delete=models.CASCADE,
        related_name="email_dispatches",
        null=True,
        blank=True,
    )
    asset_uid = models.CharField(max_length=64, db_index=True)
    rule_name = models.CharField(max_length=128, blank=True)
    recipients = models.JSONField(default=list)
    subject = models.CharField(max_length=512, blank=True)
    outcome = models.CharField(
        max_length=16, choices=Outcome.choices, db_index=True
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = "emailservice"
        indexes = [
            models.Index(fields=["asset_uid", "created_at"]),
            models.Index(fields=["instance", "outcome"]),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.asset_uid} → {self.subject[:40]} [{self.outcome}]"
