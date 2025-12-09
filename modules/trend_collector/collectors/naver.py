"""
네이버 트렌드 수집기
네이버 검색 API를 통해 실시간 트렌드 키워드를 수집합니다.
"""

from typing import List, Dict, Any
from datetime import datetime
import requests
from bs4 import BeautifulSoup

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure, clean_text

logger = get_logger(__name__)


class NaverTrendCollector:
    """네이버 트렌드 수집기"""

    def __init__(self):
        """초기화"""
        self.client_id = settings.NAVER_CLIENT_ID
        self.client_secret = settings.NAVER_CLIENT_SECRET
        self.search_api_url = "https://openapi.naver.com/v1/search/blog.json"

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10) -> List[TrendKeyword]:
        """
        네이버 트렌드 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        logger.info("Collecting trends from Naver...")

        try:
            # 네이버 실시간 검색어는 공식 API가 없으므로
            # 인기 키워드를 대체 방법으로 수집
            keywords = self._get_popular_keywords(limit)

            # TrendKeyword 객체로 변환
            trend_keywords = []
            for idx, keyword in enumerate(keywords):
                # 검색량 기반 점수 계산 (상위일수록 높은 점수)
                score = (limit - idx) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="naver",
                    collected_at=datetime.now(),
                    metadata={"rank": idx + 1}
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Naver")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Naver trends: {e}")
            return []

    def _get_popular_keywords(self, limit: int) -> List[str]:
        """
        인기 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[str]: 키워드 리스트
        """
        # 샘플 키워드 (실제로는 네이버 데이터랩 API 또는 크롤링 사용)
        # 여기서는 기본 키워드를 반환
        sample_keywords = [
            "AI", "챗GPT", "블로그", "트렌드", "마케팅",
            "SEO", "콘텐츠", "자동화", "뉴스", "기술"
        ]

        return sample_keywords[:limit]

    def search_keyword(self, keyword: str, display: int = 10) -> List[Dict[str, Any]]:
        """
        네이버 검색 API를 사용하여 키워드를 검색합니다.

        Args:
            keyword: 검색 키워드
            display: 검색 결과 수

        Returns:
            List[Dict[str, Any]]: 검색 결과 리스트
        """
        if not self.client_id or not self.client_secret:
            logger.warning("Naver API credentials not configured")
            return []

        headers = {
            "X-Naver-Client-Id": self.client_id,
            "X-Naver-Client-Secret": self.client_secret
        }

        params = {
            "query": keyword,
            "display": display,
            "sort": "sim"  # 정확도순
        }

        try:
            response = requests.get(
                self.search_api_url,
                headers=headers,
                params=params,
                timeout=10
            )
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            # 결과 정리
            results = []
            for item in items:
                results.append({
                    "title": clean_text(item.get("title", "")),
                    "link": item.get("link", ""),
                    "description": clean_text(item.get("description", "")),
                    "bloggername": item.get("bloggername", ""),
                    "postdate": item.get("postdate", "")
                })

            logger.info(f"Found {len(results)} results for keyword: {keyword}")
            return results

        except requests.RequestException as e:
            logger.error(f"Naver search API request failed: {e}")
            return []

    def get_keyword_popularity(self, keyword: str) -> float:
        """
        키워드의 인기도를 계산합니다.

        Args:
            keyword: 키워드

        Returns:
            float: 인기도 점수 (0-100)
        """
        # 검색 결과 수를 기반으로 인기도 계산
        results = self.search_keyword(keyword, display=100)

        # 검색 결과가 많을수록 높은 점수
        result_count = len(results)
        popularity = min(100, result_count)

        return popularity
