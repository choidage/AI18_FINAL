"""
구글 트렌드 수집기
SerpAPI를 통해 Google Trends 데이터를 수집합니다.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import time
import random

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

try:
    from pytrends.request import TrendReq
    PYTRENDS_AVAILABLE = True
except ImportError:
    PYTRENDS_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category
from core.utils.helpers import retry_on_failure

logger = get_logger(__name__)


class GoogleTrendsCollector:
    """구글 트렌드 수집기 (SerpAPI 사용)"""

    # 카테고리별 Google Trends 카테고리 ID 매핑
    # https://github.com/pat310/google-trends-api/wiki/Google-Trends-Categories
    CATEGORY_IDS = {
        Category.SPORTS: 20,  # Sports
        Category.ECONOMY: 7,  # Business
        Category.POLITICS: 16,  # News & Politics
        Category.ENTERTAINMENT: 3,  # Arts & Entertainment
        Category.TECHNOLOGY: 5,  # Computers & Electronics
    }

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not PYTRENDS_AVAILABLE:
            logger.warning("pytrends library not installed. Run: pip install pytrends")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

        # pytrends 초기화 (선택적)
        self.pytrends = TrendReq(hl='ko-KR', tz=540) if PYTRENDS_AVAILABLE else None

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(
        self,
        limit: int = 10,
        region: str = "KR",
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        Google Trends에서 인기 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region: 지역 코드 (KR, US, etc.)
            category: 카테고리 (선택)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info(f"Collecting trends from Google Trends (region: {region}, category: {category})...")

        try:
            # SerpAPI를 사용하여 Google Trends 데이터 수집
            params = {
                "engine": "google_trends_trending_now",
                "geo": region,
                "api_key": self.api_key
            }

            # 카테고리 ID 추가 (있는 경우)
            if category and category in self.CATEGORY_IDS:
                params["cat"] = self.CATEGORY_IDS[category]

            search = GoogleSearch(params)
            results = search.get_dict()

            # 트렌드 데이터 추출
            trending_searches = results.get("trending_searches", [])

            trend_keywords = []
            for idx, item in enumerate(trending_searches[:limit]):
                keyword = item.get("query", "")
                if not keyword:
                    continue

                # 검색량 추정 (상위일수록 높은 점수)
                traffic = item.get("search", {}).get("query", 0)
                score = self._calculate_score(idx, limit, traffic)

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="google_trends",
                    category=category,
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "region": region,
                        "traffic": traffic,
                        "articles": item.get("articles", [])
                    },
                    score_breakdown={
                        "rank_score": (limit - idx) / limit * 70,
                        "traffic_score": min(30, traffic / 10000 * 30) if traffic else 0
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Google Trends")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Google Trends: {e}")
            return []

    def collect_trends_by_category(
        self,
        category: Category,
        limit: int = 10,
        region: str = "KR"
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 트렌드 수집

        Args:
            category: 카테고리
            limit: 수집할 트렌드 수
            region: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        return self.collect_trends(limit=limit, region=region, category=category)

    def get_trending_searches(self, region: str = "KR", limit: int = 20) -> List[Dict[str, Any]]:
        """
        실시간 인기 검색어를 가져옵니다.

        Args:
            region: 지역 코드
            limit: 결과 수

        Returns:
            List[Dict[str, Any]]: 검색어 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            return []

        try:
            params = {
                "engine": "google_trends_trending_now",
                "geo": region,
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            trending_searches = results.get("trending_searches", [])[:limit]

            formatted_results = []
            for item in trending_searches:
                formatted_results.append({
                    "keyword": item.get("query", ""),
                    "search_count": item.get("search", {}).get("query", 0),
                    "articles_count": len(item.get("articles", [])),
                    "image": item.get("image", {}).get("source")
                })

            return formatted_results

        except Exception as e:
            logger.error(f"Failed to get trending searches: {e}")
            return []

    def search_interest_over_time(
        self,
        keyword: str,
        region: str = "KR",
        timeframe: str = "now 7-d"
    ) -> Dict[str, Any]:
        """
        특정 키워드의 시간별 관심도를 조회합니다.

        Args:
            keyword: 검색 키워드
            region: 지역 코드
            timeframe: 시간 범위 (예: "now 7-d", "today 1-m", "today 3-m")

        Returns:
            Dict[str, Any]: 관심도 데이터
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            return {}

        try:
            params = {
                "engine": "google_trends",
                "q": keyword,
                "geo": region,
                "data_type": "TIMESERIES",
                "date": timeframe,
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            interest_over_time = results.get("interest_over_time", {})

            return {
                "keyword": keyword,
                "timeline_data": interest_over_time.get("timeline_data", []),
                "averages": interest_over_time.get("averages", [])
            }

        except Exception as e:
            logger.error(f"Failed to get interest over time for '{keyword}': {e}")
            return {}

    def get_related_queries(self, keyword: str, region: str = "KR") -> List[str]:
        """
        관련 검색어를 가져옵니다.

        Args:
            keyword: 기준 키워드
            region: 지역 코드

        Returns:
            List[str]: 관련 검색어 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            return []

        try:
            params = {
                "engine": "google_trends",
                "q": keyword,
                "geo": region,
                "data_type": "RELATED_QUERIES",
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            related_queries = results.get("related_queries", {})
            rising = related_queries.get("rising", [])

            # 상승 중인 관련 검색어 추출
            keywords = [item.get("query", "") for item in rising if item.get("query")]

            logger.info(f"Found {len(keywords)} related queries for '{keyword}'")
            return keywords[:10]  # 상위 10개

        except Exception as e:
            logger.error(f"Failed to get related queries for '{keyword}': {e}")
            return []

    def _calculate_score(self, rank: int, total: int, traffic: int = 0) -> float:
        """
        트렌드 점수를 계산합니다.

        Args:
            rank: 순위 (0부터 시작)
            total: 전체 개수
            traffic: 검색량

        Returns:
            float: 점수 (0-100)
        """
        # 순위 기반 점수 (70%)
        rank_score = (total - rank) / total * 70

        # 트래픽 기반 점수 (30%)
        # 트래픽이 높을수록 높은 점수
        traffic_score = min(30, traffic / 10000 * 30) if traffic else 0

        return rank_score + traffic_score

