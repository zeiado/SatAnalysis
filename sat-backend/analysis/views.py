import logging
from datetime import datetime, timezone

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisTask, SimilarityTask
from .serializers import (
    AnalyzeRequestSerializer,
    AnalysisTaskSerializer,
    AnalysisTaskListSerializer,
)
from .tasks import perform_analysis, perform_similarity

logger = logging.getLogger(__name__)


class AnalyzeView(APIView):
    """
    POST /api/analyze/
    Accept a GeoJSON polygon + optional region name.
    Enqueue a Celery task and return the task_id immediately.
    """

    def post(self, request, *args, **kwargs):
        serializer = AnalyzeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data

        # Create the DB record first
        task = AnalysisTask.objects.create(
            status=AnalysisTask.Status.PENDING,
            region_name=data.get('region_name', ''),
            input_geojson=data['geojson'],
        )

        # Fire the Celery task (eager mode = runs synchronously; no Redis needed)
        try:
            perform_analysis.apply_async(
                args=[
                    str(task.task_id),
                    data['geojson'],
                    data.get('region_name', ''),
                    data.get('buildings_geojson'),  # may be None; task will call data_loader if so
                ],
                task_id=str(task.task_id),
            )
        except Exception as exc:
            logger.exception('Failed to run analysis task')
            task.status = AnalysisTask.Status.FAILED
            task.error_message = str(exc)
            task.save(update_fields=['status', 'error_message'])
            return Response(
                {'error': f'Analysis failed: {exc}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {'task_id': str(task.task_id), 'status': task.status},
            status=status.HTTP_202_ACCEPTED,
        )



class ResultView(APIView):
    """
    GET /api/results/<task_id>/
    Poll for the result of a previously submitted analysis.
    """

    def get(self, request, task_id, *args, **kwargs):
        try:
            task = AnalysisTask.objects.get(pk=task_id)
        except AnalysisTask.DoesNotExist:
            return Response(
                {'error': f'Task {task_id} not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AnalysisTaskSerializer(task)
        return Response(serializer.data)


class HistoryView(APIView):
    """
    GET /api/history/
    Returns the last 50 analysis tasks (most recent first).
    """

    def get(self, request, *args, **kwargs):
        tasks = AnalysisTask.objects.all()[:50]
        serializer = AnalysisTaskListSerializer(tasks, many=True)
        return Response({'count': len(serializer.data), 'results': serializer.data})


class HealthView(APIView):
    """
    GET /api/health/
    Simple health check endpoint.
    """

    def get(self, request, *args, **kwargs):
        return Response({
            'status': 'ok',
            'service': 'satellite-building-analysis',
            'timestamp': datetime.now(timezone.utc).isoformat(),
        })

class SimilaritySearchView(APIView):
    """
    POST /api/similarity/
    Accept a GeoJSON sequence of coordinates + target search box.
    """
    def post(self, request, *args, **kwargs):
        data = request.data
        if 'reference_geojson' not in data or 'search_bbox' not in data:
            return Response({'error': 'Missing reference_geojson or search_bbox'}, status=status.HTTP_400_BAD_REQUEST)

        # Create the DB record first
        task = SimilarityTask.objects.create(
            status=SimilarityTask.Status.PENDING,
            reference_geojson=data['reference_geojson'],
            search_bbox=data['search_bbox'],
        )

        # Fire the Celery task (eager mode = runs synchronously; no Redis needed)
        try:
            perform_similarity.apply_async(
                args=[
                    str(task.task_id),
                    data['reference_geojson'],
                    data['search_bbox'],
                ],
                task_id=str(task.task_id),
            )
        except Exception as exc:
            logger.exception('Failed to run similarity task')
            task.status = SimilarityTask.Status.FAILED
            task.error_message = str(exc)
            task.save(update_fields=['status', 'error_message'])
            return Response(
                {'error': f'Analysis failed: {exc}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {'task_id': str(task.task_id), 'status': task.status},
            status=status.HTTP_202_ACCEPTED,
        )

class SimilarityResultView(APIView):
    """
    GET /api/results/similarity/<task_id>/
    Poll for the result of a previously submitted analysis.
    """
    def get(self, request, task_id, *args, **kwargs):
        try:
            task = SimilarityTask.objects.get(pk=task_id)
        except SimilarityTask.DoesNotExist:
            return Response(
                {'error': f'Task {task_id} not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response({
            'task_id': str(task.task_id),
            'status': task.status,
            'result_json': task.result_json,
            'error_message': task.error_message
        })
