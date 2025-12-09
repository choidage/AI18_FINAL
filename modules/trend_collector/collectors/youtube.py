"""
유튜브 트렌드 수집기
YouTube Data API를 통해 인기 동영상 키워드를 수집합니다.
"""

from typing import List, Dict, Any
from datetime import datetime

try:
    from googleapiclient.discovery import build
    YOUTUBE_API_AVAILABLE = True
except ImportError:
    YOUTUBE_API_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure, extract_keywords

logger = get_logger(__name__)


class YouTubeTrendCollector:
    """유튜브 트렌드 수집기"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.YOUTUBE_API_KEY

        if not YOUTUBE_API_AVAILABLE:
            logger.warning("YouTube API library not installed. Run: pip install google-api-python-client")

        if not self.api_key:
            logger.warning("YOUTUBE_API_KEY not configured")

        self.youtube = None
        if YOUTUBE_API_AVAILABLE and self.api_key:
            try:
                self.youtube = build('youtube', 'v3', developerKey=self.api_key)
            except Exception as e:
                logger.error(f"Failed to initialize YouTube API: {e}")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10, region_code: str = "KR") -> List[TrendKeyword]:
        """
        YouTube에서 인기 동영상 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region_code: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not self.youtube:
            logger.warning("YouTube API not available, returning empty list")
            return []

        logger.info(f"Collecting trends from YouTube (region: {region_code})...")

        try:
            # 인기 동영상 조회
            request = self.youtube.videos().list(
                part="snippet,statistics",
                chart="mostPopular",
                regionCode=region_code,
                maxResults=limit * 2  # 키워드 추출을 위해 더 많이 가져옴
            )
            response = request.execute()

            # 제목과 설명에서 키워드 추출
            keywords_counter = {}
            for item in response.get("items", []):
                snippet = item.get("snippet", {})
                title = snippet.get("title", "")
                description = snippet.get("description", "")
                tags = snippet.get("tags", [])

                # 키워드 추출
                title_keywords = extract_keywords(title)
                desc_keywords = extract_keywords(description)

                # 키워드 빈도 계산
                for keyword in title_keywords + tags:
                    keywords_counter[keyword] = keywords_counter.get(keyword, 0) + 2  # 제목 가중치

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
                        "region": region_code
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from YouTube")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect YouTube trends: {e}")
            return []

    def get_popular_videos(
        self,
        region_code: str = "KR",
        category_id: str = None,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        인기 동영상 목록을 가져옵니다.

        Args:
            region_code: 지역 코드
            category_id: 카테고리 ID (선택)
            max_results: 결과 수

        Returns:
            List[Dict[str, Any]]: 동영상 리스트
        """
        if not self.youtube:
            return []

        try:
            params = {
                "part": "snippet,statistics",
                "chart": "mostPopular",
                "regionCode": region_code,
                "maxResults": max_results
            }

            if category_id:
                params["videoCategoryId"] = category_id

            request = self.youtube.videos().list(**params)
            response = request.execute()

            videos = []
            for item in response.get("items", []):
                snippet = item.get("snippet", {})
                statistics = item.get("statistics", {})

                videos.append({
                    "video_id": item.get("id"),
                    "title": snippet.get("title"),
                    "channel": snippet.get("channelTitle"),
                    "published_at": snippet.get("publishedAt"),
                    "view_count": int(statistics.get("viewCount", 0)),
                    "like_count": int(statistics.get("likeCount", 0)),
                    "comment_count": int(statistics.get("commentCount", 0)),
                    "tags": snippet.get("tags", [])
                })

            logger.info(f"Retrieved {len(videos)} popular videos")
            return videos

        except Exception as e:
            logger.error(f"Failed to get popular videos: {e}")
            return []

    def search_videos(self, keyword: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        키워드로 동영상을 검색합니다.

        Args:
            keyword: 검색 키워드
            max_results: 결과 수

        Returns:
            List[Dict[str, Any]]: 검색 결과 리스트
        """
        if not self.youtube:
            return []

        try:
            request = self.youtube.search().list(
                part="snippet",
                q=keyword,
                type="video",
                order="viewCount",
                maxResults=max_results
            )
            response = request.execute()

            videos = []
            for item in response.get("items", []):
                snippet = item.get("snippet", {})

                videos.append({
                    "video_id": item.get("id", {}).get("videoId"),
                    "title": snippet.get("title"),
                    "channel": snippet.get("channelTitle"),
                    "published_at": snippet.get("publishedAt"),
                    "description": snippet.get("description")
                })

            logger.info(f"Found {len(videos)} videos for keyword: {keyword}")
            return videos

        except Exception as e:
            logger.error(f"Failed to search videos for '{keyword}': {e}")
            return []
