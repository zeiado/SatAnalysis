from rest_framework import serializers
from shapely.geometry import shape
from .models import AnalysisTask


class AnalyzeRequestSerializer(serializers.Serializer):
    region_name = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        default='',
    )
    geojson = serializers.JSONField()
    # Optional: pre-fetched building footprints from the browser (bypasses server-side data_loader)
    buildings_geojson = serializers.JSONField(required=False, allow_null=True, default=None)

    def validate_geojson(self, value):
        """Validate the GeoJSON is a valid Polygon or MultiPolygon geometry."""
        if not isinstance(value, dict):
            raise serializers.ValidationError('geojson must be a JSON object.')

        geo_type = value.get('type')
        if geo_type not in ('Polygon', 'MultiPolygon'):
            raise serializers.ValidationError(
                f'geojson type must be "Polygon" or "MultiPolygon", got "{geo_type}".'
            )

        if 'coordinates' not in value:
            raise serializers.ValidationError('geojson must have a "coordinates" field.')

        try:
            geom = shape(value)
            if not geom.is_valid:
                raise serializers.ValidationError(
                    f'GeoJSON geometry is invalid: {geom.wkt[:200]}'
                )
            if geom.is_empty:
                raise serializers.ValidationError('GeoJSON geometry is empty.')
        except Exception as exc:
            raise serializers.ValidationError(f'Failed to parse GeoJSON geometry: {exc}')

        return value



class AnalysisTaskSerializer(serializers.ModelSerializer):
    task_id = serializers.UUIDField(read_only=True)

    # Flatten result_json fields to top level when completed
    total_buildings = serializers.SerializerMethodField()
    total_area_km2 = serializers.SerializerMethodField()
    avg_building_size_m2 = serializers.SerializerMethodField()
    density_per_km2 = serializers.SerializerMethodField()
    size_distribution = serializers.SerializerMethodField()
    land_use = serializers.SerializerMethodField()
    density_zones = serializers.SerializerMethodField()
    geojson = serializers.SerializerMethodField()

    class Meta:
        model = AnalysisTask
        fields = [
            'task_id',
            'status',
            'region_name',
            'error_message',
            'created_at',
            'updated_at',
            # Result fields (null when not yet completed)
            'total_buildings',
            'total_area_km2',
            'avg_building_size_m2',
            'density_per_km2',
            'size_distribution',
            'land_use',
            'density_zones',
            'geojson',
        ]

    def _result(self, obj, key, default=None):
        if obj.result_json:
            return obj.result_json.get(key, default)
        return default

    def get_total_buildings(self, obj):
        return self._result(obj, 'total_buildings')

    def get_total_area_km2(self, obj):
        return self._result(obj, 'total_area_km2')

    def get_avg_building_size_m2(self, obj):
        return self._result(obj, 'avg_building_size_m2')

    def get_density_per_km2(self, obj):
        return self._result(obj, 'density_per_km2')

    def get_size_distribution(self, obj):
        return self._result(obj, 'size_distribution')

    def get_land_use(self, obj):
        return self._result(obj, 'land_use')

    def get_density_zones(self, obj):
        return self._result(obj, 'density_zones')

    def get_geojson(self, obj):
        return self._result(obj, 'geojson', {'type': 'FeatureCollection', 'features': []})


class AnalysisTaskListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for history list — omits heavy result fields."""
    task_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = AnalysisTask
        fields = ['task_id', 'status', 'region_name', 'created_at', 'updated_at']
