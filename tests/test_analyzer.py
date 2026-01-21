"""
단위 테스트 - analyzer.py
"""

import pytest
from src.analyzer import IFCAnalyzer


def test_analyzer_initialization():
    """Analyzer 초기화 테스트"""
    analyzer = IFCAnalyzer("test.ifc")
    assert analyzer.ifc_file_path == "test.ifc"
    assert analyzer.model is None
    assert analyzer.wbs_key is None


def test_detect_delimiter():
    """구분자 감지 테스트"""
    from src.tree_builder import WBSTreeBuilder
    
    builder = WBSTreeBuilder()
    paths = [
        "(02) 토공시설 > (02A2) 배수시설",
        "(03) 구조물 > (03B) 옹벽"
    ]
    
    delimiter = builder.detect_delimiter(paths)
    assert delimiter == ">"


def test_parse_path():
    """WBS 경로 파싱 테스트"""
    from src.tree_builder import WBSTreeBuilder
    
    builder = WBSTreeBuilder(delimiter=">")
    path = "(02) 토공시설 > (02A2) 배수시설 > Curb"
    
    parts = builder.parse_path(path)
    assert len(parts) == 3
    assert parts[0] == "(02) 토공시설"
    assert parts[1] == "(02A2) 배수시설"
    assert parts[2] == "Curb"


# 실제 IFC 파일이 필요한 테스트는 스킵
@pytest.mark.skip(reason="실제 IFC 파일 필요")
def test_load_ifc():
    """IFC 로딩 테스트"""
    analyzer = IFCAnalyzer("sample.ifc")
    model = analyzer.load_ifc()
    assert model is not None
