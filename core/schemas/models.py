"""
공통 데이터 모델 정의
트렌드, 뉴스, 콘텐츠 등 공통 데이터 구조를 정의합니다.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum


class Category(Enum):
    """카테고리"""
    SPORTS = "sports"  # 스포츠
    ECONOMY = "economy"  # 경제 (비즈니스/금융)
    POLITICS = "politics"  # 정치 (법률 및 정부)
    ENTERTAINMENT = "entertainment"  # 연예 (엔터테인먼트)
    TECHNOLOGY = "technology"  # 기술

    @classmethod
    def get_korean_name(cls, category: "Category") -> str:
        """카테고리의 한글 이름 반환"""
        names = {
            cls.SPORTS: "스포츠",
            cls.ECONOMY: "경제",
            cls.POLITICS: "정치",
            cls.ENTERTAINMENT: "연예",
            cls.TECHNOLOGY: "기술",
        }
        return names.get(category, category.value)

    @classmethod
    def from_string(cls, value: str) -> "Category":
        """문자열로부터 카테고리 생성"""
        value_lower = value.lower()
        for cat in cls:
            if cat.value == value_lower or cat.name.lower() == value_lower:
                return cat
        raise ValueError(f"Invalid category: {value}")


class ContentStatus(Enum):
    """콘텐츠 상태"""
    DRAFT = "draft"
    HUMANIZED = "humanized"
    VERIFIED = "verified"
    PUBLISHED = "published"
    FAILED = "failed"


class WorkflowStatus(Enum):
    """워크플로우 상태"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TrendKeyword:
    """트렌드 키워드 모델"""
    keyword: str
    score: float
    source: str  # naver, google, youtube 등
    category: Optional[Category] = None  # 카테고리
    collected_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 점수 산정 상세 정보
    score_breakdown: Optional[Dict[str, float]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "keyword": self.keyword,
            "score": self.score,
            "source": self.source,
            "category": self.category.value if self.category else None,
            "collected_at": self.collected_at.isoformat(),
            "metadata": self.metadata,
            "score_breakdown": self.score_breakdown or {},
        }


@dataclass
class NewsArticle:
    """뉴스 기사 모델"""
    title: str
    content: str
    url: str
    source: str
    published_at: Optional[datetime] = None
    credibility_score: Optional[float] = None
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "title": self.title,
            "content": self.content,
            "url": self.url,
            "source": self.source,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "credibility_score": self.credibility_score,
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class GeneratedContent:
    """생성된 콘텐츠 모델"""
    keyword: str
    title: str
    content: str
    draft_content: Optional[str] = None
    humanized_content: Optional[str] = None
    quality_score: Optional[float] = None
    ai_detection_rate: Optional[float] = None
    seo_score: Optional[float] = None
    status: ContentStatus = ContentStatus.DRAFT
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "keyword": self.keyword,
            "title": self.title,
            "content": self.content,
            "draft_content": self.draft_content,
            "humanized_content": self.humanized_content,
            "quality_score": self.quality_score,
            "ai_detection_rate": self.ai_detection_rate,
            "seo_score": self.seo_score,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata,
        }

    def update_status(self, status: ContentStatus) -> None:
        """상태 업데이트"""
        self.status = status
        self.updated_at = datetime.now()


@dataclass
class PublishedPost:
    """발행된 포스트 모델"""
    content_id: int
    platform: str  # tistory, naver 등
    post_id: Optional[str] = None
    url: Optional[str] = None
    published_at: datetime = field(default_factory=datetime.now)
    status: str = "success"
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "content_id": self.content_id,
            "platform": self.platform,
            "post_id": self.post_id,
            "url": self.url,
            "published_at": self.published_at.isoformat(),
            "status": self.status,
            "error_message": self.error_message,
            "metadata": self.metadata,
        }


@dataclass
class QualityMetrics:
    """품질 메트릭 모델"""
    overall_score: float  # 전체 품질 점수
    seo_score: float  # SEO 점수
    readability_score: float  # 가독성 점수
    originality_score: float  # 독창성 점수
    internal_similarity: float  # 내부 중복도
    external_similarity: float  # 외부 중복도
    keyword_density: float  # 키워드 밀도
    passed: bool = False  # 품질 기준 통과 여부
    issues: List[str] = field(default_factory=list)  # 발견된 문제점

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "overall_score": self.overall_score,
            "seo_score": self.seo_score,
            "readability_score": self.readability_score,
            "originality_score": self.originality_score,
            "internal_similarity": self.internal_similarity,
            "external_similarity": self.external_similarity,
            "keyword_density": self.keyword_density,
            "passed": self.passed,
            "issues": self.issues,
        }


@dataclass
class WorkflowLog:
    """워크플로우 로그 모델"""
    workflow_id: str
    step_name: str
    status: WorkflowStatus
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "workflow_id": self.workflow_id,
            "step_name": self.step_name,
            "status": self.status.value,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat(),
        }

    def start(self) -> None:
        """작업 시작"""
        self.status = WorkflowStatus.RUNNING
        self.started_at = datetime.now()

    def complete(self, output_data: Optional[Dict[str, Any]] = None) -> None:
        """작업 완료"""
        self.status = WorkflowStatus.COMPLETED
        self.completed_at = datetime.now()
        if output_data:
            self.output_data = output_data

    def fail(self, error_message: str) -> None:
        """작업 실패"""
        self.status = WorkflowStatus.FAILED
        self.completed_at = datetime.now()
        self.error_message = error_message


@dataclass
class ContentMetadata:
    """콘텐츠 메타데이터 모델"""
    tags: List[str] = field(default_factory=list)
    category: Optional[str] = None
    summary: Optional[str] = None
    thumbnail_url: Optional[str] = None
    word_count: int = 0
    estimated_reading_time: int = 0  # 분 단위
    related_keywords: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "tags": self.tags,
            "category": self.category,
            "summary": self.summary,
            "thumbnail_url": self.thumbnail_url,
            "word_count": self.word_count,
            "estimated_reading_time": self.estimated_reading_time,
            "related_keywords": self.related_keywords,
        }


@dataclass
class RAGContext:
    """RAG 검색 컨텍스트 모델"""
    query: str
    documents: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    relevance_scores: List[float] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "query": self.query,
            "documents": self.documents,
            "sources": self.sources,
            "relevance_scores": self.relevance_scores,
            "metadata": self.metadata,
        }

    def get_top_documents(self, n: int = 3) -> List[tuple]:
        """
        상위 N개 문서 반환

        Args:
            n: 반환할 문서 수

        Returns:
            List[tuple]: (문서, 소스, 점수) 튜플 리스트
        """
        combined = list(zip(self.documents, self.sources, self.relevance_scores))
        sorted_combined = sorted(combined, key=lambda x: x[2], reverse=True)
        return sorted_combined[:n]

