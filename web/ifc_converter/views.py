"""
IFC Converter 앱의 뷰
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView
from django.urls import reverse_lazy
from django.http import JsonResponse, FileResponse, Http404
from django.contrib import messages
from .models import ConversionJob
from .forms import ConversionJobForm
from .tasks import execute_conversion_async
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

import ifcopenshell
import time
from src.property_manager import PropertyManager
from src.classification_manager import ClassificationManager
from src.quantity_manager import QuantityManager

# 간단한 인메모리 모델 캐시 (주의: 프로덕션 환경의 멀티 프로세스에서는 공유되지 않음)
# 데모/개발 모드에서는 성능 향상 효과가 매우 큼
MODEL_CACHE = {
    'job_id': None,
    'model': None,
    'timestamp': 0
}

def get_cached_model(job_id, file_path):
    """모델 캐싱 또는 로드"""
    global MODEL_CACHE
    
    # 캐시된 모델이 있고, 요청한 job_id와 같으면 반환
    if MODEL_CACHE['job_id'] == job_id and MODEL_CACHE['model'] is not None:
        # print(f"Using cached model for job {job_id}")
        return MODEL_CACHE['model']
    
    # 캐시 미스: 파일 로드
    # print(f"Loading model for job {job_id} from {file_path}")
    model = ifcopenshell.open(file_path)
    
    # 캐시 업데이트 (메모리 관리를 위해 하나만 유지)
    MODEL_CACHE = {
        'job_id': job_id,
        'model': model,
        'timestamp': time.time()
    }
    return model


class JobListView(ListView):
    """변환 작업 목록 뷰"""
    model = ConversionJob
    template_name = 'ifc_converter/job_list.html'
    context_object_name = 'jobs'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.GET.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['status_filter'] = self.request.GET.get('status', '')
        context['status_choices'] = ConversionJob.STATUS_CHOICES
        return context


class JobDetailView(DetailView):
    """변환 작업 상세 뷰"""
    model = ConversionJob
    template_name = 'ifc_converter/job_detail.html'
    context_object_name = 'job'


class JobCreateView(CreateView):
    """변환 작업 생성 뷰"""
    model = ConversionJob
    form_class = ConversionJobForm
    template_name = 'ifc_converter/job_create.html'
    success_url = reverse_lazy('job_list')
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'작업 #{self.object.pk}가 생성되었습니다.')
        return response


def execute_job(request, pk):
    """작업 실행 뷰"""
    job = get_object_or_404(ConversionJob, pk=pk)
    
    if job.status != 'pending':
        messages.warning(request, '이미 실행 중이거나 완료된 작업입니다.')
        return redirect('job_detail', pk=pk)
    
    # 비동기 작업 시작
    execute_conversion_async(job.pk)
    messages.success(request, '변환 작업이 시작되었습니다.')
    
    return redirect('job_detail', pk=pk)


def job_progress(request, pk):
    """작업 진행률 API (AJAX)"""
    job = get_object_or_404(ConversionJob, pk=pk)
    
    return JsonResponse({
        'status': job.status,
        'progress': job.progress,
        'mapping_rate': job.mapping_rate,
        'max_depth': job.max_depth,
        'total_objects': job.total_objects,
        'error_message': job.error_message,
        'status_display': job.get_status_display(),
    })


def download_result(request, pk):
    """변환된 파일 다운로드"""
    job = get_object_or_404(ConversionJob, pk=pk)
    
    if not job.output_file:
        raise Http404('변환된 파일이 없습니다.')
    
    file_path = job.output_file.path
    if not os.path.exists(file_path):
        raise Http404('파일을 찾을 수 없습니다.')
    
    filename = job.get_output_filename()
    
    # 한글 파일명 처리를 위한 인코딩
    from django.utils.encoding import escape_uri_path
    
    response = FileResponse(open(file_path, 'rb'))
    response['Content-Disposition'] = f'attachment; filename="{escape_uri_path(filename)}"; filename*=UTF-8\'\'{escape_uri_path(filename)}'
    
    return response


def delete_job(request, pk):
    """작업 삭제"""
    job = get_object_or_404(ConversionJob, pk=pk)
    
    # 파일 삭제
    if job.input_file:
        job.input_file.delete()
    if job.csv_file:
        job.csv_file.delete()
    if job.xml_file:
        job.xml_file.delete()
    if job.output_file:
        job.output_file.delete()
    
    job.delete()
    messages.success(request, f'작업 #{pk}가 삭제되었습니다.')
    
    return redirect('job_list')


def viewer(request, pk):
    """IFC 뷰어 페이지"""
    job = get_object_or_404(ConversionJob, pk=pk)
    
    if not job.output_file:
        messages.error(request, '변환된 파일이 없습니다.')
        return redirect('job_detail', pk=pk)
    
    return render(request, 'ifc_converter/viewer.html', {
        'job': job
    })


def get_element_properties(request, job_id, express_id):
    """요소의 모든 속성 조회 (6개 탭 데이터)"""
    job = get_object_or_404(ConversionJob, pk=job_id)
    
    if not job.output_file:
        return JsonResponse({'error': 'No output file'}, status=404)
    
    try:
        # IFC 파일 로드 (캐시 사용)
        model = get_cached_model(job_id, job.output_file.path)
        
        try:
            element = model.by_id(int(express_id))
        except:
            return JsonResponse({'error': 'Element not found'}, status=404)
        
        # WBS 폴더(IfcBuildingStorey, IfcGroup)인지 확인
        if element.is_a("IfcBuildingStorey") or element.is_a("IfcGroup"):
            # WBS 폴더 집계 정보 생성
            return get_wbs_folder_summary(element, model)

        # 각 탭 데이터 수집
        property_mgr = PropertyManager(model)
        classification_mgr = ClassificationManager(model)
        quantity_mgr = QuantityManager(model)
        
        # Classification 정보 가져오기
        classification_info = classification_mgr.get_classification_info(element)
        
        # Classification이 없으면 property set에서 WBS 정보 찾기
        if not classification_info:
            all_psets = property_mgr.get_all_psets(element)
            classification_info = {}
            
            # 분류 레벨 매핑
            level_keys = {
                '업무분야': ['업무', '업무분야'],
                '시설분류대': ['시설대', '시설분류대', '시설분류(대)'],
                '시설분류중': ['시설중', '시설분류중', '시설분류(중)'],
                '시설분류소': ['시설소', '시설분류소', '시설분류(소)'],
                '대공종': ['대공종'],
                '중공종': ['중공종'],
                '소공종': ['소공종']
            }
            
            # 모든 property set에서 검색
            for pset_name, props in all_psets.items():
                for target_key, search_keys in level_keys.items():
                    if target_key in classification_info:
                        continue  # 이미 찾음
                    
                    for search_key in search_keys:
                        for prop_key, prop_value in props.items():
                            if search_key in prop_key:
                                classification_info[target_key] = str(prop_value)
                                break
                        if target_key in classification_info:
                            break
            
            # 빈 딕셔너리면 디버깅 정보를 포함하여 반환
            if not classification_info:
                # 디버깅: '사용자 입력 정보'가 있으면 그 안의 내용을 통째로 반환해본다
                for pset_name, props in all_psets.items():
                    if '사용자' in pset_name or 'User' in pset_name:
                        classification_info = {'_debug_message': f"Matched pset: {pset_name}", **props}
                        break
        
        data = {
            'common': get_common_info(element),
            'classification': classification_info,
            'specification': property_mgr.get_all_psets(element),
            'information': get_information(element, quantity_mgr),
            'quantities': quantity_mgr._get_element_quantities(element),
            'summary': {}  # 향후 구현
        }
        
        return JsonResponse(data)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def get_common_info(element):
    """탭 1: 공통정보"""
    return {
        'Name': element.Name if hasattr(element, 'Name') else '',
        'Tag': element.is_a(),
        'Class': element.__class__.__name__,
        'ObjectType': element.ObjectType if hasattr(element, 'ObjectType') else '',
        'GlobalId': element.GlobalId if hasattr(element, 'GlobalId') else '',
        'ExpressID': element.id()
    }


def get_information(element, quantity_mgr):
    """탭 4: 객체정보"""
    info = {
        'Type': element.is_a(),
    }
    
    # 위치 정보 추가
    if hasattr(element, 'ObjectPlacement'):
        info['HasPlacement'] = True
    else:
        info['HasPlacement'] = False
    
    return info


# 합계 결과 캐시
SUMMARY_CACHE = {
    'job_id': None,
    'data': None
}

def get_quantity_summary(request, job_id):
    """전체 물량 합계 조회"""
    global SUMMARY_CACHE
    
    # 캐시 확인 (간단한 인메모리 캐시)
    if SUMMARY_CACHE['job_id'] == job_id and SUMMARY_CACHE['data'] is not None:
        # print(f"Using cached summary for job {job_id}")
        return JsonResponse(SUMMARY_CACHE['data'])

    job = get_object_or_404(ConversionJob, pk=job_id)
    
    if not job.output_file:
        return JsonResponse({'error': 'No output file'}, status=404)
    
    try:
        # IFC 파일 로드 (캐시 사용)
        model = get_cached_model(job_id, job.output_file.path)
        quantity_mgr = QuantityManager(model)
        
        # 주요 수량 집계
        # 주요 수량 집계
        summary = {
            'quantities': {},
            'type_counts': {},
            'total_elements': 0
        }
        
        # 수량 별칭 정의 (영어/한글 지원)
        quantity_definitions = {
            'Length': ['Length', '길이', 'Height', '높이', 'Width', '너비', '폭', 'Deep', 'Depth', '깊이'],
            'GrossArea': ['GrossArea', 'Area', '면적', '전용면적', '연면적', '공용면적', 'NetArea'],
            'NetVolume': ['NetVolume', 'Volume', '부피', '체적', 'GrossVolume'],
            'Weight': ['Weight', '무게', '중량', 'Mass', '질량']
        }
        
        # 각 수량 유형별로 집계
        for qty_type, aliases in quantity_definitions.items():
            qty_summary = quantity_mgr.calculate_summary(aliases)
            if qty_summary['count'] > 0:
                summary['quantities'][qty_type] = {
                    'total': qty_summary['total'],
                    'count': qty_summary['count'],
                    'average': qty_summary['average'],
                    'by_type': qty_summary['by_type']
                }
        
        # 상세 BOM 집계 (품목/규격별)
        summary['detailed_summary'] = quantity_mgr.calculate_item_summary()
        
        # 타입별 요소 개수
        all_products = model.by_type('IfcProduct')
        summary['total_elements'] = len(all_products)
        
        for product in all_products:
            ifc_type = product.is_a()
            if ifc_type not in summary['type_counts']:
                summary['type_counts'][ifc_type] = 0
            summary['type_counts'][ifc_type] += 1
            
        # 결과 캐싱
        SUMMARY_CACHE = {
            'job_id': job_id,
            'data': summary
        }
        
        return JsonResponse(summary)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)


def get_model_tree(request, job_id):
    """모델 공간 구조 트리 조회 (Site -> Building -> Storey -> Element)"""
    job = get_object_or_404(ConversionJob, pk=job_id)
    
    if not job.output_file:
        return JsonResponse({'error': 'No output file'}, status=404)
        
    try:
        # IFC 파일 로드 (캐시 사용)
        model = get_cached_model(job_id, job.output_file.path)
        project = model.by_type("IfcProject")[0]
        
        def get_decomposes(element):
            """하위 공간 요소(Building, Storey) 조회"""
            children = []
            if hasattr(element, "IsDecomposedBy"):
                for rel in element.IsDecomposedBy:
                    children.extend(rel.RelatedObjects)
            return children
            
        def get_contains(spatial_element):
            """공간에 포함된 요소(Product) 조회"""
            elements = []
            if hasattr(spatial_element, "ContainsElements"):
                for rel in spatial_element.ContainsElements:
                    elements.extend(rel.RelatedElements)
            return elements

        def get_grouped(element):
            """그룹에 포함된 요소 조회 (IfcGroup 등)"""
            children = []
            if hasattr(element, "IsGroupedBy"):
                for rel in element.IsGroupedBy:
                    children.extend(rel.RelatedObjects)
            return children

        def build_tree(element):
            """재귀적으로 트리 노드 생성"""
            node = {
                'id': str(element.id()),
                'text': element.Name if element.Name else f"Unnamed {element.is_a()}",
                'data': {'globalId': element.GlobalId if hasattr(element, "GlobalId") else None},
                'children': []
            }
            
            # 1. 하위 공간 (예: Building -> Storey)
            decomposed_children = get_decomposes(element)
            # 이름순 정렬
            decomposed_children.sort(key=lambda x: x.Name if x.Name else "")
            
            for child in decomposed_children:
                node['children'].append(build_tree(child))
                
            # 2. 포함된 요소 (예: Storey -> Wall)
            # 재귀적으로 호출하여 하위 부품(Assembly 등)도 탐색
            contained_elements = get_contains(element)
            # 이름순 정렬
            contained_elements.sort(key=lambda x: x.Name if x.Name else "")
            
            for el in contained_elements:
                 node['children'].append(build_tree(el))

            # 3. 그룹핑된 요소 (예: Group -> Element) [NEW]
            grouped_elements = get_grouped(element)
            # 이름순 정렬
            grouped_elements.sort(key=lambda x: x.Name if x.Name else "")
            
            for el in grouped_elements:
                node['children'].append(build_tree(el))
                
            # 타입 및 아이콘 결정
            # 공간 구조 요소, 프로젝트, 또는 IfcGroup이면 기본값 (폴더)
            if element.is_a("IfcSpatialStructureElement") or element.is_a("IfcProject") or element.is_a("IfcGroup"):
                node['type'] = element.is_a()
            else:
                # 일반 요소 중 자식이 있으면 폴더(default), 없으면 상자(element)
                if node['children']:
                    node['type'] = 'default'
                    # icon은 jstree default 테마의 폴더 아이콘 사용
                else:
                    node['type'] = 'element'
                    node['icon'] = 'bi bi-box' # 말단 요소 아이콘
                
            return node

        # 프로젝트부터 시작하여 트리 빌드
        # tree_data = build_tree(project)
        
        # WBS 구조인지 확인 (Building 이름이 "WBS Structure")
        wbs_building = None
        buildings = model.by_type("IfcBuilding")
        for b in buildings:
            if b.Name == "WBS Structure":
                wbs_building = b
                break
        
        if wbs_building:
            # WBS 구조이면, Building의 하위 요소(층/그룹)들을 최상위 루트로 반환
            children = get_decomposes(wbs_building)
            tree_nodes = []
            for child in children:
                tree_nodes.append(build_tree(child))
            return JsonResponse(tree_nodes, safe=False)
        else:
            # 일반 구조이면 Project부터 표시
            tree_data = build_tree(project)
            return JsonResponse([tree_data], safe=False)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def get_wbs_folder_summary(element, model):
    """WBS 폴더(층/그룹)의 집계 정보 생성"""
    
    # 1. 모든 하위 객체 재귀적 수집
    products = []
    
    def collect_products(spatial_element):
        # 1. 직접 포함된 요소 (ContainsElements)
        if hasattr(spatial_element, "ContainsElements"):
            for rel in spatial_element.ContainsElements:
                products.extend(rel.RelatedElements)
        
        # 2. 그룹핑된 요소 (IsGroupedBy)
        if hasattr(spatial_element, "IsGroupedBy"):
            for rel in spatial_element.IsGroupedBy:
                # 그룹 멤버는 Product일 수도 있고 다른 것일 수도 있음
                products.extend([o for o in rel.RelatedObjects if o.is_a("IfcProduct")])

        # 3. 하위 공간/분해 요소 (IsDecomposedBy)
        if hasattr(spatial_element, "IsDecomposedBy"):
            for rel in spatial_element.IsDecomposedBy:
                for child in rel.RelatedObjects:
                    collect_products(child)
                    
    collect_products(element)
    
    total_count = len(products)
    
    # 2. 타입별 개수 집계
    type_counts = {}
    for p in products:
        t = p.is_a()
        type_counts[t] = type_counts.get(t, 0) + 1
        
    # 3. 물량 합계 계산
    quantity_mgr = QuantityManager(model)
    
    # 주요 물량 4가지
    total_quantities = {
        'Length': 0.0,
        'GrossArea': 0.0,
        'NetVolume': 0.0,
        'Weight': 0.0
    }
    
    # 단위 (대표값)
    units = {'Length': 'm', 'GrossArea': 'm²', 'NetVolume': 'm³', 'Weight': 'kg'}
    
    for p in products:
        q = quantity_mgr._get_element_quantities(p)
        
        # 매핑
        # Length
        for key in ['Length', '길이', 'Height', '높이']:
            if key in q:
                total_quantities['Length'] += q[key]
                break
        # Area
        for key in ['GrossArea', 'Area', '면적', '연면적']:
            if key in q:
                total_quantities['GrossArea'] += q[key]
                break
        # Volume
        for key in ['NetVolume', 'Volume', '부피', '체적']:
            if key in q:
                total_quantities['NetVolume'] += q[key]
                break
        # Weight
        for key in ['Weight', '무게', '중량']:
            if key in q:
                total_quantities['Weight'] += q[key]
                break

    # 4. 응답 구성 (단일 객체 API와 호환 유지)
    # Common 탭에 폴더 정보 표시
    common_info = {
        'Name': element.Name,
        'Tag': f"WBS Folder ({total_count} items)",
        'Class': element.is_a(),
        'GlobalId': element.GlobalId,
        'ExpressID': element.id()
    }
    
    # Classification 탭에 타입 분포 표시
    class_info = {
        '총 객체 수': str(total_count),
        '_title': '객체 타입 분포'
    }
    for t, c in sorted(type_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
        class_info[t] = f"{c} ea"
        
    # Quantities 탭에 합계 표시
    qty_info = {}
    if total_quantities['Length'] > 0: qty_info['Total Length'] = total_quantities['Length']
    if total_quantities['GrossArea'] > 0: qty_info['Total Area'] = total_quantities['GrossArea']
    if total_quantities['NetVolume'] > 0: qty_info['Total Volume'] = total_quantities['NetVolume']
    if total_quantities['Weight'] > 0: qty_info['Total Weight'] = total_quantities['Weight']
    
    return JsonResponse({
        'common': common_info,
        'classification': class_info,
        'specification': {}, # 폴더 자체 속성은 생략
        'information': {'Type': 'WBS Group', 'Items': total_count},
        'quantities': qty_info,
        'summary': {}
    })
