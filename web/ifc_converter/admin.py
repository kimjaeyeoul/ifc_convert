"""
IFC Converter 앱의 Admin 설정
"""
from django.contrib import admin
from .models import ConversionJob


@admin.register(ConversionJob)
class ConversionJobAdmin(admin.ModelAdmin):
    """ConversionJob 관리자 페이지"""
    
    list_display = [
        'id',
        'get_input_filename',
        'status',
        'progress',
        'mapping_rate',
        'created_at',
        'completed_at',
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['input_file', 'error_message']
    readonly_fields = [
        'created_at',
        'started_at',
        'completed_at',
        'status',
        'progress',
        'mapping_rate',
        'max_depth',
        'total_objects',
    ]
    
    fieldsets = (
        ('파일', {
            'fields': ('input_file', 'csv_file', 'output_file')
        }),
        ('설정', {
            'fields': ('delimiter', 'keep_old_storeys')
        }),
        ('상태', {
            'fields': ('status', 'progress', 'error_message')
        }),
        ('통계', {
            'fields': ('mapping_rate', 'max_depth', 'total_objects', 'validation_report')
        }),
        ('타임스탬프', {
            'fields': ('created_at', 'started_at', 'completed_at')
        }),
    )
