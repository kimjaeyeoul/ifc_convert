"""
IFC 수량 정보 관리 모듈

IfcElementQuantity와 IfcQuantity 계열 엔티티를 생성하고 관리합니다.
"""

import ifcopenshell
import ifcopenshell.api
from typing import Dict, Optional, Any, List, Union
import logging

logger = logging.getLogger(__name__)


class QuantityManager:
    """IFC 수량 정보를 관리하는 클래스"""
    
    # 수량 타입 정의
    QUANTITY_TYPES = {
        "Length": "IfcQuantityLength",
        "Area": "IfcQuantityArea",
        "Volume": "IfcQuantityVolume",
        "Weight": "IfcQuantityWeight",
        "Count": "IfcQuantityCount",
        "Time": "IfcQuantityTime",
    }
    
    # 단위 매핑
    DEFAULT_UNITS = {
        "Length": "m",
        "Area": "m²",
        "Volume": "m³",
        "Weight": "kg",
        "Count": "ea",
        "Time": "h"
    }
    
    def __init__(self, model: ifcopenshell.file):
        """
        Args:
            model: IfcOpenShell 모델
        """
        self.model = model
    
    def add_quantity_set(
        self,
        element: Any,
        qto_name: str,
        quantities: Dict[str, float]
    ) -> Any:
        """
        요소에 수량 세트를 추가합니다.
        
        Args:
            element: IFC 요소
            qto_name: 수량 세트 이름 (예: "BaseQuantities")
            quantities: {수량명: 값} 딕셔너리
            
        Returns:
            생성된 IfcElementQuantity
            
        Example:
            quantities = {
                "Length": 5.0,
                "Width": 0.2,
                "Height": 2.8,
                "GrossArea": 14.0,
                "NetVolume": 2.8
            }
            qto = quantity_mgr.add_quantity_set(wall, "BaseQuantities", quantities)
        """
        try:
            logger.info(f"수량 세트 추가: {qto_name}")
            
            # IfcElementQuantity 생성
            qto = ifcopenshell.api.run(
                "pset.add_qto",
                self.model,
                product=element,
                name=qto_name
            )
            
            # 각 수량 추가
            for quantity_name, value in quantities.items():
                self._add_quantity_to_qto(qto, quantity_name, value)
            
            return qto
            
        except Exception as e:
            logger.error(f"수량 세트 추가 실패: {e}")
            raise
    
    def add_length_quantity(
        self,
        qto: Any,
        name: str,
        value: float,
        unit: str = "m"
    ) -> None:
        """
        길이 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값 (m 단위)
            unit: 단위
        """
        self._add_typed_quantity(qto, name, value, "Length", unit)
    
    def add_area_quantity(
        self,
        qto: Any,
        name: str,
        value: float,
        unit: str = "m²"
    ) -> None:
        """
        면적 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값 (m² 단위)
            unit: 단위
        """
        self._add_typed_quantity(qto, name, value, "Area", unit)
    
    def add_volume_quantity(
        self,
        qto: Any,
        name: str,
        value: float,
        unit: str = "m³"
    ) -> None:
        """
        부피 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값 (m³ 단위)
            unit: 단위
        """
        self._add_typed_quantity(qto, name, value, "Volume", unit)
    
    def add_weight_quantity(
        self,
        qto: Any,
        name: str,
        value: float,
        unit: str = "kg"
    ) -> None:
        """
        무게 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값 (kg 단위)
            unit: 단위
        """
        self._add_typed_quantity(qto, name, value, "Weight", unit)
    
    def add_count_quantity(
        self,
        qto: Any,
        name: str,
        value: int,
        unit: str = "ea"
    ) -> None:
        """
        개수 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 개수
            unit: 단위
        """
        self._add_typed_quantity(qto, name, float(value), "Count", unit)
    
    def _add_quantity_to_qto(
        self,
        qto: Any,
        name: str,
        value: float
    ) -> None:
        """
        수량 이름에서 타입을 추론하여 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값
        """
        name_lower = name.lower()
        
        # 이름으로 타입 추론
        if any(x in name_lower for x in ["length", "길이", "height", "높이", "width", "폭", "depth", "깊이"]):
            quantity_type = "Length"
        elif any(x in name_lower for x in ["area", "면적", "넓이"]):
            quantity_type = "Area"
        elif any(x in name_lower for x in ["volume", "부피", "체적"]):
            quantity_type = "Volume"
        elif any(x in name_lower for x in ["weight", "무게", "중량", "mass"]):
            quantity_type = "Weight"
        elif any(x in name_lower for x in ["count", "개수", "수량", "qty"]):
            quantity_type = "Count"
        else:
            # 기본값: Length
            quantity_type = "Length"
        
        unit = self.DEFAULT_UNITS.get(quantity_type, "")
        self._add_typed_quantity(qto, name, value, quantity_type, unit)
    
    def _add_typed_quantity(
        self,
        qto: Any,
        name: str,
        value: float,
        quantity_type: str,
        unit: str
    ) -> None:
        """
        특정 타입의 수량을 추가합니다.
        
        Args:
            qto: IfcElementQuantity
            name: 수량 이름
            value: 값
            quantity_type: 수량 타입 ("Length", "Area", 등)
            unit: 단위
        """
        try:
            # ifcopenshell.api를 사용하여 수량 추가
            # edit_qto API는 수량 딕셔너리를 받음
            quantity_dict = {name: value}
            
            ifcopenshell.api.run(
                "pset.edit_qto",
                self.model,
                qto=qto,
                properties=quantity_dict
            )
            
        except Exception as e:
            logger.error(f"수량 추가 실패 ({name}): {e}")
    
    def calculate_summary(
        self,
        quantity_names: Union[str, List[str]],
        filter_by_class: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        특정 수량(들)의 합계를 계산합니다.
        여러 이름을 제공하면, 각 요소별로 첫 번째로 발견된 수량을 사용합니다.
        
        Args:
            quantity_names: 집계할 수량 이름 또는 이름 리스트 (예: ["Length", "길이"])
            filter_by_class: 특정 IFC 클래스로 필터링 (선택)
            
        Returns:
            {
                "total": 합계,
                "count": 요소 개수,
                "average": 평균,
                "by_type": {타입별 합계}
            }
        """
        summary = {
            "total": 0.0,
            "count": 0,
            "average": 0.0,
            "by_type": {}
        }
        
        if isinstance(quantity_names, str):
            quantity_names = [quantity_names]
        
        try:
            # 모든 요소 또는 특정 클래스의 요소만
            if filter_by_class:
                elements = self.model.by_type(filter_by_class)
            else:
                elements = self.model.by_type("IfcProduct")
            
            for element in elements:
                # 요소의 수량 정보 조회
                quantities = self._get_element_quantities(element)
                
                # 매칭되는 첫 번째 수량 찾기
                value = None
                for name in quantity_names:
                    if name in quantities:
                        value = quantities[name]
                        break
                
                if value is not None:
                    summary["total"] += value
                    summary["count"] += 1
                    
                    # 타입별 집계
                    element_type = element.is_a()
                    if element_type not in summary["by_type"]:
                        summary["by_type"][element_type] = 0.0
                    summary["by_type"][element_type] += value
            
            if summary["count"] > 0:
                summary["average"] = summary["total"] / summary["count"]
            
            return summary
            
        except Exception as e:
            logger.error(f"수량 집계 실패: {e}")
            return summary

    def calculate_item_summary(self) -> Dict[str, Dict[str, Any]]:
        """
        품목(Property Name)별 수량 집계 (BOM)
        
        Returns:
            {
                "품목명": {
                    "total": 합계,
                    "unit": 단위,
                    "count": 요소 개수,
                    "spec": 규격 (괄호 안 내용 등)
                }
            }
        """
        bom_summary = {}
        
        try:
            elements = self.model.by_type("IfcProduct")
            
            for element in elements:
                quantities = self._get_element_quantities(element)
                
                for name, value in quantities.items():
                    # 수량 이름 정제 (공백 제거 등)
                    clean_name = name.strip()
                    
                    # 규격 분리 (예: "거푸집(합판6회)" -> 품목: "거푸집", 규격: "합판6회")
                    item_name = clean_name
                    item_spec = ""
                    
                    if "(" in clean_name and clean_name.endswith(")"):
                        parts = clean_name.split("(", 1)
                        item_name = parts[0].strip()
                        item_spec = parts[1][:-1].strip()
                    
                    # 키 생성 (품목명 + 규격)
                    key = f"{item_name}__{item_spec}"
                    
                    if key not in bom_summary:
                        bom_summary[key] = {
                            "name": item_name,
                            "spec": item_spec,
                            "total": 0.0,
                            "count": 0,
                            "unit": "" # 단위 추론 필요
                        }
                    
                    bom_summary[key]["total"] += value
                    bom_summary[key]["count"] += 1
                    
                    # 단위 추론 (이름에 포함되어 있거나 값의 크기로 추정.. 어렵지만 일단 생략하거나 이름 매핑)
                    if not bom_summary[key]["unit"]:
                         if "면적" in clean_name or "Area" in clean_name: bom_summary[key]["unit"] = "m²"
                         elif "부피" in clean_name or "Volume" in clean_name or "콘크리트" in clean_name: bom_summary[key]["unit"] = "m³"
                         elif "길이" in clean_name or "Length" in clean_name: bom_summary[key]["unit"] = "m"
                         elif "무게" in clean_name or "Weight" in clean_name: bom_summary[key]["unit"] = "kg"
                         else: bom_summary[key]["unit"] = "" # 기본값
            
            # 딕셔너리 리스트로 변환하여 반환해도 됨
            return bom_summary
            
        except Exception as e:
            logger.error(f"BOM 집계 실패: {e}")
            return {}
    
    def _get_element_quantities(self, element: Any) -> Dict[str, float]:
        """
        요소의 모든 수량 정보를 조회합니다.
        
        Args:
            element: IFC 요소
            
        Returns:
            {수량명: 값} 딕셔너리
        """
        quantities = {}
        
        try:
            # 1. IfcElementQuantity에서 수량 추출
            if hasattr(element, "IsDefinedBy"):
                for rel in element.IsDefinedBy:
                    if rel.is_a("IfcRelDefinesByProperties"):
                        relating_qto = rel.RelatingPropertyDefinition
                        if relating_qto.is_a("IfcElementQuantity"):
                            if hasattr(relating_qto, "Quantities"):
                                for qty in relating_qto.Quantities:
                                    qty_name = qty.Name if hasattr(qty, "Name") else ""
                                    qty_value = None
                                    
                                    # 타입에 따라 값 추출
                                    if qty.is_a("IfcQuantityLength"):
                                        qty_value = qty.LengthValue if hasattr(qty, "LengthValue") else None
                                    elif qty.is_a("IfcQuantityArea"):
                                        qty_value = qty.AreaValue if hasattr(qty, "AreaValue") else None
                                    elif qty.is_a("IfcQuantityVolume"):
                                        qty_value = qty.VolumeValue if hasattr(qty, "VolumeValue") else None
                                    elif qty.is_a("IfcQuantityWeight"):
                                        qty_value = qty.WeightValue if hasattr(qty, "WeightValue") else None
                                    elif qty.is_a("IfcQuantityCount"):
                                        qty_value = qty.CountValue if hasattr(qty, "CountValue") else None
                                    
                                    if qty_name and qty_value is not None:
                                        quantities[qty_name] = float(qty_value)

            # 2. 수량이 없으면 일반 Property Set에서 숫자형 속성 추출
            if not quantities and hasattr(element, "IsDefinedBy"):
                for rel in element.IsDefinedBy:
                    if rel.is_a("IfcRelDefinesByProperties"):
                        pset = rel.RelatingPropertyDefinition
                        if pset.is_a("IfcPropertySet") and hasattr(pset, "HasProperties"):
                            for prop in pset.HasProperties:
                                if prop.is_a("IfcPropertySingleValue"):
                                    # 값 추출
                                    val = prop.NominalValue.wrappedValue if hasattr(prop, "NominalValue") and prop.NominalValue else None
                                    
                                    # 수량으로 보이는 속성만 추가 (관대하게)
                                    if val is not None:
                                        try:
                                            # 불리언 제외
                                            if isinstance(val, bool):
                                                continue
                                                
                                            # 숫자로 변환 시도
                                            float_val = float(val)
                                            
                                            prop_name = prop.Name if hasattr(prop, "Name") else ""
                                            if prop_name:
                                                quantities[prop_name] = float_val
                                        except (ValueError, TypeError):
                                            pass
            
            return quantities
            
        except Exception as e:
            logger.error(f"수량 조회 실패: {e}")
            return quantities


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("QuantityManager 모듈 로드 완료")
