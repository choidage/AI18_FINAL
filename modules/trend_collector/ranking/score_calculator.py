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

            for idx, trend in enumerate(trends):
                # 딕셔너리인지 TrendKeyword 객체인지 확인
                if isinstance(trend, dict):
                    keyword = trend.get("keyword", "").lower()  # 대소문자 무시
                    # 딕셔너리에서 점수 추출 (없으면 순위 기반 점수 계산)
                    if "score" in trend:
                        score = trend["score"]
                    elif "search_count" in trend:
                        # search_count를 점수로 사용 (정규화 필요)
                        score = min(trend["search_count"] / 100, 100)  # 최대 100점으로 제한
                    else:
                        # 순위 기반 점수 계산 (상위일수록 높은 점수)
                        score = (len(trends) - idx) / len(trends) * 100 if trends else 0
                    
                    metadata = trend.get("metadata", {})
                    rank = metadata.get("rank", 0) if metadata else trend.get("rank", idx + 1)
                    original_keyword = trend.get("keyword", "")
                else:
                    # TrendKeyword 객체인 경우
                    keyword = trend.keyword.lower()  # 대소문자 무시
                    score = trend.score
                    metadata = trend.metadata if hasattr(trend, 'metadata') else {}
                    rank = metadata.get("rank", 0) if isinstance(metadata, dict) else (idx + 1)
                    original_keyword = trend.keyword

                if not keyword:
                    continue

                if keyword not in keyword_scores:
                    keyword_scores[keyword] = {
                        "keyword": original_keyword,  # 원본 키워드 보존
                        "total_score": 0,
                        "sources": [],
                        "metadata": {}
                    }

                # 가중치 적용 점수
                weighted_score = score * weight

                keyword_scores[keyword]["total_score"] += weighted_score
                keyword_scores[keyword]["sources"].append(source)
                keyword_scores[keyword]["metadata"][source] = {
                    "score": score,
                    "rank": rank
                }

        # TrendKeyword 객체로 변환
        result_trends = []
        for data in keyword_scores.values():
            source_count = len(data["sources"])
            trend = TrendKeyword(
                keyword=data["keyword"],
                score=data["total_score"],
                source="aggregated",
                metadata={
                    "sources": data["sources"],
                    "source_count": source_count,
                    **data["metadata"]
                }
            )
            result_trends.append(trend)

        # 점수순 정렬
        result_trends.sort(key=lambda x: x.score, reverse=True)

        # 디버깅: 상위 3개 트렌드의 source_count 확인
        if result_trends:
            sample_trends = result_trends[:3]
            for trend in sample_trends:
                source_count = trend.metadata.get("source_count", "N/A") if isinstance(trend.metadata, dict) else "N/A"
                logger.debug(
                    f"Sample trend: {trend.keyword}, "
                    f"score={trend.score:.2f}, "
                    f"source_count={source_count}, "
                    f"sources={trend.metadata.get('sources', []) if isinstance(trend.metadata, dict) else []}"
                )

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
        if not trends:
            logger.warning("No trends provided to get_top_keywords")
            return []

        # 최소 소스 개수 필터링
        filtered_trends = []
        filtered_out_count = 0
        
        for trend in trends:
            # metadata가 딕셔너리인지 확인하고 안전하게 접근
            if hasattr(trend, 'metadata') and isinstance(trend.metadata, dict):
                source_count = trend.metadata.get("source_count", 0)
                sources = trend.metadata.get("sources", [])
            else:
                # metadata가 없거나 딕셔너리가 아닌 경우, sources 리스트 길이로 판단
                sources = trend.metadata.get("sources", []) if isinstance(trend.metadata, dict) else []
                source_count = len(sources) if isinstance(sources, list) else 1
            
            if source_count >= min_source_count:
                filtered_trends.append(trend)
            else:
                filtered_out_count += 1
                logger.debug(
                    f"Filtered out: {trend.keyword} "
                    f"(source_count={source_count} < {min_source_count}, sources={sources})"
                )

        logger.info(
            f"Filtered {len(filtered_trends)} trends (from {len(trends)} total, "
            f"{filtered_out_count} filtered out) "
            f"with min_source_count >= {min_source_count}"
        )

        # 필터링 결과가 없을 때 경고
        if len(filtered_trends) == 0 and len(trends) > 0:
            # source_count 분포 확인
            source_count_dist = {}
            for trend in trends:
                if hasattr(trend, 'metadata') and isinstance(trend.metadata, dict):
                    source_count = trend.metadata.get("source_count", 0)
                else:
                    sources = trend.metadata.get("sources", []) if isinstance(trend.metadata, dict) else []
                    source_count = len(sources) if isinstance(sources, list) else 1
                source_count_dist[source_count] = source_count_dist.get(source_count, 0) + 1
            
            logger.warning(
                f"No trends passed the filter (min_source_count >= {min_source_count}). "
                f"Source count distribution: {source_count_dist}. "
                f"Consider lowering min_source_count to 1 to see results."
            )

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
        # 검색 기반 모드 + 실시간 모드 모두 지원
        weights = {
            # 검색 기반 모드
            "naver": self.naver_weight,
            "google_trends": self.google_weight,
            "google_category": self.google_weight,
            "naver_datalab": self.naver_weight,
            "youtube": self.youtube_weight,
            # 실시간 모드 (동일한 가중치 적용)
            "naver_realtime": self.naver_weight,
            "google_trending_now": self.google_weight,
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

