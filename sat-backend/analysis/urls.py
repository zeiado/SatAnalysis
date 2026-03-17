from django.urls import path
from . import views

urlpatterns = [
    path('analyze/', views.AnalyzeView.as_view(), name='analyze'),
    path('results/<uuid:task_id>/', views.ResultView.as_view(), name='results'),
    path('similarity/', views.SimilaritySearchView.as_view(), name='similarity'),
    path('results/similarity/<uuid:task_id>/', views.SimilarityResultView.as_view(), name='similarity_results'),
    path('history/', views.HistoryView.as_view(), name='history'),
    path('health/', views.HealthView.as_view(), name='health'),
]
