"""
네이버 데이터랩 검색어 트렌드 API
공식 API를 사용하여 카테고리별 인기 검색어를 수집합니다.
"""

import os
import json
import urllib.request
from typing import List, Dict, Optional
from datetime import datetime, timedelta

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword, Category

logger = get_logger(__name__)


class NaverDatalabCollector:
    """
    네이버 데이터랩 검색어 트렌드 수집기

    참고: https://developers.naver.com/products/service-api/datalab/datalab.md
    """

    # 카테고리별 검색 키워드 매핑
    CATEGORY_KEYWORDS = {
        Category.SPORTS: [
            "야구", "축구", "농구", "배구", "골프", "테니스", "e스포츠", "올림픽", "월드컵"
        ],
        Category.ECONOMY: [
            "주식", "부동산", "금융", "경제", "코스피", "비트코인", "환율", "금리", "투자"
        ],
        Category.POLITICS: [
            "정치", "국회", "선거", "대통령", "법률", "정부", "정책", "여론조사"
        ],
        Category.ENTERTAINMENT: [
            "영화", "드라마", "예능", "음악", "아이돌", "배우", "가수", "연예인", "공연"
        ],
        Category.TECHNOLOGY: [
            "IT", "기술", "인공지능", "AI", "스마트폰", "반도체", "소프트웨어", "하드웨어", "클라우드"
        ],
    }

    def __init__(self, client_id: Optional[str] = None, client_secret: Optional[str] = None):
        """
        초기화

        Args:
            client_id: 네이버 API 클라이언트 ID
            client_secret: 네이버 API 클라이언트 시크릿
        """
        self.client_id = client_id or os.getenv("NAVER_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv("NAVER_CLIENT_SECRET", "")

        if not self.client_id or not self.client_secret:
            logger.warning("Naver Datalab API credentials not set. Set NAVER_CLIENT_ID and NAVER_CLIENT_SECRET")

        self.api_url = "https://openapi.naver.com/v1/datalab/search"

    def collect_trends(
        self,
        category: Category,
        limit: int = 10,
        time_unit: str = "date",
        days: int = 7
    ) -> List[TrendKeyword]:
        """
        카테고리별 트렌드 수집

        Args:
            category: 카테고리
            limit: 수집할 트렌드 수
            time_unit: 시간 단위 (date, week, month)
            days: 조회 기간 (일 수)

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        if not self.client_id or not self.client_secret:
            logger.error("Naver Datalab API credentials are required")
            return []

        # 카테고리별 키워드 가져오기
        keywords = self.CATEGORY_KEYWORDS.get(category, [])
        if not keywords:
            logger.warning(f"No keywords defined for category: {category.value}")
            return []

        # 날짜 범위 설정
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        # API 요청 데이터 구성
        request_body = {
            "startDate": start_date.strftime("%Y-%m-%d"),
            "endDate": end_date.strftime("%Y-%m-%d"),
            "timeUnit": time_unit,
            "keywordGroups": []
        }

        # 각 키워드를 개별 그룹으로 추가
        for idx, keyword in enumerate(keywords[:limit]):
            request_body["keywordGroups"].append({
                "groupName": keyword,
                "keywords": [keyword]
            })

        try:
            # API 요청
            request = urllib.request.Request(self.api_url)
            request.add_header("X-Naver-Client-Id", self.client_id)
            request.add_header("X-Naver-Client-Secret", self.client_secret)
            request.add_header("Content-Type", "application/json")

            response = urllib.request.urlopen(request, json.dumps(request_body).encode("utf-8"))
            response_code = response.getcode()

            if response_code == 200:
                response_body = response.read().decode("utf-8")
                data = json.loads(response_body)

                # 응답 데이터 파싱
                trends = self._parse_response(data, category)
                logger.info(f"Collected {len(trends)} trends from Naver Datalab for {category.value}")
                return trends[:limit]
            else:
                logger.error(f"Naver Datalab API error: {response_code}")
                return []

        except Exception as e:
            logger.error(f"Failed to collect from Naver Datalab: {e}")
            return []

    def _parse_response(self, data: Dict, category: Category) -> List[TrendKeyword]:
        """
        API 응답 데이터 파싱

        Args:
            data: API 응답 데이터
            category: 카테고리

        Returns:
            List[TrendKeyword]: 파싱된 트렌드 리스트
        """
        trends = []

        try:
            results = data.get("results", [])

            for result in results:
                keyword = result.get("title", "")
                data_points = result.get("data", [])

                if not data_points:
                    continue

                # 최근 데이터 기준으로 점수 계산
                recent_ratio = data_points[-1].get("ratio", 0)

                # 증가율 계산 (최근 vs 시작)
                start_ratio = data_points[0].get("ratio", 1)
                growth_rate = ((recent_ratio - start_ratio) / max(start_ratio, 1)) * 100 if start_ratio else 0

                # 평균 검색 비율
                avg_ratio = sum(d.get("ratio", 0) for d in data_points) / len(data_points)

                # 점수 계산: 최근 검색량(50%) + 증가율(30%) + 평균(20%)
                score = (recent_ratio * 0.5) + (max(growth_rate, 0) * 0.3) + (avg_ratio * 0.2)

                trend = TrendKeyword(
                    keyword=keyword,
                    score=score,
                    source="naver_datalab",
                    category=category,
                    collected_at=datetime.now(),
                    metadata={
                        "recent_ratio": recent_ratio,
                        "growth_rate": growth_rate,
                        "avg_ratio": avg_ratio,
                        "data_points": len(data_points)
                    },
                    score_breakdown={
                        "recent_ratio": recent_ratio * 0.5,
                        "growth_rate": max(growth_rate, 0) * 0.3,
                        "avg_ratio": avg_ratio * 0.2
                    }
                )
                trends.append(trend)

            # 점수순 정렬
            trends.sort(key=lambda x: x.score, reverse=True)

        except Exception as e:
            logger.error(f"Failed to parse Naver Datalab response: {e}")

        return trends

    def get_keyword_trend_data(
        self,
        keywords: List[str],
        days: int = 30,
        time_unit: str = "date"
    ) -> Dict:
        """
        특정 키워드들의 트렌드 데이터 조회

        Args:
            keywords: 키워드 리스트 (최대 5개)
            days: 조회 기간 (일 수)
            time_unit: 시간 단위 (date, week, month)

        Returns:
            Dict: 트렌드 데이터
        """
        if not self.client_id or not self.client_secret:
            logger.error("Naver Datalab API credentials are required")
            return {}

        if len(keywords) > 5:
            logger.warning("Naver Datalab API supports up to 5 keywords. Using first 5.")
            keywords = keywords[:5]

        # 날짜 범위 설정
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        # API 요청 데이터 구성
        request_body = {
            "startDate": start_date.strftime("%Y-%m-%d"),
            "endDate": end_date.strftime("%Y-%m-%d"),
            "timeUnit": time_unit,
            "keywordGroups": []
        }

        for keyword in keywords:
            request_body["keywordGroups"].append({
                "groupName": keyword,
                "keywords": [keyword]
            })

        try:
            request = urllib.request.Request(self.api_url)
            request.add_header("X-Naver-Client-Id", self.client_id)
            request.add_header("X-Naver-Client-Secret", self.client_secret)
            request.add_header("Content-Type", "application/json")

            response = urllib.request.urlopen(request, json.dumps(request_body).encode("utf-8"))
            response_code = response.getcode()

            if response_code == 200:
                response_body = response.read().decode("utf-8")
                return json.loads(response_body)
            else:
                logger.error(f"Naver Datalab API error: {response_code}")
                return {}

        except Exception as e:
            logger.error(f"Failed to get keyword trend data: {e}")
            return {}


# 사용 예시
if __name__ == "__main__":
    """
    네이버 데이터랩 API 테스트

    환경 변수 설정 필요:
    - NAVER_CLIENT_ID
    - NAVER_CLIENT_SECRET
    """

    collector = NaverDatalabCollector()

    # 스포츠 카테고리 트렌드 수집
    sports_trends = collector.collect_trends(Category.SPORTS, limit=10)

    print(f"\n📊 스포츠 카테고리 트렌드 (Top 10):")
    print("=" * 60)
    for idx, trend in enumerate(sports_trends, 1):
        print(f"{idx}. {trend.keyword} - Score: {trend.score:.2f}")
        print(f"   Growth: {trend.metadata.get('growth_rate', 0):.2f}%")
        print(f"   Recent Ratio: {trend.metadata.get('recent_ratio', 0):.2f}")
        print()
