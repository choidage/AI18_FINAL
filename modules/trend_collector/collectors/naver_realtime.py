"""
네이버 실시간 검색어 크롤러
시그널(signal.bz)에서 네이버 검색어 기반 실시간 트렌드를 크롤링합니다.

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
    """네이버 실시간 검색어 크롤러 (시그널 기반)"""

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
        시그널에서 네이버 기반 실시간 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not REQUESTS_AVAILABLE or not self.session:
            logger.warning("requests not available, returning empty list")
            return []

        logger.info("Collecting realtime trends from Signal (Naver-based)...")

        try:
            # 시그널 실시간 검색어 (네이버 데이터 기반)
            url = "https://signal.bz/news"

            # 사람처럼 천천히 접근
            self._human_delay(1.0, 2.0)

            response = self.session.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            # HTML 파싱
            soup = BeautifulSoup(response.text, 'html.parser')

            # 실시간 검색어 추출
            # 시그널의 HTML 구조에 맞게 여러 선택자 시도
            trend_keywords = []

            # 시도 1: 리스트 기반 선택자
            keyword_elements = (
                soup.select('.realtime_keyword li a') or
                soup.select('.rank_list li a') or
                soup.select('.keyword_list li') or
                soup.select('li.keyword_item') or
                soup.select('.live_keyword li')
            )

            # 시도 2: div 기반 선택자
            if not keyword_elements:
                keyword_elements = (
                    soup.select('div.keyword') or
                    soup.select('.realtime_area a') or
                    soup.find_all('a', class_='keyword')
                )

            # 시도 3: 일반 링크에서 추출
            if not keyword_elements:
                # signal.bz의 실제 구조를 찾기 위해 넓은 범위 검색
                keyword_elements = soup.find_all('a', href=lambda x: x and '/news/' in x)[:limit]

            if not keyword_elements:
                logger.warning("Could not find Signal keyword elements")
                return []

            for idx, elem in enumerate(keyword_elements[:limit], 1):
                # 키워드 텍스트 추출
                keyword_text = elem.get_text(strip=True)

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
                    source="naver_realtime",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx,
                        "type": "realtime",
                        "source_site": "signal.bz"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} realtime trends from Signal (Naver-based)")
            return trend_keywords

        except requests.RequestException as e:
            logger.error(f"Failed to collect Signal trends: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error collecting Signal trends: {e}")
            return []
