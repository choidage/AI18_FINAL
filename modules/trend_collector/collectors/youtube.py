"""
유튜브 트렌드 수집기
YouTube Data API v3를 사용하여 인기 동영상 키워드를 수집합니다.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime

try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    YOUTUBE_API_AVAILABLE = True
except ImportError:
    YOUTUBE_API_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category
from core.utils.helpers import retry_on_failure, extract_keywords

logger = get_logger(__name__)


class YouTubeTrendCollector:
    """유튜브 트렌드 수집기 (YouTube Data API v3 사용)"""

    # 카테고리별 YouTube 카테고리 ID 매핑
    # 참고: https://mixedanalytics.com/blog/list-of-youtube-video-category-ids/
    CATEGORY_IDS = {
        Category.SPORTS: "17",  # Sports
        Category.ECONOMY: "25",  # News & Politics (경제 뉴스)
        Category.POLITICS: "25",  # News & Politics
        Category.ENTERTAINMENT: "24",  # Entertainment
        Category.TECHNOLOGY: "28",  # Science & Technology
    }

    # 카테고리별 검색 키워드
    CATEGORY_KEYWORDS = {
        Category.SPORTS: ["스포츠", "야구", "축구", "sports", "baseball", "soccer"],
        Category.ECONOMY: ["경제", "주식", "부동산", "economy", "stock", "business"],
        Category.POLITICS: ["정치", "뉴스", "politics", "news"],
        Category.ENTERTAINMENT: ["연예", "영화", "드라마", "entertainment", "movie", "drama"],
        Category.TECHNOLOGY: ["기술", "IT", "스마트폰", "technology", "tech", "smartphone"],
    }

    def __init__(self):
        """초기화"""
        self.api_key = settings.YOUTUBE_API_KEY

        if not YOUTUBE_API_AVAILABLE:
            logger.warning("Google API client library not installed. Run: pip install google-api-python-client")
            self.youtube = None
        elif not self.api_key:
            logger.warning("YOUTUBE_API_KEY not configured")
            self.youtube = None
        else:
            try:
                self.youtube = build('youtube', 'v3', developerKey=self.api_key)
            except Exception as e:
                logger.error(f"Failed to initialize YouTube API client: {e}")
                self.youtube = None

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(
        self,
        limit: int = 10,
        region_code: str = "KR",
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        YouTube에서 인기 동영상 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region_code: 지역 코드 (KR, US 등)
            category: 카테고리 (선택)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not YOUTUBE_API_AVAILABLE or not self.youtube:
            logger.warning("YouTube API not available, returning empty list")
            return []

        logger.info(f"Collecting trends from YouTube (region: {region_code}, category: {category})...")

        try:
            # 카테고리 ID 추출
            video_category_id = None
            if category and category in self.CATEGORY_IDS:
                video_category_id = self.CATEGORY_IDS[category]

            # YouTube API - 인기 동영상 조회
            request_params = {
                'part': 'snippet,statistics',
                'chart': 'mostPopular',
                'regionCode': region_code,
                'maxResults': min(50, limit * 3)  # 키워드 추출을 위해 더 많이 가져옴
            }

            if video_category_id:
                request_params['videoCategoryId'] = video_category_id

            request = self.youtube.videos().list(**request_params)
            response = request.execute()

            video_results = response.get('items', [])

            if not video_results:
                logger.warning("No video results found")
                return []

            # 제목, 채널명, 태그에서 키워드 추출
            keywords_counter = {}
            for video in video_results:
                snippet = video.get('snippet', {})
                title = snippet.get('title', '')
                channel = snippet.get('channelTitle', '')
                description = snippet.get('description', '')
                tags = snippet.get('tags', [])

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

                # 태그도 추가
                for tag in tags:
                    tag_keywords = extract_keywords(tag)
                    for keyword in tag_keywords:
                        keywords_counter[keyword] = keywords_counter.get(keyword, 0) + 2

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
                    category=category,
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "count": count,
                        "region": region_code,
                    },
                    score_breakdown={
                        "rank_score": (limit - idx) / limit * 70,
                        "count_score": min(30, count / 10 * 30)
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from YouTube")
            return trend_keywords

        except HttpError as e:
            logger.error(f"YouTube API error: {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to collect YouTube trends: {e}")
            return []

    def collect_trends_by_category(
        self,
        category: Category,
        limit: int = 10,
        region_code: str = "KR"
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 YouTube 트렌드 수집

        Args:
            category: 카테고리
            limit: 수집할 트렌드 수
            region_code: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        return self.collect_trends(limit=limit, region_code=region_code, category=category)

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
        if not YOUTUBE_API_AVAILABLE or not self.youtube:
            logger.warning("YouTube API not available")
            return []

        try:
            request = self.youtube.search().list(
                part='snippet',
                q=keyword,
                type='video',
                regionCode=region_code,
                maxResults=max_results,
                order='viewCount'  # 조회수 순
            )
            response = request.execute()

            video_results = response.get('items', [])

            videos = []
            for item in video_results:
                snippet = item.get('snippet', {})
                video_id = item.get('id', {}).get('videoId')

                videos.append({
                    "video_id": video_id,
                    "title": snippet.get('title'),
                    "channel": snippet.get('channelTitle'),
                    "channel_id": snippet.get('channelId'),
                    "published_at": snippet.get('publishedAt'),
                    "description": snippet.get('description'),
                    "thumbnail": snippet.get('thumbnails', {}).get('high', {}).get('url')
                })

            logger.info(f"Found {len(videos)} videos for keyword '{keyword}'")
            return videos

        except HttpError as e:
            logger.error(f"YouTube API error while searching for '{keyword}': {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to search videos for '{keyword}': {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def get_popular_videos(
        self,
        region_code: str = "KR",
        category: Optional[Category] = None,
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
        if not YOUTUBE_API_AVAILABLE or not self.youtube:
            return []

        try:
            request_params = {
                'part': 'snippet,statistics',
                'chart': 'mostPopular',
                'regionCode': region_code,
                'maxResults': max_results
            }

            if category and category in self.CATEGORY_IDS:
                request_params['videoCategoryId'] = self.CATEGORY_IDS[category]

            request = self.youtube.videos().list(**request_params)
            response = request.execute()

            video_results = response.get('items', [])

            videos = []
            for item in video_results:
                snippet = item.get('snippet', {})
                statistics = item.get('statistics', {})

                videos.append({
                    "video_id": item.get('id'),
                    "title": snippet.get('title'),
                    "channel": snippet.get('channelTitle'),
                    "channel_id": snippet.get('channelId'),
                    "published_at": snippet.get('publishedAt'),
                    "description": snippet.get('description'),
                    "thumbnail": snippet.get('thumbnails', {}).get('high', {}).get('url'),
                    "view_count": statistics.get('viewCount'),
                    "like_count": statistics.get('likeCount'),
                    "comment_count": statistics.get('commentCount')
                })

            logger.info(f"Found {len(videos)} popular videos")
            return videos

        except HttpError as e:
            logger.error(f"YouTube API error: {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to get popular videos: {e}")
            return []
