import uuid
from django.db import models


class AnalysisTask(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    task_id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    region_name = models.CharField(max_length=255, blank=True, default='')
    input_geojson = models.JSONField()
    result_json = models.JSONField(null=True, blank=True)
    error_message = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Analysis Task'
        verbose_name_plural = 'Analysis Tasks'

    def __str__(self):
        label = self.region_name or str(self.task_id)[:8]
        return f'{label} [{self.status}]'

    @property
    def result_or_none(self):
        """Return result dict if completed, else None."""
        if self.status == self.Status.COMPLETED:
            return self.result_json
        return None

class SimilarityTask(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    task_id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reference_geojson = models.JSONField()
    search_bbox = models.JSONField()
    result_json = models.JSONField(null=True, blank=True)
    error_message = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Similarity Task'
        verbose_name_plural = 'Similarity Tasks'

