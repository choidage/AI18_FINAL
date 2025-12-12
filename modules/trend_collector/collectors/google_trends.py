"""
구글 트렌드 수집기
pytrends를 통해 Google Trends 데이터를 수집합니다.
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

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure, clean_text
from bs4 import BeautifulSoup
import requests
import re

logger = get_logger(__name__)

# Google Trends 카테고리 ID (pytrends용)
CATEGORY_IDS = {
    "스포츠": 20,      # Sports
    "경제": 7,         # Business
    "정치": 396,       # Politics
    "연예": 3,         # Arts & Entertainment
    "기술": 13,        # Computers & Electronics
}

# Google Trends 카테고리별 실시간 인기 URL (크롤링 백업용)
CATEGORY_URLS = {
    "기술": "https://trends.google.co.kr/trending?geo=KR&category=18",
    "스포츠": "https://trends.google.co.kr/trending?geo=KR&category=17",
    "연예": "https://trends.google.co.kr/trending?geo=KR&category=4",
    "경제": "https://trends.google.co.kr/trending?geo=KR&category=3",
    "정치": "https://trends.google.co.kr/trending?geo=KR&category=10",
}

# 카테고리별 시드 키워드 (pytrends용 - 실제 트렌드 키워드 발견용)
CATEGORY_SEED_KEYWORDS = {
    "스포츠": ["축구", "야구", "농구", "배구", "골프"],
    "경제": ["주식", "환율", "금리", "부동산", "코인"],
    "정치": ["선거", "국회", "정당", "외교", "정책"],
    "연예": ["드라마", "영화", "음악", "예능", "아이돌"],
    "기술": ["AI", "스마트폰", "전기차", "반도체", "게임"]
}

CATEGORY_NAMES = {
    "스포츠": "Sports",
    "경제": "Business & Finance",
    "정치": "Law & Government",
    "연예": "Entertainment",
    "기술": "Technology"
}


class GoogleTrendsCollector:
    """구글 트렌드 수집기 (pytrends 사용)"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY

        if not PYTRENDS_AVAILABLE:
            logger.warning("pytrends library not installed. Run: pip install pytrends")
        else:
            # pytrends 세션 초기화
            try:
                self.pytrends = TrendReq(hl='ko-KR', tz=540)
                logger.info("pytrends initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize pytrends: {e}")
                self.pytrends = None

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10, region: str = "KR") -> List[TrendKeyword]:
        """
        Google Trends에서 인기 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수
            region: 지역 코드 (KR, US, etc.)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info(f"Collecting trends from Google Trends (region: {region})...")

        try:
            # SerpAPI를 사용하여 Google Trends 데이터 수집
            params = {
                "engine": "google_trends_trending_now",
                "geo": region,
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            # 트렌드 데이터 추출
            trending_searches = results.get("trending_searches", [])

            trend_keywords = []
            for idx, item in enumerate(trending_searches[:limit]):
                keyword = item.get("query", "")
                if not keyword:
                    continue

                # 검색량 추정 (상위일수록 높은 점수)
                traffic = item.get("search", {}).get("query", 0)
                score = self._calculate_score(idx, limit, traffic)

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="google_trends",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "region": region,
                        "traffic": traffic,
                        "articles": item.get("articles", [])
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Google Trends")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Google Trends: {e}")
            return []

    def get_trending_searches(self, region: str = "KR", limit: int = 20) -> List[Dict[str, Any]]:
        """
        실시간 인기 검색어를 가져옵니다.

        Args:
            region: 지역 코드
            limit: 결과 수

        Returns:
            List[Dict[str, Any]]: 검색어 리스트
        """
        # 기존 실시간 검색어는 SerpAPI 유지 (카테고리 수집과 별도)
        if not SERPAPI_AVAILABLE or not self.api_key:
            return []

        try:
            params = {
                "engine": "google_trends_trending_now",
                "geo": region,
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            trending_searches = results.get("trending_searches", [])[:limit]

            formatted_results = []
            for item in trending_searches:
                formatted_results.append({
                    "keyword": item.get("query", ""),
                    "search_count": item.get("search", {}).get("query", 0),
                    "articles_count": len(item.get("articles", [])),
                    "image": item.get("image", {}).get("source")
                })

            return formatted_results

        except Exception as e:
            logger.error(f"Failed to get trending searches: {e}")
            return []

    def search_interest_over_time(
        self,
        keyword: str,
        region: str = "KR",
        timeframe: str = "now 7-d"
    ) -> Dict[str, Any]:
        """
        특정 키워드의 시간별 관심도를 조회합니다.

        Args:
            keyword: 검색 키워드
            region: 지역 코드
            timeframe: 시간 범위 (예: "now 7-d", "today 1-m", "today 3-m")

        Returns:
            Dict[str, Any]: 관심도 데이터
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            return {}

        try:
            params = {
                "engine": "google_trends",
                "q": keyword,
                "geo": region,
                "data_type": "TIMESERIES",
                "date": timeframe,
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            interest_over_time = results.get("interest_over_time", {})

            return {
                "keyword": keyword,
                "timeline_data": interest_over_time.get("timeline_data", []),
                "averages": interest_over_time.get("averages", [])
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
        if not SERPAPI_AVAILABLE or not self.api_key:
            return []

        try:
            params = {
                "engine": "google_trends",
                "q": keyword,
                "geo": region,
                "data_type": "RELATED_QUERIES",
                "api_key": self.api_key
            }

            search = GoogleSearch(params)
            results = search.get_dict()

            related_queries = results.get("related_queries", {})
            rising = related_queries.get("rising", [])

            # 상승 중인 관련 검색어 추출
            keywords = [item.get("query", "") for item in rising if item.get("query")]

            logger.info(f"Found {len(keywords)} related queries for '{keyword}'")
            return keywords[:10]  # 상위 10개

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
        특정 카테고리의 트렌드를 Selenium으로 수집합니다.
        Google Trends 카테고리 페이지를 직접 크롤링하여 실시간 인기 검색어를 가져옵니다.

        Args:
            category: 카테고리 이름 (스포츠, 경제, 정치, 연예, 기술)
            limit: 수집할 키워드 수
            region: 지역 코드 (KR, US 등)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        # Selenium 우선 시도
        if SELENIUM_AVAILABLE:
            logger.info(f"Using Selenium to collect {category} trends...")
            try:
                return self._get_category_trends_by_selenium(category, limit, region)
            except Exception as e:
                logger.error(f"Selenium crawling failed: {e}")
                logger.info("Falling back to BeautifulSoup crawling...")

        # Selenium 실패시 기존 크롤링 방식 시도
        return self._get_category_trends_by_crawling(category, limit, region)

    def _get_trending_searches_pytrends(self, category: str, region: str = "KR") -> List[Dict[str, Any]]:
        """
        pytrends로 실시간 트렌딩 검색어 수집

        Args:
            category: 카테고리
            region: 지역 코드

        Returns:
            List[Dict]: 트렌딩 검색어 리스트
        """
        try:
            # pytrends의 trending_searches 메서드 사용
            df = self.pytrends.trending_searches(pn=region.lower())

            trending = []
            for idx, keyword in enumerate(df[0].tolist()[:20]):  # 상위 20개
                trending.append({
                    "keyword": str(keyword),
                    "traffic": 1000 - (idx * 10),  # 추정 트래픽
                    "articles_count": 0
                })

            return trending

        except Exception as e:
            logger.warning(f"Failed to get trending searches with pytrends: {e}")
            return []

    def _get_related_queries_pytrends(
        self,
        seed_keywords: List[str],
        category_id: int,
        region: str = "KR"
    ) -> List[str]:
        """
        pytrends로 관련 검색어 수집

        Args:
            seed_keywords: 시드 키워드 리스트
            category_id: 카테고리 ID
            region: 지역 코드

        Returns:
            List[str]: 관련 검색어 리스트
        """
        related = []
        seen = set()

        for seed in seed_keywords[:3]:  # 시드 키워드 3개까지만 사용
            try:
                # pytrends payload 설정
                self.pytrends.build_payload(
                    [seed],
                    cat=category_id,
                    timeframe='now 1-d',
                    geo=region
                )

                # 관련 검색어 가져오기
                related_queries = self.pytrends.related_queries()

                if seed in related_queries:
                    # 상승 중인 검색어
                    rising = related_queries[seed].get('rising')
                    if rising is not None and not rising.empty:
                        for query in rising['query'].tolist()[:5]:
                            if query and query.lower() not in seen:
                                related.append(str(query))
                                seen.add(query.lower())

                    # 인기 검색어
                    top = related_queries[seed].get('top')
                    if top is not None and not top.empty:
                        for query in top['query'].tolist()[:3]:
                            if query and query.lower() not in seen:
                                related.append(str(query))
                                seen.add(query.lower())

                # API 호출 간 지연
                time.sleep(1)

            except Exception as e:
                logger.warning(f"Failed to get related queries for '{seed}': {e}")
                continue

        return related[:20]  # 최대 20개

    def _get_category_trends_by_selenium(
        self,
        category: str,
        limit: int = 10,
        region: str = "KR"
    ) -> List[TrendKeyword]:
        """
        Selenium을 사용하여 Google Trends 카테고리 페이지에서 트렌드 수집
        JavaScript로 렌더링된 실시간 인기 검색어를 정확하게 수집합니다.

        Args:
            category: 카테고리 이름
            limit: 수집할 키워드 수
            region: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        url = CATEGORY_URLS.get(category)
        if not url:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Using Selenium to scrape Google Trends: {url}")

        # Chrome 옵션 설정
        chrome_options = Options()
        chrome_options.add_argument('--headless')  # 백그라운드 실행
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        chrome_options.add_argument('--lang=ko-KR')

        driver = None
        trend_keywords: List[TrendKeyword] = []

        try:
            # WebDriver 초기화 (webdriver-manager로 자동 다운로드)
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=chrome_options)
            driver.get(url)

            # 페이지 로딩 대기 (최대 15초)
            wait = WebDriverWait(driver, 15)

            # 트렌드 아이템이 로드될 때까지 대기
            # Google Trends의 실제 트렌드 항목을 포함하는 요소를 찾기
            logger.info("Waiting for page to load...")
            time.sleep(5)  # JavaScript 렌더링 대기

            # 페이지 소스 가져오기
            page_source = driver.page_source
            soup = BeautifulSoup(page_source, "html.parser")

            # 트렌드 아이템 찾기
            # Google Trends는 보통 feed-item 또는 특정 클래스를 사용
            trend_items = soup.find_all('feed-item') or soup.find_all('div', class_=re.compile('feed.*item'))

            if not trend_items:
                # 다른 선택자 시도
                logger.info("Trying alternative selectors...")
                trend_items = soup.find_all('div', attrs={'class': re.compile('trending.*search', re.I)})

            if not trend_items:
                # 가장 일반적인 방법: 모든 텍스트에서 파싱
                logger.info("Using text-based extraction...")
                return self._extract_trends_from_selenium_text(driver, category, limit)

            logger.info(f"Found {len(trend_items)} trend items")

            seen = set()
            for idx, item in enumerate(trend_items[:limit * 2]):  # 여유있게 가져오기
                try:
                    # 키워드 추출
                    keyword_elem = item.find('div', class_=re.compile('title|query')) or item.find('a')
                    if not keyword_elem:
                        continue

                    keyword = clean_text(keyword_elem.get_text())
                    if not keyword or len(keyword) < 2 or keyword.lower() in seen:
                        continue

                    seen.add(keyword.lower())

                    # 메타데이터 추출
                    traffic_elem = item.find('div', class_=re.compile('search.*count|traffic'))
                    traffic = clean_text(traffic_elem.get_text()) if traffic_elem else None

                    # 순위 및 점수 계산
                    rank = len(trend_keywords) + 1
                    score = self._calculate_score(rank - 1, limit)

                    trend_keywords.append(
                        TrendKeyword(
                            keyword=keyword,
                            score=score,
                            source="google",
                            collected_at=datetime.now(),
                            metadata={
                                "category": category,
                                "rank": rank,
                                "source_url": url,
                                "traffic": traffic,
                                "method": "selenium"
                            },
                        )
                    )

                    if len(trend_keywords) >= limit:
                        break

                except Exception as e:
                    logger.warning(f"Failed to parse trend item: {e}")
                    continue

            logger.info(f"Collected {len(trend_keywords)} {category} trends with Selenium")
            return trend_keywords

        except Exception as e:
            logger.error(f"Selenium scraping failed for {category}: {e}")
            raise

        finally:
            if driver:
                driver.quit()

    def _extract_trends_from_selenium_text(
        self,
        driver,
        category: str,
        limit: int = 10
    ) -> List[TrendKeyword]:
        """
        Selenium으로 로드된 페이지의 텍스트에서 트렌드를 추출합니다.
        HTML 구조를 파싱할 수 없을 때 사용하는 폴백 메서드입니다.

        Args:
            driver: Selenium WebDriver
            category: 카테고리 이름
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        try:
            # 렌더링된 전체 텍스트 가져오기
            body_text = driver.find_element(By.TAG_NAME, 'body').text
            lines = [line.strip() for line in body_text.split('\n') if line.strip()]

            logger.info(f"Extracting trends from {len(lines)} text lines...")

            # 기존 텍스트 파싱 로직 재사용
            parsed = self._extract_trends_from_lines(lines, limit=limit)

            trend_keywords: List[TrendKeyword] = []
            seen = set()

            for idx, item in enumerate(parsed):
                kw = item.get("keyword")
                if not kw or kw.lower() in seen:
                    continue
                seen.add(kw.lower())

                rank = len(trend_keywords) + 1
                score = self._calculate_score(rank - 1, limit)

                trend_keywords.append(
                    TrendKeyword(
                        keyword=kw,
                        score=score,
                        source="google",
                        collected_at=datetime.now(),
                        metadata={
                            "category": category,
                            "rank": rank,
                            "traffic": item.get("traffic"),
                            "percent": item.get("percent"),
                            "time": item.get("time"),
                            "status": item.get("status"),
                            "method": "selenium_text"
                        },
                    )
                )

                if len(trend_keywords) >= limit:
                    break

            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to extract trends from Selenium text: {e}")
            return []

    def _get_category_trends_by_crawling(
        self,
        category: str,
        limit: int = 10,
        region: str = "KR"
    ) -> List[TrendKeyword]:
        """
        크롤링 방식으로 카테고리 트렌드 수집 (백업용)

        Args:
            category: 카테고리 이름
            limit: 수집할 키워드 수
            region: 지역 코드

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        url = CATEGORY_URLS.get(category)
        if not url:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Crawling Google Trends category page for {category}: {url}")

        trend_keywords: List[TrendKeyword] = []
        seen = set()

        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            lines = [clean_text(t) for t in soup.stripped_strings if clean_text(t)]
            parsed = self._extract_trends_from_lines(lines, limit=limit)

            for idx, item in enumerate(parsed):
                kw = item.get("keyword")
                if not kw or kw.lower() in seen:
                    continue
                seen.add(kw.lower())

                rank = len(trend_keywords) + 1
                score = self._calculate_score(rank - 1, limit)

                trend_keywords.append(
                    TrendKeyword(
                        keyword=kw,
                        score=score,
                        source="google",
                        collected_at=datetime.now(),
                        metadata={
                            "category": category,
                            "rank": rank,
                            "source_url": url,
                            "traffic": item.get("traffic"),
                            "percent": item.get("percent"),
                            "time": item.get("time"),
                            "status": item.get("status"),
                            "method": "crawling"
                        },
                    )
                )

                if len(trend_keywords) >= limit:
                    break

            if not trend_keywords:
                logger.warning(f"No trends parsed from Google category page: {category}")
                return []

            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to crawl Google Trends category page for {category}: {e}")
            return trend_keywords

    def _extract_trends_from_lines(self, lines: List[str], limit: int = 10) -> List[Dict[str, Any]]:
        """
        Google Trends 페이지 텍스트 라인에서 키워드/트래픽/증가율/시간을 추출합니다.
        HTML 구조 변화에 대비하여 라인 기반 휴리스틱을 사용합니다.
        """
        ignore_tokens = {
            "홈", "Trends", "탐색", "실시간 인기", "검색", "닫기", "기본 메뉴", "로그인",
            "Google", "내보내기", "CSV 다운로드", "도움말", "쿠키", "확인",
            "모든 카테고리", "트렌드 위치", "지난 24시간", "지난 48시간", "지난 7일",
            # 아이콘 텍스트 추가
            "maps", "trending_up", "location_on", "category", "arrow_upward", "timelapse",
            "Google 인기 검색어", "trending_searches", "search", "expand_more", "arrow_drop_down",
            "sports", "business", "entertainment", "tech", "science", "health",
            "calendar_month", "모든 카테고리 ▾", "calendar", "feed", "menu", "close",
            "home", "help", "settings", "arrow_back", "arrow_forward", "more_vert",
            "share", "download", "filter_list", "sort", "view_list", "view_module",
            # 드롭다운 및 필터 관련
            "대한민국", "대한민국   ▾", "관련성 기준", "관련성 기준   ▾", "트렌드 분석",
            "United States", "United Kingdom", "Canada", "Australia", "India",
            "지난 4시간", "지난 날", "지난 주", "올해", "과거 5년",
            "검색 인기도", "뉴스", "이미지", "쇼핑", "YouTube",
            "트렌드", "페이지당 행 수", "한국어", "English", "日本語",
            "행", "페이지", "페이지당", "언어", "언어 선택",
            "검색량", "개인정보처리방침", "서비스 약관", "쿠키 정책",
            "이 사이트는 우수한 서비스 제공 및 서비스 품질 개선과 트래픽 분석을 위해 Google 쿠키를 사용합니다.",
            "시작일", "종료일", "의견 보내기", "피드백", "문의하기",
        }

        traffic_re = re.compile(r"^\d[\d,]*(?:\s*[만천백]?\+)?$")
        percent_re = re.compile(r"^\d[\d,]*%$")
        time_re = re.compile(r"(시간 전|분 전|시간 동안 지속|지속됨|timelapse)")

        def is_traffic(text: str) -> bool:
            return bool(traffic_re.match(text.replace(" ", "")))

        def is_percent(text: str) -> bool:
            return bool(percent_re.match(text.replace(" ", "")))

        def is_time(text: str) -> bool:
            return bool(time_re.search(text))

        def is_ignore(text: str) -> bool:
            return text in ignore_tokens

        def is_valid_keyword(text: str) -> bool:
            """유효한 키워드인지 검증"""
            # 너무 짧은 키워드 제외 (2글자 이하)
            if len(text) <= 2:
                return False
            # 너무 긴 키워드 제외 (80자 이상 - 보통 문장이나 설명문)
            if len(text) > 80:
                return False
            # 숫자로만 이루어진 경우 제외
            if text.replace(" ", "").replace(",", "").isdigit():
                return False
            # 알파벳 단일 단어가 소문자로만 이루어진 경우 (아이콘 가능성)
            if text.islower() and " " not in text and text.isalpha():
                return False
            # Material Icons 스타일 (grid_3x3, view_list 등)
            if '_' in text and text.replace('_', '').replace('3', '').replace('x', '').isalpha():
                return False
            # 괄호로 시작하는 텍스트 (업데이트 시간 등)
            if text.startswith('(') or text.endswith(')'):
                return False
            # "업데이트됨", "중" 등으로 끝나는 UI 텍스트
            if text.endswith('업데이트됨') or text.endswith('중') or text.endswith('개'):
                return False
            # 드롭다운 메뉴 표시 문자 포함 (▾, ▴, ▸, ▹, ▼, ▲, ►, ▻)
            if any(char in text for char in ['▾', '▴', '▸', '▹', '▼', '▲', '►', '▻', '◀', '◁']):
                return False
            # "기준"이나 "내보내기" 같은 UI 텍스트 제외
            ui_keywords = ['기준', '내보내기', '정렬', '필터', '옵션', '설정', '보기', '사이트는', '서비스 제공']
            if any(ui_word in text for ui_word in ui_keywords):
                return False
            # "N 중 N-N" 패턴 (페이지네이션)
            if '중' in text and '–' in text:
                return False
            return True

        results = []
        i = 0
        n = len(lines)

        while i < n and len(results) < limit:
            line = lines[i].strip()
            if not line or is_ignore(line):
                i += 1
                continue
            # keyword 후보: 숫자/퍼센트/시간이 아니어야 함
            if is_traffic(line) or is_percent(line) or is_time(line):
                i += 1
                continue

            # 유효한 키워드인지 검증
            if not is_valid_keyword(line):
                i += 1
                continue

            kw = line
            traffic = None
            percent = None
            time_info = None
            status = None

            j = i + 1
            while j < min(i + 8, n):
                t = lines[j].strip()
                if not t:
                    j += 1
                    continue
                if is_traffic(t) and traffic is None:
                    traffic = t
                elif is_percent(t) and percent is None:
                    percent = t
                elif is_time(t) and time_info is None:
                    time_info = t
                elif "활성" in t or "trending_up" in t:
                    status = "active"
                j += 1

            if kw:
                results.append(
                    {
                        "keyword": kw,
                        "traffic": traffic,
                        "percent": percent,
                        "time": time_info,
                        "status": status,
                    }
                )

            i = j if j > i else i + 1

        return results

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

