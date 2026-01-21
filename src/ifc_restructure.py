"""
IFC 구조 재구성 모듈

WBS 트리 기반으로 IFC 파일의 공간 계층 구조를 재구성합니다.
"""

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element as element_util
from typing import Dict, List, Optional
import logging
from .tree_builder import TreeNode

logger = logging.getLogger(__name__)


class IFCRestructure:
    """IFC 공간 계층을 재구성하는 클래스"""
    
    def __init__(self, model: ifcopenshell.file):
        """
        Args:
            model: IfcOpenShell 모델
        """
        self.model = model
        self.storey_map: Dict[str, any] = {}  # 노드 이름 -> IfcBuildingStorey 매핑
        self.guid_element_map: Dict[str, any] = {}  # GUID -> 요소 매핑
        
    def build_guid_map(self):
        """GUID로 요소를 빠르게 찾기 위한 매핑을 생성합니다."""
        logger.info("GUID 매핑 생성 중...")
        products = self.model.by_type("IfcProduct")
        for product in products:
            self.guid_element_map[product.GlobalId] = product
        logger.info(f"{len(self.guid_element_map)}개 요소 매핑 완료")
    
    def create_spatial_hierarchy(self, tree_root: TreeNode) -> Dict[str, any]:
        """
        WBS 트리를 기반으로 IFC 공간 계층 구조를 생성합니다.
        
        Args:
            tree_root: WBS 트리의 루트 노드
            
        Returns:
            노드 이름과 IfcBuildingStorey 매핑
        """
        logger.info("IFC 공간 계층 구조 생성 중...")
        
        # 기본 구조 확인/생성 (Project -> Site -> Building)
        project = self.model.by_type("IfcProject")[0] if self.model.by_type("IfcProject") else None
        if not project:
            raise ValueError("IFC 파일에 IfcProject가 없습니다.")
        
        # Site 찾기/생성
        sites = self.model.by_type("IfcSite")
        site = sites[0] if sites else self._create_site(project)
        
        # Building 찾기/생성
        # Building 찾기/생성
        buildings = self.model.by_type("IfcBuilding")
        if buildings:
            building = buildings[0]
            # 뷰어에서 WBS 구조임을 인식하고 Flattening 할 수 있도록 이름 변경
            building.Name = "WBS Structure"
            logger.info(f"기존 Building 이름을 'WBS Structure'로 변경: {building.GlobalId}")
        else:
            building = self._create_building(site)
        
        # WBS 트리를 재귀적으로 순회하며 IfcBuildingStorey 생성
        for child in tree_root.children.values():
            self._create_storey_recursive(child, building, None)
        
        logger.info(f"{len(self.storey_map)}개 층 생성 완료")
        return self.storey_map
    
    def _create_site(self, project) -> any:
        """IfcSite를 생성합니다."""
        logger.info("IfcSite 생성 중...")
        site = ifcopenshell.api.run("root.create_entity", self.model, 
                                     ifc_class="IfcSite", 
                                     name="Default Site")
        ifcopenshell.api.run("aggregate.assign_object", self.model,
                             products=[site], 
                             relating_object=project)
        return site
    
    def _create_building(self, site) -> any:
        """IfcBuilding을 생성합니다."""
        logger.info("IfcBuilding 생성 중...")
        building = ifcopenshell.api.run("root.create_entity", self.model,
                                         ifc_class="IfcBuilding",
                                         name="WBS Structure")
        ifcopenshell.api.run("aggregate.assign_object", self.model,
                             products=[building],
                             relating_object=site)
        return building
    
    def _create_storey_recursive(self, node: TreeNode, parent_container, parent_storey):
        """
        재귀적으로 IfcBuildingStorey를 생성합니다.
        
        Args:
            node: 현재 트리 노드
            parent_container: 부모 컨테이너 (IfcBuilding 또는 IfcBuildingStorey)
            parent_storey: 부모 층 (집계 관계용)
        """
        # 현재 노드에 대한 IfcBuildingStorey 생성
        storey = ifcopenshell.api.run("root.create_entity", self.model,
                                       ifc_class="IfcBuildingStorey",
                                       name=node.name)
        
        # 노드 경로를 키로 사용 (중복 방지)
        path_key = " > ".join(node.get_path()[1:])  # ROOT 제외
        self.storey_map[path_key] = storey
        
        # 부모와의 관계 설정
        if parent_storey:
            # 부모가 층이면 집계 관계
            ifcopenshell.api.run("aggregate.assign_object", self.model,
                                 products=[storey],
                                 relating_object=parent_storey)
        else:
            # 부모가 Building이면 공간 관계
            ifcopenshell.api.run("aggregate.assign_object", self.model,
                                 products=[storey],
                                 relating_object=parent_container)
        
        # 자식 노드들 재귀 처리
        for child in node.children.values():
            self._create_storey_recursive(child, storey, storey)
    
    def reassign_objects(self, tree_root: TreeNode):
        """
        모든 객체를 WBS 기반 새로운 층에 재할당합니다.
        
        Args:
            tree_root: WBS 트리의 루트 노드
        """
        print("=" * 50)
        print("객체 재할당 시작...")
        print(f"storey_map 크기: {len(self.storey_map)}")
        if len(self.storey_map) > 0:
            print(f"storey_map 샘플 키: {list(self.storey_map.keys())[:3]}")
        print("=" * 50)
        logger.info("객체 재할당 시작...")
        
        if not self.guid_element_map:
            self.build_guid_map()
        
        # Use dictionary to make counters mutable across recursive calls
        counters = {'reassigned': 0, 'failed': 0}
        
        # 트리를 순회하며 각 노드의 객체들을 재할당
        self._reassign_recursive(tree_root, counters)
        
        print("=" * 50)
        print(f"재할당 완료: 성공 {counters['reassigned']}, 실패 {counters['failed']}")
        print("=" * 50)
        logger.info(f"재할당 완료: 성공 {counters['reassigned']}, 실패 {counters['failed']}")
    
    def _reassign_recursive(self, node: TreeNode, counters: dict):
        """재귀적으로 객체를 재할당합니다."""
        if node.level > 0:  # ROOT 노드 제외
            # 현재 노드에 대응하는 층 찾기
            path_key = " > ".join(node.get_path()[1:])
            target_storey = self.storey_map.get(path_key)
            
            # Debug: 첫 몇 개 노드만 출력
            if counters['reassigned'] + counters['failed'] < 5:
                print(f"DEBUG: path_key='{path_key}', target_storey={'Found' if target_storey else 'NOT FOUND'}, objects={len(node.object_guids)}")
            
            if not target_storey:
                logger.warning(f"층을 찾을 수 없습니다: {path_key}")
                counters['failed'] += len(node.object_guids)            
            if target_storey:
                # 노드에 연결된 객체들 재할당
                for guid in node.object_guids: # Changed from node.objects to node.object_guids to match original logic
                    element = self.guid_element_map.get(guid)
                    if element:
                        try:
                            # Spatial structure 요소는 건너뛰기
                            if element.is_a() in ['IfcSite', 'IfcBuilding', 'IfcBuildingStorey', 'IfcSpace']:
                                continue
                            
                            # 기존 공간 관계 제거
                            if hasattr(element, 'ContainedInStructure') and element.ContainedInStructure:
                                for rel in element.ContainedInStructure:
                                    ifcopenshell.api.run("spatial.unassign_container", self.model,
                                                        products=[element])
                            
                            # 새로운 층에 할당
                            ifcopenshell.api.run("spatial.assign_container", self.model,
                                                products=[element],
                                                relating_structure=target_storey)
                            
                            counters['reassigned'] += 1
                            
                        except Exception as e:
                            logger.warning(f"객체 재할당 실패 (GUID: {guid}): {e}")
                            counters['failed'] += 1
                    else:
                        logger.warning(f"요소를 찾을 수 없습니다: {guid}")
                        counters['failed'] += 1
        
        # 자식 노드 재귀 처리
        for child in node.children.values():
            self._reassign_recursive(child, counters)
    
    def _remove_existing_container(self, element):
        """기존 컨테이너 관계를 제거합니다."""
        for rel in self.model.by_type("IfcRelContainedInSpatialStructure"):
            if element in rel.RelatedElements:
                # 관계에서 요소 제거
                related = list(rel.RelatedElements)
                related.remove(element)
                if related:
                    rel.RelatedElements = related
                else:
                    # 관계가 비어있으면 삭제
                    self.model.remove(rel)
                break
    
    def optimize_names(self, tree_root: TreeNode):
        """
        객체 이름을 최적화합니다.
        
        Args:
            tree_root: WBS 트리의 루트 노드
        """
        logger.info("객체 이름 최적화 시작...")
        
        # 여기서는 간단하게 구현 - 필요시 확장 가능
        # 예: Navisworks 트리 표시명으로 업데이트
        
        optimized_count = 0
        for guid, element in self.guid_element_map.items():
            # 예시: Type이 있으면 Type 이름 사용
            if hasattr(element, "ObjectType") and element.ObjectType:
                element.Name = element.ObjectType
                optimized_count += 1
        
        logger.info(f"{optimized_count}개 객체 이름 최적화 완료")
    
    def remove_old_storeys(self):
        """기존의 의미 없는 층들을 제거합니다 (선택 사항)."""
        logger.info("기존 층 제거 시작...")
        
        # WBS로 생성된 층이 아닌 기존 층들 찾기
        all_storeys = self.model.by_type("IfcBuildingStorey")
        wbs_storeys = set(self.storey_map.values())
        old_storeys = [s for s in all_storeys if s not in wbs_storeys]
        
        for storey in old_storeys:
            # 해당 층에 객체가 남아있는지 확인
            has_objects = False
            for rel in self.model.by_type("IfcRelContainedInSpatialStructure"):
                if rel.RelatingStructure == storey and rel.RelatedElements:
                    has_objects = True
                    break
            
            if not has_objects:
                # 안전하게 제거
                try:
                    ifcopenshell.api.run("root.remove_product", self.model, product=storey)
                except Exception as e:
                    logger.warning(f"층 제거 실패: {e}")
        
        logger.info(f"{len(old_storeys)}개 기존 층 처리 완료")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("IFC Restructure 모듈 로드 완료")
