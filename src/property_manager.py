"""
IFC PropertySet 관리 모듈

IFC 파일의 PropertySet을 생성하고 관리하는 기능을 제공합니다.
"""

import ifcopenshell
import ifcopenshell.api
from typing import Dict, Any, Optional, Union
import logging

logger = logging.getLogger(__name__)


class PropertyManager:
    """IFC PropertySet을 생성하고 관리하는 클래스"""
    
    def __init__(self, model: ifcopenshell.file):
        """
        Args:
            model: IfcOpenShell 모델
        """
        self.model = model
        
    def create_property_set(
        self,
        element: Any,
        pset_name: str,
        properties: Dict[str, Any]
    ) -> Any:
        """
        IfcPropertySet을 생성하고 요소에 연결합니다.
        
        Args:
            element: IFC 요소 (IfcProduct)
            pset_name: 속성 세트 이름 (예: "Pset_WallCommon")
            properties: {속성명: 값} 딕셔너리
            
        Returns:
            생성된 IfcPropertySet
            
        Example:
            props = {
                "FireRating": "F2",
                "LoadBearing": True,
                "IsExternal": True,
                "ThermalTransmittance": 0.24
            }
            pset = property_mgr.create_property_set(wall, "Pset_WallCommon", props)
        """
        try:
            # 기존 PropertySet 확인
            existing_pset = self._get_existing_pset(element, pset_name)
            
            if existing_pset:
                logger.info(f"기존 PropertySet 업데이트: {pset_name}")
                pset = existing_pset
                # 기존 속성 업데이트
                self._update_pset_properties(pset, properties)
            else:
                logger.info(f"새 PropertySet 생성: {pset_name}")
                # 새 PropertySet 생성
                pset = ifcopenshell.api.run(
                    "pset.add_pset",
                    self.model,
                    product=element,
                    name=pset_name
                )
                
                # 속성 추가
                ifcopenshell.api.run(
                    "pset.edit_pset",
                    self.model,
                    pset=pset,
                    properties=properties
                )
            
            return pset
            
        except Exception as e:
            logger.error(f"PropertySet 생성 실패 ({pset_name}): {e}")
            raise
    
    def add_single_value_property(
        self,
        pset: Any,
        name: str,
        value: Any,
        unit: Optional[str] = None
    ) -> Any:
        """
        단일 값 속성을 PropertySet에 추가합니다.
        
        Args:
            pset: IfcPropertySet
            name: 속성 이름
            value: 속성 값
            unit: 단위 (선택 사항)
            
        Returns:
            생성된 IfcPropertySingleValue
        """
        try:
            # 타입 변환
            converted_value = self._convert_value_type(value)
            
            # 속성 딕셔너리 생성
            properties = {name: converted_value}
            
            # 단위가 있으면 포함
            if unit:
                # IFC 단위 처리는 복잡하므로 일단 값에 포함
                # 추후 IfcUnit 구현 필요
                pass
            
            # PropertySet 업데이트
            ifcopenshell.api.run(
                "pset.edit_pset",
                self.model,
                pset=pset,
                properties=properties
            )
            
            return pset
            
        except Exception as e:
            logger.error(f"속성 추가 실패 ({name}): {e}")
            raise
    
    def update_property(
        self,
        pset: Any,
        name: str,
        new_value: Any
    ) -> None:
        """
        기존 속성 값을 업데이트합니다.
        
        Args:
            pset: IfcPropertySet
            name: 속성 이름
            new_value: 새 값
        """
        try:
            # 타입 변환
            converted_value = self._convert_value_type(new_value)
            
            # PropertySet 업데이트
            ifcopenshell.api.run(
                "pset.edit_pset",
                self.model,
                pset=pset,
                properties={name: converted_value}
            )
            
            logger.info(f"속성 업데이트: {name} = {new_value}")
            
        except Exception as e:
            logger.error(f"속성 업데이트 실패 ({name}): {e}")
            raise
    
    def get_property_value(
        self,
        pset: Any,
        name: str
    ) -> Optional[Any]:
        """
        PropertySet에서 속성 값을 조회합니다.
        
        Args:
            pset: IfcPropertySet
            name: 속성 이름
            
        Returns:
            속성 값 또는 None
        """
        try:
            if not hasattr(pset, "HasProperties"):
                return None
            
            for prop in pset.HasProperties:
                if hasattr(prop, "Name") and prop.Name == name:
                    if hasattr(prop, "NominalValue"):
                        return prop.NominalValue.wrappedValue
            
            return None
            
        except Exception as e:
            logger.error(f"속성 조회 실패 ({name}): {e}")
            return None
    
    def _get_existing_pset(
        self,
        element: Any,
        pset_name: str
    ) -> Optional[Any]:
        """
        요소에 연결된 기존 PropertySet을 찾습니다.
        
        Args:
            element: IFC 요소
            pset_name: PropertySet 이름
            
        Returns:
            기존 PropertySet 또는 None
        """
        try:
            # IsDefinedBy 관계 확인
            if not hasattr(element, "IsDefinedBy"):
                return None
            
            for rel in element.IsDefinedBy:
                if rel.is_a("IfcRelDefinesByProperties"):
                    relating_pset = rel.RelatingPropertyDefinition
                    if relating_pset.is_a("IfcPropertySet"):
                        if relating_pset.Name == pset_name:
                            return relating_pset
            
            return None
            
        except Exception as e:
            logger.error(f"기존 PropertySet 조회 실패: {e}")
            return None
    
    def _update_pset_properties(
        self,
        pset: Any,
        properties: Dict[str, Any]
    ) -> None:
        """
        기존 PropertySet의 속성들을 업데이트합니다.
        
        Args:
            pset: IfcPropertySet
            properties: {속성명: 값} 딕셔너리
        """
        # 타입 변환된 속성 딕셔너리 생성
        converted_props = {
            name: self._convert_value_type(value)
            for name, value in properties.items()
        }
        
        # PropertySet 업데이트
        ifcopenshell.api.run(
            "pset.edit_pset",
            self.model,
            pset=pset,
            properties=converted_props
        )
    
    def _convert_value_type(self, value: Any) -> Any:
        """
        Python 타입을 IFC 호환 타입으로 변환합니다.
        
        Args:
            value: 변환할 값
            
        Returns:
            변환된 값
        """
        if value is None:
            return ""
        elif isinstance(value, bool):
            return value
        elif isinstance(value, (int, float)):
            return float(value)
        elif isinstance(value, str):
            return value
        else:
            # 기타 타입은 문자열로 변환
            return str(value)
    
    def get_all_psets(self, element: Any) -> Dict[str, Dict[str, Any]]:
        """
        요소의 모든 PropertySet을 조회합니다.
        
        Args:
            element: IFC 요소
            
        Returns:
            {PropertySet 이름: {속성명: 값}} 딕셔너리
        """
        result = {}
        
        try:
            if not hasattr(element, "IsDefinedBy"):
                return result
            
            for rel in element.IsDefinedBy:
                if rel.is_a("IfcRelDefinesByProperties"):
                    relating_pset = rel.RelatingPropertyDefinition
                    if relating_pset.is_a("IfcPropertySet"):
                        pset_name = relating_pset.Name
                        properties = {}
                        
                        if hasattr(relating_pset, "HasProperties"):
                            for prop in relating_pset.HasProperties:
                                if prop.is_a("IfcPropertySingleValue"):
                                    prop_name = prop.Name
                                    if hasattr(prop, "NominalValue") and prop.NominalValue:
                                        prop_value = prop.NominalValue.wrappedValue
                                        properties[prop_name] = prop_value
                        
                        result[pset_name] = properties
            
            return result
            
        except Exception as e:
            logger.error(f"PropertySet 조회 실패: {e}")
            return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("PropertyManager 모듈 로드 완료")
