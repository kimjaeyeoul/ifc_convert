"""
유틸리티 함수 모음

공통적으로 사용되는 헬퍼 함수들을 제공합니다.
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from tqdm import tqdm


def setup_logging(log_level: str = "INFO", log_file: Optional[str] = None):
    """
    로깅을 설정합니다.
    
    Args:
        log_level: 로그 레벨 (DEBUG, INFO, WARNING, ERROR)
        log_file: 로그 파일 경로 (None이면 콘솔만)
    """
    handlers = [logging.StreamHandler(sys.stdout)]
    
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding='utf-8'))
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )
    
    logger = logging.getLogger(__name__)
    logger.info(f"로깅 설정 완료 (레벨: {log_level})")


def validate_file_path(file_path: str, must_exist: bool = True) -> Path:
    """
    파일 경로를 검증합니다.
    
    Args:
        file_path: 검증할 파일 경로
        must_exist: 파일이 존재해야 하는지 여부
        
    Returns:
        Path 객체
        
    Raises:
        FileNotFoundError: 파일이 존재해야 하는데 없는 경우
        ValueError: 경로가 유효하지 않은 경우
    """
    path = Path(file_path)
    
    if must_exist and not path.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {file_path}")
    
    if must_exist and not path.is_file():
        raise ValueError(f"파일이 아닙니다: {file_path}")
    
    return path


def create_progress_bar(total: int, desc: str = "처리 중") -> tqdm:
    """
    진행률 표시줄을 생성합니다.
    
    Args:
        total: 전체 항목 수
        desc: 설명 텍스트
        
    Returns:
        tqdm 진행률 표시줄
    """
    return tqdm(total=total, desc=desc, unit="개", ncols=80)


def format_file_size(size_bytes: int) -> str:
    """
    파일 크기를 사람이 읽기 쉬운 형식으로 변환합니다.
    
    Args:
        size_bytes: 바이트 단위 파일 크기
        
    Returns:
        포맷된 문자열 (예: "10.5 MB")
    """
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"


def safe_get_attr(obj, attr_name: str, default=None):
    """
    안전하게 객체 속성을 가져옵니다.
    
    Args:
        obj: 객체
        attr_name: 속성 이름
        default: 기본값
        
    Returns:
        속성 값 또는 기본값
    """
    try:
        value = getattr(obj, attr_name, default)
        return value if value else default
    except Exception:
        return default


class MemoryOptimizer:
    """메모리 사용량을 최적화하기 위한 유틸리티"""
    
    @staticmethod
    def chunk_list(items: list, chunk_size: int):
        """
        리스트를 청크로 나눕니다.
        
        Args:
            items: 원본 리스트
            chunk_size: 청크 크기
            
        Yields:
            청크 리스트
        """
        for i in range(0, len(items), chunk_size):
            yield items[i:i + chunk_size]
    
    @staticmethod
    def estimate_memory_usage(obj) -> int:
        """
        객체의 메모리 사용량을 추정합니다 (바이트).
        
        Args:
            obj: 추정할 객체
            
        Returns:
            메모리 사용량 (바이트)
        """
        return sys.getsizeof(obj)


if __name__ == "__main__":
    # 테스트
    setup_logging("INFO")
    print("Utils 모듈 로드 완료")
