"""
한국형 BIM 분류체계 관리

IfcClassification 및 IfcClassificationReference를 생성하고 관리합니다.
"""

import ifcopenshell
import ifcopenshell.api
from typing import Dict, Optional, Any, List
import logging

logger = logging.getLogger(__name__)


class ClassificationManager:
    """한국형 BIM 7단계 분류체계를 관리하는 클래스"""
    
    # 한국형 BIM 분류체계 정의
    KOREAN_CLASSIFICATION = {
        "Name": "한국건설기술연구원 분류체계",
        "Edition": "2.0",
        "Location": "http://www.uniclass.co.kr"
    }
    
    # 분류 레벨 정의 (Lv1 ~ Lv7)
    CLASSIFICATION_LEVELS = [
        "업무분야",        # Lv1: S(토목), A(건축), M(기계), E(전기) 등
        "시설분류대",      # Lv2: 예: 04
        "시설분류중",      # Lv3: 예: 04L1
        "시설분류소",      # Lv4: 예: A002
        "대공종",         # Lv5: 예: C2
        "중공종",         # Lv6: 예: C8
        "소공종",         # Lv7: 예: 0316
    ]
    
    # 업무분야 코드 정의
    WORK_DOMAINS = {
        "S": "토목",
        "A": "건축",
        "M": "기계",
        "E": "전기",
        "I": "정보통신",
        "L": "조경",
        "F": "소방"
    }
    
    def __init__(self, model: ifcopenshell.file):
        """
        Args:
            model: IfcOpenShell 모델
        """
        self.model = model
        self.classification_system = None
    
    def create_classification_system(self) -> Any:
        """
        한국형 BIM 분류체계 시스템을 생성합니다.
        
        Returns:
            생성된 IfcClassification
        """
        try:
            # 기존 분류 시스템 확인
            existing = self._get_existing_classification()
            if existing:
                logger.info("기존 분류체계 사용")
                self.classification_system = existing
                return existing
            
            logger.info("한국형 BIM 분류체계 생성 중...")
            
            # IfcClassification 생성
            classification = ifcopenshell.api.run(
                "classification.add_classification",
                self.model,
                classification=self.KOREAN_CLASSIFICATION["Name"]
            )
            
            # 속성 설정
            classification.Edition = self.KOREAN_CLASSIFICATION["Edition"]
            classification.Location = self.KOREAN_CLASSIFICATION["Location"]
            
            self.classification_system = classification
            logger.info("분류체계 생성 완료")
            
            return classification
            
        except Exception as e:
            logger.error(f"분류체계 생성 실패: {e}")
            raise
    
    def add_classification_reference(
        self,
        element: Any,
        classification_data: Dict[str, str]
    ) -> Optional[Any]:
        """
        요소에 분류체계 정보를 연결합니다.
        
        Args:
            element: IFC 요소
            classification_data: {
                "업무분야": "S",
                "시설분류대": "04",
                "시설분류중": "04L1",
                ...
            }
            
        Returns:
            생성된 IfcClassificationReference
        """
        try:
            # 분류 시스템이 없으면 생성
            if not self.classification_system:
                self.create_classification_system()
            
            # 분류 코드 생성 (예: S-04-04L1-A002-C2-C8-0316)
            identification = self.build_classification_code(classification_data)
            
            # 소공종명 (또는 가장 낮은 레벨의 이름)
            name = classification_data.get("소공종", "")
            
            logger.info(f"분류 정보 추가: {identification}")
            
            # IfcClassificationReference 생성
            reference = ifcopenshell.api.run(
                "classification.add_reference",
                self.model,
                product=element,
                identification=identification,
                name=name,
                classification=self.classification_system
            )
            
            return reference
            
        except Exception as e:
            logger.error(f"분류 정보 추가 실패: {e}")
            return None
    
    def build_classification_code(
        self,
        classification_data: Dict[str, str]
    ) -> str:
        """
        분류 데이터로부터 분류 코드를 생성합니다.
        
        Args:
            classification_data: 분류 데이터 딕셔너리
            
        Returns:
            분류 코드 (예: "S-04-04L1-A002-C2-C8-0316")
        """
        code_parts = []
        
        for level in self.CLASSIFICATION_LEVELS:
            value = classification_data.get(level, "")
            if value:
                code_parts.append(str(value))
        
        # '-'로 연결
        return "-".join(code_parts) if code_parts else "UNCLASSIFIED"
    
    def validate_classification(
        self,
        classification_data: Dict[str, str]
    ) -> tuple[bool, List[str]]:
        """
        분류 데이터의 유효성을 검증합니다.
        
        Args:
            classification_data: 분류 데이터 딕셔너리
            
        Returns:
            (유효 여부, 오류 메시지 리스트)
        """
        errors = []
        
        # 업무분야 검증
        work_domain = classification_data.get("업무분야", "")
        if work_domain and work_domain not in self.WORK_DOMAINS:
            errors.append(f"잘못된 업무분야 코드: {work_domain}")
        
        # 필수 레벨 확인 (최소 1개 이상)
        has_classification = any(
            classification_data.get(level) for level in self.CLASSIFICATION_LEVELS
        )
        
        if not has_classification:
            errors.append("최소 1개 이상의 분류 정보가 필요합니다.")
        
        # 코드 형식 검증 (간단한 예시)
        # TODO: 더 상세한 형식 검증 필요
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def get_classification_info(
        self,
        element: Any
    ) -> Optional[Dict[str, str]]:
        """
        요소의 분류 정보를 조회합니다.
        
        Args:
            element: IFC 요소
            
        Returns:
            분류 정보 딕셔너리 또는 None
        """
        try:
            if not hasattr(element, "HasAssociations"):
                return None
            
            for association in element.HasAssociations:
                if association.is_a("IfcRelAssociatesClassification"):
                    ref = association.RelatingClassification
                    
                    if ref.is_a("IfcClassificationReference"):
                        # Identification에서 분류 코드 파싱
                        identification = ref.Identification if hasattr(ref, "Identification") else ""
                        name = ref.Name if hasattr(ref, "Name") else ""
                        
                        # 간단한 파싱 (코드가 '-'로 구분되어 있다고 가정)
                        parts = identification.split("-")
                        
                        classification_data = {}
                        for i, level in enumerate(self.CLASSIFICATION_LEVELS):
                            if i < len(parts):
                                classification_data[level] = parts[i]
                        
                        classification_data["_name"] = name
                        classification_data["_identification"] = identification
                        
                        return classification_data
            
            return None
            
        except Exception as e:
            logger.error(f"분류 정보 조회 실패: {e}")
            return None
    
    def _get_existing_classification(self) -> Optional[Any]:
        """
        기존 한국형 BIM 분류체계를 찾습니다.
        
        Returns:
            IfcClassification 또는 None
        """
        try:
            for classification in self.model.by_type("IfcClassification"):
                if classification.Name == self.KOREAN_CLASSIFICATION["Name"]:
                    return classification
            return None
        except Exception:
            return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        분류 통계를 반환합니다.
        
        Returns:
            통계 딕셔너리
        """
        stats = {
            "total_elements": 0,
            "classified_elements": 0,
            "work_domains": {},
        }
        
        try:
            all_products = self.model.by_type("IfcProduct")
            stats["total_elements"] = len(all_products)
            
            for product in all_products:
                classification_info = self.get_classification_info(product)
                if classification_info:
                    stats["classified_elements"] += 1
                    
                    # 업무분야별 집계
                    work_domain = classification_info.get("업무분야", "기타")
                    if work_domain not in stats["work_domains"]:
                        stats["work_domains"][work_domain] = 0
                    stats["work_domains"][work_domain] += 1
            
            # 분류율 계산
            if stats["total_elements"] > 0:
                stats["classification_rate"] = (
                    stats["classified_elements"] / stats["total_elements"]
                ) * 100
            else:
                stats["classification_rate"] = 0.0
            
            return stats
            
        except Exception as e:
            logger.error(f"통계 계산 실패: {e}")
            return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("ClassificationManager 모듈 로드 완료")
