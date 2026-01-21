"""
WBS 트리 구조 생성 모듈

WBS 경로 문자열을 파싱하여 계층적 트리 구조를 생성합니다.
"""

import logging
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TreeNode:
    """트리 노드 클래스"""
    name: str
    level: int
    children: Dict[str, 'TreeNode'] = field(default_factory=dict)
    parent: Optional['TreeNode'] = None
    object_guids: List[str] = field(default_factory=list)
    
    def add_child(self, child: 'TreeNode'):
        """자식 노드를 추가합니다."""
        child.parent = self
        self.children[child.name] = child
    
    def get_path(self) -> List[str]:
        """루트부터 현재 노드까지의 경로를 반환합니다."""
        path = []
        node = self
        while node:
            path.insert(0, node.name)
            node = node.parent
        return path
    
    def __repr__(self):
        return f"TreeNode(name={self.name}, level={self.level}, children={len(self.children)})"


class WBSTreeBuilder:
    """WBS 트리 구조를 생성하는 클래스"""
    
    def __init__(self, delimiter: Optional[str] = None):
        """
        Args:
            delimiter: WBS 경로 구분자 (None이면 자동 감지)
        """
        self.delimiter = delimiter
        self.root = TreeNode(name="ROOT", level=0)
        
    def detect_delimiter(self, wbs_paths: List[str]) -> str:
        """
        WBS 경로에서 구분자를 자동으로 감지합니다.
        
        Args:
            wbs_paths: WBS 경로 문자열 리스트
            
        Returns:
            감지된 구분자
        """
        delimiters = {">": 0, "-": 0, "/": 0, "\\": 0, "|": 0}
        
        for path in wbs_paths:
            if not path:
                continue
            for delim in delimiters.keys():
                if delim in path:
                    delimiters[delim] += 1
        
        detected = max(delimiters, key=delimiters.get)
        count = delimiters[detected]
        
        if count == 0:
            logger.warning("구분자를 감지할 수 없습니다. 기본값 '>' 사용")
            return ">"
        
        logger.info(f"구분자 감지됨: '{detected}' (빈도: {count})")
        return detected
    
    def parse_path(self, wbs_path: str) -> List[str]:
        """
        WBS 경로 문자열을 파싱하여 리스트로 변환합니다.
        
        Args:
            wbs_path: WBS 경로 문자열 (예: "(02) 토공시설 > (02A2) 배수시설")
            
        Returns:
            경로 요소 리스트 (예: ["(02) 토공시설", "(02A2) 배수시설"])
        """
        if not wbs_path:
            return []
        
        # 구분자로 분리
        parts = wbs_path.split(self.delimiter)
        
        # 공백 제거 및 빈 요소 제외
        cleaned = [part.strip() for part in parts if part.strip()]
        
        return cleaned
    
    def build_tree(self, wbs_data: List[Dict], skeleton_paths: Optional[List[str]] = None) -> TreeNode:
        """
        WBS 데이터로부터 트리 구조를 생성합니다.
        
        Args:
            wbs_data: analyzer.py에서 추출한 WBS 데이터
            skeleton_paths: 미리 생성할 빈 폴더 구조 (XML에서 추출된 경로들)
            
        Returns:
            루트 TreeNode
        """
        # 구분자 자동 감지 (설정되지 않은 경우)
        if not self.delimiter:
            valid_paths = [item["wbs_path"] for item in wbs_data if item["wbs_path"]]
            # 스켈레톤 경로도 감지에 활용
            if skeleton_paths:
                valid_paths.extend(skeleton_paths)
                
            self.delimiter = self.detect_delimiter(valid_paths)
        
        logger.info(f"트리 구조 생성 중... (구분자: '{self.delimiter}')")
        
        # 1. 스켈레톤(빈 폴더 구조) 생성
        if skeleton_paths:
            logger.info(f"스켈레톤 구조 생성: {len(skeleton_paths)}개 경로")
            for path in skeleton_paths:
                path_parts = self.parse_path(path)
                current_node = self.root
                for level, part in enumerate(path_parts, start=1):
                    current_node = self._get_or_create_node(current_node, part, level)
        
        # 2. 객체 할당
        for item in wbs_data:
            wbs_path = item.get("wbs_path")
            if not wbs_path:
                # WBS 경로가 없는 객체는 "미분류" 노드에 추가
                unclassified = self._get_or_create_node(self.root, "미분류", 1)
                unclassified.object_guids.append(item["guid"])
                continue
            
            # 경로 파싱
            path_parts = self.parse_path(wbs_path)
            
            # 트리에 경로 추가
            current_node = self.root
            for level, part in enumerate(path_parts, start=1):
                current_node = self._get_or_create_node(current_node, part, level)
            
            # 마지막 노드에 객체 GUID 추가
            current_node.object_guids.append(item["guid"])
        
        self._log_tree_stats()
        return self.root
    
    def _get_or_create_node(self, parent: TreeNode, name: str, level: int) -> TreeNode:
        """
        자식 노드를 가져오거나 생성합니다.
        
        Args:
            parent: 부모 노드
            name: 노드 이름
            level: 트리 깊이
            
        Returns:
            TreeNode
        """
        if name in parent.children:
            return parent.children[name]
        
        new_node = TreeNode(name=name, level=level)
        parent.add_child(new_node)
        return new_node
    
    def _log_tree_stats(self):
        """트리 통계를 로깅합니다."""
        total_nodes = self._count_nodes(self.root)
        max_depth = self._get_max_depth(self.root)
        total_objects = self._count_objects(self.root)
        
        logger.info(f"트리 생성 완료: {total_nodes}개 노드, 최대 깊이 {max_depth}, 총 {total_objects}개 객체")
    
    def _count_nodes(self, node: TreeNode) -> int:
        """노드 수를 재귀적으로 계산합니다."""
        count = 1
        for child in node.children.values():
            count += self._count_nodes(child)
        return count
    
    def _get_max_depth(self, node: TreeNode) -> int:
        """최대 깊이를 재귀적으로 계산합니다."""
        if not node.children:
            return node.level
        return max(self._get_max_depth(child) for child in node.children.values())
    
    def _count_objects(self, node: TreeNode) -> int:
        """할당된 객체 수를 재귀적으로 계산합니다."""
        count = len(node.object_guids)
        for child in node.children.values():
            count += self._count_objects(child)
        return count
    
    def print_tree(self, node: Optional[TreeNode] = None, indent: int = 0):
        """트리 구조를 출력합니다 (디버깅용)."""
        if node is None:
            node = self.root
        
        prefix = "  " * indent
        obj_count = len(node.object_guids)
        print(f"{prefix}{node.name} (객체: {obj_count})")
        
        for child in node.children.values():
            self.print_tree(child, indent + 1)


if __name__ == "__main__":
    # 테스트 코드
    logging.basicConfig(level=logging.INFO)
    
    # 샘플 데이터
    sample_data = [
        {"guid": "1", "wbs_path": "(02) 토공시설 > (02A2) 배수시설 > Curb"},
        {"guid": "2", "wbs_path": "(02) 토공시설 > (02A2) 배수시설 > Gutter"},
        {"guid": "3", "wbs_path": "(02) 토공시설 > (02B) 옹벽"},
        {"guid": "4", "wbs_path": None},
    ]
    
    builder = WBSTreeBuilder()
    root = builder.build_tree(sample_data)
    builder.print_tree()
