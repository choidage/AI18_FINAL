"""
유튜브 트렌드 수집기
SerpAPI YouTube Search를 통해 인기 동영상 키워드를 수집합니다.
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
from core.utils.helpers import retry_on_failure, extract_keywords

logger = get_logger(__name__)


class YouTubeTrendCollector:
    """유튜브 트렌드 수집기 (SerpAPI 기반)"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10, region_code: str = "KR") -> List[TrendKeyword]:
        """
        YouTube에서 인기 동영상 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region_code: 지역 코드 (KR, US 등)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info(f"Collecting trends from YouTube via SerpAPI (region: {region_code})...")

        try:
            # SerpAPI YouTube Search - 인기 동영상 검색
            # 한국 트렌드의 경우 "인기 동영상" 또는 "trending"으로 검색
            search_params = {
                "engine": "youtube",
                "search_query": "trending" if region_code != "KR" else "인기",
                "gl": region_code.lower(),  # 지역 코드
                "api_key": self.api_key
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            # 동영상 결과에서 키워드 추출
            video_results = results.get("video_results", [])
            if not video_results:
                logger.warning("No video results found")
                return []

            # 제목, 채널명, 설명에서 키워드 추출
            keywords_counter = {}
            for video in video_results[:limit * 2]:
                title = video.get("title", "")
                channel = video.get("channel", {}).get("name", "")
                description = video.get("description", "")

                # 키워드 추출
                title_keywords = extract_keywords(title)
                channel_keywords = extract_keywords(channel)
                desc_keywords = extract_keywords(description)

                # 키워드 빈도 계산 (제목에 더 높은 가중치)
                for keyword in title_keywords:
                    keywords_counter[keyword] = keywords_counter.get(keyword, 0) + 3

                for keyword in channel_keywords:
                    keywords_counter[keyword] = keywords_counter.get(keyword, 0) + 2

                for keyword in desc_keywords:
                    keywords_counter[keyword] = keywords_counter.get(keyword, 0) + 1

            # 상위 키워드 선택
            sorted_keywords = sorted(
                keywords_counter.items(),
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
                    source="youtube",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "count": count,
                        "region": region_code,
                        "api": "serpapi"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from YouTube via SerpAPI")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect YouTube trends via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_videos(self, keyword: str, max_results: int = 10, region_code: str = "KR") -> List[Dict[str, Any]]:
        """
        키워드로 동영상을 검색합니다.

        Args:
            keyword: 검색 키워드
            max_results: 결과 수
            region_code: 지역 코드

        Returns:
            List[Dict[str, Any]]: 검색 결과 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available")
            return []

        try:
            search_params = {
                "engine": "youtube",
                "search_query": keyword,
                "gl": region_code.lower(),
                "api_key": self.api_key
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            video_results = results.get("video_results", [])[:max_results]

            videos = []
            for video in video_results:
                videos.append({
                    "video_id": video.get("link", "").split("v=")[-1] if "v=" in video.get("link", "") else None,
                    "title": video.get("title"),
                    "channel": video.get("channel", {}).get("name"),
                    "channel_link": video.get("channel", {}).get("link"),
                    "published_date": video.get("published_date"),
                    "views": video.get("views"),
                    "length": video.get("length"),
                    "description": video.get("description"),
                    "thumbnail": video.get("thumbnail", {}).get("static") if video.get("thumbnail") else None
                })

            logger.info(f"Found {len(videos)} videos for keyword '{keyword}' via SerpAPI")
            return videos

        except Exception as e:
            logger.error(f"Failed to search videos for '{keyword}' via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def get_popular_videos(
        self,
        region_code: str = "KR",
        category: str = None,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        인기 동영상 목록을 가져옵니다.

        Args:
            region_code: 지역 코드
            category: 카테고리 (선택)
            max_results: 결과 수

        Returns:
            List[Dict[str, Any]]: 동영상 리스트
        """
        # 카테고리별 검색어
        search_query = "trending"
        if region_code == "KR":
            search_query = "인기"
            if category:
                search_query = f"{category} 인기"

        return self.search_videos(search_query, max_results, region_code)

