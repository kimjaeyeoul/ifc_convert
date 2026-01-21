"""
IFC Converter 앱의 URL 라우팅
"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.JobListView.as_view(), name='job_list'),
    path('create/', views.JobCreateView.as_view(), name='job_create'),
    path('<int:pk>/', views.JobDetailView.as_view(), name='job_detail'),
    path('<int:pk>/execute/', views.execute_job, name='job_execute'),
    path('<int:pk>/progress/', views.job_progress, name='job_progress'),
    path('<int:pk>/download/', views.download_result, name='job_download'),
    path('<int:pk>/delete/', views.delete_job, name='job_delete'),
    
    # 뷰어 및 API
    path('<int:pk>/viewer/', views.viewer, name='viewer'),
    path('api/jobs/<int:job_id>/elements/<int:express_id>/properties/',
         views.get_element_properties, name='element_properties'),
    path('api/jobs/<int:job_id>/tree/', views.get_model_tree, name='model_tree'),
    path('api/jobs/<int:job_id>/summary/',
         views.get_quantity_summary, name='quantity_summary'),
]
