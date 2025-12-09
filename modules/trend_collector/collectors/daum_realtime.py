"""
Daum 실시간 검색어 크롤러
Daum 연예 TOP 키워드에서 실시간 검색어를 크롤링합니다.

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
    """Daum 실시간 검색어 크롤러 (연예 TOP 키워드)"""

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
        Daum 연예 TOP 키워드에서 실시간 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            logger.warning("requests not available, returning empty list")
            return []

        logger.info("Collecting realtime trends from Daum Entertainment...")

        try:
            # Daum 연예 TOP 키워드 페이지
            url = "https://entertain.daum.net/ranking/keyword"

            # 사람처럼 천천히 접근
            self._human_delay(1.5, 3.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # 연예 TOP 키워드 추출
            # 여러 선택자 시도
            trend_keywords = []

            # 시도 1: 순위 리스트 기반
            keyword_elements = (
                soup.select('.ranking_keyword li a') or
                soup.select('.rank_list li a') or
                soup.select('.keyword_list li') or
                soup.select('.list_keyword li a')
            )

            # 시도 2: div/span 기반
            if not keyword_elements:
                keyword_elements = (
                    soup.select('div.keyword') or
                    soup.select('span.keyword') or
                    soup.select('.keyword_area a')
                )

            # 시도 3: 일반 링크 검색
            if not keyword_elements:
                # 연예 페이지의 링크들 중에서 키워드 추출
                keyword_elements = soup.find_all('a', class_=lambda x: x and 'keyword' in x.lower())

            # 시도 4: 테이블 기반
            if not keyword_elements:
                keyword_elements = soup.select('table.tbl_keyword tr td a') or soup.select('.tbl_ranking td a')

            if not keyword_elements:
                logger.warning("Could not find Daum entertainment keyword elements")
                return []

            for idx, element in enumerate(keyword_elements[:limit], 1):
                keyword_text = element.get_text(strip=True)

                # 빈 문자열이나 너무 짧은 키워드 제외
                if not keyword_text or len(keyword_text) < 2:
                    continue

                # 순위 정보가 포함되어 있으면 제거 (예: "1. 키워드")
                if '.' in keyword_text and keyword_text.split('.')[0].isdigit():
                    keyword_text = keyword_text.split('.', 1)[-1].strip()

                # 점수 계산 (순위 기반)
                score = (limit - idx + 1) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword_text,
                    score=score,
                    source="daum_realtime",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx,
                        "type": "realtime",
                        "category": "entertainment"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} realtime trends from Daum Entertainment")
            return trend_keywords

        except requests.RequestException as e:
            logger.error(f"Failed to collect Daum entertainment trends: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error collecting Daum trends: {e}")
            return []
