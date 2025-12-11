"""
네이버 뉴스 본문 크롤러
네이버 뉴스 URL에서 본문 내용을 추출합니다.
"""

import requests
from bs4 import BeautifulSoup
from typing import Optional
import re


class NaverNewsCrawler:
    """네이버 뉴스 본문 크롤러"""

    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

    def crawl_article_content(self, url: str) -> Optional[str]:
        """
        네이버 뉴스 기사 본문 크롤링

        Args:
            url: 네이버 뉴스 기사 URL

        Returns:
            str: 기사 본문 텍스트 (실패 시 None)
        """
        try:
            # 네이버 뉴스 URL이 아니면 기본 크롤링
            if "news.naver.com" not in url:
                return self._crawl_generic_article(url)

            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # 네이버 뉴스 본문 추출 (여러 패턴 시도)
            content = None

            # 패턴 1: article#dic_area (최신 네이버 뉴스)
            article_body = soup.select_one("article#dic_area")
            if article_body:
                content = article_body.get_text(strip=True, separator="\n")

            # 패턴 2: div#articleBodyContents (구 네이버 뉴스)
            if not content:
                article_body = soup.select_one("div#articleBodyContents")
                if article_body:
                    # 불필요한 스크립트/광고 제거
                    for tag in article_body.select("script, style, .ad_area"):
                        tag.decompose()
                    content = article_body.get_text(strip=True, separator="\n")

            # 패턴 3: div.article_body (모바일 뉴스)
            if not content:
                article_body = soup.select_one("div.article_body")
                if article_body:
                    content = article_body.get_text(strip=True, separator="\n")

            # 본문 정제
            if content:
                content = self._clean_content(content)

            return content

        except Exception as e:
            print(f"❌ 본문 크롤링 실패 ({url}): {e}")
            return None

    def _crawl_generic_article(self, url: str) -> Optional[str]:
        """
        일반 뉴스 사이트 크롤링 (네이버 외)

        Args:
            url: 뉴스 기사 URL

        Returns:
            str: 기사 본문 (실패 시 None)
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # 일반적인 본문 패턴들 시도
            patterns = [
                "article",
                "div.article_body",
                "div.article-body",
                "div.news_body",
                "div.newsBody",
                "div.content",
            ]

            for pattern in patterns:
                article_body = soup.select_one(pattern)
                if article_body:
                    # 불필요한 태그 제거
                    for tag in article_body.select("script, style, .ad, .advertisement"):
                        tag.decompose()

                    content = article_body.get_text(strip=True, separator="\n")
                    if content and len(content) > 100:  # 최소 길이 확인
                        return self._clean_content(content)

            return None

        except Exception as e:
            print(f"❌ 일반 뉴스 크롤링 실패 ({url}): {e}")
            return None

    def _clean_content(self, content: str) -> str:
        """
        본문 텍스트 정제

        Args:
            content: 원본 본문

        Returns:
            str: 정제된 본문
        """
        # 불필요한 공백 제거
        content = re.sub(r"\n{3,}", "\n\n", content)
        content = re.sub(r" {2,}", " ", content)

        # 네이버 뉴스 특정 문구 제거
        remove_phrases = [
            "// flash 오류를 우회하기 위한 함수 추가",
            "function _flash_removeCallback",
            "무단전재 및 재배포 금지",
            "ⓒ",
            "Copyright ⓒ",
        ]

        for phrase in remove_phrases:
            content = content.replace(phrase, "")

        return content.strip()
