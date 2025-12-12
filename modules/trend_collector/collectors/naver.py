"""
네이버 트렌드 수집기
네이버 데이터랩 API를 통해 검색어 트렌드를 수집합니다.
"""

from typing import List, Dict, Any
from datetime import datetime, timedelta
import requests
import json

try:
    from serpapi import GoogleSearch
    SERPAPI_AVAILABLE = True
except ImportError:
    SERPAPI_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword
from core.utils.helpers import retry_on_failure, clean_text, extract_keywords

logger = get_logger(__name__)

# 네이버 데이터랩 API URL
NAVER_DATALAB_URL = "https://openapi.naver.com/v1/datalab/search"

# 카테고리별 시드 키워드 (데이터랩 API용)
CATEGORY_SEED_KEYWORDS = {
    "스포츠": ["축구", "야구", "농구", "배구", "손흥민"],
    "경제": ["주식", "환율", "금리", "부동산", "코스피"],
    "정치": ["선거", "국회", "대통령", "정당", "외교"],
    "연예": ["드라마", "영화", "예능", "아이돌", "BTS"],
    "기술": ["AI", "스마트폰", "반도체", "전기차", "게임"]
}

# 카테고리별 검색 키워드 (SerpAPI 백업용)
CATEGORY_KEYWORDS = {
    "스포츠": "스포츠 뉴스",
    "경제": "경제 금융 뉴스",
    "정치": "정치 뉴스",
    "연예": "연예 엔터테인먼트 뉴스",
    "기술": "IT 기술 뉴스"
}


