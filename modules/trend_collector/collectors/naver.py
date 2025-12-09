"""
네이버 트렌드 수집기
SerpAPI Naver Search를 통해 실시간 트렌드 키워드를 수집합니다.
"""

from typing import List, Dict, Any
from datetime import datetime

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure, clean_text, extract_keywords

logger = get_logger(__name__)


class NaverTrendCollector:
    """네이버 트렌드 수집기 (SerpAPI 기반)"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10) -> List[TrendKeyword]:
        """
        네이버 트렌드 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info("Collecting trends from Naver via SerpAPI...")

        try:
            # 네이버에서 인기 키워드 검색
            # "트렌드", "인기", "뉴스" 등의 키워드로 검색하여 관련 키워드 추출
            popular_queries = ["트렌드", "인기", "실시간"]

            all_keywords = {}

            for query in popular_queries:
                search_params = {
                    "engine": "naver",
                    "query": query,
                    "where": "web",
                    "api_key": self.api_key
                }

                search = GoogleSearch(search_params)
                results = search.get_dict()

                # 웹 검색 결과에서 키워드 추출
                web_results = results.get("web_organic_results", [])[:10]

                for result in web_results:
                    title = result.get("title", "")
                    snippet = result.get("snippet", "")

                    # 키워드 추출
                    title_keywords = extract_keywords(title)
                    snippet_keywords = extract_keywords(snippet)

                    # 키워드 빈도 계산
                    for keyword in title_keywords:
                        all_keywords[keyword] = all_keywords.get(keyword, 0) + 2

                    for keyword in snippet_keywords:
                        all_keywords[keyword] = all_keywords.get(keyword, 0) + 1

            # 상위 키워드 선택
            sorted_keywords = sorted(
                all_keywords.items(),
                key=lambda x: x[1],
                reverse=True
            )[:limit]

            # TrendKeyword 객체로 변환
            trend_keywords = []
            for idx, (keyword, count) in enumerate(sorted_keywords):
                score = (limit - idx) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="naver",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "count": count,
                        "api": "serpapi"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Naver via SerpAPI")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Naver trends via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_keyword(self, keyword: str, display: int = 10, where: str = "web") -> List[Dict[str, Any]]:
        """
        네이버 검색 API를 사용하여 키워드를 검색합니다.

        Args:
            keyword: 검색 키워드
            display: 검색 결과 수
            where: 검색 타입 (web, blog, news, image, video 등)

        Returns:
            List[Dict[str, Any]]: 검색 결과 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available")
            return []

        try:
            search_params = {
                "engine": "naver",
                "query": keyword,
                "where": where,
                "api_key": self.api_key
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            # 검색 타입에 따른 결과 키 매핑
            result_keys = {
                "web": "web_organic_results",
                "blog": "blog_results",
                "news": "news_results",
                "image": "images",
                "video": "video_results"
            }

            result_key = result_keys.get(where, "web_organic_results")
            items = results.get(result_key, [])[:display]

            # 결과 정리
            search_results = []
            for item in items:
                result_data = {
                    "title": clean_text(item.get("title", "")),
                    "link": item.get("link", ""),
                    "snippet": clean_text(item.get("snippet", "")),
                }

                # 타입별 추가 필드
                if where == "blog":
                    result_data["blogger"] = item.get("blogger", {}).get("name", "")
                    result_data["date"] = item.get("date", "")
                elif where == "news":
                    result_data["source"] = item.get("source", "")
                    result_data["date"] = item.get("date", "")
                elif where == "video":
                    result_data["channel"] = item.get("channel", "")
                    result_data["duration"] = item.get("duration", "")

                search_results.append(result_data)

            logger.info(f"Found {len(search_results)} {where} results for keyword '{keyword}' via SerpAPI")
            return search_results

        except Exception as e:
            logger.error(f"Naver search failed for '{keyword}' via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_blog(self, keyword: str, display: int = 10) -> List[Dict[str, Any]]:
        """
        네이버 블로그 검색

        Args:
            keyword: 검색 키워드
            display: 결과 수

        Returns:
            List[Dict[str, Any]]: 블로그 검색 결과
        """
        return self.search_keyword(keyword, display, where="blog")

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_news(self, keyword: str, display: int = 10) -> List[Dict[str, Any]]:
        """
        네이버 뉴스 검색

        Args:
            keyword: 검색 키워드
            display: 결과 수

        Returns:
            List[Dict[str, Any]]: 뉴스 검색 결과
        """
        return self.search_keyword(keyword, display, where="news")

    def get_keyword_popularity(self, keyword: str) -> float:
        """
        키워드의 인기도를 계산합니다.

        Args:
            keyword: 키워드

        Returns:
            float: 인기도 점수 (0-100)
        """
        # 검색 결과 수를 기반으로 인기도 계산
        web_results = self.search_keyword(keyword, display=10, where="web")
        blog_results = self.search_blog(keyword, display=10)
        news_results = self.search_news(keyword, display=10)

        # 각 채널별 가중치 적용
        total_score = (
            len(web_results) * 1.0 +
            len(blog_results) * 0.8 +
            len(news_results) * 1.2
        )

        # 정규화 (0-100)
        popularity = min(100, (total_score / 30) * 100)

        return popularity

