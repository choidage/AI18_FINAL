"""
신뢰도 점수 계산기
매체 신뢰도, 내용 품질, 최신성을 종합하여 신뢰도 점수를 산출합니다.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
from core.schemas.models import NewsArticle


class CredibilityScorer:
    """기사 신뢰도 점수 계산기"""

    # 매체 신뢰도 점수 (0-40점)
    MEDIA_CREDIBILITY = {
        # 주요 일간지
        "조선일보": 35,
        "중앙일보": 35,
        "동아일보": 35,
        "한겨레": 35,
        "경향신문": 35,
        # 경제지
        "매일경제": 38,
        "한국경제": 38,
        "서울경제": 35,
        "헤럴드경제": 35,
        # 방송사
        "KBS": 40,
        "MBC": 40,
        "SBS": 40,
        "YTN": 38,
        # 통신사
        "연합뉴스": 40,
        "뉴시스": 35,
        "뉴스1": 35,
        # 기타
        "네이버뉴스": 30,
    }

    # 기본 신뢰도 점수 (위에 없는 매체)
    DEFAULT_MEDIA_SCORE = 25

    def __init__(self, min_credibility_score: int = 70):
        """
        신뢰도 점수 계산기 초기화

        Args:
            min_credibility_score: 최소 신뢰도 점수 기준 (기본값: 70점)
        """
        self.min_credibility_score = min_credibility_score

    def calculate_credibility(self, article: NewsArticle) -> float:
        """
        기사의 신뢰도 점수 계산

        Args:
            article: NewsArticle 객체

        Returns:
            float: 0-100 사이의 신뢰도 점수
        """
        # 1. 매체 신뢰도 점수 (0-40점)
        media_score = self._get_media_score(article.source)

        # 2. 내용 품질 점수 (0-40점)
        content_score = self._calculate_content_quality(article)

        # 3. 최신성 점수 (0-20점)
        recency_score = self._calculate_recency_score(article.published_at)

        # 총점 계산
        total_score = media_score + content_score + recency_score

        # 점수 상세 정보를 메타데이터에 저장
        article.metadata["credibility_breakdown"] = {
            "media_score": media_score,
            "content_score": content_score,
            "recency_score": recency_score,
            "total_score": total_score,
        }

        return round(total_score, 2)

    def _get_media_score(self, source: str) -> float:
        """
        매체 신뢰도 점수 반환

        Args:
            source: 매체명

        Returns:
            float: 매체 신뢰도 점수 (0-40점)
        """
        return self.MEDIA_CREDIBILITY.get(source, self.DEFAULT_MEDIA_SCORE)

    def _calculate_content_quality(self, article: NewsArticle) -> float:
        """
        내용 품질 점수 계산

        Args:
            article: NewsArticle 객체

        Returns:
            float: 내용 품질 점수 (0-40점)
        """
        score = 0.0

        # 1. 제목 길이 체크 (0-10점)
        title_len = len(article.title)
        if 10 <= title_len <= 50:
            score += 10
        elif 5 <= title_len < 10 or 50 < title_len <= 80:
            score += 7
        else:
            score += 3

        # 2. 본문 길이 체크 (0-15점)
        content_len = len(article.content)
        if content_len >= 200:
            score += 15
        elif content_len >= 100:
            score += 12
        elif content_len >= 50:
            score += 8
        else:
            score += 3

        # 3. URL 유효성 체크 (0-5점)
        if article.url and article.url.startswith("http"):
            score += 5

        # 4. 중복 체크 (0-10점)
        # 기사 제목과 본문이 중복되지 않는지 확인
        if article.title and article.content:
            title_words = set(article.title.split())
            content_words = set(article.content.split())
            overlap = len(title_words & content_words) / max(len(title_words), 1)

            # 중복도가 낮을수록 좋음 (완전히 다른 내용 = 10점, 많이 겹침 = 5점)
            if overlap < 0.3:
                score += 10
            elif overlap < 0.6:
                score += 7
            else:
                score += 5

        return score

    def _calculate_recency_score(self, published_at: Optional[datetime]) -> float:
        """
        최신성 점수 계산

        Args:
            published_at: 발행 시간

        Returns:
            float: 최신성 점수 (0-20점)
        """
        if not published_at:
            return 10  # 발행 시간 정보 없으면 중간 점수

        now = datetime.now(published_at.tzinfo) if published_at.tzinfo else datetime.now()
        time_diff = now - published_at

        # 시간 차이에 따른 점수
        if time_diff < timedelta(hours=6):
            return 20  # 6시간 이내: 최고점
        elif time_diff < timedelta(hours=24):
            return 18  # 24시간 이내
        elif time_diff < timedelta(days=3):
            return 15  # 3일 이내
        elif time_diff < timedelta(days=7):
            return 12  # 7일 이내
        elif time_diff < timedelta(days=14):
            return 8  # 14일 이내
        else:
            return 5  # 14일 이상 경과

    def filter_by_credibility(
        self,
        articles: List[NewsArticle],
        calculate_scores: bool = True,
    ) -> List[NewsArticle]:
        """
        신뢰도 기준으로 기사 필터링

        Args:
            articles: NewsArticle 리스트
            calculate_scores: True면 점수 계산 후 필터링, False면 기존 점수 사용

        Returns:
            List[NewsArticle]: 신뢰도 기준을 통과한 기사 리스트
        """
        filtered = []

        for article in articles:
            # 점수 계산
            if calculate_scores or article.credibility_score is None:
                score = self.calculate_credibility(article)
                article.credibility_score = score
            else:
                score = article.credibility_score

            # 최소 점수 이상만 통과
            if score >= self.min_credibility_score:
                filtered.append(article)

        return filtered

    def rank_articles(
        self,
        articles: List[NewsArticle],
        calculate_scores: bool = True,
    ) -> List[NewsArticle]:
        """
        신뢰도 점수 순으로 기사 정렬

        Args:
            articles: NewsArticle 리스트
            calculate_scores: True면 점수 계산 후 정렬, False면 기존 점수 사용

        Returns:
            List[NewsArticle]: 신뢰도 점수 높은 순으로 정렬된 기사 리스트
        """
        # 점수 계산
        if calculate_scores:
            for article in articles:
                if article.credibility_score is None:
                    article.credibility_score = self.calculate_credibility(article)

        # 점수 순으로 정렬 (높은 순)
        sorted_articles = sorted(
            articles,
            key=lambda x: x.credibility_score or 0,
            reverse=True,
        )

        return sorted_articles

    def get_top_articles(
        self,
        articles: List[NewsArticle],
        top_n: int = 5,
        min_score: Optional[int] = None,
    ) -> List[NewsArticle]:
        """
        상위 N개 신뢰도 높은 기사 선택

        Args:
            articles: NewsArticle 리스트
            top_n: 선택할 상위 기사 개수
            min_score: 최소 점수 (None이면 self.min_credibility_score 사용)

        Returns:
            List[NewsArticle]: 상위 N개 기사
        """
        min_score = min_score or self.min_credibility_score

        # 점수 계산 및 정렬
        ranked = self.rank_articles(articles, calculate_scores=True)

        # 최소 점수 이상 필터링
        filtered = [a for a in ranked if (a.credibility_score or 0) >= min_score]

        # 상위 N개 선택
        return filtered[:top_n]

    def get_credibility_stats(self, articles: List[NewsArticle]) -> Dict:
        """
        기사 신뢰도 통계 반환

        Args:
            articles: NewsArticle 리스트

        Returns:
            Dict: 통계 정보
        """
        if not articles:
            return {
                "count": 0,
                "avg_score": 0,
                "max_score": 0,
                "min_score": 0,
                "passed_count": 0,
                "failed_count": 0,
            }

        scores = [a.credibility_score for a in articles if a.credibility_score is not None]

        if not scores:
            # 점수가 없으면 계산
            for article in articles:
                article.credibility_score = self.calculate_credibility(article)
            scores = [a.credibility_score for a in articles]

        passed_count = sum(1 for s in scores if s >= self.min_credibility_score)

        return {
            "count": len(articles),
            "avg_score": round(sum(scores) / len(scores), 2) if scores else 0,
            "max_score": max(scores) if scores else 0,
            "min_score": min(scores) if scores else 0,
            "passed_count": passed_count,
            "failed_count": len(articles) - passed_count,
            "pass_rate": round(passed_count / len(articles) * 100, 2) if articles else 0,
        }
