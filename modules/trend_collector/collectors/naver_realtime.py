"""
네이버 실시간 검색어 크롤러
네이버 데이터랩에서 실시간 검색어를 크롤링합니다.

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


class NaverRealtimeCollector:
    """네이버 실시간 검색어 크롤러"""

    def __init__(self):
        """초기화"""
        if not REQUESTS_AVAILABLE:
            logger.warning("requests or beautifulsoup4 not installed")

        # 사람처럼 보이기 위한 User-Agent
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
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
        네이버 실시간 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            logger.warning("requests not available, returning empty list")
            return []

        logger.info("Collecting realtime trends from Naver...")

        try:
            # 네이버 데이터랩 실시간 검색어 API
            # (공식 API는 아니지만 공개된 엔드포인트)
            url = "https://datalab.naver.com/keyword/realtimeList.naver?where=main"

            # 사람처럼 천천히 접근
            self._human_delay(1.0, 2.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            # JSON 응답 파싱
            data = response.json()

            keywords_data = data.get("results", [])
            if not keywords_data:
                # 대체: HTML 파싱 시도
                return self._parse_html_fallback()

            trend_keywords = []
            for item in keywords_data[:limit]:
                rank = item.get("rank", 0)
                keyword = item.get("keyword", "")

                if not keyword:
                    continue

                # 점수 계산 (순위 기반)
                score = (limit - rank + 1) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="naver_realtime",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": rank,
                        "type": "realtime"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} realtime trends from Naver")
            return trend_keywords

        except requests.RequestException as e:
            logger.error(f"Failed to collect Naver realtime trends: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error collecting Naver trends: {e}")
            return []

    def _parse_html_fallback(self) -> List[TrendKeyword]:
        """
        HTML 파싱 대체 방법

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        try:
            # 네이버 메인 페이지에서 실시간 검색어 크롤링
            url = "https://www.naver.com/"

            self._human_delay(1.0, 2.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # 실시간 검색어 영역 찾기 (네이버 메인의 구조에 따라 변경 가능)
            # 참고: 네이버가 실시간 검색어 서비스를 종료했으므로
            # 이 부분은 작동하지 않을 수 있습니다.

            logger.warning("Naver realtime search service may not be available")
            return []

        except Exception as e:
            logger.error(f"HTML fallback failed: {e}")
            return []

    def get_shopping_keywords(self, limit: int = 20) -> List[TrendKeyword]:
        """
        네이버 쇼핑 인기 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            return []

        try:
            url = "https://search.shopping.naver.com/search/all"

            self._human_delay(1.0, 2.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # 인기 검색어 추출 (HTML 구조에 따라 수정 필요)
            keywords = []

            # 실제 구현은 네이버 쇼핑 페이지 구조 분석 후 작성
            logger.warning("Shopping keywords extraction not fully implemented")

            return keywords

        except Exception as e:
            logger.error(f"Failed to get shopping keywords: {e}")
            return []
