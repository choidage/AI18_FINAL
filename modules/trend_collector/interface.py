"""
트렌드 수집 모듈 인터페이스
메인 워크플로우와 연결하기 위한 외부 API를 제공합니다.
"""

from typing import List, Dict, Any, Optional

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category

from modules.trend_collector.service import TrendCollectorService

logger = get_logger(__name__)


def collect_trends(
    limit: int = 10,
    save_to_db: bool = True,
    min_source_count: int = 1,
    region: str = "KR",
    use_realtime: bool = True,  # 기본값을 True로 변경 - 실시간 검색어 모드
    use_official_apis: bool = True,  # 공식 API 사용 여부
    category: Optional[Category] = None  # 카테고리 (선택)
) -> List[TrendKeyword]:
    """
    트렌드를 수집합니다.

    Args:
        limit: 수집할 트렌드 수
        save_to_db: DB 저장 여부
        min_source_count: 최소 소스 개수 (여러 소스에서 나온 키워드만 선택)
        region: 지역 코드
        use_realtime: 실시간 인기 검색어 수집 모드 (기본값: True)
            - True: 포털 제공 실시간 검색어 (Google Trending Now, 네이버/Daum 실시간, YouTube 인기차트)
            - False: 검색 기반 트렌드 (Google/Naver 검색 결과, YouTube)
        use_official_apis: 공식 API 사용 여부 (기본값: True)
            - True: 네이버 데이터랩, YouTube Data API v3 등 공식 API 사용
            - False: 크롤링만 사용
        category: 카테고리 (선택) - None이면 전체, 지정하면 해당 카테고리만

    Returns:
        List[TrendKeyword]: 수집된 트렌드 리스트

    Example:
        >>> # 실시간 인기 검색어만 수집 (기본)
        >>> trends = collect_trends(limit=10)
        >>> for trend in trends:
        ...     print(f"{trend.keyword}: {trend.score}")

        >>> # 스포츠 카테고리만 수집
        >>> from core.schemas.models import Category
        >>> sports_trends = collect_trends(limit=10, category=Category.SPORTS)
    """
    service = TrendCollectorService(use_realtime=use_realtime, use_official_apis=use_official_apis)
    return service.run(
        limit=limit,
        save_to_db=save_to_db,
        min_source_count=min_source_count,
        region=region,
        category=category
    )


def get_trends_by_source(
    source: str,
    limit: int = 10,
    region: str = "KR"
) -> List[TrendKeyword]:
    """
    특정 소스에서만 트렌드를 수집합니다.

    Args:
        source: 소스 이름
            - 검색 기반: naver, google_trends, youtube
            - 실시간: google_trending_now, naver_realtime, daum_realtime
        limit: 수집할 트렌드 수
        region: 지역 코드

    Returns:
        List[TrendKeyword]: 트렌드 리스트

    Example:
        >>> trends = get_trends_by_source(source="naver_realtime", limit=20)
    """
    # Realtime sources require use_realtime=True
    use_realtime = source in ["google_trending_now", "naver_realtime", "daum_realtime"]
    service = TrendCollectorService(use_realtime=use_realtime)

    if source == "naver":
        return service.naver_collector.collect_trends(limit=limit)
    elif source == "google_trends":
        return service.google_collector.collect_trends(limit=limit, region=region)
    elif source == "google_trending_now":
        return service.google_collector.get_trending_searches(limit=limit, region=region)
    elif source == "youtube":
        return service.youtube_collector.collect_trends(limit=limit, region_code=region)
    elif source == "naver_realtime":
        return service.naver_realtime_collector.collect_trends(limit=limit)
    elif source == "daum_realtime":
        return service.daum_realtime_collector.collect_trends(limit=limit)
    else:
        logger.error(f"Unknown source: {source}")
        return []


def get_stored_trends(
    limit: int = 10,
    source: str = None,
    days: int = 1
) -> List[TrendKeyword]:
    """
    저장된 트렌드를 조회합니다.

    Args:
        limit: 조회할 개수
        source: 소스 필터 (선택)
        days: 조회할 일수

    Returns:
        List[TrendKeyword]: 트렌드 리스트

    Example:
        >>> trends = get_stored_trends(limit=20, days=7)
    """
    service = TrendCollectorService()
    return service.get_trends_from_db(
        limit=limit,
        source=source,
        days=days
    )


def get_trend_statistics(trends: List[TrendKeyword]) -> Dict[str, Any]:
    """
    트렌드 통계를 조회합니다.

    Args:
        trends: 트렌드 리스트

    Returns:
        Dict[str, Any]: 통계 정보

    Example:
        >>> trends = collect_trends()
        >>> stats = get_trend_statistics(trends)
        >>> print(stats["total_keywords"])
    """
    service = TrendCollectorService()
    return service.score_calculator.get_keyword_statistics(trends)


# 편의 함수
def quick_collect(limit: int = 5) -> List[TrendKeyword]:
    """
    빠르게 상위 실시간 검색어를 수집합니다 (출처 포함).

    Args:
        limit: 수집할 키워드 수

    Returns:
        List[TrendKeyword]: 트렌드 객체 리스트 (keyword, source, score 포함)

    Example:
        >>> trends = quick_collect(limit=5)
        >>> for trend in trends:
        ...     print(f"{trend.source}: {trend.keyword}")
    """
    # 실시간 검색어 모드로 수집 (use_realtime=True는 기본값)
    trends = collect_trends(limit=limit, save_to_db=False, min_source_count=1)
    return trends

