"""
카테고리별 트렌드 점수 계산기
순위점수 + 소스점수 + 유사도점수 방식으로 최종점수 산정
"""

from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import numpy as np

from core.logging.logger import get_logger
from core.schemas.models import TrendKeyword

logger = get_logger(__name__)

# sentence-transformers 로드 시도
try:
    from sentence_transformers import SentenceTransformer, util
    SENTENCE_TRANSFORMER_AVAILABLE = True
    # 모델 로드 (한국어 지원 모델)
    _model = None
    
    def get_similarity_model():
        global _model
        if _model is None:
            try:
                _model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
                logger.info("Loaded sentence-transformer model")
            except Exception as e:
                logger.warning(f"Failed to load sentence-transformer: {e}")
                return None
        return _model
except ImportError:
    SENTENCE_TRANSFORMER_AVAILABLE = False
    logger.warning("sentence-transformers not available. Similarity scoring will be disabled.")
    
    def get_similarity_model():
        return None


@dataclass
class ScoredKeyword:
    """점수가 계산된 키워드"""
    rank: int
    category: str
    source: str  # google 또는 naver
    keyword: str
    final_score: float
    rank_score: float
    similarity_score: float
    source_score: float
    formula: str
    collected_at: datetime = None
    
    def to_dict(self) -> dict:
        return {
            "순위": self.rank,
            "카테고리": self.category,
            "소스": self.source,
            "키워드": self.keyword,
            "최종점수": self.final_score,
            "순위점수": self.rank_score,
            "유사도점수": self.similarity_score,
            "소스점수": self.source_score,
            "산정식": self.formula,
            "수집일시": self.collected_at.strftime("%Y-%m-%d %H:%M:%S") if self.collected_at else ""
        }


