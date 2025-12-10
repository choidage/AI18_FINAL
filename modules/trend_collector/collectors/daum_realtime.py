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

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure

logger = get_logger(__name__)

# 카테고리별 검색 키워드
CATEGORY_KEYWORDS = {
    "스포츠": "스포츠 뉴스",
    "경제": "경제 금융 뉴스",
    "정치": "정치 뉴스",
    "연예": "연예 엔터테인먼트 뉴스",
    "기술": "IT 기술 뉴스"
}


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
            # Daum 연예 페이지의 실제 HTML 구조에 맞게 선택자 수정
            trend_keywords = []

            # 시도 1: Daum 연예 페이지의 실제 구조 (list_ranking 클래스)
            keyword_elements = (
                soup.select('.list_ranking li a') or
                soup.select('.list_ranking .link_keyword') or
                soup.select('.list_ranking .txt_keyword')
            )

            # 시도 2: ranking_keyword 클래스
            if not keyword_elements:
                keyword_elements = (
                    soup.select('.ranking_keyword li a') or
                    soup.select('.ranking_keyword .link_keyword') or
                    soup.select('.ranking_keyword a')
                )

            # 시도 3: rank_list 클래스
            if not keyword_elements:
                keyword_elements = (
                    soup.select('.rank_list li a') or
                    soup.select('.rank_list .link_keyword') or
                    soup.select('.rank_list a')
                )

            # 시도 4: keyword_list 클래스
            if not keyword_elements:
                keyword_elements = (
                    soup.select('.keyword_list li a') or
                    soup.select('.keyword_list .link_keyword') or
                    soup.select('.keyword_list a')
                )

            # 시도 5: list_keyword 클래스
            if not keyword_elements:
                keyword_elements = (
                    soup.select('.list_keyword li a') or
                    soup.select('.list_keyword .link_keyword') or
                    soup.select('.list_keyword a')
                )

            # 시도 6: div/span 기반
            if not keyword_elements:
                keyword_elements = (
                    soup.select('div.keyword a') or
                    soup.select('span.keyword a') or
                    soup.select('.keyword_area a') or
                    soup.select('[class*="keyword"] a')
                )

            # 시도 7: 테이블 기반
            if not keyword_elements:
                keyword_elements = (
                    soup.select('table.tbl_keyword tr td a') or
                    soup.select('.tbl_ranking td a') or
                    soup.select('table.ranking tr td a')
                )

            # 시도 8: 일반 링크에서 키워드 추출 (href에 keyword가 포함된 경우)
            if not keyword_elements:
                keyword_elements = soup.find_all('a', href=lambda x: x and ('keyword' in x.lower() or '/ranking' in x.lower()))[:limit]

            if not keyword_elements:
                logger.warning("Could not find Daum entertainment keyword elements. HTML structure may have changed.")
                # 디버깅을 위해 HTML 일부 출력
                logger.debug(f"Response status: {response.status_code}, Content length: {len(response.text)}")
                # HTML 구조 확인을 위해 일부 출력
                if soup.select('.list_ranking'):
                    logger.debug("Found .list_ranking element but no keywords")
                return []

            for idx, element in enumerate(keyword_elements[:limit], 1):
                keyword_text = element.get_text(strip=True)

                # 빈 문자열이나 너무 짧은 키워드 제외
                if not keyword_text or len(keyword_text) < 2:
                    continue

                # 순위 정보 제거 (다양한 패턴 처리)
                import re
                
                # 패턴 1: "1위키워드", "2위키워드" 형태
                keyword_text = re.sub(r'^\d+위\s*', '', keyword_text)
                
                # 패턴 2: "1. 키워드", "2. 키워드" 형태
                if '.' in keyword_text and keyword_text.split('.')[0].strip().isdigit():
                    keyword_text = keyword_text.split('.', 1)[-1].strip()
                
                # 패턴 3: "1위 키워드" (공백 포함)
                keyword_text = re.sub(r'^\d+위\s+', '', keyword_text)
                
                # 패턴 4: 앞뒤 공백 및 특수문자 정리
                keyword_text = keyword_text.strip()
                
                # 빈 문자열이 되면 스킵
                if not keyword_text or len(keyword_text) < 2:
                    continue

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

    @retry_on_failure(max_retries=3, delay=2.0)
    def get_category_trends(
        self,
        category: str,
        limit: int = 10
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 트렌드를 Daum 검색에서 수집합니다.

        Args:
            category: 카테고리 이름 (스포츠, 경제, 정치, 연예, 기술)
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        api_key = settings.SERPAPI_API_KEY
        if not api_key:
            logger.warning("SERPAPI_API_KEY not configured")
            return []

        search_keyword = CATEGORY_KEYWORDS.get(category)
        if search_keyword is None:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Collecting {category} trends from Daum Search (keyword={search_keyword})...")

        try:
            # Daum 검색 API를 통해 카테고리 관련 트렌드 수집
            search_params = {
                "engine": "daum",
                "q": search_keyword,
                "api_key": api_key
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            # 웹 결과에서 키워드 추출
            web_results = results.get("organic_results", [])

            trend_keywords = []
            seen_keywords = set()

            for idx, item in enumerate(web_results):
                title = item.get("title", "")
                if not title:
                    continue

                # 제목을 키워드로 사용 (너무 긴 경우 축약)
                keyword = title[:50] if len(title) > 50 else title

                # 중복 제거
                if keyword.lower() in seen_keywords:
                    continue
                seen_keywords.add(keyword.lower())

                score = (limit - len(trend_keywords)) / limit * 100

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="daum_category",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": len(trend_keywords) + 1,
                        "category": category,
                        "search_keyword": search_keyword,
                        "source_url": item.get("link", ""),
                        "snippet": item.get("snippet", "")[:100] if item.get("snippet") else ""
                    }
                )
                trend_keywords.append(trend)

                if len(trend_keywords) >= limit:
                    break

            logger.info(f"Collected {len(trend_keywords)} {category} trends from Daum")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect {category} trends from Daum: {e}")
            return []
