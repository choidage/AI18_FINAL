"""
출처 검증 모듈 인터페이스
메인 워크플로우와 연결하기 위한 외부 API를 제공합니다.
"""

from typing import List, Dict, Optional
from modules.source_verifier.service import SourceVerifierService


class SourceVerifierInterface:
    """
    출처 검증 모듈의 외부 인터페이스
    다른 모듈(워크플로우, rag_generator 등)에서 사용하기 위한 간단한 API 제공
    """

    def __init__(
        self,
        min_credibility_score: int = 70,
        top_n_articles: int = 5,
        embedding_model: str = "local",
        embedding_api_key: Optional[str] = None,
        use_article_crawler: bool = True,
    ):
        """
        인터페이스 초기화

        Args:
            min_credibility_score: 최소 신뢰도 점수
            top_n_articles: 키워드당 선택할 상위 기사 수
            embedding_model: 임베딩 모델 이름(local 또는 OpenAI 모델명)
            embedding_api_key: OpenAI 임베딩 사용 시 API 키
            use_article_crawler: 네이버 뉴스 본문 크롤링 여부
        """
        self.service = SourceVerifierService(
            min_credibility_score=min_credibility_score,
            top_n_articles=top_n_articles,
            embedding_model=embedding_model,
            embedding_api_key=embedding_api_key,
            use_article_crawler=use_article_crawler,
        )
        self.min_credibility_score = min_credibility_score
        self.top_n_articles = top_n_articles

    def verify_and_store_sources(
        self,
        keywords: List[str],
        max_fetch_per_keyword: int = 20,
        category_map: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Dict]:
        """
        키워드 리스트에 대해 뉴스 검색 → 검증 → 저장 전체 프로세스 실행

        Args:
            keywords: 검색할 키워드 리스트
            max_fetch_per_keyword: 키워드당 최대 수집 기사 수
            category_map: 키워드별 카테고리 매핑 (예: {"손흥민": "스포츠"})

        Returns:
            Dict[str, Dict]: 키워드별 처리 결과
        """
        return self.service.process_keywords(
            keywords=keywords,
            max_fetch_per_keyword=max_fetch_per_keyword,
            category_map=category_map,
        )

    def get_verified_articles(
        self,
        keyword: str,
        top_k: int = 5,
    ) -> List[Dict]:
        """
        벡터 DB에서 검증된 기사 검색

        Args:
            keyword: 검색 키워드
            top_k: 반환할 상위 문서 수

        Returns:
            List[Dict]: 검색된 기사 리스트
        """
        return self.service.get_articles_from_vectordb(
            keyword=keyword,
            top_k=top_k,
        )

    def get_vectordb_stats(self) -> Dict:
        """
        벡터 DB 통계 정보 조회

        Returns:
            Dict: 통계 정보
        """
        return self.service.chroma_client.get_stats()

    def get_retriever(
        self,
        top_k: int = 5,
        keyword_filter: Optional[str] = None,
    ):
        """
        LangChain에서 사용할 수 있는 리트리버 반환

        Args:
            top_k: 검색 결과 개수
            keyword_filter: 특정 키워드로 메타데이터 필터링

        Returns:
            BaseRetriever: LangChain 호환 리트리버
        """
        return self.service.get_retriever(top_k=top_k, keyword_filter=keyword_filter)


# 전역 인스턴스 (선택적)
source_verifier = SourceVerifierInterface()
