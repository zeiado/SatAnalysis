from django.contrib import admin
from .models import AnalysisTask


@admin.register(AnalysisTask)
class AnalysisTaskAdmin(admin.ModelAdmin):
    list_display = ['task_id', 'region_name', 'status', 'created_at', 'updated_at']
    list_filter = ['status']
    search_fields = ['region_name', 'task_id']
    readonly_fields = ['task_id', 'created_at', 'updated_at', 'result_json', 'input_geojson']
    ordering = ['-created_at']
