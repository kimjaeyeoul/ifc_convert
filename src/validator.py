"""
검증 모듈

변환된 IFC 파일의 품질을 검증합니다.
"""

import ifcopenshell
import ifcopenshell.util.element as element_util
from typing import Dict, List, Tuple
import logging

logger = logging.getLogger(__name__)


class IFCValidator:
    """IFC 파일 품질을 검증하는 클래스"""
    
    def __init__(self, model: ifcopenshell.file):
        """
        Args:
            model: IfcOpenShell 모델
        """
        self.model = model
        
    def validate_all(self) -> Dict:
        """
        모든 검증을 실행합니다.
        
        Returns:
            검증 결과 딕셔너리
        """
        logger.info("전체 검증 시작...")
        
        results = {
            "tree_completeness": self.check_tree_completeness(),
            "orphan_objects": self.detect_orphan_objects(),
            "mapping_stats": self.get_mapping_statistics(),
            "schema_validity": self.validate_schema()
        }
        
        self._log_summary(results)
        
        return results
    
    def check_tree_completeness(self) -> Dict:
        """
        트리 구조 완전성을 검사합니다.
        
        Returns:
            완전성 정보
        """
        logger.info("트리 완전성 검사 중...")
        
        all_products = self.model.by_type("IfcProduct")
        contained_products = set()
        
        # 모든 공간 관계에서 포함된 객체들 수집
        for rel in self.model.by_type("IfcRelContainedInSpatialStructure"):
            contained_products.update(rel.RelatedElements)
        
        # 집계 관계에서도 수집
        for rel in self.model.by_type("IfcRelAggregates"):
            for obj in rel.RelatedObjects:
                if obj.is_a("IfcProduct"):
                    contained_products.add(obj)
        
        total = len(all_products)
        assigned = len(contained_products)
        
        result = {
            "total_products": total,
            "assigned_products": assigned,
            "assignment_rate": assigned / total if total > 0 else 0,
            "completeness": "PASS" if assigned == total else "FAIL"
        }
        
        logger.info(f"트리 완전성: {assigned}/{total} ({result['assignment_rate']*100:.1f}%)")
        
        return result
    
    def detect_orphan_objects(self) -> List[Dict]:
        """
        고아 객체(컨테이너가 없는 객체)를 탐지합니다.
        
        Returns:
            고아 객체 리스트
        """
        logger.info("고아 객체 탐지 중...")
        
        all_products = self.model.by_type("IfcProduct")
        contained_products = set()
        
        for rel in self.model.by_type("IfcRelContainedInSpatialStructure"):
            contained_products.update(rel.RelatedElements)
        
        for rel in self.model.by_type("IfcRelAggregates"):
            for obj in rel.RelatedObjects:
                if obj.is_a("IfcProduct"):
                    contained_products.add(obj)
        
        # 특정 타입은 제외 (프로젝트, 사이트, 건물 등은 고아가 정상)
        excluded_types = {"IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey"}
        
        orphans = []
        for product in all_products:
            if product not in contained_products and product.is_a() not in excluded_types:
                orphans.append({
                    "guid": product.GlobalId,
                    "type": product.is_a(),
                    "name": getattr(product, "Name", None)
                })
        
        logger.info(f"고아 객체: {len(orphans)}개 발견")
        
        if orphans:
            logger.warning(f"고아 객체 샘플 (최대 5개):")
            for orphan in orphans[:5]:
                logger.warning(f"  - {orphan['type']}: {orphan['name']} (GUID: {orphan['guid']})")
        
        return orphans
    
    def get_mapping_statistics(self) -> Dict:
        """
        WBS 매핑 통계를 계산합니다.
        
        Returns:
            통계 정보
        """
        logger.info("매핑 통계 계산 중...")
        
        all_storeys = self.model.by_type("IfcBuildingStorey")
        storey_stats = {}
        
        for storey in all_storeys:
            object_count = 0
            for rel in self.model.by_type("IfcRelContainedInSpatialStructure"):
                if rel.RelatingStructure == storey:
                    object_count += len(rel.RelatedElements)
            
            storey_stats[storey.Name] = object_count
        
        total_storeys = len(all_storeys)
        total_objects_in_storeys = sum(storey_stats.values())
        
        stats = {
            "total_storeys": total_storeys,
            "total_objects_in_storeys": total_objects_in_storeys,
            "storey_distribution": storey_stats
        }
        
        logger.info(f"매핑 통계: {total_storeys}개 층, {total_objects_in_storeys}개 객체")
        
        return stats
    
    def validate_schema(self) -> Dict:
        """
        IFC 스키마 유효성을 검사합니다.
        
        Returns:
            스키마 정보
        """
        logger.info("스키마 유효성 검사 중...")
        
        schema_info = {
            "schema_version": self.model.schema,
            "valid": True,  # IfcOpenShell이 로드했다면 기본적으로 유효
            "warnings": []
        }
        
        # 기본 엔티티 존재 확인
        required_entities = ["IfcProject", "IfcSite", "IfcBuilding"]
        for entity_type in required_entities:
            if not self.model.by_type(entity_type):
                schema_info["warnings"].append(f"{entity_type}가 없습니다.")
                schema_info["valid"] = False
        
        if schema_info["valid"]:
            logger.info(f"스키마 검증 성공 (버전: {schema_info['schema_version']})")
        else:
            logger.warning(f"스키마 검증 경고: {schema_info['warnings']}")
        
        return schema_info
    
    def _log_summary(self, results: Dict):
        """검증 결과 요약을 로깅합니다."""
        logger.info("=" * 50)
        logger.info("검증 결과 요약")
        logger.info("=" * 50)
        
        # 트리 완전성
        tree = results["tree_completeness"]
        logger.info(f"✓ 트리 완전성: {tree['completeness']}")
        logger.info(f"  - 할당률: {tree['assignment_rate']*100:.1f}%")
        
        # 고아 객체
        orphans = results["orphan_objects"]
        status = "✓ PASS" if len(orphans) == 0 else "✗ FAIL"
        logger.info(f"{status} 고아 객체: {len(orphans)}개")
        
        # 매핑 통계
        mapping = results["mapping_stats"]
        logger.info(f"✓ WBS 매핑:")
        logger.info(f"  - 총 층 수: {mapping['total_storeys']}")
        logger.info(f"  - 할당된 객체: {mapping['total_objects_in_storeys']}")
        
        # 스키마
        schema = results["schema_validity"]
        status = "✓ VALID" if schema["valid"] else "✗ INVALID"
        logger.info(f"{status} 스키마: {schema['schema_version']}")
        
        logger.info("=" * 50)
    
    def export_report(self, results: Dict, output_path: str):
        """
        검증 결과를 파일로 내보냅니다.
        
        Args:
            results: validate_all() 결과
            output_path: 출력 파일 경로 (.txt)
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("IFC 검증 보고서\n")
            f.write("=" * 50 + "\n\n")
            
            # 트리 완전성
            tree = results["tree_completeness"]
            f.write(f"1. 트리 완전성: {tree['completeness']}\n")
            f.write(f"   - 전체 객체: {tree['total_products']}\n")
            f.write(f"   - 할당된 객체: {tree['assigned_products']}\n")
            f.write(f"   - 할당률: {tree['assignment_rate']*100:.1f}%\n\n")
            
            # 고아 객체
            orphans = results["orphan_objects"]
            f.write(f"2. 고아 객체: {len(orphans)}개\n")
            if orphans:
                f.write("   샘플:\n")
                for orphan in orphans[:10]:
                    f.write(f"   - {orphan['type']}: {orphan['name']}\n")
            f.write("\n")
            
            # 매핑 통계
            mapping = results["mapping_stats"]
            f.write(f"3. WBS 매핑 통계\n")
            f.write(f"   - 총 층 수: {mapping['total_storeys']}\n")
            f.write(f"   - 할당된 객체: {mapping['total_objects_in_storeys']}\n")
            f.write("   층별 분포:\n")
            for storey_name, count in mapping['storey_distribution'].items():
                f.write(f"     {storey_name}: {count}개\n")
            f.write("\n")
            
            # 스키마
            schema = results["schema_validity"]
            f.write(f"4. 스키마 검증: {schema['schema_version']}\n")
            f.write(f"   - 유효성: {'VALID' if schema['valid'] else 'INVALID'}\n")
            if schema["warnings"]:
                f.write("   경고:\n")
                for warning in schema["warnings"]:
                    f.write(f"     - {warning}\n")
        
        logger.info(f"검증 보고서 저장됨: {output_path}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("IFC Validator 모듈 로드 완료")
