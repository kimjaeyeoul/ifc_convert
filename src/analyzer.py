"""
IFC 파일 분석 모듈

Navisworks Pset 데이터를 추출하고 WBS 속성을 식별합니다.
"""

import ifcopenshell
import ifcopenshell.util.element as element_util
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class IFCAnalyzer:
    """IFC 파일을 분석하고 Navisworks Pset 데이터를 추출하는 클래스"""
    
    def __init__(self, ifc_file_path: str):
        """
        Args:
            ifc_file_path: IFC 파일 경로
        """
        self.ifc_file_path = ifc_file_path
        self.model: Optional[ifcopenshell.file] = None
        self.wbs_key: Optional[str] = None
        
    def load_ifc(self) -> ifcopenshell.file:
        """IFC 파일을 로드합니다."""
        logger.info(f"IFC 파일 로딩 중: {self.ifc_file_path}")
        self.model = ifcopenshell.open(self.ifc_file_path)
        logger.info(f"IFC 스키마: {self.model.schema}")
        return self.model
    
    def identify_wbs_key(self) -> str:
        """
        Pset_Navisworks에서 WBS 정보를 담고 있는 속성 키를 자동으로 식별합니다.
        
        Returns:
            WBS 키 이름 (예: "WBS", "Category", "Selection Path")
        """
        if not self.model:
            raise ValueError("IFC 파일을 먼저 로드해야 합니다.")
        
        # 가능한 WBS 키 후보들
        candidate_keys = ["WBS", "Category", "Selection Path", "Set", "Classification"]
        key_counts = defaultdict(int)
        
        # 샘플링: 처음 100개 객체만 검사
        products = self.model.by_type("IfcProduct")[:100]
        
        for product in products:
            psets = element_util.get_psets(product)
            
            # Pset_Navisworks 또는 유사한 Pset 찾기
            for pset_name, pset_data in psets.items():
                if "navisworks" in pset_name.lower() or "nwd" in pset_name.lower():
                    for key in pset_data.keys():
                        if any(candidate in key for candidate in candidate_keys):
                            key_counts[key] += 1
        
        if not key_counts:
            logger.warning("WBS 키를 찾을 수 없습니다. 기본값 'WBS' 사용")
            self.wbs_key = "WBS"
        else:
            # 가장 많이 등장하는 키 선택
            self.wbs_key = max(key_counts, key=key_counts.get)
            logger.info(f"WBS 키 식별됨: {self.wbs_key} (빈도: {key_counts[self.wbs_key]})")
        
        return self.wbs_key
    
    def extract_wbs_data(self) -> List[Dict]:
        """
        모든 IfcProduct에서 WBS 데이터를 추출합니다.
        
        Returns:
            객체 정보 리스트 [{"guid": ..., "name": ..., "wbs_path": ...}, ...]
        """
        if not self.model:
            raise ValueError("IFC 파일을 먼저 로드해야 합니다.")
        
        if not self.wbs_key:
            self.identify_wbs_key()
        
        wbs_data = []
        products = self.model.by_type("IfcProduct")
        
        logger.info(f"총 {len(products)}개 객체에서 WBS 데이터 추출 중...")
        
        for product in products:
            psets = element_util.get_psets(product)
            wbs_path = None
            
            # Navisworks Pset에서 WBS 정보 찾기
            for pset_name, pset_data in psets.items():
                if "navisworks" in pset_name.lower() or "nwd" in pset_name.lower():
                    wbs_path = pset_data.get(self.wbs_key)
                    if wbs_path:
                        break
            
            # 이름 추출 (Navis Item 등 일반적인 이름일 경우 Pset에서 검색)
            name = getattr(product, "Name", None)
            
            # 일반적인 이름 리스트
            generic_names = ["Navis Item", "Solid", "Body", "Mesh", "Component"]
            
            if not name or name in generic_names:
                # Pset_Navisworks에서 Name, Item Name, Element Name 등을 검색
                for pset_name, pset_data in psets.items():
                    if "navisworks" in pset_name.lower():
                        # 우선순위: Name > Item Name > Element Name
                        if "Name" in pset_data:
                            name = pset_data["Name"]
                            break
                        elif "Item Name" in pset_data:
                            name = pset_data["Item Name"]
                            break
                        elif "Element Name" in pset_data:
                            name = pset_data["Element Name"]
                            break
                            
            wbs_data.append({
                "guid": product.GlobalId,
                "name": name,
                "type": product.is_a(),
                "wbs_path": wbs_path,
                "element": product
            })
        
        # 통계
        mapped_count = sum(1 for item in wbs_data if item["wbs_path"])
        logger.info(f"WBS 매핑 성공: {mapped_count}/{len(wbs_data)} ({mapped_count/len(wbs_data)*100:.1f}%)")
        
        return wbs_data
    
    def analyze_wbs_structure(self, wbs_data: List[Dict]) -> Dict:
        """
        추출된 WBS 데이터의 구조를 분석합니다.
        
        Returns:
            통계 정보 딕셔너리
        """
        total = len(wbs_data)
        mapped = sum(1 for item in wbs_data if item["wbs_path"])
        
        # 구분자 패턴 분석
        delimiters = defaultdict(int)
        max_depth = 0
        
        for item in wbs_data:
            if item["wbs_path"]:
                path = item["wbs_path"]
                for delim in [">", "-", "/", "\\"]:
                    if delim in path:
                        delimiters[delim] += 1
                
                # 깊이 계산 (가장 빈번한 구분자 기준)
                if delimiters:
                    main_delim = max(delimiters, key=delimiters.get)
                    depth = path.count(main_delim) + 1
                    max_depth = max(max_depth, depth)
        
        stats = {
            "total_objects": total,
            "mapped_objects": mapped,
            "mapping_rate": mapped / total if total > 0 else 0,
            "detected_delimiter": max(delimiters, key=delimiters.get) if delimiters else None,
            "max_depth": max_depth
        }
        
        logger.info(f"WBS 구조 분석 완료: {stats}")
        return stats


if __name__ == "__main__":
    # 테스트 코드
    logging.basicConfig(level=logging.INFO)
    
    # analyzer = IFCAnalyzer("sample.ifc")
    # analyzer.load_ifc()
    # wbs_data = analyzer.extract_wbs_data()
    # stats = analyzer.analyze_wbs_structure(wbs_data)
    
    print("IFC Analyzer 모듈 로드 완료")
