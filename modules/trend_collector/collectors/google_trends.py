"""
구글 트렌드 수집기
pytrends 공식 라이브러리를 사용하여 Google Trends 데이터를 수집합니다.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import time
import random

try:
    from pytrends.request import TrendReq
    PYTRENDS_AVAILABLE = True
except ImportError:
    PYTRENDS_AVAILABLE = False

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category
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
    """구글 트렌드 수집기 (pytrends 공식 라이브러리 사용)"""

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
        if not PYTRENDS_AVAILABLE:
            logger.warning("pytrends library not installed. Run: pip install pytrends")
            self.pytrends = None
        else:
            # pytrends 초기화
            self.pytrends = TrendReq(hl='ko-KR', tz=540)

    @retry_on_failure(max_retries=3, delay=2.0)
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
        if not PYTRENDS_AVAILABLE or not self.pytrends:
            logger.warning("pytrends not available, returning empty list")
            return []

        logger.info(f"Collecting trends from Google Trends (region: {region}, category: {category})...")

        try:
            # 실시간 트렌드 데이터 수집
            trend_keywords = []

            # 1. 실시간 검색 트렌드 (Trending Searches)
            trending_searches_df = self.pytrends.trending_searches(pn=region.lower())

            if not trending_searches_df.empty:
                for idx, keyword in enumerate(trending_searches_df[0].head(limit).tolist()):
                    # 카테고리 필터링 (있는 경우)
                    if category:
                        # 키워드 관심도 조회로 카테고리 확인
                        time.sleep(random.uniform(0.5, 1.5))  # Rate limiting

                    score = (limit - idx) / limit * 100

                    trend = TrendKeyword(
                        keyword=keyword,
                        score=score,
                        source="google_trends",
                        category=category,
                        collected_at=datetime.now(),
                        metadata={
                            "rank": idx + 1,
                            "region": region,
                        },
                        score_breakdown={
                            "rank_score": score,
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
        if not PYTRENDS_AVAILABLE or not self.pytrends:
            return []

        try:
            trending_searches_df = self.pytrends.trending_searches(pn=region.lower())

            if trending_searches_df.empty:
                return []

            formatted_results = []
            for keyword in trending_searches_df[0].head(limit).tolist():
                formatted_results.append({
                    "keyword": keyword,
                })

            return formatted_results

        except Exception as e:
            logger.error(f"Failed to get trending searches: {e}")
            return []

    def search_interest_over_time(
        self,
        keyword: str,
        region: str = "KR",
        timeframe: str = "now 7-d",
        category: Optional[Category] = None
    ) -> Dict[str, Any]:
        """
        특정 키워드의 시간별 관심도를 조회합니다.

        Args:
            keyword: 검색 키워드
            region: 지역 코드
            timeframe: 시간 범위 (예: "now 7-d", "today 1-m", "today 3-m")
            category: 카테고리 (선택)

        Returns:
            Dict[str, Any]: 관심도 데이터
        """
        if not PYTRENDS_AVAILABLE or not self.pytrends:
            return {}

        try:
            # 카테고리 ID 추출
            cat = 0
            if category and category in self.CATEGORY_IDS:
                cat = self.CATEGORY_IDS[category]

            # Build payload
            self.pytrends.build_payload(
                [keyword],
                cat=cat,
                timeframe=timeframe,
                geo=region
            )

            # Get interest over time
            interest_over_time_df = self.pytrends.interest_over_time()

            if interest_over_time_df.empty:
                return {}

            # Convert to list of dicts
            timeline_data = []
            for timestamp, row in interest_over_time_df.iterrows():
                timeline_data.append({
                    "time": timestamp.isoformat(),
                    "value": int(row[keyword]) if keyword in row else 0
                })

            return {
                "keyword": keyword,
                "timeline_data": timeline_data,
                "average": interest_over_time_df[keyword].mean() if keyword in interest_over_time_df else 0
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
        if not PYTRENDS_AVAILABLE or not self.pytrends:
            return []

        try:
            # Build payload
            self.pytrends.build_payload([keyword], timeframe='now 7-d', geo=region)

            # Get related queries
            related_queries_dict = self.pytrends.related_queries()

            if not related_queries_dict or keyword not in related_queries_dict:
                return []

            # Extract rising queries
            rising_df = related_queries_dict[keyword].get('rising')

            if rising_df is None or rising_df.empty:
                # Fallback to top queries
                top_df = related_queries_dict[keyword].get('top')
                if top_df is None or top_df.empty:
                    return []
                keywords = top_df['query'].head(10).tolist()
            else:
                keywords = rising_df['query'].head(10).tolist()

            logger.info(f"Found {len(keywords)} related queries for '{keyword}'")
            return keywords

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
