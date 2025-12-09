"""
트렌드 점수 계산기
여러 소스의 트렌드 데이터를 통합하여 종합 점수를 산출합니다.
"""

from typing import List, Dict
from collections import Counter

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword

logger = get_logger(__name__)


class TrendScoreCalculator:
    """트렌드 점수 계산기"""

    def __init__(
        self,
        naver_weight: float = 0.3,
        google_weight: float = 0.4,
        youtube_weight: float = 0.3
    ):
        """
        초기화

        Args:
            naver_weight: 네이버 가중치
            google_weight: 구글 가중치
            youtube_weight: 유튜브 가중치
        """
        self.naver_weight = naver_weight
        self.google_weight = google_weight
        self.youtube_weight = youtube_weight

        # 가중치 정규화
        total_weight = naver_weight + google_weight + youtube_weight
        self.naver_weight /= total_weight
        self.google_weight /= total_weight
        self.youtube_weight /= total_weight

        logger.info(
            f"Initialized TrendScoreCalculator with weights: "
            f"naver={self.naver_weight:.2f}, google={self.google_weight:.2f}, "
            f"youtube={self.youtube_weight:.2f}"
        )

    def calculate_scores(self, trends_by_source: Dict[str, List[TrendKeyword]]) -> List[TrendKeyword]:
        """
        여러 소스의 트렌드를 통합하여 종합 점수를 계산합니다.

        Args:
            trends_by_source: 소스별 트렌드 딕셔너리
                {"naver": [...], "google_trends": [...], "youtube": [...]}

        Returns:
            List[TrendKeyword]: 종합 점수가 계산된 트렌드 리스트
        """
        logger.info("Calculating综合 scores...")

        # 키워드별 점수 집계
        keyword_scores = {}

        for source, trends in trends_by_source.items():
            weight = self._get_weight(source)

            for trend in trends:
                keyword = trend.keyword.lower()  # 대소문자 무시

                if keyword not in keyword_scores:
                    keyword_scores[keyword] = {
                        "keyword": trend.keyword,  # 원본 키워드 보존
                        "total_score": 0,
                        "sources": [],
                        "metadata": {}
                    }

                # 가중치 적용 점수
                weighted_score = trend.score * weight

                keyword_scores[keyword]["total_score"] += weighted_score
                keyword_scores[keyword]["sources"].append(source)
                keyword_scores[keyword]["metadata"][source] = {
                    "score": trend.score,
                    "rank": trend.metadata.get("rank", 0)
                }

        # TrendKeyword 객체로 변환
        result_trends = []
        for data in keyword_scores.values():
            trend = TrendKeyword(
                keyword=data["keyword"],
                score=data["total_score"],
                source="aggregated",
                metadata={
                    "sources": data["sources"],
                    "source_count": len(data["sources"]),
                    **data["metadata"]
                }
            )
            result_trends.append(trend)

        # 점수순 정렬
        result_trends.sort(key=lambda x: x.score, reverse=True)

        logger.info(f"Calculated scores for {len(result_trends)} unique keywords")
        return result_trends

    def get_top_keywords(
        self,
        trends: List[TrendKeyword],
        top_n: int = 10,
        min_source_count: int = 1
    ) -> List[TrendKeyword]:
        """
        상위 N개의 키워드를 반환합니다.

        Args:
            trends: 트렌드 리스트
            top_n: 반환할 개수
            min_source_count: 최소 소스 개수

        Returns:
            List[TrendKeyword]: 상위 키워드 리스트
        """
        # 최소 소스 개수 필터링
        filtered_trends = [
            trend for trend in trends
            if trend.metadata.get("source_count", 0) >= min_source_count
        ]

        # 상위 N개 반환
        return filtered_trends[:top_n]

    def _get_weight(self, source: str) -> float:
        """
        소스에 해당하는 가중치를 반환합니다.

        Args:
            source: 소스 이름

        Returns:
            float: 가중치
        """
        weights = {
            "naver": self.naver_weight,
            "google_trends": self.google_weight,
            "youtube": self.youtube_weight
        }

        return weights.get(source, 0.1)  # 기본값 0.1

    def get_keyword_statistics(self, trends: List[TrendKeyword]) -> Dict:
        """
        키워드 통계를 계산합니다.

        Args:
            trends: 트렌드 리스트

        Returns:
            Dict: 통계 정보
        """
        if not trends:
            return {}

        # 소스별 개수
        source_counter = Counter()
        for trend in trends:
            sources = trend.metadata.get("sources", [])
            for source in sources:
                source_counter[source] += 1

        # 점수 분포
        scores = [trend.score for trend in trends]

        return {
            "total_keywords": len(trends),
            "source_distribution": dict(source_counter),
            "avg_score": sum(scores) / len(scores),
            "max_score": max(scores),
            "min_score": min(scores),
            "multi_source_keywords": sum(
                1 for trend in trends
                if trend.metadata.get("source_count", 0) > 1
            )
        }
