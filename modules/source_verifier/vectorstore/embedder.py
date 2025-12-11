"""
임베딩 생성기
텍스트를 벡터로 변환하여 RAG 검색에 활용합니다.
"""

from typing import List, Union, Optional
from core.config.settings import settings


class TextEmbedder:
    """
    텍스트 임베딩 생성기
    - OpenAI API (유료) 또는 로컬 모델 (무료) 지원
    """

    def __init__(
        self,
        model: str = "local",
        api_key: str = None,
    ):
        """
        텍스트 임베딩 생성기 초기화

        Args:
            model: 임베딩 모델 선택
                - "local" (기본값): HuggingFace 로컬 모델 (무료, all-MiniLM-L6-v2)
                - "text-embedding-3-small": OpenAI (유료, 1536차원)
                - "text-embedding-3-large": OpenAI (유료, 3072차원)
            api_key: OpenAI API 키 (OpenAI 모델 사용 시 필요)
        """
        self.model = model
        self.use_local = model == "local"

        if self.use_local:
            # 로컬 임베딩 모델 사용 (무료)
            print("📦 로컬 임베딩 모델(HuggingFace) 로딩 중...")
            from sentence_transformers import SentenceTransformer
            self.local_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            print("✅ 로컬 임베딩 모델 로드 완료 (all-MiniLM-L6-v2, 384차원)")
            self.client = None
        else:
            # OpenAI 임베딩 사용 (유료)
            from openai import OpenAI
            self.api_key = api_key or settings.OPENAI_API_KEY

            if not self.api_key:
                raise ValueError(
                    "OpenAI API 키가 설정되지 않았습니다. "
                    "로컬 모델을 사용하려면 model='local'로 설정하세요."
                )

            self.client = OpenAI(api_key=self.api_key)
            self.local_model = None
            print(f"✅ OpenAI 임베딩 모델 사용: {model}")

    def generate_embedding(self, text: str) -> List[float]:
        """
        단일 텍스트에 대한 임베딩 생성

        Args:
            text: 임베딩할 텍스트

        Returns:
            List[float]: 임베딩 벡터
        """
        if not text or not text.strip():
            raise ValueError("빈 텍스트는 임베딩할 수 없습니다.")

        try:
            if self.use_local:
                # 로컬 모델 사용 (무료)
                embedding = self.local_model.encode(text, convert_to_tensor=False)
                return embedding.tolist()
            else:
                # OpenAI API 호출 (유료)
                response = self.client.embeddings.create(
                    model=self.model,
                    input=text,
                )
                embedding = response.data[0].embedding
                return embedding

        except Exception as e:
            print(f"❌ 임베딩 생성 실패: {e}")
            raise

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        여러 텍스트에 대한 임베딩 일괄 생성

        Args:
            texts: 임베딩할 텍스트 리스트

        Returns:
            List[List[float]]: 임베딩 벡터 리스트
        """
        if not texts:
            return []

        # 빈 텍스트 필터링
        valid_texts = [t for t in texts if t and t.strip()]

        if not valid_texts:
            raise ValueError("유효한 텍스트가 없습니다.")

        try:
            if self.use_local:
                # 로컬 모델 사용 (무료)
                embeddings = self.local_model.encode(valid_texts, convert_to_tensor=False)
                return [emb.tolist() for emb in embeddings]
            else:
                # OpenAI API 호출 (배치, 유료)
                response = self.client.embeddings.create(
                    model=self.model,
                    input=valid_texts,
                )
                embeddings = [item.embedding for item in response.data]
                return embeddings

        except Exception as e:
            print(f"❌ 임베딩 일괄 생성 실패: {e}")
            raise

    def get_embedding_dimension(self) -> int:
        """
        현재 모델의 임베딩 차원 반환

        Returns:
            int: 임베딩 벡터 차원
        """
        if self.use_local:
            return 384  # all-MiniLM-L6-v2 차원
        else:
            # OpenAI 모델별 임베딩 차원
            dimensions = {
                "text-embedding-3-small": 1536,
                "text-embedding-3-large": 3072,
                "text-embedding-ada-002": 1536,
            }
            return dimensions.get(self.model, 1536)

    def calculate_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float],
    ) -> float:
        """
        두 임베딩 벡터 간의 코사인 유사도 계산

        Args:
            embedding1: 첫 번째 임베딩 벡터
            embedding2: 두 번째 임베딩 벡터

        Returns:
            float: 코사인 유사도 (-1 ~ 1)
        """
        import numpy as np

        # NumPy 배열로 변환
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        # 코사인 유사도 계산
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        similarity = dot_product / (norm1 * norm2)

        return float(similarity)
