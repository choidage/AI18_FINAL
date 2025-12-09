"""
Daum 실시간 검색어 크롤러
Daum 포털에서 실시간 검색어를 크롤링합니다.

⚠️ 주의: 개인 용도로만 사용하세요.
"""

from typing import List
from datetime import datetime
import time
import random

try:
    import requests
    from bs4 import BeautifulSoup
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure

logger = get_logger(__name__)


class DaumRealtimeCollector:
    """Daum 실시간 검색어 크롤러"""

    def __init__(self):
        """초기화"""
        if not REQUESTS_AVAILABLE:
            logger.warning("requests or beautifulsoup4 not installed")

        # 사람처럼 보이기 위한 User-Agent
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none"
        }

        self.session = requests.Session() if REQUESTS_AVAILABLE else None

    def _human_delay(self, min_sec: float = 1.0, max_sec: float = 3.0):
        """
        사람처럼 랜덤 딜레이를 추가합니다.

        Args:
            min_sec: 최소 딜레이 (초)
            max_sec: 최대 딜레이 (초)
        """
        delay = random.uniform(min_sec, max_sec)
        logger.debug(f"Human delay: {delay:.2f}s")
        time.sleep(delay)

    @retry_on_failure(max_retries=3, delay=2.0)
    def collect_trends(self, limit: int = 20) -> List[TrendKeyword]:
        """
        Daum 실시간 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            logger.warning("requests not available, returning empty list")
            return []

        logger.info("Collecting realtime trends from Daum...")

        try:
            # Daum 실시간 검색어 페이지
            url = "https://www.daum.net/"

            # 사람처럼 천천히 접근
            self._human_delay(1.5, 3.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # Daum 메인 페이지의 실시간 검색어 추출
            # CSS 선택자는 Daum 페이지 구조에 따라 변경될 수 있음
            keywords_elements = soup.select('.rank_cont .link_issue')

            if not keywords_elements:
                # 대체 선택자 시도
                keywords_elements = soup.select('.realtime_part .link_favorsch')

            if not keywords_elements:
                logger.warning("Could not find Daum realtime keywords elements")
                return []

            trend_keywords = []
            for idx, element in enumerate(keywords_elements[:limit], 1):
                keyword = element.get_text(strip=True)

                if not keyword:
                    continue

                # 점수 계산 (순위 기반)
                score = (limit - idx + 1) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="daum_realtime",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx,
                        "type": "realtime"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} realtime trends from Daum")
            return trend_keywords

        except requests.RequestException as e:
            logger.error(f"Failed to collect Daum realtime trends: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error collecting Daum trends: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=2.0)
    def get_news_keywords(self, limit: int = 10) -> List[TrendKeyword]:
        """
        Daum 뉴스 인기 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            return []

        try:
            url = "https://news.daum.net/"

            self._human_delay(1.0, 2.5)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # 뉴스 인기 키워드 추출
            keywords_elements = soup.select('.rank_news .link_txt')

            trend_keywords = []
            for idx, element in enumerate(keywords_elements[:limit], 1):
                keyword = element.get_text(strip=True)

                if not keyword:
                    continue

                score = (limit - idx + 1) / limit * 80  # 뉴스는 약간 낮은 점수

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="daum_news",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx,
                        "type": "news"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} news keywords from Daum")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to get Daum news keywords: {e}")
            return []

    def get_combined_trends(self, limit: int = 20) -> List[TrendKeyword]:
        """
        실시간 검색어와 뉴스 키워드를 통합하여 반환합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        realtime = self.collect_trends(limit=limit)

        # 뉴스 키워드도 추가
        self._human_delay(2.0, 4.0)  # 페이지 간 이동 딜레이

        news = self.get_news_keywords(limit=limit // 2)

        # 중복 제거하며 통합
        combined = {}
        for trend in realtime + news:
            if trend.keyword not in combined:
                combined[trend.keyword] = trend
            else:
                # 이미 있으면 더 높은 점수 유지
                if trend.score > combined[trend.keyword].score:
                    combined[trend.keyword] = trend

        return list(combined.values())[:limit]
