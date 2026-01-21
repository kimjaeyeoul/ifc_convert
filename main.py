"""
IFC-UP 메인 실행 파일

Navisworks WBS 구조를 IFC 파일로 변환하는 메인 워크플로우
"""

import argparse
import logging
from pathlib import Path
import sys

from src.analyzer import IFCAnalyzer
from src.tree_builder import WBSTreeBuilder
from src.ifc_restructure import IFCRestructure
from src.csv_mapper import CSVMapper
from src.validator import IFCValidator
from src.property_manager import PropertyManager
from src.element_classifier import ElementClassifier
from src.classification_manager import ClassificationManager
from src.quantity_manager import QuantityManager
from src.utils import setup_logging, validate_file_path, format_file_size


def main():
    """메인 실행 함수"""
    
    # 명령줄 인자 파싱
    parser = argparse.ArgumentParser(
        description="Navisworks WBS 구조를 IFC 파일로 변환",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="입력 IFC 파일 경로"
    )
    
    parser.add_argument(
        "--output", "-o",
        required=True,
        help="출력 IFC 파일 경로"
    )
    
    parser.add_argument(
        "--csv", "-c",
        help="CSV 매핑 파일 경로 (선택 사항)"
    )
    
    parser.add_argument(
        "--delimiter", "-d",
        help="WBS 경로 구분자 (기본값: 자동 감지)"
    )
    
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="로그 레벨 (기본값: INFO)"
    )
    
    parser.add_argument(
        "--log-file",
        help="로그 파일 경로 (기본값: 콘솔만)"
    )
    
    parser.add_argument(
        "--validation-report",
        help="검증 보고서 출력 경로 (기본값: 출력 안 함)"
    )
    
    parser.add_argument(
        "--keep-old-storeys",
        action="store_true",
        help="기존 층 구조 유지 (기본값: 제거)"
    )
    
    args = parser.parse_args()
    
    # 로깅 설정
    setup_logging(args.log_level, args.log_file)
    logger = logging.getLogger(__name__)
    
    try:
        # 1단계: 파일 경로 검증
        logger.info("=" * 60)
        logger.info("IFC-UP: Navisworks WBS to IFC Converter")
        logger.info("=" * 60)
        
        input_path = validate_file_path(args.input, must_exist=True)
        output_path = Path(args.output)
        
        input_size = format_file_size(input_path.stat().st_size)
        logger.info(f"입력 파일: {input_path} ({input_size})")
        logger.info(f"출력 파일: {output_path}")
        
        # 2단계: IFC 파일 분석
        logger.info("\n" + "=" * 60)
        logger.info("STEP 1: IFC 파일 분석")
        logger.info("=" * 60)
        
        analyzer = IFCAnalyzer(str(input_path))
        model = analyzer.load_ifc()
        wbs_data = analyzer.extract_wbs_data()
        stats = analyzer.analyze_wbs_structure(wbs_data)
        
        # 3단계: CSV 매핑 (선택 사항)
        if args.csv:
            logger.info("\n" + "=" * 60)
            logger.info("STEP 2: CSV 데이터 매핑")
            logger.info("=" * 60)
            
            csv_mapper = CSVMapper(args.csv)
            csv_mapper.load_csv()
            wbs_data = csv_mapper.map_to_ifc(wbs_data)
        
        # 4단계: WBS 트리 구조 생성
        logger.info("\n" + "=" * 60)
        logger.info("STEP 3: WBS 트리 구조 생성")
        logger.info("=" * 60)
        
        tree_builder = WBSTreeBuilder(delimiter=args.delimiter)
        tree_root = tree_builder.build_tree(wbs_data)
        
        # 트리 구조 미리보기 (최대 레벨 3까지)
        logger.info("\n트리 구조 미리보기:")
        tree_builder.print_tree()
        
        # 5단계: IFC 구조 재구성
        logger.info("\n" + "=" * 60)
        logger.info("STEP 4: IFC 공간 계층 재구성")
        logger.info("=" * 60)
        
        restructure = IFCRestructure(model)
        restructure.build_guid_map()
        restructure.create_spatial_hierarchy(tree_root)
        restructure.reassign_objects(tree_root)
        restructure.optimize_names(tree_root)
        
        if not args.keep_old_storeys:
            restructure.remove_old_storeys()
        
        # 6단계: 요소 분류 및 속성 추가
        logger.info("\n" + "=" * 60)
        logger.info("STEP 5: 요소 분류 및 속성 추가")
        logger.info("=" * 60)
        
        # 6-1: PropertyManager 초기화
        property_mgr = PropertyManager(model)
        
        # 6-2: ElementClassifier 초기화
        classifier = ElementClassifier()
        
        # 6-3: CSV가 있으면 PropertySet 생성
        if args.csv:
            csv_mapper.create_property_sets(wbs_data, property_mgr)
        
        # 6-4: 요소 분류 (필요시 IFC 클래스 변경)
        # 주의: 기존 요소의 클래스를 변경하는 것은 복잡하므로
        # 현재는 분류 정보만 로깅하고, 향후 새 요소 생성 시 활용
        logger.info("요소 분류 시작...")
        classified_count = 0
        for element in model.by_type("IfcProduct"):
            if hasattr(element, "Name") and element.Name:
                ifc_class = classifier.classify_element(element.Name)
                # 분류 결과를 Property로 저장
                try:
                    property_mgr.create_property_set(
                        element,
                        "Pset_Classification",
                        {"RecommendedClass": ifc_class}
                    )
                    classified_count += 1
                except Exception as e:
                    logger.debug(f"분류 정보 저장 실패: {e}")
        logger.info(f"{classified_count}개 요소 분류 완료")
        
        # 6-5: 분류체계 추가 (CSV에 분류 정보가 있으면)
        classification_mgr = None
        if args.csv:
            classification_mgr = ClassificationManager(model)
            classification_mgr.create_classification_system()
            
            logger.info("분류체계 정보 추가 시작...")
            classification_count = 0
            
            for element in model.by_type("IfcProduct"):
                if hasattr(element, "GlobalId"):
                    # CSV에서 분류 정보 찾기
                    for _, row in csv_mapper.df.iterrows():
                        if str(row.get("GUID", "")) == element.GlobalId:
                            classification_data = csv_mapper.extract_classification_data(row.to_dict())
                            if classification_data:
                                classification_mgr.add_classification_reference(element, classification_data)
                                classification_count += 1
                            break
            
            logger.info(f"{classification_count}개 요소에 분류체계 추가 완료")
        
        # 7단계: 변환된 IFC 파일 저장
        logger.info("\n" + "=" * 60)
        logger.info("STEP 6: IFC 파일 저장")
        logger.info("=" * 60)
        
        model.write(str(output_path))
        output_size = format_file_size(output_path.stat().st_size)
        logger.info(f"저장 완료: {output_path} ({output_size})")
        
        # 8단계: 검증
        logger.info("\n" + "=" * 60)
        logger.info("STEP 7: 품질 검증")
        logger.info("=" * 60)
        
        validator = IFCValidator(model)
        validation_results = validator.validate_all()
        
        if args.validation_report:
            validator.export_report(validation_results, args.validation_report)
        
        # 완료
        logger.info("\n" + "=" * 60)
        logger.info("변환 완료!")
        logger.info("=" * 60)
        logger.info(f"✓ 입력: {input_path}")
        logger.info(f"✓ 출력: {output_path}")
        logger.info(f"✓ WBS 매핑률: {stats['mapping_rate']*100:.1f}%")
        logger.info(f"✓ 최대 트리 깊이: {stats['max_depth']}")
        
        # BIMvision 안내
        logger.info("\n다음 단계:")
        logger.info("1. BIMvision 등 IFC 뷰어에서 파일을 열어보세요")
        logger.info("2. 좌측 프로젝트 트리에서 WBS 구조를 확인하세요")
        logger.info("3. 개별 객체의 속성을 확인하세요")
        
        return 0
        
    except FileNotFoundError as e:
        logger.error(f"파일을 찾을 수 없습니다: {e}")
        return 1
    except ValueError as e:
        logger.error(f"유효하지 않은 값: {e}")
        return 1
    except Exception as e:
        logger.exception(f"예상치 못한 오류 발생: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
