"""
CSV 매핑 모듈

Navisworks에서 추출한 CSV 파일과 IFC 객체를 매핑합니다.
"""

import pandas as pd
import logging
from typing import Dict, List, Optional, Any
import numpy as np

logger = logging.getLogger(__name__)


class CSVMapper:
    """CSV 데이터와 IFC 객체를 매핑하는 클래스"""
    
    def __init__(self, csv_path: str):
        """
        Args:
            csv_path: CSV 파일 경로
        """
        self.csv_path = csv_path
        self.df: Optional[pd.DataFrame] = None
        
    def load_csv(self) -> pd.DataFrame:
        """CSV 파일을 로드합니다."""
        logger.info(f"CSV 파일 로딩 중: {self.csv_path}")
        
        try:
            # 여러 인코딩 시도
            encodings = ['utf-8', 'cp949', 'euc-kr', 'latin1']
            for encoding in encodings:
                try:
                    self.df = pd.read_csv(self.csv_path, encoding=encoding)
                    logger.info(f"CSV 로드 성공 (인코딩: {encoding})")
                    break
                except UnicodeDecodeError:
                    continue
            
            if self.df is None:
                raise ValueError("CSV 파일 인코딩을 감지할 수 없습니다.")
            
            logger.info(f"CSV 로드 완료: {len(self.df)} 행")
            logger.info(f"컬럼: {list(self.df.columns)}")
            
        except Exception as e:
            logger.error(f"CSV 로드 실패: {e}")
            raise
        
        return self.df
    
    def normalize_columns(self):
        """컬럼명에서 줄바꿈 제거 및 공백 제거"""
        if self.df is not None:
            self.df.columns = [c.replace('\n', ' ').strip() for c in self.df.columns]
            logger.info(f"컬럼 정규화 완료: {list(self.df.columns)}")

    def _find_column(self, candidates: List[str]) -> Optional[str]:
        """
        주어진 후보군 중 실제 존재하는 컬럼명을 찾습니다. (대소문자 무시, 부분 일치)
        """
        if self.df is None:
            return None
            
        columns_lower = {c.lower(): c for c in self.df.columns}
        
        for candidate in candidates:
            cand_lower = candidate.lower()
            # 1. 완전 일치 (대소문자 무시)
            if cand_lower in columns_lower:
                return columns_lower[cand_lower]
            
            # 2. 부분 일치 (컬럼명에 후보군이 포함되는 경우)
            for col_lower, col_orig in columns_lower.items():
                if cand_lower in col_lower:
                    return col_orig
        return None

    def update_names_from_csv(self, wbs_data: List[Dict], guid_column: str = "GUID", name_column: str = "Name") -> List[Dict]:
        """
        CSV 데이터를 사용하여 IFC 객체의 이름을 업데이트합니다.
        """
        if self.df is None:
            self.load_csv()
        
        self.normalize_columns()
        
        # GUID 및 Name 컬럼 후보군
        guid_candidates = [guid_column, "GlobalId", "객체ID", "GUID", "Guid"]
        name_candidates = [name_column, "이름", "객체명", "Item Name", "Name"]
        
        real_guid_col = self._find_column(guid_candidates)
        real_name_col = self._find_column(name_candidates)
        
        if not real_guid_col or not real_name_col:
            # 로그에 후보군 정보 포함
            logger.warning(f"이름 업데이트 실패: 컬럼을 찾을 수 없음. (GUID 후보: {guid_candidates}, Name 후보: {name_candidates})")
            logger.warning(f"현재 CSV 컬럼: {list(self.df.columns)}")
            return wbs_data
            
        logger.info(f"CSV 이름 매핑 시작 (GUID: {real_guid_col}, Name: {real_name_col})")
        
        guid_map = {}
        for _, row in self.df.iterrows():
            g = row.get(real_guid_col)
            n = row.get(real_name_col)
            if pd.notna(g) and pd.notna(n):
                guid_map[str(g)] = str(n)
        
        updated_count = 0
        for item in wbs_data:
            guid = item['guid']
            if guid in guid_map:
                new_name = guid_map[guid]
                item['name'] = new_name
                if 'element' in item and item['element']:
                    try:
                        item['element'].Name = new_name
                    except:
                        pass
                updated_count += 1
                
        logger.info(f"이름 업데이트 완료: {updated_count}개 객체 변경됨")
        return wbs_data
    
    def map_to_ifc(self, wbs_data: List[Dict], 
                   guid_column: str = "GUID",
                   name_column: str = "Name",
                   wbs_column: str = "Set") -> List[Dict]:
        """
        CSV 데이터를 IFC 객체에 매핑합니다.
        """
        if self.df is None:
            self.load_csv()
        
        logger.info("CSV 데이터 매핑 시작...")
        
        guid_candidates = [guid_column, "GlobalId", "객체ID", "GUID"]
        name_candidates = [name_column, "이름", "객체명", "Name"]
        wbs_candidates = [wbs_column, "WBS", "Set", "초기 WBS 경로"]
        
        real_guid_col = self._find_column(guid_candidates)
        real_name_col = self._find_column(name_candidates)
        real_wbs_col = self._find_column(wbs_candidates)
        
        # GUID 기반 매핑
        csv_guid_map = {}
        if real_guid_col and real_wbs_col:
            for _, row in self.df.iterrows():
                guid = row.get(real_guid_col)
                wbs = row.get(real_wbs_col)
                if pd.notna(guid) and pd.notna(wbs):
                    csv_guid_map[str(guid)] = str(wbs)
        
        # Name 기반 매핑
        csv_name_map = {}
        if real_name_col and real_wbs_col:
            for _, row in self.df.iterrows():
                name = row.get(real_name_col)
                wbs = row.get(real_wbs_col)
                if pd.notna(name) and pd.notna(wbs):
                    csv_name_map[str(name)] = str(wbs)
        
        mapped_count = 0
        for item in wbs_data:
            if item["wbs_path"]:
                continue
            
            guid = item["guid"]
            if guid in csv_guid_map:
                item["wbs_path"] = csv_guid_map[guid]
                mapped_count += 1
                continue
            
            name = item.get("name")
            if name and name in csv_name_map:
                item["wbs_path"] = csv_name_map[name]
                mapped_count += 1
        
        logger.info(f"CSV 매핑 완료: {mapped_count}개 객체 매핑됨")
        return wbs_data

    def get_layer_keyword_map(self, guid_column: str = "GUID", layer_column: str = "항목 도면층") -> Dict[str, str]:
        """
        '항목 도면층' 컬럼에서 키워드(마지막 단어)를 추출하여 매핑 정보를 생성합니다.
        """
        if self.df is None:
            self.load_csv()
            
        self.normalize_columns()
        
        guid_candidates = [guid_column, "GlobalId", "객체ID", "GUID"]
        layer_candidates = [layer_column, "Layer", "도면층", "Product Layer"]
        
        real_guid_col = self._find_column(guid_candidates)
        real_layer_col = self._find_column(layer_candidates)
        
        if not real_guid_col or not real_layer_col:
            logger.warning(f"레이어 키워드 매핑 실패: 컬럼을 찾을 수 없음. (GUID 후보: {guid_candidates}, Layer 후보: {layer_candidates})")
            logger.warning(f"현재 CSV 컬럼: {list(self.df.columns)}")
            return {}
            
        keyword_map = {}
        
        for _, row in self.df.iterrows():
            guid = row.get(real_guid_col)
            layer = row.get(real_layer_col)
            
            if pd.notna(guid) and pd.notna(layer):
                # 레이어 이름 처리 (예: "01-Civil-Road-보조기층" -> "보조기층")
                layer_str = str(layer).strip()
                
                # 구분자로 분리 (하이픈, 언더바, 공백 등)
                # 가장 마지막 부분이 키워드가 될 가능성이 높음
                if '-' in layer_str:
                    keyword = layer_str.split('-')[-1].strip()
                elif '_' in layer_str:
                    keyword = layer_str.split('_')[-1].strip()
                else:
                    keyword = layer_str
                    
                if keyword:
                    keyword_map[str(guid)] = keyword
                    
        logger.info(f"레이어 키워드 매핑 생성 완료: {len(keyword_map)}개 항목")
        return keyword_map


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("CSV Mapper 모듈 로드 완료")
