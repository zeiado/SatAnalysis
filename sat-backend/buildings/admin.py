from django.contrib import admin
from .models import CachedTile


@admin.register(CachedTile)
class CachedTileAdmin(admin.ModelAdmin):
    list_display = ['quad_key', 'feature_count', 'file_size_bytes', 'downloaded_at']
    readonly_fields = ['quad_key', 'local_path', 'file_size_bytes', 'downloaded_at', 'feature_count']