class CategoryTrendScorer:
    """카테고리별 트렌드 점수 계산기"""
    
    def __init__(self):
        """초기화"""
        self.similarity_model = get_similarity_model()
        self.similarity_threshold = 0.85  # 유사도 임계값
        logger.info(f"CategoryTrendScorer initialized. Similarity model: {'available' if self.similarity_model else 'not available'}")
    
    def calculate_rank_score(self, rank: int) -> float:
        """
        순위점수 계산
        1위=10점, 2위=9점, ... 10위=1점
        """
        if rank <= 0:
            return 0
        return max(11 - rank, 0)
    
    def calculate_source_score(self, source: str) -> float:
        """
        소스점수 계산
        네이버: +1점, 구글: +0점
        """
        if source.lower() == "naver":
            return 1.0
        return 0.0
    
    def calculate_similarity_score(
        self,
        keyword: str,
        compare_keywords: List[str]
    ) -> Tuple[float, Optional[str]]:
        """
        유사도점수 계산
        동일 카테고리 내에서 다른 소스의 키워드와 유사도 0.85 이상이면 +1점
        
        Returns:
            Tuple[float, Optional[str]]: (유사도점수, 유사한 키워드)
        """
        if not self.similarity_model or not compare_keywords:
            return 0.0, None
        
        try:
            # 키워드 임베딩
            keyword_embedding = self.similarity_model.encode(keyword, convert_to_tensor=True)
            compare_embeddings = self.similarity_model.encode(compare_keywords, convert_to_tensor=True)
            
            # 코사인 유사도 계산
            similarities = util.cos_sim(keyword_embedding, compare_embeddings)[0]
            
            # 최대 유사도 및 해당 키워드 찾기
            max_sim_idx = similarities.argmax().item()
            max_similarity = similarities[max_sim_idx].item()
            
            if max_similarity >= self.similarity_threshold:
                return 1.0, compare_keywords[max_sim_idx]
            
            return 0.0, None
            
        except Exception as e:
            logger.warning(f"Similarity calculation failed: {e}")
            return 0.0, None
    
    def score_category_trends(
        self,
        category_trends: Dict[str, Dict[str, List[TrendKeyword]]]
    ) -> Dict[str, List[ScoredKeyword]]:
        """
        카테고리별 트렌드 점수 계산
        
        Args:
            category_trends: {카테고리: {소스: [TrendKeyword, ...]}}
            
        Returns:
            Dict[str, List[ScoredKeyword]]: 카테고리별 점수 계산된 키워드 리스트
        """
        scored_by_category = {}
        
        for category, sources_data in category_trends.items():
            scored_keywords = []
            
            # 구글과 네이버 키워드 리스트 추출
            google_keywords = sources_data.get("google", [])
            naver_keywords = sources_data.get("naver", [])
            
            google_keyword_texts = [t.keyword for t in google_keywords]
            naver_keyword_texts = [t.keyword for t in naver_keywords]
            
            # 구글 키워드 점수 계산
            for idx, trend in enumerate(google_keywords):
                rank = idx + 1
                rank_score = self.calculate_rank_score(rank)
                source_score = self.calculate_source_score("google")
                similarity_score, similar_kw = self.calculate_similarity_score(
                    trend.keyword, naver_keyword_texts
                )
                
                final_score = rank_score + source_score + similarity_score
                
                # 산정식 생성
                formula_parts = [f"순위({rank_score:.0f})"]
                formula_parts.append(f"소스(0)")
                if similarity_score > 0:
                    formula_parts.append(f"유사도(1)")
                else:
                    formula_parts.append(f"유사도(0)")
                formula = " + ".join(formula_parts) + f" = {final_score:.0f}"
                
                scored_keywords.append(ScoredKeyword(
                    rank=0,  # 나중에 최종 순위 설정
                    category=category,
                    source="google",
                    keyword=trend.keyword,
                    final_score=final_score,
                    rank_score=rank_score,
                    similarity_score=similarity_score,
                    source_score=source_score,
                    formula=formula,
                    collected_at=trend.collected_at if hasattr(trend, 'collected_at') else datetime.now()
                ))
            
            # 네이버 키워드 점수 계산
            for idx, trend in enumerate(naver_keywords):
                rank = idx + 1
                rank_score = self.calculate_rank_score(rank)
                source_score = self.calculate_source_score("naver")
                similarity_score, similar_kw = self.calculate_similarity_score(
                    trend.keyword, google_keyword_texts
                )
                
                final_score = rank_score + source_score + similarity_score
                
                # 산정식 생성
                formula_parts = [f"순위({rank_score:.0f})"]
                formula_parts.append(f"소스(1)")
                if similarity_score > 0:
                    formula_parts.append(f"유사도(1)")
                else:
                    formula_parts.append(f"유사도(0)")
                formula = " + ".join(formula_parts) + f" = {final_score:.0f}"
                
                scored_keywords.append(ScoredKeyword(
                    rank=0,
                    category=category,
                    source="naver",
                    keyword=trend.keyword,
                    final_score=final_score,
                    rank_score=rank_score,
                    similarity_score=similarity_score,
                    source_score=source_score,
                    formula=formula,
                    collected_at=trend.collected_at if hasattr(trend, 'collected_at') else datetime.now()
                ))
            
            # 최종점수 기준 정렬 및 순위 부여
            scored_keywords.sort(key=lambda x: x.final_score, reverse=True)
            for i, kw in enumerate(scored_keywords):
                kw.rank = i + 1
            
            scored_by_category[category] = scored_keywords
            logger.info(f"Scored {len(scored_keywords)} keywords for category: {category}")
        
        return scored_by_category
    
    def get_top_n_per_category(
        self,
        scored_by_category: Dict[str, List[ScoredKeyword]],
        top_n: int = 5
    ) -> Dict[str, List[ScoredKeyword]]:
        """
        카테고리별 Top N 키워드 추출
        
        Args:
            scored_by_category: 점수 계산된 카테고리별 키워드
            top_n: 상위 N개
            
        Returns:
            Dict[str, List[ScoredKeyword]]: 카테고리별 Top N 키워드
        """
        return {
            cat: keywords[:top_n]
            for cat, keywords in scored_by_category.items()
        }
    
    def to_trend_keywords(
        self,
        scored_keywords: List[ScoredKeyword]
    ) -> List[TrendKeyword]:
        """
        ScoredKeyword를 TrendKeyword로 변환 (DB 저장용)
        """
        result = []
        for sk in scored_keywords:
            trend = TrendKeyword(
                keyword=sk.keyword,
                score=sk.final_score,
                source=sk.source,
                collected_at=sk.collected_at or datetime.now(),
                metadata={
                    "category": sk.category,
                    "rank": sk.rank,
                    "rank_score": sk.rank_score,
                    "similarity_score": sk.similarity_score,
                    "source_score": sk.source_score,
                    "formula": sk.formula
                },
                score_breakdown={
                    "rank_score": sk.rank_score,
                    "similarity_score": sk.similarity_score,
                    "source_score": sk.source_score,
                    "final_score": sk.final_score
                }
            )
            result.append(trend)
        return result

