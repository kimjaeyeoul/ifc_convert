"""
IFC 파일 간단 분석 스크립트
원본 IFC와 변환된 IFC의 구조를 비교합니다.
"""
import sys
sys.path.insert(0, 'D:/DEV/IFC-UP')

import ifcopenshell

def analyze_ifc_structure(ifc_path):
    """IFC 파일 구조 분석"""
    print(f"\n{'='*60}")
    print(f"파일: {ifc_path}")
    print('='*60)
    
    model = ifcopenshell.open(ifc_path)
    
    # 기본 정보
    print(f"스키마: {model.schema}")
    
    # IfcBuildingStorey 개수
    storeys = model.by_type("IfcBuildingStorey")
    print(f"\n총 IfcBuildingStorey 개수: {len(storeys)}")
    
    # 각 층의 이름과 포함된 객체 수
    print("\n층 구조:")
    for storey in storeys:
        name = storey.Name if hasattr(storey, 'Name') else "이름 없음"
        
        # 이 층에 포함된 객체 수 계산
        obj_count = 0
        for rel in model.by_type("IfcRelContainedInSpatialStructure"):
            if rel.RelatingStructure == storey:
                obj_count += len(rel.RelatedElements)
        
        print(f"  - {name}: {obj_count}개 객체")
    
    # 총 객체 수
    products = model.by_type("IfcProduct")
    print(f"\n총 IfcProduct 개수: {len(products)}")
    
    # Pset_Navisworks 확인
    import ifcopenshell.util.element as element_util
    
    print("\nPset_Navisworks 확인 (샘플 5개):")
    count = 0
    for product in products[:5]:
        psets = element_util.get_psets(product)
        for pset_name, pset_data in psets.items():
            if "navisworks" in pset_name.lower() or "nwd" in pset_name.lower():
                print(f"\n  {product.is_a()} #{product.id()}")
                print(f"    Pset: {pset_name}")
                for key, value in pset_data.items():
                    if value:
                        print(f"      {key}: {value}")
                count += 1
                break
    
    if count == 0:
        print("  ⚠️ Pset_Navisworks를 찾을 수 없습니다!")

if __name__ == "__main__":
    # 원본 파일
    print("\n" + "📄 원본 IFC 파일 분석")
    analyze_ifc_structure("d:/DEV/IFC-UP/web/media/uploads/input/xbim_test_YldMJbH.ifc")
    
    # 변환된 파일
    print("\n" + "📄 변환된 IFC 파일 분석")
    analyze_ifc_structure("d:/DEV/IFC-UP/web/media/uploads/output/converted_2_xbim_test_YldMJbH.ifc")
