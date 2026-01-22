"""
WBS 매핑 진단 스크립트

이 스크립트는 다음을 확인합니다:
1. XML에서 추출된 경로와 GUID
2. IFC 파일의 객체 이름과 GUID
3. TreeNode에 할당된 object_guids
4. 매핑 성공/실패 통계
"""

import sys
import os
import ifcopenshell
from src.xml_mapper import XMLMapper
from src.analyzer import IFCAnalyzer
from src.tree_builder import WBSTreeBuilder

def diagnose_mapping(ifc_path: str, xml_path: str = None):
    """WBS 매핑 상태를 진단합니다."""
    
    print("=" * 80)
    print("WBS 매핑 진단 시작")
    print("=" * 80)
    
    # 1. IFC 파일 분석
    print("\n[1] IFC 파일 분석 중...")
    analyzer = IFCAnalyzer(ifc_path)
    analyzer.load_ifc()
    wbs_data = analyzer.extract_wbs_data()
    
    print(f"   총 객체 수: {len(wbs_data)}")
    print(f"   샘플 객체 (처음 3개):")
    for i, item in enumerate(wbs_data[:3]):
        print(f"      {i+1}. Name: {item['name'][:50] if item['name'] else 'None'}")
        print(f"         GUID: {item['guid']}")
        print(f"         WBS Path: {item.get('wbs_path', 'None')}")
    
    # 2. XML 매핑 (있는 경우)
    if xml_path and os.path.exists(xml_path):
        print(f"\n[2] XML 매핑 중... ({xml_path})")
        mapper = XMLMapper(xml_path)
        mapper.load_xml()
        
        print(f"   XML에서 추출된 경로 수: {len(mapper.all_paths)}")
        print(f"   GUID 매핑 가능 수: {len(mapper.guid_paths)}")
        print(f"   이름 매핑 가능 수: {len(mapper.tree_paths)}")
        
        # GUID 매핑 샘플 출력
        print(f"\n   GUID 매핑 샘플 (처음 5개):")
        for i, (guid, path) in enumerate(list(mapper.guid_paths.items())[:5]):
            print(f"      {i+1}. {guid} -> {path}")
        
        # 이름 매핑 샘플 출력
        print(f"\n   이름 매핑 샘플 (처음 5개):")
        for i, (name, path) in enumerate(list(mapper.tree_paths.items())[:5]):
            print(f"      {i+1}. {name} -> {path}")
        
        # 매핑 실행
        wbs_data = mapper.map_to_ifc(wbs_data)
        
        # 매핑 결과 통계
        mapped_count = sum(1 for item in wbs_data if item.get('wbs_path'))
        print(f"\n   매핑 후 통계:")
        print(f"      매핑 성공: {mapped_count}/{len(wbs_data)} ({mapped_count/len(wbs_data)*100:.1f}%)")
        print(f"      매핑 실패: {len(wbs_data) - mapped_count}")
        
        # 매핑된 객체 샘플
        mapped_items = [item for item in wbs_data if item.get('wbs_path')]
        if mapped_items:
            print(f"\n   매핑된 객체 샘플 (처음 3개):")
            for i, item in enumerate(mapped_items[:3]):
                print(f"      {i+1}. Name: {item['name'][:50] if item['name'] else 'None'}")
                print(f"         GUID: {item['guid']}")
                print(f"         WBS Path: {item['wbs_path']}")
        
        # 매핑 실패 객체 샘플
        unmapped_items = [item for item in wbs_data if not item.get('wbs_path')]
        if unmapped_items:
            print(f"\n   매핑 실패 객체 샘플 (처음 3개):")
            for i, item in enumerate(unmapped_items[:3]):
                print(f"      {i+1}. Name: {item['name'][:50] if item['name'] else 'None'}")
                print(f"         GUID: {item['guid']}")
    else:
        print(f"\n[2] XML 파일 없음 - 매핑 스킵")
    
    # 3. TreeNode 구조 생성
    print(f"\n[3] TreeNode 구조 생성 중...")
    builder = WBSTreeBuilder()
    
    # 스켈레톤 경로 (XML에서 추출)
    skeleton_paths = []
    if xml_path and os.path.exists(xml_path):
        mapper = XMLMapper(xml_path)
        skeleton_paths = mapper.get_all_paths()
    
    root = builder.build_tree(wbs_data, skeleton_paths)
    
    # TreeNode 통계
    def count_nodes_with_objects(node):
        """object_guids가 있는 노드 수를 계산"""
        count = 1 if node.object_guids else 0
        for child in node.children.values():
            count += count_nodes_with_objects(child)
        return count
    
    def get_total_object_count(node):
        """모든 노드의 object_guids 총 개수"""
        count = len(node.object_guids)
        for child in node.children.values():
            count += get_total_object_count(child)
        return count
    
    total_nodes = builder._count_nodes(root)
    nodes_with_objects = count_nodes_with_objects(root)
    total_objects_in_tree = get_total_object_count(root)
    
    print(f"   총 노드 수: {total_nodes}")
    print(f"   객체가 할당된 노드 수: {nodes_with_objects}")
    print(f"   트리에 할당된 총 객체 수: {total_objects_in_tree}")
    
    # 4. 트리 구조 샘플 출력 (최대 깊이 3까지)
    print(f"\n[4] 트리 구조 샘플 (최대 깊이 3):")
    
    def print_tree_sample(node, indent=0, max_depth=3):
        if indent > max_depth:
            return
        prefix = "  " * indent
        obj_count = len(node.object_guids)
        print(f"{prefix}- {node.name} (객체: {obj_count})")
        
        # 처음 5개 자식만 출력
        for i, child in enumerate(list(node.children.values())[:5]):
            print_tree_sample(child, indent + 1, max_depth)
        
        if len(node.children) > 5:
            print(f"{prefix}  ... ({len(node.children) - 5}개 더)")
    
    print_tree_sample(root)
    
    # 5. 특정 노드의 object_guids 확인
    print(f"\n[5] 특정 노드의 GUID 샘플:")
    
    def find_node_with_most_objects(node, max_node=None):
        """가장 많은 객체를 가진 노드 찾기"""
        if max_node is None or len(node.object_guids) > len(max_node.object_guids):
            max_node = node
        
        for child in node.children.values():
            max_node = find_node_with_most_objects(child, max_node)
        
        return max_node
    
    max_node = find_node_with_most_objects(root)
    if max_node:
        print(f"   가장 많은 객체를 가진 노드: {max_node.name}")
        print(f"   객체 수: {len(max_node.object_guids)}")
        print(f"   GUID 샘플 (처음 5개):")
        for i, guid in enumerate(max_node.object_guids[:5]):
            print(f"      {i+1}. {guid}")
    
    # 6. 결론 및 권장사항
    print("\n" + "=" * 80)
    print("진단 결과 요약")
    print("=" * 80)
    
    if xml_path and os.path.exists(xml_path):
        mapping_rate = mapped_count / len(wbs_data) * 100 if wbs_data else 0
        
        print(f"\n✓ XML 매핑률: {mapping_rate:.1f}%")
        
        if mapping_rate < 50:
            print("\n⚠️ 경고: 매핑률이 50% 미만입니다!")
            print("   가능한 원인:")
            print("   1. XML의 객체 이름과 IFC 객체 이름이 일치하지 않음")
            print("   2. XML의 GUID와 IFC GUID가 다름")
            print("   3. XML 구조가 예상과 다름")
            print("\n   권장사항:")
            print("   - XML과 IFC 파일이 같은 모델에서 추출되었는지 확인")
            print("   - 객체 이름 매칭 규칙 검토")
        elif mapping_rate < 80:
            print("\n⚠️ 주의: 매핑률이 80% 미만입니다.")
            print("   일부 객체가 매핑되지 않았지만, Fallback으로 할당되었을 수 있습니다.")
        else:
            print("\n✓ 양호: 대부분의 객체가 성공적으로 매핑되었습니다.")
    
    print(f"\n✓ 트리 구조: {total_nodes}개 노드, {total_objects_in_tree}개 객체 할당됨")
    
    if total_objects_in_tree != len(wbs_data):
        print(f"\n⚠️ 경고: 트리에 할당된 객체 수({total_objects_in_tree})와 ")
        print(f"   전체 객체 수({len(wbs_data)})가 일치하지 않습니다!")
    else:
        print("\n✓ 모든 객체가 트리에 할당되었습니다.")
    
    print("\n" + "=" * 80)
    
    return {
        'total_objects': len(wbs_data),
        'mapped_objects': mapped_count if xml_path else 0,
        'total_nodes': total_nodes,
        'nodes_with_objects': nodes_with_objects,
        'total_objects_in_tree': total_objects_in_tree
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python debug_wbs_mapping.py <IFC파일경로> [XML파일경로]")
        print("\n예시:")
        print("  python debug_wbs_mapping.py output.ifc")
        print("  python debug_wbs_mapping.py output.ifc navisworks_export.xml")
        sys.exit(1)
    
    ifc_path = sys.argv[1]
    xml_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not os.path.exists(ifc_path):
        print(f"오류: IFC 파일을 찾을 수 없습니다: {ifc_path}")
        sys.exit(1)
    
    diagnose_mapping(ifc_path, xml_path)
