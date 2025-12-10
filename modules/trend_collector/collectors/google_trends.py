"""
구글 트렌드 수집기
SerpAPI를 통해 Google Trends 데이터를 수집합니다.
"""

from typing import List, Dict, Any
from datetime import datetime
import time
import random

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure

logger = get_logger(__name__)

# Google Trends 카테고리 코드
# https://serpapi.com/google-trends-categories
CATEGORY_CODES = {
    "스포츠": 20,
    "경제": 12,
    "정치": 16,
    "연예": 3,
    "기술": 13
}

# 카테고리별 검색 키워드
CATEGORY_KEYWORDS = {
    "스포츠": "스포츠 뉴스",
    "경제": "경제 금융 뉴스",
    "정치": "정치 뉴스",
    "연예": "연예 엔터테인먼트 뉴스",
    "기술": "IT 기술 뉴스"
}

CATEGORY_NAMES = {
    "스포츠": "Sports",
    "경제": "Business & Finance",
    "정치": "Law & Government",
    "연예": "Entertainment",
    "기술": "Technology"
}


class GoogleTrendsCollector:
    """구글 트렌드 수집기 (SerpAPI 사용)"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10, region: str = "KR") -> List[TrendKeyword]:
        """
        Google Trends에서 인기 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region: 지역 코드 (KR, US, etc.)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info(f"Collecting trends from Google Trends (region: {region})...")

        try:
            # SerpAPI를 사용하여 Google Trends 데이터 수집
            params = {
                "engine": "google_trends_trending_now",
                "geo": region,
                "api_key": self.api_key
            }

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
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "region": region,
                        "traffic": traffic,
                        "articles": item.get("articles", [])
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Google Trends")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Google Trends: {e}")
            return []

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

    @retry_on_failure(max_retries=3, delay=1.0)
    def get_category_trends(
        self,
        category: str,
        limit: int = 10,
        region: str = "KR"
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 트렌드를 Google 검색에서 수집합니다.

        Args:
            category: 카테고리 이름 (스포츠, 경제, 정치, 연예, 기술)
            limit: 수집할 키워드 수
            region: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        search_keyword = CATEGORY_KEYWORDS.get(category)
        if search_keyword is None:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Collecting {category} trends from Google Search (keyword={search_keyword}, region={region})...")

        try:
            # Google 검색으로 카테고리 관련 뉴스/트렌드 검색
            params = {
                "engine": "google",
                "q": search_keyword,
                "gl": region.lower(),
                "hl": "ko",
                "tbm": "nws",  # 뉴스 검색
                "num": limit * 2,  # 더 많이 가져와서 필터링
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            # 뉴스 결과에서 키워드 추출
            news_results = results.get("news_results", [])
            
            trend_keywords = []
            seen_keywords = set()
            
            for idx, item in enumerate(news_results):
                # 제목에서 주요 키워드 추출
                title = item.get("title", "")
                if not title:
                    continue
                
                # 제목을 키워드로 사용 (너무 긴 경우 축약)
                keyword = title[:50] if len(title) > 50 else title
                
                # 중복 제거
                if keyword.lower() in seen_keywords:
                    continue
                seen_keywords.add(keyword.lower())
                
                score = self._calculate_score(len(trend_keywords), limit)

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="google_category",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": len(trend_keywords) + 1,
                        "category": category,
                        "search_keyword": search_keyword,
                        "region": region,
                        "source_url": item.get("link", ""),
                        "snippet": item.get("snippet", "")[:100] if item.get("snippet") else ""
                    }
                )
                trend_keywords.append(trend)
                
                if len(trend_keywords) >= limit:
                    break

            logger.info(f"Collected {len(trend_keywords)} {category} trends from Google")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect {category} trends from Google: {e}")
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

