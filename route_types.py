from typing import Dict, Set, Any


class RouteStat:
    """각 라우트 (엔드포인트)별 통계를 저장하는 클래스"""

    def __init__(self, full_url: str = ""):
        self.count: int = 0
        self.params: Set[str] = set()
        self.example_url: str = full_url


# 경로 접두사 -> 엔드포인트 -> 통계
PathMap = Dict[str, Dict[str, RouteStat]]
