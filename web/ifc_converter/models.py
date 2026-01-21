"""
IFC Converter 앱의 데이터 모델
"""
from django.db import models
from django.utils import timezone


class ConversionJob(models.Model):
    """IFC 파일 변환 작업을 관리하는 모델"""
    
    STATUS_CHOICES = [
        ('pending', '대기 중'),
        ('processing', '처리 중'),
        ('completed', '완료'),
        ('failed', '실패'),
    ]
    
    # 파일
    input_file = models.FileField(
        upload_to='uploads/input/',
        verbose_name='입력 IFC 파일',
        help_text='변환할 IFC 파일을 업로드하세요'
    )
    csv_file = models.FileField(
        upload_to='uploads/csv/',
        null=True,
        blank=True,
        verbose_name='CSV 매핑 파일',
        help_text='선택 사항: Navisworks에서 내보낸 CSV 매핑 파일'
    )
    xml_file = models.FileField(
        upload_to='uploads/xml/',
        null=True,
        blank=True,
        verbose_name='XML 모델 파일',
        help_text='선택 사항: Navisworks Selection XML 파일'
    )
    output_file = models.FileField(
        upload_to='uploads/output/',
        null=True,
        blank=True,
        verbose_name='출력 IFC 파일'
    )
    
    # 설정
    delimiter = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        verbose_name='WBS 구분자',
        help_text='비워두면 자동 감지'
    )
    keep_old_storeys = models.BooleanField(
        default=False,
        verbose_name='기존 층 구조 유지'
    )
    
    # 상태
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='상태'
    )
    progress = models.IntegerField(
        default=0,
        verbose_name='진행률 (%)',
        help_text='0-100 사이의 값'
    )
    error_message = models.TextField(
        null=True,
        blank=True,
        verbose_name='오류 메시지'
    )
    
    # 통계
    mapping_rate = models.FloatField(
        null=True,
        blank=True,
        verbose_name='WBS 매핑률 (%)'
    )
    max_depth = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='최대 트리 깊이'
    )
    total_objects = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='총 객체 수'
    )
    validation_report = models.TextField(
        null=True,
        blank=True,
        verbose_name='검증 보고서'
    )
    
    # 타임스탬프
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='생성 일시'
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='시작 일시'
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='완료 일시'
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = '변환 작업'
        verbose_name_plural = '변환 작업 목록'
    
    def __str__(self):
        return f"작업 #{self.pk} - {self.get_input_filename()}"
    
    def get_input_filename(self):
        """입력 파일명 반환"""
        if self.input_file:
            return self.input_file.name.split('/')[-1]
        return "파일 없음"
    
    def get_output_filename(self):
        """출력 파일명 반환"""
        if self.output_file:
            return self.output_file.name.split('/')[-1]
        return "파일 없음"
    
    def get_status_display_class(self):
        """상태에 따른 Bootstrap 클래스 반환"""
        status_classes = {
            'pending': 'secondary',
            'processing': 'primary',
            'completed': 'success',
            'failed': 'danger',
        }
        return status_classes.get(self.status, 'secondary')
    
    def get_duration(self):
        """작업 소요 시간 계산"""
        if self.started_at and self.completed_at:
            duration = self.completed_at - self.started_at
            return str(duration).split('.')[0]  # 마이크로초 제거
        return None
