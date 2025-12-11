"""
출처 검증 서비스
뉴스 수집 → 검증 → 벡터스토어 저장의 전체 프로세스를 관리합니다.
"""

from typing import List, Dict, Optional, Set
from core.schemas.models import NewsArticle
from modules.source_verifier.fetcher.naver_news_api import NaverNewsAPI
from modules.source_verifier.fetcher.article_crawler import NaverNewsCrawler
from modules.source_verifier.scoring.credibility_score import CredibilityScorer
from modules.source_verifier.vectorstore.embedder import TextEmbedder
from modules.source_verifier.vectorstore.chroma_client import ChromaDBClient
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever


class SourceVerifierService:
    """출처 검증 서비스 - 뉴스 수집부터 벡터 DB 저장까지의 전체 프로세스"""

    def __init__(
        self,
        min_credibility_score: int = 70,
        top_n_articles: int = 5,
        embedding_model: str = "local",
        embedding_api_key: Optional[str] = None,
        use_article_crawler: bool = True,
    ):
        """
        출처 검증 서비스 초기화

        Args:
            min_credibility_score: 최소 신뢰도 점수
            top_n_articles: 키워드당 선택할 상위 기사 수
            embedding_model: 임베딩 모델(local 또는 OpenAI 모델명)
            embedding_api_key: OpenAI 임베딩 사용 시 API 키
            use_article_crawler: 뉴스 본문 크롤링 사용 여부
        """
        self.min_credibility_score = min_credibility_score
        self.top_n_articles = top_n_articles
        self.embedding_model = embedding_model

        # 각 컴포넌트 초기화
        self.news_api = NaverNewsAPI()
        self.scorer = CredibilityScorer(min_credibility_score=min_credibility_score)
        self.embedder = TextEmbedder(model=embedding_model, api_key=embedding_api_key)
        self.chroma_client = ChromaDBClient()
        self.article_crawler = NaverNewsCrawler() if use_article_crawler else None

    def process_keyword(
        self,
        keyword: str,
        max_fetch: int = 20,
        category: Optional[str] = None,
    ) -> Dict:
        """
        단일 키워드에 대한 전체 프로세스 실행
        1. 뉴스 검색
        2. 신뢰도 스코어링
        3. 상위 5개 선택
        4. 벡터 DB 저장

        Args:
            keyword: 검색 키워드
            max_fetch: 최대 수집 기사 수

        Returns:
            Dict: 처리 결과 정보
        """
        print(f"\n{'='*60}")
        print(f"🔍 키워드: '{keyword}' 처리 시작")
        print(f"{'='*60}")

        # 1. 뉴스 검색
        print(f"\n[1/4] 뉴스 검색 중...")
        articles = self.news_api.fetch_articles_for_topic(
            topic=keyword,
            max_count=max_fetch,
        )
        raw_fetched_count = len(articles)

        # 카테고리 메타데이터 주입 (상위 단계가 제공한 경우)
        if category:
            for article in articles:
                article.metadata["category"] = category

        if not articles:
            print(f"⚠️  '{keyword}' 관련 뉴스를 찾을 수 없습니다.")
            return {
                "keyword": keyword,
                "fetched_count": 0,
                "passed_count": 0,
                "selected_count": 0,
                "saved_count": 0,
                "articles": [],
            }

        print(f"✅ {len(articles)}개 기사 수집 완료")

        # 1-1. 중복 제거 (URL/제목 기준)
        articles = self._deduplicate_articles(articles)
        if not articles:
            print(f"⚠️  중복 제거 후 남은 기사가 없습니다.")
            return {
                "keyword": keyword,
                "fetched_count": raw_fetched_count,
                "passed_count": 0,
                "selected_count": 0,
                "saved_count": 0,
                "articles": [],
            }

        # 1-2. 본문 크롤링으로 내용 보강
        if self.article_crawler:
            articles = self._enrich_articles_with_content(articles)

        # 2. 신뢰도 스코어링
        print(f"\n[2/4] 신뢰도 점수 계산 중...")
        for article in articles:
            article.credibility_score = self.scorer.calculate_credibility(article)

        # 통계 출력
        stats = self.scorer.get_credibility_stats(articles)
        print(f"📊 신뢰도 통계:")
        print(f"   - 평균 점수: {stats['avg_score']:.2f}")
        print(f"   - 최고 점수: {stats['max_score']:.2f}")
        print(f"   - 최저 점수: {stats['min_score']:.2f}")
        print(f"   - 통과 기사: {stats['passed_count']}/{stats['count']} ({stats['pass_rate']:.1f}%)")

        # 3. 상위 N개 선택
        print(f"\n[3/4] 상위 {self.top_n_articles}개 기사 선택 중...")
        top_articles = self.scorer.get_top_articles(
            articles=articles,
            top_n=self.top_n_articles,
            min_score=self.min_credibility_score,
        )

        if not top_articles:
            print(f"⚠️  신뢰도 기준({self.min_credibility_score}점)을 통과한 기사가 없습니다.")
            return {
                "keyword": keyword,
                "fetched_count": len(articles),
                "passed_count": 0,
                "selected_count": 0,
                "saved_count": 0,
                "articles": [],
            }

        print(f"✅ {len(top_articles)}개 기사 선택 완료")
        self._print_selected_articles(top_articles)

        # 4. 벡터 DB 저장
        print(f"\n[4/4] 벡터 DB에 저장 중...")
        saved_count = self._save_to_vectordb(keyword, top_articles)
        print(f"✅ {saved_count}개 기사 저장 완료")

        result = {
            "keyword": keyword,
            "fetched_count": raw_fetched_count,
            "passed_count": stats['passed_count'],
            "selected_count": len(top_articles),
            "saved_count": saved_count,
            "articles": top_articles,
        }

        print(f"\n{'='*60}")
        print(f"✨ 키워드 '{keyword}' 처리 완료!")
        print(f"{'='*60}\n")

        return result

    def process_keywords(
        self,
        keywords: List[str],
        max_fetch_per_keyword: int = 20,
        category_map: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Dict]:
        """
        여러 키워드에 대한 전체 프로세스 일괄 실행

        Args:
            keywords: 검색할 키워드 리스트
            max_fetch_per_keyword: 키워드당 최대 수집 기사 수
            category_map: 키워드별 카테고리 매핑 (예: {"손흥민": "스포츠"})

        Returns:
            Dict[str, Dict]: 키워드별 처리 결과
        """
        results = {}

        print(f"\n🚀 총 {len(keywords)}개 키워드 처리 시작\n")

        for i, keyword in enumerate(keywords, 1):
            print(f"\n[{i}/{len(keywords)}] 키워드 처리 중...")
            kw_category = category_map.get(keyword) if category_map else None
            result = self.process_keyword(
                keyword=keyword,
                max_fetch=max_fetch_per_keyword,
                category=kw_category,
            )
            results[keyword] = result

        # 전체 통계 출력
        self._print_overall_stats(results)

        return results

    def _deduplicate_articles(self, articles: List[NewsArticle]) -> List[NewsArticle]:
        """URL/제목 기준으로 중복 기사를 제거합니다."""
        unique_articles: List[NewsArticle] = []
        seen_keys: Set[str] = set()
        removed = 0

        for article in articles:
            dedup_key = None

            # URL 우선 기준
            if article.url:
                from urllib.parse import urlparse, urlunparse

                parsed = urlparse(article.url)
                # 쿼리 스트링 제거한 표준 URL
                dedup_key = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))

            # URL이 없거나 빈 경우 제목 기반 키 사용
            if not dedup_key and article.title:
                normalized_title = "".join(
                    ch.lower() for ch in article.title if ch.isalnum() or ch.isspace()
                ).strip()
                dedup_key = normalized_title

            # 키가 여전히 없으면 스킵
            if not dedup_key:
                unique_articles.append(article)
                continue

            if dedup_key in seen_keys:
                removed += 1
                continue

            seen_keys.add(dedup_key)
            article.metadata["dedup_key"] = dedup_key
            unique_articles.append(article)

        if removed:
            print(f"♻️  중복 기사 {removed}개 제거 (남은 {len(unique_articles)}개)")

        return unique_articles

    def _enrich_articles_with_content(
        self,
        articles: List[NewsArticle],
        min_length: int = 150,
    ) -> List[NewsArticle]:
        """
        크롤링으로 본문을 보강합니다.

        Args:
            articles: 기사 목록
            min_length: 크롤링 시도 기준이 되는 최소 길이

        Returns:
            List[NewsArticle]: 보강된 기사 목록
        """
        if not self.article_crawler:
            return articles

        enriched = []
        success, fail = 0, 0

        for article in articles:
            # 이미 충분한 본문이 있으면 그대로 사용
            if article.content and len(article.content) >= min_length:
                enriched.append(article)
                continue

            if not article.url:
                enriched.append(article)
                continue

            full_content = self.article_crawler.crawl_article_content(article.url)
            if full_content and len(full_content) >= min_length:
                article.content = full_content
                success += 1
            else:
                fail += 1

            enriched.append(article)

        if success or fail:
            print(f"🧹 본문 보강 완료 - 성공 {success}건 / 실패 {fail}건")

        return enriched

    def _save_to_vectordb(self, keyword: str, articles: List[NewsArticle]) -> int:
        """
        선택된 기사를 벡터 DB에 저장

        Args:
            keyword: 키워드
            articles: NewsArticle 리스트

        Returns:
            int: 저장된 기사 수
        """
        if not articles:
            return 0

        # 각 기사에 대해 임베딩 생성 및 저장
        saved_count = 0
        for article in articles:
            try:
                # 문서 텍스트 생성 (제목 + 본문)
                document = f"{article.title}\n\n{article.content}"

                # 임베딩 생성
                embedding = self.embedder.generate_embedding(document)

                # 메타데이터 구성
                metadata = {
                    "keyword": keyword,
                    "category": article.metadata.get("category", "미분류"),
                    "title": article.title,
                    "source": article.source,
                    "url": article.url,
                    "published_at": article.published_at.isoformat() if article.published_at else None,
                    "credibility_score": article.credibility_score,
                    "embedding_model": self.embedding_model,
                }

                # ChromaDB에 저장
                self.chroma_client.add_document(
                    document=document,
                    embedding=embedding,
                    metadata=metadata,
                    doc_id=f"{keyword}_{article.url}",
                )

                saved_count += 1

            except Exception as e:
                print(f"⚠️  기사 저장 실패 ({article.title[:30]}...): {e}")
                continue

        return saved_count

    def _print_selected_articles(self, articles: List[NewsArticle]) -> None:
        """선택된 기사 정보 출력"""
        print(f"\n📋 선택된 기사 목록:")
        print(f"{'순위':<5} {'점수':<8} {'매체':<12} {'제목':<40}")
        print("-" * 70)

        for i, article in enumerate(articles, 1):
            title = article.title[:40] + "..." if len(article.title) > 40 else article.title
            print(f"{i:<5} {article.credibility_score:<8.2f} {article.source:<12} {title}")

    def _print_overall_stats(self, results: Dict[str, Dict]) -> None:
        """전체 처리 통계 출력"""
        total_fetched = sum(r["fetched_count"] for r in results.values())
        total_passed = sum(r["passed_count"] for r in results.values())
        total_selected = sum(r["selected_count"] for r in results.values())
        total_saved = sum(r["saved_count"] for r in results.values())

        print(f"\n{'='*60}")
        print(f"📊 전체 처리 결과 요약")
        print(f"{'='*60}")
        print(f"총 키워드 수: {len(results)}개")
        print(f"총 수집 기사: {total_fetched}개")
        print(f"신뢰도 통과: {total_passed}개 ({total_passed/max(total_fetched,1)*100:.1f}%)")
        print(f"선택된 기사: {total_selected}개")
        print(f"저장된 기사: {total_saved}개")
        print(f"{'='*60}\n")

    def get_articles_from_vectordb(
        self,
        keyword: str,
        top_k: int = 5,
    ) -> List[Dict]:
        """
        벡터 DB에서 키워드 관련 기사 검색

        Args:
            keyword: 검색 키워드
            top_k: 반환할 상위 문서 수

        Returns:
            List[Dict]: 검색된 문서 리스트
        """
        # 키워드로 임베딩 생성
        query_embedding = self.embedder.generate_embedding(keyword)

        # ChromaDB에서 검색
        results = self.chroma_client.search(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict={"keyword": keyword},
        )

        return results

    def get_retriever(
        self,
        top_k: int = 5,
        keyword_filter: Optional[str] = None,
    ) -> BaseRetriever:
        """
        LangChain에서 사용 가능한 RAG Retriever를 반환합니다.

        Args:
            top_k: 반환할 문서 수
            keyword_filter: 특정 키워드로 메타데이터 필터링

        Returns:
            BaseRetriever: LangChain 호환 리트리버
        """
        filter_dict = {"keyword": keyword_filter} if keyword_filter else None
        return _ChromaNewsRetriever(
            chroma_client=self.chroma_client,
            embedder=self.embedder,
            top_k=top_k,
            filter_dict=filter_dict,
        )

    def clear_vectordb(self) -> None:
        """벡터 DB 전체 삭제 (주의!)"""
        print("⚠️  벡터 DB 초기화 중...")
        self.chroma_client.delete_collection()
        print("✅ 벡터 DB 초기화 완료")


class _ChromaNewsRetriever(BaseRetriever):
    """
    LangChain에서 사용할 수 있는 간단한 Chroma 기반 리트리버.
    SourceVerifierService의 임베더/컬렉션 설정을 그대로 사용합니다.
    """

    def __init__(
        self,
        chroma_client: ChromaDBClient,
        embedder: TextEmbedder,
        top_k: int = 5,
        filter_dict: Optional[Dict[str, str]] = None,
    ):
        super().__init__()
        self.chroma_client = chroma_client
        self.embedder = embedder
        self.top_k = top_k
        self.filter_dict = filter_dict

    def _get_relevant_documents(self, query: str, *, run_manager=None) -> List[Document]:
        """동기 검색 구현"""
        query_embedding = self.embedder.generate_embedding(query)
        results = self.chroma_client.search(
            query_embedding=query_embedding,
            top_k=self.top_k,
            filter_dict=self.filter_dict,
        )
        return [
            Document(page_content=item["document"], metadata=item["metadata"])
            for item in results
        ]

    async def _aget_relevant_documents(self, query: str, *, run_manager=None) -> List[Document]:
        """비동기 검색 구현"""
        return self._get_relevant_documents(query, run_manager=run_manager)
