"""
비동기 작업 처리 모듈
"""
import threading
import sys
import os
from pathlib import Path
from django.utils import timezone
from django.core.files.base import ContentFile

# IFC-UP 루트 디렉토리를 Python path에 추가
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.analyzer import IFCAnalyzer
from src.tree_builder import WBSTreeBuilder
from src.ifc_restructure import IFCRestructure
from src.csv_mapper import CSVMapper
from src.xml_mapper import XMLMapper
from src.validator import IFCValidator


def execute_conversion(job_id):
    """IFC 변환 작업을 실행하는 백그라운드 함수"""
    from .models import ConversionJob
    
    job = ConversionJob.objects.get(id=job_id)
    
    try:
        # 상태 업데이트
        job.status = 'processing'
        job.started_at = timezone.now()
        job.progress = 10
        job.save()
        
        # 파일 경로 가져오기
        input_path = job.input_file.path
        csv_path = job.csv_file.path if job.csv_file else None
        
        # 1단계: IFC 파일 분석
        job.progress = 20
        job.save()
        
        analyzer = IFCAnalyzer(input_path)
        model = analyzer.load_ifc()
        wbs_data = analyzer.extract_wbs_data()
        
        # CSV 매퍼 초기화
        csv_mapper = None
        if csv_path and os.path.exists(csv_path):
            try:
                csv_mapper = CSVMapper(csv_path)
                # 이름을 우선 업데이트 (Navis Item -> 실제 이름)
                wbs_data = csv_mapper.update_names_from_csv(wbs_data)
            except Exception as e:
                print(f"CSV Mapper Init/Update Failed: {e}")
        
        # 2단계: CSV/XML 매핑
        job.progress = 50
        job.save()

        # XML 파일 확인
        # 1. 업로드된 XML 파일 (xml_file) 확인
        # 2. 같은 폴더 (input/) 확인
        # 3. 상위 폴더 (uploads/) 확인 (기존 업로드된 파일 지원)
        
        xml_path = None
        
        # 1. 업로드된 XML 파일 존재 여부 확인
        if job.xml_file:
            uploaded_xml_path = job.xml_file.path
            if os.path.exists(uploaded_xml_path):
                xml_path = uploaded_xml_path
                
        # 2. 자동 감지 (업로드된 파일이 없을 경우)
        if not xml_path:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            input_dir = os.path.dirname(input_path)
            parent_dir = os.path.dirname(input_dir)
            
            candidates = [
                os.path.join(input_dir, base_name + '.xml'),
                os.path.join(parent_dir, base_name + '.xml'),
                # 특수 케이스: 사용자가 직접 언급한 파일명 하드코딩 체크 (개발용)
                os.path.join(parent_dir, '소형샘플_모델 작성_정상.xml')
            ]
            
            for path in candidates:
                if os.path.exists(path):
                    xml_path = path
                    break
        
        if xml_path:
            print(f"XML file matched: {xml_path}")
            xml_mapper = XMLMapper(xml_path)
            # csv_mapper 전달하여 Fallback 로직 활성화
            wbs_data = xml_mapper.map_to_ifc(wbs_data, csv_mapper=csv_mapper)
        
        # CSV 직접 매핑 (선택 사항 - XML 매핑이 안된 건들에 대해)
        if csv_mapper:
            wbs_data = csv_mapper.map_to_ifc(wbs_data)

        # 통계 계산 및 저장 (모든 매핑 완료 후)
        stats = analyzer.analyze_wbs_structure(wbs_data)
        job.mapping_rate = stats['mapping_rate'] * 100
        job.max_depth = stats['max_depth']
        job.total_objects = stats['total_objects']
        job.save()
        
        # 3단계: WBS 트리 구조 생성
        job.progress = 60
        job.save()
        
        # XML 구조(스켈레톤) 추출
        skeleton_paths = []
        if xml_path and 'xml_mapper' in locals():
            try:
                skeleton_paths = xml_mapper.get_all_paths()
                print(f"Skeleton paths extracted: {len(skeleton_paths)}")
            except Exception as e:
                print(f"Skeleton extraction failed: {e}")
        
        tree_builder = WBSTreeBuilder(delimiter=job.delimiter)
        # 스켈레톤 경로를 전달하여 빈 폴더도 생성되도록 함
        tree_root = tree_builder.build_tree(wbs_data, skeleton_paths=skeleton_paths)
        
        # 4단계: IFC 구조 재구성
        job.progress = 70
        job.save()
        
        restructure = IFCRestructure(model)
        restructure.build_guid_map()
        restructure.create_spatial_hierarchy(tree_root)
        restructure.reassign_objects(tree_root)
        
        # 이름 최적화 (XML 매핑이 안된 경우, CSV 이름 사용 등)
        # restructure.optimize_names(tree_root)
        
        if not job.keep_old_storeys:
            restructure.remove_old_storeys()
        
        # 5단계: 결과 파일 저장
        job.progress = 85
        job.save()
        
        # 임시 파일 생성
        output_filename = f"converted_{job.pk}_{job.get_input_filename()}"
        temp_output_path = Path(input_path).parent / output_filename
        model.write(str(temp_output_path))
        
        # Django 파일 필드에 저장
        with open(temp_output_path, 'rb') as f:
            job.output_file.save(output_filename, ContentFile(f.read()), save=False)
        
        # 임시 파일 삭제
        temp_output_path.unlink()
        
        # 6단계: 검증
        job.progress = 95
        job.save()
        
        validator = IFCValidator(model)
        validation_results = validator.validate_all()
        
        # 검증 보고서 텍스트 생성
        report_lines = []
        report_lines.append("=== IFC 검증 보고서 ===\n")
        
        tree = validation_results["tree_completeness"]
        report_lines.append(f"트리 완전성: {tree['completeness']}")
        report_lines.append(f"  - 전체 객체: {tree['total_products']}")
        report_lines.append(f"  - 할당된 객체: {tree['assigned_products']}")
        report_lines.append(f"  - 할당률: {tree['assignment_rate']*100:.1f}%\n")
        
        orphans = validation_results["orphan_objects"]
        report_lines.append(f"고아 객체: {len(orphans)}개\n")
        
        mapping = validation_results["mapping_stats"]
        report_lines.append(f"WBS 매핑 통계:")
        report_lines.append(f"  - 총 층 수: {mapping['total_storeys']}")
        report_lines.append(f"  - 할당된 객체: {mapping['total_objects_in_storeys']}\n")
        
        job.validation_report = "\n".join(report_lines)
        
        # 완료
        job.status = 'completed'
        job.progress = 100
        job.completed_at = timezone.now()
        job.save()
        
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
        job.progress = 0
        job.save()


def execute_conversion_async(job_id):
    """비동기로 변환 작업 실행"""
    thread = threading.Thread(target=execute_conversion, args=(job_id,))
    thread.daemon = True
    thread.start()
