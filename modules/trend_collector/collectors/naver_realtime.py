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
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure

logger = get_logger(__name__)


class NaverRealtimeCollector:
    """네이버 실시간 검색어 크롤러 (시그널 기반, Playwright 사용)"""

    def __init__(self, headless: bool = True):
        """
        초기화
        
        Args:
            headless: 브라우저를 백그라운드에서 실행할지 여부
        """
        if not PLAYWRIGHT_AVAILABLE:
            logger.error(
                "⚠️ Playwright가 설치되지 않았습니다!\n"
                "설치 방법:\n"
                "  1. pip install playwright\n"
                "  2. playwright install chromium\n"
                "또는 scripts/setup.sh 스크립트를 실행하세요."
            )
        
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page = None

    def _start_browser(self):
        """브라우저 시작"""
        if not PLAYWRIGHT_AVAILABLE:
            return False
        
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=self.headless)
            self.page = self.browser.new_page()
            logger.debug("Browser started successfully")
            return True
        except Exception as e:
            error_msg = str(e).lower()
            if "executable doesn't exist" in error_msg or "browser" in error_msg:
                logger.error(
                    "❌ Playwright 브라우저 바이너리가 설치되지 않았습니다!\n"
                    "다음 명령어를 실행하세요:\n"
                    "  playwright install chromium\n"
                    "또는 scripts/setup.sh 스크립트를 실행하세요."
                )
            else:
                logger.error(f"브라우저 시작 실패: {e}")
            return False

    def _close_browser(self):
        """브라우저 종료"""
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            logger.debug("Browser closed")
        except Exception as e:
            logger.error(f"Failed to close browser: {e}")

    @retry_on_failure(max_retries=3, delay=2.0)
    def collect_trends(self, limit: int = 20) -> List[TrendKeyword]:
        """
        시그널에서 네이버 기반 실시간 검색어를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not PLAYWRIGHT_AVAILABLE:
            logger.error("Playwright가 설치되지 않아 네이버 실시간 검색어를 수집할 수 없습니다.")
            return []

        logger.info("Collecting realtime trends from Signal (Naver-based)...")

        try:
            # 브라우저 시작
            if not self._start_browser():
                logger.error("브라우저를 시작할 수 없어 네이버 실시간 검색어 수집을 건너뜁니다.")
                return []

            # 시그널 실시간 검색어 페이지
            url = "https://signal.bz/news"

            # 페이지 로드
            self.page.goto(url, wait_until="networkidle", timeout=30000)
            
            # JavaScript 렌더링 대기 (최대 5초)
            self.page.wait_for_timeout(3000)

            # 실시간 검색어 요소가 로드될 때까지 대기
            # 여러 선택자 시도
            keyword_elements = None
            
            selectors = [
                '.keyword-item',
                '.keyword',
                '[class*="keyword"]',
                '[class*="rank"]',
                'li a',
                '.list-item',
                'a[href*="/news/"]'
            ]

            for selector in selectors:
                try:
                    self.page.wait_for_selector(selector, timeout=2000)
                    keyword_elements = self.page.query_selector_all(selector)
                    if keyword_elements:
                        logger.debug(f"Found elements with selector: {selector}")
                        break
                except:
                    continue

            if not keyword_elements:
                # 페이지의 모든 텍스트 링크에서 키워드 추출 시도
                all_links = self.page.query_selector_all('a')
                keyword_elements = [link for link in all_links if link.inner_text().strip()]

            if not keyword_elements:
                logger.warning("Could not find Signal keyword elements")
                # 디버깅을 위해 페이지 HTML 일부 확인
                page_content = self.page.content()
                logger.debug(f"Page content length: {len(page_content)}")
                self._close_browser()
                return []

            trend_keywords = []
            seen_keywords = set()
            import re

            def parse_combined_keywords(text: str) -> List[tuple]:
                """
                연속된 키워드를 파싱하여 개별 키워드로 분리
                예: "1김혜경 여사, 주한대사와 김장2비트코인 반감기 랠리 종료3동덕여대 공학전환 반대 수용하라"
                -> [(1, "김혜경 여사, 주한대사와 김장"), (2, "비트코인 반감기 랠리 종료"), ...]
                """
                keywords = []
                # 패턴: 숫자로 시작하는 키워드들 (숫자 바로 뒤에 한글이나 공백이 오는 경우)
                # 예: "1김혜경 여사, 주한대사와 김장2비트코인 반감기 랠리 종료3동덕여대 공학전환 반대 수용하라"
                # 또는 "1위 김혜경 여사2위 비트코인 반감기"
                
                # 먼저 "1위", "2위" 형식 확인
                pattern_with_rank = r'(\d+)위\s+([^0-9]+?)(?=\d+위|$)'
                matches = re.finditer(pattern_with_rank, text)
                found = False
                
                for match in matches:
                    found = True
                    rank = int(match.group(1))
                    keyword = match.group(2).strip()
                    if keyword and len(keyword) >= 2:
                        keywords.append((rank, keyword))
                
                # "1위" 형식이 없으면 숫자 바로 뒤에 키워드가 오는 형식 확인
                if not found:
                    pattern_direct = r'(\d+)([가-힣\s,]+?)(?=\d+|$)'
                    matches = re.finditer(pattern_direct, text)
                    
                    for match in matches:
                        rank = int(match.group(1))
                        keyword = match.group(2).strip()
                        if keyword and len(keyword) >= 2:
                            keywords.append((rank, keyword))
                
                # 패턴이 매치되지 않으면 전체 텍스트를 하나의 키워드로 처리
                if not keywords:
                    # 순위 정보만 제거
                    cleaned = re.sub(r'^\d+위\s*', '', text).strip()
                    cleaned = re.sub(r'^\d+\.\s*', '', cleaned).strip()
                    if cleaned and len(cleaned) >= 2:
                        keywords.append((1, cleaned))
                
                return keywords

            for idx, elem in enumerate(keyword_elements[:limit * 2], 1):
                try:
                    keyword_text = elem.inner_text().strip()
                    
                    # 빈 문자열이나 너무 짧은 키워드 제외
                    if not keyword_text or len(keyword_text) < 2:
                        continue

                    # 연속된 키워드 파싱
                    parsed_keywords = parse_combined_keywords(keyword_text)
                    
                    # 파싱된 키워드가 여러 개면 각각을 개별 트렌드로 추가
                    if len(parsed_keywords) > 1:
                        for rank, keyword in parsed_keywords:
                            # 중복 제거
                            if keyword in seen_keywords:
                                continue
                            seen_keywords.add(keyword)
                            
                            # 점수 계산 (순위 기반, 상위일수록 높은 점수)
                            score = (6 - rank) / 5 * 100  # 1위=100점, 5위=20점
                            
                            trend = TrendKeyword(
                                keyword=keyword,
                                score=score,
                                source="naver_realtime",
                                collected_at=datetime.now(),
                                metadata={
                                    "rank": rank,
                                    "type": "realtime",
                                    "source_site": "signal.bz"
                                }
                            )
                            trend_keywords.append(trend)
                            
                            if len(trend_keywords) >= limit:
                                break
                    else:
                        # 단일 키워드인 경우
                        keyword = parsed_keywords[0][1] if parsed_keywords else keyword_text
                        
                        # 중복 제거
                        if keyword in seen_keywords:
                            continue
                        seen_keywords.add(keyword)
                        
                        # 순위 정보 제거 (다양한 패턴)
                        keyword = re.sub(r'^\d+위\s*', '', keyword)
                        keyword = re.sub(r'^\d+\.\s*', '', keyword)
                        keyword = keyword.strip()
                        
                        if not keyword or len(keyword) < 2:
                            continue
                        
                        # 특수 문자 정리
                        keyword = keyword.replace('\n', '').replace('\t', '').strip()
                        
                        # 점수 계산 (순위 기반)
                        score = (limit - len(trend_keywords)) / limit * 100
                        
                        trend = TrendKeyword(
                            keyword=keyword,
                            score=score,
                            source="naver_realtime",
                            collected_at=datetime.now(),
                            metadata={
                                "rank": len(trend_keywords) + 1,
                                "type": "realtime",
                                "source_site": "signal.bz"
                            }
                        )
                        trend_keywords.append(trend)

                    if len(trend_keywords) >= limit:
                        break

                except Exception as e:
                    logger.debug(f"Error processing element {idx}: {e}")
                    continue

            self._close_browser()

            logger.info(f"Collected {len(trend_keywords)} realtime trends from Signal (Naver-based)")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Signal trends: {e}")
            self._close_browser()
            return []
