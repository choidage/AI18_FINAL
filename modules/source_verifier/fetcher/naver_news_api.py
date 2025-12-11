"""
네이버 뉴스 API 클라이언트
네이버 뉴스 검색 API를 통해 관련 기사를 수집합니다.
"""

import requests
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from core.config.settings import settings
from core.schemas.models import NewsArticle


class NaverNewsAPI:
    """네이버 뉴스 검색 API 클라이언트"""

    BASE_URL = "https://openapi.naver.com/v1/search/news.json"

    def __init__(self, client_id: Optional[str] = None, client_secret: Optional[str] = None):
        """
        네이버 뉴스 API 초기화

        Args:
            client_id: 네이버 클라이언트 ID (기본값: settings에서 가져옴)
            client_secret: 네이버 클라이언트 시크릿 (기본값: settings에서 가져옴)
        """
        self.client_id = client_id or settings.NAVER_CLIENT_ID
        self.client_secret = client_secret or settings.NAVER_CLIENT_SECRET

        if not self.client_id or not self.client_secret:
            raise ValueError("네이버 API 키가 설정되지 않았습니다. .env 파일을 확인해주세요.")

        self.headers = {
            "X-Naver-Client-Id": self.client_id,
            "X-Naver-Client-Secret": self.client_secret,
        }

    def search_news(
        self,
        keyword: str,
        display: int = 10,
        start: int = 1,
        sort: str = "date",
    ) -> List[Dict[str, Any]]:
        """
        네이버 뉴스 검색

        Args:
            keyword: 검색 키워드
            display: 한 번에 표시할 검색 결과 개수 (최대 100)
            start: 검색 시작 위치 (최대 1000)
            sort: 정렬 옵션 (date: 최신순, sim: 관련도순)

        Returns:
            List[Dict]: 검색된 뉴스 기사 목록
        """
        params = {
            "query": keyword,
            "display": min(display, 100),
            "start": start,
            "sort": sort,
        }

        try:
            response = requests.get(
                self.BASE_URL,
                headers=self.headers,
                params=params,
                timeout=10,
            )
            response.raise_for_status()

            data = response.json()
            return data.get("items", [])

        except requests.exceptions.RequestException as e:
            print(f"❌ 네이버 뉴스 API 요청 실패: {e}")
            return []

    def fetch_articles_for_topic(
        self,
        topic: str,
        max_count: int = 20,
        days_back: int = 7,
    ) -> List[NewsArticle]:
        """
        토픽에 대한 최신 기사 수집

        Args:
            topic: 검색 토픽 (키워드)
            max_count: 최대 수집 기사 수
            days_back: 과거 며칠까지 검색할지 (사용 안함, 네이버 API는 최신순으로만 제공)

        Returns:
            List[NewsArticle]: NewsArticle 객체 리스트
        """
        print(f"📰 토픽 '{topic}' 관련 뉴스 검색 중...")

        # 네이버 뉴스 API 호출 (최신순)
        raw_articles = self.search_news(
            keyword=topic,
            display=max_count,
            sort="date",  # 최신순
        )

        if not raw_articles:
            print(f"⚠️  '{topic}' 관련 뉴스를 찾을 수 없습니다.")
            return []

        # NewsArticle 객체로 변환
        articles = []
        for item in raw_articles:
            article = self._parse_article(item, topic)
            if article:
                articles.append(article)

        print(f"✅ {len(articles)}개 기사 수집 완료")
        return articles

    def _parse_article(self, item: Dict[str, Any], topic: str) -> Optional[NewsArticle]:
        """
        네이버 API 응답을 NewsArticle 객체로 변환

        Args:
            item: 네이버 API 응답 아이템
            topic: 검색 토픽

        Returns:
            Optional[NewsArticle]: 파싱된 NewsArticle 객체
        """
        try:
            # HTML 태그 제거
            title = self._remove_html_tags(item.get("title", ""))
            description = self._remove_html_tags(item.get("description", ""))

            # 발행일 파싱 (ISO 8601 형식)
            pub_date_str = item.get("pubDate", "")
            published_at = self._parse_pubdate(pub_date_str)

            # NewsArticle 객체 생성
            article = NewsArticle(
                title=title,
                content=description,  # 네이버 API는 본문 대신 요약만 제공
                url=item.get("originallink", item.get("link", "")),
                source=self._extract_source(item.get("originallink", "")),
                published_at=published_at,
                metadata={
                    "topic": topic,
                    "naver_link": item.get("link", ""),
                    "original_link": item.get("originallink", ""),
                },
            )

            return article

        except Exception as e:
            print(f"⚠️  기사 파싱 실패: {e}")
            return None

    @staticmethod
    def _remove_html_tags(text: str) -> str:
        """HTML 태그 제거"""
        import re
        clean_text = re.sub(r"<[^>]+>", "", text)
        clean_text = clean_text.replace("&quot;", '"')
        clean_text = clean_text.replace("&apos;", "'")
        clean_text = clean_text.replace("&amp;", "&")
        clean_text = clean_text.replace("&lt;", "<")
        clean_text = clean_text.replace("&gt;", ">")
        return clean_text.strip()

    @staticmethod
    def _parse_pubdate(pub_date_str: str) -> Optional[datetime]:
        """
        네이버 API pubDate 파싱 (RFC 822 형식)
        예: "Mon, 11 Dec 2023 10:30:00 +0900"
        """
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(pub_date_str)
        except Exception:
            return None

    @staticmethod
    def _extract_source(url: str) -> str:
        """URL에서 매체명 추출"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc

            # 도메인에서 매체명 추출 (간단한 규칙)
            if "naver.com" in domain:
                return "네이버뉴스"
            elif "chosun.com" in domain:
                return "조선일보"
            elif "joongang.co.kr" in domain:
                return "중앙일보"
            elif "donga.com" in domain:
                return "동아일보"
            elif "khan.co.kr" in domain:
                return "경향신문"
            elif "hani.co.kr" in domain:
                return "한겨레"
            elif "mk.co.kr" in domain:
                return "매일경제"
            elif "hankyung.com" in domain:
                return "한국경제"
            elif "ytn.co.kr" in domain:
                return "YTN"
            elif "sbs.co.kr" in domain:
                return "SBS"
            elif "kbs.co.kr" in domain:
                return "KBS"
            elif "mbc.co.kr" in domain:
                return "MBC"
            else:
                # 도메인의 두 번째 레벨 도메인을 매체명으로 사용
                parts = domain.split(".")
                if len(parts) >= 2:
                    return parts[-2].upper()
                return domain

        except Exception:
            return "Unknown"

    def get_trending_news(
        self,
        keywords: List[str],
        articles_per_keyword: int = 5,
    ) -> Dict[str, List[NewsArticle]]:
        """
        여러 키워드에 대한 뉴스 일괄 수집

        Args:
            keywords: 검색할 키워드 리스트
            articles_per_keyword: 키워드당 수집할 기사 수

        Returns:
            Dict[str, List[NewsArticle]]: 키워드별 기사 목록
        """
        result = {}

        for keyword in keywords:
            articles = self.fetch_articles_for_topic(
                topic=keyword,
                max_count=articles_per_keyword,
            )
            result[keyword] = articles

        return result
