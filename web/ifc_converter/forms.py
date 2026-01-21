"""
IFC Converter 앱의 폼
"""
from django import forms
from .models import ConversionJob


class ConversionJobForm(forms.ModelForm):
    """변환 작업 생성 폼"""
    
    class Meta:
        model = ConversionJob
        fields = ['input_file', 'csv_file', 'xml_file', 'delimiter', 'keep_old_storeys']
        widgets = {
            'input_file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.ifc',
                'required': True,
            }),
            'csv_file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.csv',
            }),
            'xml_file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.xml',
            }),
            'delimiter': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '자동 감지',
            }),
            'keep_old_storeys': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
            }),
        }
        labels = {
            'input_file': 'IFC 파일 *',
            'csv_file': 'CSV 매핑 파일 (선택 사항)',
            'xml_file': 'XML 모델 파일 (선택 사항)',
            'delimiter': 'WBS 구분자',
            'keep_old_storeys': '기존 층 구조 유지',
        }
        help_texts = {
            'input_file': '변환할 IFC 파일을 선택하세요',
            'csv_file': 'Navisworks에서 내보낸 세트 목록 CSV 파일',
            'xml_file': 'Navisworks Selection XML 파일',
            'delimiter': '비워두면 자동으로 감지합니다 (예: >, -, /)',
            'keep_old_storeys': '체크하면 기존 층 구조를 제거하지 않습니다',
        }
    
    def clean_input_file(self):
        """IFC 파일 검증"""
        file = self.cleaned_data.get('input_file')
        if file:
            if not file.name.endswith('.ifc'):
                raise forms.ValidationError('IFC 파일만 업로드 가능합니다.')
            # 파일 크기 검증 (500MB)
            if file.size > 524288000:
                raise forms.ValidationError('파일 크기는 500MB 이하여야 합니다.')
        return file
    
    def clean_csv_file(self):
        """CSV 파일 검증"""
        file = self.cleaned_data.get('csv_file')
        if file and not file.name.endswith('.csv'):
            raise forms.ValidationError('CSV 파일만 업로드 가능합니다.')
        return file

    def clean_xml_file(self):
        """XML 파일 검증"""
        file = self.cleaned_data.get('xml_file')
        if file and not file.name.endswith('.xml'):
            raise forms.ValidationError('XML 파일만 업로드 가능합니다.')
        return file
