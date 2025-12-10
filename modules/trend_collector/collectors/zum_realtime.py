"""
ZUM 실시간 검색어 크롤러
비공식 크롤링 방식으로 ZUM의 실시간 인기 검색어를 수집합니다.
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
from datetime import datetime

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category

logger = get_logger(__name__)


class ZumRealtimeCollector:
    """
    ZUM 실시간 검색어 수집기

    ZUM 메인 페이지에서 실시간 인기 검색어를 크롤링합니다.
    """

    # 카테고리별 ZUM URL 매핑
    CATEGORY_URLS = {
        Category.SPORTS: "https://zum.com/sports",
        Category.ECONOMY: "https://zum.com/economy",
        Category.POLITICS: "https://zum.com/politics",
        Category.ENTERTAINMENT: "https://zum.com/entertainment",
        Category.TECHNOLOGY: "https://zum.com/technology",
    }

    def __init__(self):
        """초기화"""
        self.base_url = "https://zum.com"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    def collect_trends(
        self,
        limit: int = 10,
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        ZUM 실시간 검색어 수집

        Args:
            limit: 수집할 트렌드 수
            category: 카테고리 (None이면 전체)

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        try:
            # 카테고리별 URL 선택
            url = self.CATEGORY_URLS.get(category, self.base_url) if category else self.base_url

            logger.info(f"Collecting ZUM realtime trends from {url}")

            # 페이지 요청
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            # HTML 파싱
            soup = BeautifulSoup(response.text, "html.parser")

            # 실시간 검색어 추출
            trends = self._parse_realtime_keywords(soup, category)

            logger.info(f"Collected {len(trends)} trends from ZUM")
            return trends[:limit]

        except requests.RequestException as e:
            logger.error(f"Failed to fetch ZUM page: {e}")
            return []
        except Exception as e:
            logger.error(f"Failed to collect from ZUM: {e}")
            return []

    def _parse_realtime_keywords(
        self,
        soup: BeautifulSoup,
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        HTML에서 실시간 검색어 파싱

        Args:
            soup: BeautifulSoup 객체
            category: 카테고리

        Returns:
            List[TrendKeyword]: 파싱된 트렌드 리스트
        """
        trends = []

        try:
            # ZUM 실시간 검색어 영역 찾기
            # (실제 ZUM 사이트 구조에 맞게 selector를 수정해야 함)

            # 방법 1: 클래스명으로 찾기
            realtime_section = soup.find("div", class_="realtime_keyword")
            if not realtime_section:
                realtime_section = soup.find("div", class_="issue_keyword")
            if not realtime_section:
                realtime_section = soup.find("div", class_="hot_keyword")

            if not realtime_section:
                logger.warning("Could not find realtime keyword section in ZUM page")
                return []

            # 키워드 항목 추출
            keyword_items = realtime_section.find_all("li") or realtime_section.find_all("a")

            for idx, item in enumerate(keyword_items, 1):
                try:
                    # 키워드 텍스트 추출
                    keyword = item.get_text(strip=True)

                    # 순위 번호 제거 (예: "1. 키워드" -> "키워드")
                    if keyword and keyword[0].isdigit():
                        keyword = keyword.split(".", 1)[-1].strip()
                        if keyword and keyword[0].isdigit():
                            keyword = keyword.split(" ", 1)[-1].strip()

                    if not keyword:
                        continue

                    # 순위 기반 점수 계산 (1위: 100점, 2위: 95점, ...)
                    score = max(100 - (idx - 1) * 5, 0)

                    # 변화량 추출 (있는 경우)
                    change_elem = item.find("span", class_=lambda c: c and ("change" in c or "updown" in c or "rank" in c))
                    change = 0
                    if change_elem:
                        change_text = change_elem.get_text(strip=True)
                        try:
                            change = int(change_text.replace("+", "").replace("-", "").replace("▲", "").replace("▼", ""))
                        except ValueError:
                            pass

                    trend = TrendKeyword(
                        keyword=keyword,
                        score=score,
                        source="zum_realtime",
                        category=category,
                        collected_at=datetime.now(),
                        metadata={
                            "rank": idx,
                            "change": change,
                            "type": "realtime"
                        },
                        score_breakdown={
                            "rank_score": score
                        }
                    )
                    trends.append(trend)

                except Exception as e:
                    logger.warning(f"Failed to parse ZUM keyword item: {e}")
                    continue

        except Exception as e:
            logger.error(f"Failed to parse ZUM realtime keywords: {e}")

        return trends

    def collect_trends_by_category(
        self,
        category: Category,
        limit: int = 10
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 트렌드 수집

        Args:
            category: 카테고리
            limit: 수집할 트렌드 수

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        return self.collect_trends(limit=limit, category=category)

    def collect_all_categories(self, limit_per_category: int = 10) -> Dict[Category, List[TrendKeyword]]:
        """
        모든 카테고리의 트렌드 수집

        Args:
            limit_per_category: 카테고리당 수집할 트렌드 수

        Returns:
            Dict[Category, List[TrendKeyword]]: 카테고리별 트렌드 딕셔너리
        """
        results = {}

        for category in Category:
            try:
                trends = self.collect_trends_by_category(category, limit=limit_per_category)
                results[category] = trends
                logger.info(f"Collected {len(trends)} trends for {category.value}")
            except Exception as e:
                logger.error(f"Failed to collect trends for {category.value}: {e}")
                results[category] = []

        return results


# 사용 예시
if __name__ == "__main__":
    """ZUM 크롤러 테스트"""

    collector = ZumRealtimeCollector()

    # 전체 실시간 검색어 수집
    print("\n📊 ZUM 실시간 검색어 (전체):")
    print("=" * 60)
    trends = collector.collect_trends(limit=10)
    for idx, trend in enumerate(trends, 1):
        print(f"{idx}. {trend.keyword} - Score: {trend.score:.2f}")
        print(f"   Rank: {trend.metadata.get('rank', 'N/A')}")
        print(f"   Change: {trend.metadata.get('change', 0)}")
        print()

    # 스포츠 카테고리만 수집
    print("\n📊 ZUM 스포츠 카테고리:")
    print("=" * 60)
    sports_trends = collector.collect_trends_by_category(Category.SPORTS, limit=5)
    for idx, trend in enumerate(sports_trends, 1):
        print(f"{idx}. {trend.keyword} - Score: {trend.score:.2f}")
        print()
