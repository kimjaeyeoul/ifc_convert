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

    def update_names_from_csv(self, wbs_data: List[Dict], guid_column: str = "GUID", name_column: str = "Name") -> List[Dict]:
        """
        CSV 데이터를 사용하여 IFC 객체의 이름을 업데이트합니다. (Navis Item 등 일반 이름 해결용)
        
        Args:
            wbs_data: WBS 데이터 리스트
            guid_column: CSV의 GUID 컬럼명 (부분 일치 허용)
            name_column: CSV의 이름 컬럼명 (부분 일치 허용)
        """
        if self.df is None:
            self.load_csv()
        
        # 컬럼 정규화 확인
        self.normalize_columns()
        
        # 실제 컬럼명 찾기 (부분 일치)
        real_guid_col = next((c for c in self.df.columns if guid_column in c), None)
        real_name_col = next((c for c in self.df.columns if name_column in c and "재질" not in c), None)
        
        if not real_guid_col or not real_name_col:
            logger.warning(f"이름 업데이트 실패: GUID({guid_column}) 또는 Name({name_column}) 컬럼을 찾을 수 없습니다.")
            return wbs_data
            
        logger.info(f"CSV 이름 매핑 시작 (GUID: {real_guid_col}, Name: {real_name_col})")
        
        # 매핑 딕셔너리 생성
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
                # 리스트의 이름 업데이트
                item['name'] = new_name
                
                # 실제 IFC 객체 이름 업데이트 (중요: Viewer에 반영되도록)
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
        
        Args:
            wbs_data: analyzer.py에서 추출한 WBS 데이터
            guid_column: CSV의 GUID 컬럼명
            name_column: CSV의 이름 컬럼명
            wbs_column: CSV의 WBS/Set 컬럼명
            
        Returns:
            WBS 경로가 업데이트된 wbs_data
        """
        if self.df is None:
            self.load_csv()
        
        logger.info("CSV 데이터 매핑 시작...")
        
        # GUID 기반 매핑
        csv_guid_map = {}
        if guid_column in self.df.columns and wbs_column in self.df.columns:
            for _, row in self.df.iterrows():
                guid = row.get(guid_column)
                wbs = row.get(wbs_column)
                if pd.notna(guid) and pd.notna(wbs):
                    csv_guid_map[str(guid)] = str(wbs)
        
        # Name 기반 매핑 (GUID가 없을 경우)
        csv_name_map = {}
        if name_column in self.df.columns and wbs_column in self.df.columns:
            for _, row in self.df.iterrows():
                name = row.get(name_column)
                wbs = row.get(wbs_column)
                if pd.notna(name) and pd.notna(wbs):
                    csv_name_map[str(name)] = str(wbs)
        
        # WBS 데이터 업데이트
        mapped_count = 0
        for item in wbs_data:
            if item["wbs_path"]:
                # 이미 WBS 경로가 있으면 스킵
                continue
            
            # GUID로 먼저 시도
            guid = item["guid"]
            if guid in csv_guid_map:
                item["wbs_path"] = csv_guid_map[guid]
                mapped_count += 1
                continue
            
            # Name으로 시도
            name = item.get("name")
            if name and name in csv_name_map:
                item["wbs_path"] = csv_name_map[name]
                mapped_count += 1
        
        logger.info(f"CSV 매핑 완료: {mapped_count}개 객체 매핑됨")
        
        return wbs_data
    
    def create_property_sets(
        self,
        wbs_data: List[Dict],
        property_manager: Any,
        guid_column: str = "GUID",
        pset_name: str = "Pset_Custom_Properties"
    ) -> int:
        """
        CSV 데이터를 PropertySet으로 변환합니다.
        
        Args:
            wbs_data: WBS 데이터 리스트
            property_manager: PropertyManager 인스턴스
            guid_column: GUID 컬럼명
            pset_name: PropertySet 이름
            
        Returns:
            생성된 PropertySet 개수
        """
        if self.df is None:
            self.load_csv()
        
        logger.info("CSV → PropertySet 변환 시작...")
        
        # GUID로 CSV 데이터 인덱싱
        if guid_column not in self.df.columns:
            logger.error(f"GUID 컬럼을 찾을 수 없음: {guid_column}")
            return 0
        
        csv_data_map = {}
        for _, row in self.df.iterrows():
            guid = row.get(guid_column)
            if pd.notna(guid):
                csv_data_map[str(guid)] = row.to_dict()
        
        created_count = 0
        
        # WBS 데이터를 순회하며 PropertySet 생성
        for item in wbs_data:
            guid = item.get("guid")
            element = item.get("element")  # IFC 요소 객체
            
            if not element or guid not in csv_data_map:
                continue
            
            # CSV 행 데이터
            csv_row = csv_data_map[guid]
            
            # 속성 딕셔너리 생성
            properties = self.map_columns_to_properties(csv_row)
            
            if properties:
                try:
                    # PropertySet 생성
                    property_manager.create_property_set(
                        element,
                        pset_name,
                        properties
                    )
                    created_count += 1
                except Exception as e:
                    logger.error(f"PropertySet 생성 실패 (GUID: {guid}): {e}")
        
        logger.info(f"PropertySet 생성 완료: {created_count}개")
        return created_count
    
    def map_columns_to_properties(
        self,
        row: Dict[str, Any],
        exclude_columns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        CSV 행의 컬럼을 속성 딕셔너리로 변환합니다.
        
        Args:
            row: CSV 행 딕셔너리
            exclude_columns: 제외할 컬럼 리스트
            
        Returns:
            {속성명: 값} 딕셔너리
        """
        if exclude_columns is None:
            # 기본 제외 컬럼 (시스템 컬럼)
            exclude_columns = [
                "GUID", "GlobalId", "ExpressID", "Name", "Set",
                "Type", "Class", "ObjectType"
            ]
        
        properties = {}
        
        for column, value in row.items():
            # 제외 컬럼 스킵
            if column in exclude_columns:
                continue
            
            # NaN 값 스킵
            if pd.isna(value):
                continue
            
            # 값 타입 정리
            if isinstance(value, (np.integer, np.floating)):
                value = float(value)
            elif isinstance(value, str):
                value = value.strip()
                if not value:  # 빈 문자열 스킵
                    continue
            
            properties[column] = value
        
        return properties
    
    def detect_classification_columns(self) -> List[str]:
        """
        CSV에서 분류체계 관련 컬럼을 감지합니다.
        
        Returns:
            분류체계 컬럼 리스트
        """
        if self.df is None:
            self.load_csv()
        
        classification_keywords = [
            "업무분야", "시설분류", "공종", "분류",
            "classification", "category", "type",
            "대공종", "중공종", "소공종"
        ]
        
        classification_columns = []
        
        for column in self.df.columns:
            column_lower = column.lower()
            for keyword in classification_keywords:
                if keyword in column_lower:
                    classification_columns.append(column)
                    break
        
        if classification_columns:
            logger.info(f"분류체계 컬럼 감지: {classification_columns}")
        else:
            logger.warning("분류체계 컬럼을 찾을 수 없습니다.")
        
        return classification_columns
    
    def extract_classification_data(
        self,
        row: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        CSV 행에서 분류체계 데이터를 추출합니다.
        
        Args:
            row: CSV 행 딕셔너리
            
        Returns:
            분류체계 데이터 딕셔너리
        """
        classification_data = {}
        
        # 한국형 BIM 분류체계 7단계
        classification_levels = [
            "업무분야",
            "시설분류대", "시설분류(대)",
            "시설분류중", "시설분류(중)",
            "시설분류소", "시설분류(소)",
            "대공종",
            "중공종",
            "소공종"
        ]
        
        for level in classification_levels:
            if level in row and pd.notna(row[level]):
                # 표준 이름으로 정규화
                standard_name = level.replace("(", "").replace(")", "")
                classification_data[standard_name] = str(row[level]).strip()
        
        return classification_data
    
    def analyze_csv_structure(self) -> Dict:
        """
        CSV 파일 구조를 분석합니다.
        
        Returns:
            구조 정보 딕셔너리
        """
        if self.df is None:
            self.load_csv()
        
        analysis = {
            "total_rows": len(self.df),
            "columns": list(self.df.columns),
            "dtypes": self.df.dtypes.to_dict(),
            "null_counts": self.df.isnull().sum().to_dict(),
            "sample_rows": self.df.head(5).to_dict('records')
        }
        
        logger.info(f"CSV 구조 분석:\n"
                   f"  - 총 행수: {analysis['total_rows']}\n"
                   f"  - 컬럼: {analysis['columns']}")
        
        return analysis


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("CSV Mapper 모듈 로드 완료")