class NaverTrendCollector:
    """네이버 트렌드 수집기 (데이터랩 API + SerpAPI)"""

    def __init__(self):
        """초기화"""
        self.api_key = settings.SERPAPI_API_KEY
        self.naver_client_id = settings.NAVER_CLIENT_ID
        self.naver_client_secret = settings.NAVER_CLIENT_SECRET

        if not SERPAPI_AVAILABLE:
            logger.warning("SerpAPI library not installed. Run: pip install google-search-results")

        if not self.api_key:
            logger.warning("SERPAPI_API_KEY not configured")

        if not self.naver_client_id or not self.naver_client_secret:
            logger.warning("NAVER_CLIENT_ID/SECRET not configured. DataLab API will not work.")

    @retry_on_failure(max_retries=3, delay=1.0)
    def collect_trends(self, limit: int = 10) -> List[TrendKeyword]:
        """
        네이버 트렌드 키워드를 수집합니다.

        Args:
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available, returning empty list")
            return []

        logger.info("Collecting trends from Naver via SerpAPI...")

        try:
            # 네이버에서 인기 키워드 검색
            # "트렌드", "인기", "뉴스" 등의 키워드로 검색하여 관련 키워드 추출
            popular_queries = ["트렌드", "인기", "실시간"]

            all_keywords = {}

            for query in popular_queries:
                search_params = {
                    "engine": "naver",
                    "query": query,
                    "where": "web",
                    "api_key": self.api_key
                }

                search = GoogleSearch(search_params)
                results = search.get_dict()

                # 웹 검색 결과에서 키워드 추출
                web_results = results.get("web_organic_results", [])[:10]

                for result in web_results:
                    title = result.get("title", "")
                    snippet = result.get("snippet", "")

                    # 키워드 추출
                    title_keywords = extract_keywords(title)
                    snippet_keywords = extract_keywords(snippet)

                    # 키워드 빈도 계산
                    for keyword in title_keywords:
                        all_keywords[keyword] = all_keywords.get(keyword, 0) + 2

                    for keyword in snippet_keywords:
                        all_keywords[keyword] = all_keywords.get(keyword, 0) + 1

            # 상위 키워드 선택
            sorted_keywords = sorted(
                all_keywords.items(),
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
                    source="naver",
                    collected_at=datetime.now(),
                    metadata={
                        "rank": idx + 1,
                        "count": count,
                        "api": "serpapi"
                    }
                )
                trend_keywords.append(trend)

            logger.info(f"Collected {len(trend_keywords)} trends from Naver via SerpAPI")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect Naver trends via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_keyword(self, keyword: str, display: int = 10, where: str = "web") -> List[Dict[str, Any]]:
        """
        네이버 검색 API를 사용하여 키워드를 검색합니다.

        Args:
            keyword: 검색 키워드
            display: 검색 결과 수
            where: 검색 타입 (web, blog, news, image, video 등)

        Returns:
            List[Dict[str, Any]]: 검색 결과 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available")
            return []

        try:
            search_params = {
                "engine": "naver",
                "query": keyword,
                "where": where,
                "api_key": self.api_key
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            # 검색 타입에 따른 결과 키 매핑
            result_keys = {
                "web": "web_organic_results",
                "blog": "blog_results",
                "news": "news_results",
                "image": "images",
                "video": "video_results"
            }

            result_key = result_keys.get(where, "web_organic_results")
            items = results.get(result_key, [])[:display]

            # 결과 정리
            search_results = []
            for item in items:
                result_data = {
                    "title": clean_text(item.get("title", "")),
                    "link": item.get("link", ""),
                    "snippet": clean_text(item.get("snippet", "")),
                }

                # 타입별 추가 필드
                if where == "blog":
                    result_data["blogger"] = item.get("blogger", {}).get("name", "")
                    result_data["date"] = item.get("date", "")
                elif where == "news":
                    result_data["source"] = item.get("source", "")
                    result_data["date"] = item.get("date", "")
                elif where == "video":
                    result_data["channel"] = item.get("channel", "")
                    result_data["duration"] = item.get("duration", "")

                search_results.append(result_data)

            logger.info(f"Found {len(search_results)} {where} results for keyword '{keyword}' via SerpAPI")
            return search_results

        except Exception as e:
            logger.error(f"Naver search failed for '{keyword}' via SerpAPI: {e}")
            return []

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_blog(self, keyword: str, display: int = 10) -> List[Dict[str, Any]]:
        """
        네이버 블로그 검색

        Args:
            keyword: 검색 키워드
            display: 결과 수

        Returns:
            List[Dict[str, Any]]: 블로그 검색 결과
        """
        return self.search_keyword(keyword, display, where="blog")

    @retry_on_failure(max_retries=3, delay=1.0)
    def search_news(self, keyword: str, display: int = 10) -> List[Dict[str, Any]]:
        """
        네이버 뉴스 검색

        Args:
            keyword: 검색 키워드
            display: 결과 수

        Returns:
            List[Dict[str, Any]]: 뉴스 검색 결과
        """
        return self.search_keyword(keyword, display, where="news")

    def get_keyword_popularity(self, keyword: str) -> float:
        """
        키워드의 인기도를 계산합니다.

        Args:
            keyword: 키워드

        Returns:
            float: 인기도 점수 (0-100)
        """
        # 검색 결과 수를 기반으로 인기도 계산
        web_results = self.search_keyword(keyword, display=10, where="web")
        blog_results = self.search_blog(keyword, display=10)
        news_results = self.search_news(keyword, display=10)

        # 각 채널별 가중치 적용
        total_score = (
            len(web_results) * 1.0 +
            len(blog_results) * 0.8 +
            len(news_results) * 1.2
        )

        # 정규화 (0-100)
        popularity = min(100, (total_score / 30) * 100)

        return popularity

    @retry_on_failure(max_retries=3, delay=1.0)
    def get_category_trends(
        self,
        category: str,
        limit: int = 10,
        days: int = 2,
    ) -> List[TrendKeyword]:
        """
        특정 카테고리의 트렌드를 네이버 데이터랩 API로 수집합니다.
        시드 키워드의 검색 트렌드를 분석하여 관심도가 높은 키워드를 반환합니다.

        Args:
            category: 카테고리 이름 (스포츠, 경제, 정치, 연예, 기술)
            limit: 수집할 키워드 수
            days: 조회 일수 (기본 2일)

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        # 먼저 데이터랩 API 시도
        if self.naver_client_id and self.naver_client_secret:
            datalab_trends = self._get_category_trends_datalab(category, limit, days)
            if datalab_trends:
                return datalab_trends

        # 데이터랩 실패 시 SerpAPI 폴백
        logger.info(f"Falling back to SerpAPI for {category}")
        return self._get_category_trends_serpapi(category, limit)

    def _get_category_trends_datalab(
        self,
        category: str,
        limit: int = 10,
        days: int = 2
    ) -> List[TrendKeyword]:
        """
        네이버 데이터랩 API로 카테고리 트렌드 수집

        Args:
            category: 카테고리
            limit: 수집할 키워드 수
            days: 조회 일수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        seed_keywords = CATEGORY_SEED_KEYWORDS.get(category)
        if not seed_keywords:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Collecting {category} trends from Naver DataLab API...")

        try:
            # 날짜 설정
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=days - 1)

            # keywordGroups 설정 (최대 5개)
            keyword_groups = [
                {"groupName": kw, "keywords": [kw]}
                for kw in seed_keywords[:5]
            ]

            # API 요청 페이로드
            payload = {
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "timeUnit": "date",
                "keywordGroups": keyword_groups,
                "device": "",
                "gender": "",
                "ages": []
            }

            # 헤더 설정
            headers = {
                "X-Naver-Client-Id": self.naver_client_id,
                "X-Naver-Client-Secret": self.naver_client_secret,
                "Content-Type": "application/json"
            }

            # API 요청
            response = requests.post(
                NAVER_DATALAB_URL,
                headers=headers,
                data=json.dumps(payload),
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            # 결과 파싱
            results = data.get("results", [])
            trend_keywords = []

            for result in results:
                title = result.get("title")
                series = result.get("data", [])

                if not title or not series:
                    continue

                # 최신 날짜의 ratio 사용
                latest = series[-1]
                ratio = latest.get("ratio", 0)
                period = latest.get("period", "")

                # 평균 ratio 계산
                avg_ratio = sum(item.get("ratio", 0) for item in series) / len(series) if series else 0

                rank = len(trend_keywords) + 1

                trend_keywords.append(
                    TrendKeyword(
                        keyword=title,
                        score=float(ratio),
                        source="naver",
                        collected_at=datetime.now(),
                        metadata={
                            "category": category,
                            "rank": rank,
                            "current_ratio": float(ratio),
                            "avg_ratio": float(avg_ratio),
                            "period": period,
                            "timeUnit": "date",
                            "startDate": payload["startDate"],
                            "endDate": payload["endDate"],
                            "method": "datalab_api"
                        }
                    )
                )

            # ratio 기준 정렬 및 limit 적용
            trend_keywords.sort(key=lambda t: t.score, reverse=True)
            logger.info(f"Collected {len(trend_keywords)} {category} trends from Naver DataLab")
            return trend_keywords[:limit]

        except Exception as e:
            logger.error(f"Failed to collect {category} trends from Naver DataLab: {e}")
            return []

    def _get_category_trends_serpapi(
        self,
        category: str,
        limit: int = 10
    ) -> List[TrendKeyword]:
        """
        SerpAPI로 카테고리 트렌드 수집 (백업)

        Args:
            category: 카테고리
            limit: 수집할 키워드 수

        Returns:
            List[TrendKeyword]: 트렌드 키워드 리스트
        """
        if not SERPAPI_AVAILABLE or not self.api_key:
            logger.warning("SerpAPI not available")
            return []

        search_keyword = CATEGORY_KEYWORDS.get(category)
        if not search_keyword:
            logger.warning(f"Unknown category: {category}")
            return []

        logger.info(f"Collecting {category} trends from Naver via SerpAPI...")

        try:
            # 네이버 뉴스 검색
            search_params = {
                "engine": "naver",
                "query": search_keyword,
                "where": "news",
                "api_key": self.api_key,
                "sort": "date"
            }

            search = GoogleSearch(search_params)
            results = search.get_dict()

            news_results = results.get("news_results", [])

            trend_keywords = []
            seen_keywords = set()

            for idx, item in enumerate(news_results):
                title = item.get("title", "")
                if not title:
                    continue

                title = clean_text(title)
                keywords = self._extract_main_keywords(title, category)

                for keyword in keywords:
                    if keyword.lower() in seen_keywords or len(keyword) < 3:
                        continue

                    seen_keywords.add(keyword.lower())
                    score = (limit - len(trend_keywords)) / limit * 100

                    trend = TrendKeyword(
                        keyword=keyword,
                        score=score,
                        source="naver",
                        collected_at=datetime.now(),
                        metadata={
                            "rank": len(trend_keywords) + 1,
                            "category": category,
                            "search_keyword": search_keyword,
                            "source_name": item.get("source", ""),
                            "source_url": item.get("link", ""),
                            "method": "serpapi"
                        }
                    )
                    trend_keywords.append(trend)

                    if len(trend_keywords) >= limit:
                        break

                if len(trend_keywords) >= limit:
                    break

            logger.info(f"Collected {len(trend_keywords)} {category} trends from Naver via SerpAPI")
            return trend_keywords

        except Exception as e:
            logger.error(f"Failed to collect {category} trends via SerpAPI: {e}")
            return []

    def _extract_main_keywords(self, title: str, category: str) -> List[str]:
        """
        뉴스 제목에서 주요 키워드를 추출합니다.
        제목 전체를 하나의 키워드로 사용하거나, 의미있는 핵심 단어를 추출합니다.

        Args:
            title: 뉴스 제목
            category: 카테고리

        Returns:
            List[str]: 추출된 키워드 리스트
        """
        # 카테고리별 불용어 (제목 시작 부분에서 제거)
        prefix_stops = ["뉴스", "속보", "단독", "[", "]", "★", "☆", "◆", "◇"]

        # 제목 정제
        cleaned_title = title.strip()

        # 앞부분 불용어 제거
        for stop in prefix_stops:
            if cleaned_title.startswith(stop):
                cleaned_title = cleaned_title[len(stop):].strip()

        # 대괄호 내용 제거 (예: [속보], [단독])
        import re
        cleaned_title = re.sub(r'\[[^\]]*\]', '', cleaned_title).strip()
        cleaned_title = re.sub(r'\([^\)]*\)', '', cleaned_title).strip()

        # 제목이 너무 짧으면 원본 사용
        if len(cleaned_title) < 3:
            cleaned_title = title

        # 전체 제목을 하나의 키워드로 사용 (최대 50자)
        main_keyword = cleaned_title[:50] if len(cleaned_title) > 50 else cleaned_title

        # 추가 키워드 추출: 명사구 찾기 (간단한 방식)
        additional_keywords = []
        words = cleaned_title.split()

        # 고유명사나 중요 단어 추출 (대문자, 숫자 포함, 3글자 이상)
        for word in words[:5]:  # 앞 5개 단어만
            # 특수문자 제거
            word_clean = re.sub(r'[^\w\s가-힣]', '', word).strip()

            # 유효성 검증
            if len(word_clean) >= 3 and word_clean not in prefix_stops:
                # 숫자 포함하거나, 한글 3글자 이상
                if any(c.isdigit() for c in word_clean) or len(word_clean) >= 3:
                    additional_keywords.append(word_clean)
                    if len(additional_keywords) >= 2:
                        break

        # 메인 키워드 + 추가 키워드 반환
        result = [main_keyword]
        result.extend([k for k in additional_keywords if k != main_keyword])

        return result[:3]  # 최대 3개

