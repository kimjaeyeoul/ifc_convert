"""
요소 분류 모듈

요소 이름과 속성을 기반으로 적절한 IFC 클래스를 자동으로 분류합니다.
"""

import logging
from typing import Optional, Dict, List, Tuple
import re

logger = logging.getLogger(__name__)


class ElementClassifier:
    """요소 이름 기반 IFC 클래스 자동 분류 클래스"""
    
    # IFC 클래스별 키워드 매핑 (우선순위 순)
    KEYWORD_MAP = {
        # 건축 요소
        "IfcWall": [
            "wall", "벽", "담장", "옹벽", "경계벽", "partition", "파티션",
            "retaining wall", "boundary wall"
        ],
        "IfcWallStandardCase": [
            "standard wall", "표준벽", "일반벽"
        ],
        "IfcCurtainWall": [
            "curtain", "커튼월", "커튼wall", "glazing wall"
        ],
        "IfcSlab": [
            "slab", "슬래브", "바닥", "floor", "deck", "데크",
            "포장", "pavement", "plate"
        ],
        "IfcRoof": [
            "roof", "지붕", "rooftop", "옥상"
        ],
        "IfcColumn": [
            "column", "기둥", "pillar", "post", "pier", "교각"
        ],
        "IfcBeam": [
            "beam", "보", "girder", "거더", "joist"
        ],
        "IfcDoor": [
            "door", "문", "gate", "gate", "출입문"
        ],
        "IfcWindow": [
            "window", "창", "창문", "유리창"
        ],
        "IfcStair": [
            "stair", "stairs", "계단", "step", "steps"
        ],
        "IfcRailing": [
            "railing", "난간", "handrail", "balustrade", "guard"
        ],
        "IfcRamp": [
            "ramp", "경사로", "램프", "slope"
        ],
        "IfcStairFlight": [
            "flight", "계단참", "stair flight"
        ],
        
        # 구조 요소
        "IfcFooting": [
            "footing", "기초", "foundation", "base"
        ],
        "IfcPile": [
            "pile", "말뚝", "파일", "piling"
        ],
        
        # 토목 요소
        "IfcKerb": [
            "kerb", "curb", "연석", "경계석", "curb stone",
            "border stone", "edge stone"
        ],
        "IfcPavement": [
            "pavement", "포장", "paving", "아스팔트", "asphalt",
            "concrete pavement", "콘크리트포장"
        ],
        "IfcEarthworksCut": [
            "cut", "절토", "excavation", "굴착", "cutting"
        ],
        "IfcEarthworksFill": [
            "fill", "성토", "embankment", "filling"
        ],
        
        # MEP 요소
        "IfcPipeSegment": [
            "pipe", "관", "배관", "파이프", "pipeline", "conduit"
        ],
        "IfcPipeFitting": [
            "fitting", "피팅", "elbow", "tee", "reducer", "밸브", "valve"
        ],
        "IfcDuctSegment": [
            "duct", "덕트", "air duct", "환기관"
        ],
        "IfcCableSegment": [
            "cable", "케이블", "전선", "wire"
        ],
        
        # 기타 건축 요소
        "IfcCovering": [
            "covering", "마감", "finish", "ceiling", "천장",
            "flooring", "바닥마감"
        ],
        "IfcMember": [
            "member", "부재", "brace", "가새", "strut"
        ],
        "IfcPlate": [
            "plate", "판", "panel", "패널"
        ],
        
        # 특수 요소
        "IfcSpace": [
            "space", "공간", "room", "실", "zone", "영역"
        ],
        "IfcBuildingElementProxy": [
            "proxy", "generic", "undefined", "기타", "etc"
        ]
    }
    
    # IFC 클래스 우선순위 (높을수록 우선)
    PRIORITY_MAP = {
        "IfcWallStandardCase": 100,
        "IfcCurtainWall": 95,
        "IfcWall": 90,
        "IfcDoor": 95,
        "IfcWindow": 95,
        "IfcStairFlight": 95,
        "IfcStair": 90,
        "IfcRoof": 90,
        "IfcSlab": 85,
        "IfcColumn": 85,
        "IfcBeam": 85,
        "IfcRailing": 80,
        "IfcRamp": 80,
        "IfcFooting": 85,
        "IfcPile": 85,
        "IfcKerb": 90,
        "IfcPavement": 85,
        "IfcEarthworksCut": 80,
        "IfcEarthworksFill": 80,
        "IfcPipeSegment": 90,
        "IfcPipeFitting": 95,
        "IfcDuctSegment": 90,
        "IfcCableSegment": 85,
        "IfcCovering": 70,
        "IfcMember": 75,
        "IfcPlate": 75,
        "IfcSpace": 60,
        "IfcBuildingElementProxy": 0
    }
    
    def __init__(self):
        """ElementClassifier 초기화"""
        # 키워드 인덱스 생성 (검색 최적화)
        self._build_keyword_index()
    
    def _build_keyword_index(self):
        """키워드 검색을 위한 역인덱스 생성"""
        self.keyword_index = {}
        for ifc_class, keywords in self.KEYWORD_MAP.items():
            for keyword in keywords:
                keyword_lower = keyword.lower()
                if keyword_lower not in self.keyword_index:
                    self.keyword_index[keyword_lower] = []
                self.keyword_index[keyword_lower].append(ifc_class)
    
    def classify_element(
        self,
        name: str,
        properties: Optional[Dict[str, any]] = None
    ) -> str:
        """
        요소 이름과 속성을 기반으로 IFC 클래스를 결정합니다.
        
        Args:
            name: 요소 이름
            properties: 요소 속성 딕셔너리 (선택 사항)
            
        Returns:
            IFC 클래스 이름 (예: "IfcWall")
            
        Example:
            classifier = ElementClassifier()
            ifc_class = classifier.classify_element("외벽-200")
            # Returns: "IfcWall"
        """
        if not name:
            logger.warning("요소 이름이 비어있습니다. IfcBuildingElementProxy 반환")
            return "IfcBuildingElementProxy"
        
        # 1단계: 이름 기반 분류
        candidates = self.classify_by_keywords(name)
        
        # 2단계: 속성 기반 분류 (구현 예정)
        if properties:
            # TODO: 속성 정보를 활용한 추가 분류
            pass
        
        # 3단계: 최종 결정
        if candidates:
            # 우선순위가 가장 높은 클래스 선택
            best_class = max(
                candidates,
                key=lambda x: (x[1], self.PRIORITY_MAP.get(x[0], 0))
            )
            logger.info(f"'{name}' → {best_class[0]} (신뢰도: {best_class[1]:.2f})")
            return best_class[0]
        else:
            logger.warning(f"'{name}'에 대한 분류를 찾을 수 없음. IfcBuildingElementProxy 반환")
            return "IfcBuildingElementProxy"
    
    def classify_by_keywords(
        self,
        name: str
    ) -> List[Tuple[str, float]]:
        """
        키워드 매칭으로 IFC 클래스 후보를 찾습니다.
        
        Args:
            name: 요소 이름
            
        Returns:
            [(IFC 클래스, 신뢰도)] 리스트
        """
        name_lower = name.lower()
        name_normalized = self._normalize_name(name_lower)
        
        candidates = []
        
        # 모든 IFC 클래스에 대해 매칭 시도
        for ifc_class, keywords in self.KEYWORD_MAP.items():
            confidence = 0.0
            matched_keywords = []
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                
                # 완전 일치
                if keyword_lower == name_normalized:
                    confidence = 1.0
                    matched_keywords.append(keyword)
                    break
                
                # 포함 여부
                elif keyword_lower in name_normalized:
                    # 키워드 길이에 비례한 가중치
                    weight = len(keyword_lower) / len(name_normalized)
                    confidence = max(confidence, weight * 0.9)
                    matched_keywords.append(keyword)
                
                # 단어 경계 매칭
                elif re.search(r'\b' + re.escape(keyword_lower) + r'\b', name_normalized):
                    confidence = max(confidence, 0.85)
                    matched_keywords.append(keyword)
            
            if confidence > 0:
                candidates.append((ifc_class, confidence, matched_keywords))
        
        # 신뢰도 순으로 정렬
        candidates.sort(key=lambda x: x[1], reverse=True)
        
        # 신뢰도와 클래스만 반환
        return [(cls, conf) for cls, conf, _ in candidates]
    
    def get_classification_confidence(
        self,
        name: str,
        ifc_class: str
    ) -> float:
        """
        특정 IFC 클래스에 대한 분류 신뢰도를 반환합니다.
        
        Args:
            name: 요소 이름
            ifc_class: IFC 클래스
            
        Returns:
            신뢰도 (0.0 ~ 1.0)
        """
        candidates = self.classify_by_keywords(name)
        for cls, confidence in candidates:
            if cls == ifc_class:
                return confidence
        return 0.0
    
    def _normalize_name(self, name: str) -> str:
        """
        이름을 정규화합니다 (공백, 특수문자 제거).
        
        Args:
            name: 원본 이름
            
        Returns:
            정규화된 이름
        """
        # 특수문자를 공백으로 치환
        normalized = re.sub(r'[^a-z0-9가-힣\s]', ' ', name.lower())
        
        # 연속된 공백을 하나로
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # 앞뒤 공백 제거
        return normalized.strip()
    
    def get_supported_classes(self) -> List[str]:
        """
        지원하는 모든 IFC 클래스 목록을 반환합니다.
        
        Returns:
            IFC 클래스 리스트
        """
        return list(self.KEYWORD_MAP.keys())
    
    def add_custom_keywords(
        self,
        ifc_class: str,
        keywords: List[str]
    ) -> None:
        """
        커스텀 키워드를 추가합니다.
        
        Args:
            ifc_class: IFC 클래스
            keywords: 추가할 키워드 리스트
        """
        if ifc_class not in self.KEYWORD_MAP:
            logger.warning(f"알 수 없는 IFC 클래스: {ifc_class}")
            return
        
        self.KEYWORD_MAP[ifc_class].extend(keywords)
        self._build_keyword_index()  # 인덱스 재구성
        logger.info(f"{ifc_class}에 {len(keywords)}개 키워드 추가")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # 테스트
    classifier = ElementClassifier()
    
    test_names = [
        "외벽-200",
        "슬래브-1F",
        "기둥-C1",
        "계단-S1",
        "연석-L1",
        "아스팔트포장",
        "배관-100",
        "curtain wall-1"
    ]
    
    print("\n=== Element Classification Test ===")
    for name in test_names:
        ifc_class = classifier.classify_element(name)
        print(f"{name:20s} → {ifc_class}")
