from django.db import models


class RateLimitCounter(models.Model):
    """Attempts of one origin in the current window. Shared by every process."""

    # Hash of what is being limited: no emails or addresses are stored.
    key = models.CharField(max_length=64, primary_key=True)
    window_start = models.DateTimeField(db_index=True)
    count = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.key[:8]}: {self.count}"
