from django.conf import settings
from django.db import models


class Rating(models.Model):
    """One person's 1-5 rating of another. Profile.trust_rating is derived
    from the ratings a user has received; nothing here is stored on Profile."""

    rater = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ratings_given",
    )
    rated_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ratings_received",
    )
    score = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ratings"
        constraints = [
            models.UniqueConstraint(fields=["rater", "rated_user"], name="unique_rating_per_pair"),
            models.CheckConstraint(condition=~models.Q(rater=models.F("rated_user")), name="rating_no_self_rating"),
            models.CheckConstraint(
                condition=models.Q(score__gte=1, score__lte=5),
                name="rating_score_1_to_5",
            )
        ]

    def __str__(self):
        return f"{self.rater} rated {self.rated_user}: {self.score}"
