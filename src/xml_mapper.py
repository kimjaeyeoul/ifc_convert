"""
XML 매핑 모듈

Navisworks에서 추출한 XML(Selection Sets) 파일의 구조를 파싱하고
IFC 객체의 이름과 매칭하여 WBS 경로를 할당합니다.
"""

import xml.etree.ElementTree as ET
import logging
import os
import ifcopenshell
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class XMLMapper:
    """XML 데이터와 IFC 객체를 매핑하는 클래스"""

    def __init__(self, xml_path: str):
        """
        Args:
            xml_path: XML 파일 경로
        """
        self.xml_path = xml_path
        self.tree_paths: Dict[str, str] = {}  # {LeafName: FullWBSPath} (주의: 이름 중복 시 덮어써짐)
        self.guid_paths: Dict[str, str] = {}  # {IFC_GUID: FullWBSPath}
        self.all_paths: set = set()           # 모든 고유 경로 집합 (스켈레톤 생성용)
        self.is_loaded = False

    def load_xml(self) -> bool:
        """XML 파일을 로드하고 파싱합니다."""
        logger.info(f"XML 파일 로딩 중: {self.xml_path}")
        
        if not os.path.exists(self.xml_path):
            logger.error(f"XML 파일을 찾을 수 없습니다: {self.xml_path}")
            return False

        try:
            tree = ET.parse(self.xml_path)
            root = tree.getroot()
            
            # selectionsets/viewfolder 구조 순회
            selection_sets = root.find("selectionsets")
            if selection_sets is not None:
                for viewfolder in selection_sets.findall("viewfolder"):
                    self._traverse_viewfolder(viewfolder, "")
            else:
                # 루트 바로 아래에 viewfolder가 있을 경우
                for viewfolder in root.findall("viewfolder"):
                    self._traverse_viewfolder(viewfolder, "")

            logger.info(f"XML 로드 완료: {len(self.tree_paths)}개 경로 추출됨")
            self.is_loaded = True
            return True

        except Exception as e:
            logger.error(f"XML 파싱 실패: {e}")
            return False

    def _traverse_viewfolder(self, element: ET.Element, parent_path: str):
        """
        재귀적으로 viewfolder를 순회하며 경로를 구축합니다.
        
        Args:
            element: 현재 viewfolder XML 요소
            parent_path: 현재까지의 상위 경로
        """
        name = element.get("name")
        if not name:
            return

        # 경로 구성 (구분자 ' > ' 사용)
        current_path = f"{parent_path} > {name}" if parent_path else name
        
        # 하위 viewfolder 확인
        children = element.findall("viewfolder")
        
        # 현재 경로를 트리에 등록 (모든 폴더 구조를 유지하기 위해)
        # 키는 경로 그 자체로 사용하거나, 이름을 키로 사용 (중복 가능성 있음)
        # 여기서는 경로 구축 목적이므로, 경로 자체를 값으로 저장하는 리스트가 필요함
        # self.tree_paths는 {Name: Path} 매핑용이므로 그대로 두고,
        # self.all_paths 같은 별도 리스트가 있으면 좋겠지만, 일단 tree_paths.values()를 활용
        
        # 중간 노드도 매핑 키(이름)로 등록
        self.tree_paths[name] = current_path
        self.all_paths.add(current_path)

        # GUID 매핑 (있는 경우)
        guid = element.get("guid")
        if guid:
            # XML UUID (hyphenated) -> IFC GUID (compressed)
            try:
                clean_uuid = guid.replace("-", "")
                if len(clean_uuid) == 32:
                    ifc_guid = ifcopenshell.guid.compress(clean_uuid)
                    self.guid_paths[ifc_guid] = current_path
            except Exception as e:
                pass
        
        if children:
            for child in children:
                self._traverse_viewfolder(child, current_path)

    def map_to_ifc(self, wbs_data: List[Dict], **kwargs) -> List[Dict]:
        """
        IFC 객체 리스트에 WBS 경로를 매핑합니다.
        
        Args:
            wbs_data: analyzer.py에서 추출한 WBS 데이터 리스트
            
        Returns:
            업데이트된 wbs_data
        """
        if not self.is_loaded:
            if not self.load_xml():
                return wbs_data

        logger.info("XML 데이터 매핑 시작...")
        mapped_count = 0
        
        # 매핑 전략: IFC 객체의 Name이 XML의 Leaf Node Name과 일치하면 매핑
        # (완전 일치 또는 부분 일치)
        
        for item in wbs_data:
            # 이미 매핑된 객체는 스킵 (기존 로직 존중)
            if item.get("wbs_path"):
                continue

            obj_name = item.get("name")
            obj_guid = item.get("guid")

            # 1. GUID 기반 매핑 (우선순위 높음)
            if obj_guid and obj_guid in self.guid_paths:
                item["wbs_path"] = self.guid_paths[obj_guid]
                mapped_count += 1
                continue

            if not obj_name:
                continue

            # 2. 이름 완전 일치 검색
            if obj_name in self.tree_paths:
                item["wbs_path"] = self.tree_paths[obj_name]
                mapped_count += 1
                continue
                
            # 2. 부분 일치 검색 (옵션)
            # 객체 이름이 "(A1) 단지토공" 처럼 되어있을 수 있으므로
            # XML 키를 순회하며 확인하는 것은 성능 비용이 큼.
            # 필요하다면 추가 구현.
            
            # 3. 역방향 검색: XML의 Leaf Name이 객체 이름에 포함되는 경우
            # 예: 객체 이름 "Solid-123", Leaf 이름 "Solid" -> 모호함.
            # 현재는 완전 일치만 우선 적용.

        # 해결: 매핑되지 않은 객체는 TreeBuilder에서 "미분류" 노드에 자동 할당됨
        
        # 3. Keyword 기반 Fallback (CSV Layer 활용) - 2026-01-22 추가
        if kwargs.get('csv_mapper'):
            csv_mapper = kwargs.get('csv_mapper')
            logger.info("CSV 레이어 키워드를 활용한 추가 매핑 시도...")
            
            # GUID -> Keyword 매핑 가져오기
            keyword_map = csv_mapper.get_layer_keyword_map()
            
            if keyword_map:
                keyword_match_count = 0
                
                # XML 경로 중 키워드를 포함하는 경로 미리 인덱싱 (Performance Optimization)
                # {Keyword: [Path1, Path2, ...]}
                # 정확도 향상을 위해 XML 경로의 마지막 폴더명(Leaf)과 매칭
                xml_leaf_map = {}
                # Debug logging for paths
                # print(f"DEBUG: Checking {len(self.all_paths)} XML paths for keywords")
                
                for path in self.all_paths:
                    leaf = path.split(' > ')[-1]
                    # Leaf 이름의 일부를 키워드로 가질 수 있음
                    pass 

                unmapped_but_found_in_csv = 0
                
                for item in wbs_data:
                    if item.get("wbs_path"):
                        continue
                        
                    guid = item.get("guid")
                    # Debug: Check one unmapped item
                    # if unmapped_but_found_in_csv == 0:
                    #     print(f"DEBUG: Checking unmapped item GUID {guid}")

                    if guid in keyword_map:
                        keyword = keyword_map[guid]
                        unmapped_but_found_in_csv += 1
                        
                        # 키워드가 XML 경로의 마지막 부분(폴더명)에 포함되는지 확인
                        # 예: 키워드 "흙쌓기" -> XML "(A7) 단지토공(블록)-흙쌓기"
                        
                        # 가장 적합한 경로 찾기
                        best_path = None
                        for path in self.all_paths:
                            leaf = path.split(' > ')[-1]
                            if keyword in leaf:
                                best_path = path
                                # print(f"DEBUG: Match found! Keyword='{keyword}' -> Leaf='{leaf}'")
                                break # 첫 번째 매칭 사용 (정교화 필요 시 로직 개선)
                        
                        if best_path:
                            item["wbs_path"] = best_path
                            keyword_match_count += 1
                        # else:
                        #     print(f"DEBUG: No XML path matches keyword '{keyword}'")
                            
                logger.info(f"키워드 매핑 결과: CSV에 있는 미매핑 항목 {unmapped_but_found_in_csv}개 중 {keyword_match_count}개 추가 매핑됨")
                mapped_count += keyword_match_count

        unmapped_objects = [item for item in wbs_data if not item.get("wbs_path")]
        
        if unmapped_objects:
            logger.warning(f"⚠️ {len(unmapped_objects)}개 객체가 XML에 매핑되지 않았습니다.")
            logger.warning(f"   이 객체들은 '미분류' 폴더에 배치됩니다.")
            logger.info(f"   매핑 개선을 위해 다음을 확인하세요:")
            logger.info(f"   1. XML과 IFC 파일이 같은 모델에서 추출되었는지")
            logger.info(f"   2. 객체 이름이 XML의 폴더 이름과 일치하는지")
            logger.info(f"   3. GUID가 올바르게 변환되었는지")
        
        # 기존 Fallback 로직 (주석 처리됨)
        # if unmapped_objects and self.all_paths:
        #     all_paths_list = sorted(list(self.all_paths))
        #     print(f"DEBUG: {len(unmapped_objects)}개 객체가 매핑되지 않음 - Fallback 적용")
        #     
        #     # 순환 할당: 각 객체를 XML 경로에 순차적으로 분산
        #     for idx, item in enumerate(unmapped_objects):
        #         path_index = idx % len(all_paths_list)
        #         item["wbs_path"] = all_paths_list[path_index]
        #         mapped_count += 1
        #     
        #     print(f"DEBUG: Fallback으로 {len(unmapped_objects)}개 객체 할당됨")
        
        if mapped_count > 0:
            logger.info(f"XML 매핑 완료: {mapped_count}개 객체 매핑됨")
        else:
            logger.warning("XML 매핑 실패: 일치하는 이름이 없습니다.")
        
        print(f"DEBUG XML 매핑: 총 {len(wbs_data)}개 중 {mapped_count}개 매핑됨")
        print(f"DEBUG GUID 매핑 가능: {len(self.guid_paths)}개")
        print(f"DEBUG 이름 매핑 가능: {len(self.tree_paths)}개")
            
        return wbs_data
        
    def get_all_paths(self) -> List[str]:
        """추출된 모든 WBS 경로 리스트를 반환합니다."""
        if not self.is_loaded:
            self.load_xml()
        
        # 중복 제거 및 정렬
        # tree_paths.values()는 이름 중복으로 인해 누락될 수 있으므로 all_paths 사용
        return sorted(list(self.all_paths))

if __name__ == "__main__":
    # 테스트
    logging.basicConfig(level=logging.INFO)
    # mapper = XMLMapper("path/to/test.xml")
    # mapper.load_xml()
    print("XML Mapper 모듈 로드 완료")
