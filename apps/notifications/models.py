from django.conf import settings
from django.db import models
from django.urls import reverse


class Notification(models.Model):
    class Type(models.TextChoices):
        NEW_MESSAGE = "new_message", "New Hub message"
        DISCOVERY_MATCH = "discovery_match", "Meetup"
        RATING_UPDATE = "rating_update", "Rating"
        REPORT_UPDATE = "report_update", "Report"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    notif_type = models.CharField(max_length=20, choices=Type.choices)
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "is_read"], name="notif_user_read_idx")]

    def __str__(self):
        return f"{self.user}: {self.message}"

    def link(self):
        """Where clicking the notification should lead (None = nowhere in particular)."""
        if self.notif_type == self.Type.DISCOVERY_MATCH:
            return reverse("discovery:list")
        if self.notif_type == self.Type.RATING_UPDATE:
            return reverse("safety:person", args=[self.user.username])
        return None
