"""
ChromaDB 클라이언트
ChromaDB와의 연결 및 벡터 데이터 저장/조회를 관리합니다.
"""

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional, Any
from core.config.settings import settings
from modules.source_verifier.vectorstore.embedder import TextEmbedder


class ChromaDBClient:
    """ChromaDB 클라이언트 - 벡터 데이터 저장 및 검색"""

    def __init__(
        self,
        collection_name: str = "news_articles",
        persist_directory: str = None,
    ):
        """
        ChromaDB 클라이언트 초기화

        Args:
            collection_name: 컬렉션 이름
            persist_directory: 데이터 저장 경로 (None이면 settings에서 가져옴)
        """
        self.collection_name = collection_name
        self.persist_directory = persist_directory

        # 저장 경로 설정
        if persist_directory is None:
            persist_directory = str(settings.get_chroma_path(absolute=True))
            self.persist_directory = persist_directory
        else:
            self.persist_directory = persist_directory

        # ChromaDB 클라이언트 초기화
        self.client = chromadb.PersistentClient(
            path=persist_directory,
            settings=Settings(
                anonymized_telemetry=False,
            ),
        )

        # 컬렉션 생성 또는 로드
        try:
            self.collection = self.client.get_collection(name=collection_name)
            print(f"✅ 기존 컬렉션 '{collection_name}' 로드 완료")
        except Exception:
            self.collection = self.client.create_collection(
                name=collection_name,
                metadata={"description": "뉴스 기사 벡터 저장소"},
            )
            print(f"✅ 새 컬렉션 '{collection_name}' 생성 완료")

    def add_document(
        self,
        document: str,
        embedding: List[float],
        metadata: Dict[str, Any],
        doc_id: str = None,
    ) -> str:
        """
        문서 및 임베딩을 ChromaDB에 저장

        Args:
            document: 문서 텍스트
            embedding: 임베딩 벡터
            metadata: 메타데이터 (keyword, title, source 등)
            doc_id: 문서 ID (None이면 자동 생성)

        Returns:
            str: 저장된 문서 ID
        """
        # 문서 ID 생성 (없으면 자동)
        if doc_id is None:
            import hashlib
            doc_id = hashlib.md5(document.encode()).hexdigest()

        # ChromaDB에 저장
        try:
            self.collection.add(
                documents=[document],
                embeddings=[embedding],
                metadatas=[metadata],
                ids=[doc_id],
            )
        except Exception as e:
            # 중복 ID 오류 처리 (업데이트)
            if "already exists" in str(e).lower():
                self.collection.update(
                    documents=[document],
                    embeddings=[embedding],
                    metadatas=[metadata],
                    ids=[doc_id],
                )
            else:
                raise

        return doc_id

    def add_documents(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        doc_ids: List[str] = None,
    ) -> List[str]:
        """
        여러 문서를 일괄 저장

        Args:
            documents: 문서 텍스트 리스트
            embeddings: 임베딩 벡터 리스트
            metadatas: 메타데이터 리스트
            doc_ids: 문서 ID 리스트 (None이면 자동 생성)

        Returns:
            List[str]: 저장된 문서 ID 리스트
        """
        # 문서 ID 생성
        if doc_ids is None:
            import hashlib
            doc_ids = [hashlib.md5(doc.encode()).hexdigest() for doc in documents]

        # ChromaDB에 일괄 저장
        self.collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=doc_ids,
        )

        return doc_ids

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """
        임베딩 벡터로 유사 문서 검색

        Args:
            query_embedding: 쿼리 임베딩 벡터
            top_k: 반환할 상위 문서 수
            filter_dict: 메타데이터 필터 (예: {"keyword": "BTS"})

        Returns:
            List[Dict]: 검색 결과 (문서, 메타데이터, 거리 점수 포함)
        """
        # ChromaDB 검색
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=filter_dict if filter_dict else None,
        )

        # 결과 파싱
        parsed_results = []
        for i in range(len(results["ids"][0])):
            parsed_results.append({
                "id": results["ids"][0][i],
                "document": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i] if "distances" in results else None,
            })

        return parsed_results

    def search_by_text(
        self,
        query_text: str,
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
        embedder: Optional[TextEmbedder] = None,
    ) -> List[Dict]:
        """
        텍스트로 유사 문서 검색 (임베딩 자동 생성)

        Args:
            query_text: 쿼리 텍스트
            top_k: 반환할 상위 문서 수
            filter_dict: 메타데이터 필터
            embedder: 검색에 사용할 임베더 (저장 시 사용한 모델과 동일해야 함)

        Returns:
            List[Dict]: 검색 결과
        """
        # 임베딩 생성
        embedder = embedder or TextEmbedder()
        query_embedding = embedder.generate_embedding(query_text)

        # 검색 수행
        return self.search(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict,
        )

    def get_document_by_id(self, doc_id: str) -> Optional[Dict]:
        """
        문서 ID로 문서 조회

        Args:
            doc_id: 문서 ID

        Returns:
            Optional[Dict]: 문서 정보 (없으면 None)
        """
        try:
            result = self.collection.get(ids=[doc_id])

            if not result["ids"]:
                return None

            return {
                "id": result["ids"][0],
                "document": result["documents"][0],
                "metadata": result["metadatas"][0],
                "embedding": result["embeddings"][0] if result.get("embeddings") else None,
            }
        except Exception:
            return None

    def delete_document(self, doc_id: str) -> bool:
        """
        문서 삭제

        Args:
            doc_id: 문서 ID

        Returns:
            bool: 삭제 성공 여부
        """
        try:
            self.collection.delete(ids=[doc_id])
            return True
        except Exception:
            return False

    def delete_by_filter(self, filter_dict: Dict[str, Any]) -> int:
        """
        메타데이터 필터로 문서 삭제

        Args:
            filter_dict: 메타데이터 필터 (예: {"keyword": "BTS"})

        Returns:
            int: 삭제된 문서 수
        """
        # 먼저 해당 필터에 맞는 문서 ID 조회
        results = self.collection.get(where=filter_dict)

        if not results["ids"]:
            return 0

        # 삭제
        self.collection.delete(ids=results["ids"])

        return len(results["ids"])

    def count_documents(self, filter_dict: Optional[Dict[str, Any]] = None) -> int:
        """
        문서 개수 조회

        Args:
            filter_dict: 메타데이터 필터 (None이면 전체)

        Returns:
            int: 문서 개수
        """
        if filter_dict:
            results = self.collection.get(where=filter_dict)
            return len(results["ids"])
        else:
            return self.collection.count()

    def delete_collection(self) -> None:
        """컬렉션 삭제 (주의: 모든 데이터 삭제!)"""
        self.client.delete_collection(name=self.collection_name)
        print(f"⚠️  컬렉션 '{self.collection_name}' 삭제 완료")

        # 새 컬렉션 생성
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"description": "뉴스 기사 벡터 저장소"},
        )
        print(f"✅ 새 컬렉션 '{self.collection_name}' 생성 완료")

    def get_all_keywords(self) -> List[str]:
        """
        저장된 모든 키워드 조회

        Returns:
            List[str]: 키워드 리스트
        """
        # 모든 문서의 메타데이터 조회
        results = self.collection.get()

        # 키워드 추출 (중복 제거)
        keywords = set()
        for metadata in results["metadatas"]:
            if "keyword" in metadata:
                keywords.add(metadata["keyword"])

        return sorted(list(keywords))

    def get_stats(self) -> Dict:
        """
        ChromaDB 통계 정보 반환

        Returns:
            Dict: 통계 정보
        """
        total_count = self.count_documents()
        keywords = self.get_all_keywords()

        # 키워드별 문서 수
        keyword_counts = {}
        for keyword in keywords:
            count = self.count_documents(filter_dict={"keyword": keyword})
            keyword_counts[keyword] = count

        return {
            "total_documents": total_count,
            "total_keywords": len(keywords),
            "keywords": keywords,
            "keyword_counts": keyword_counts,
        }
