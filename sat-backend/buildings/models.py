from django.db import models


class CachedTile(models.Model):
    """Tracks which Microsoft GBF tiles have been downloaded and cached locally."""
    quad_key = models.CharField(max_length=20, unique=True, db_index=True)
    local_path = models.FilePathField(max_length=500)
    file_size_bytes = models.BigIntegerField(default=0)
    downloaded_at = models.DateTimeField(auto_now_add=True)
    feature_count = models.IntegerField(default=0)

    class Meta:
        ordering = ['-downloaded_at']
        verbose_name = 'Cached GBF Tile'
        verbose_name_plural = 'Cached GBF Tiles'

    def __str__(self):
        return f'Tile {self.quad_key} ({self.feature_count} features)'
