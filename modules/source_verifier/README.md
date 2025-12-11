# Source Verifier 모듈

뉴스 출처 검증 및 RAG 벡터 DB 구축 모듈입니다.

## 담당 기능 (2-1 ~ 2-6)

이 모듈은 다음 기능을 담당합니다:

1. **2-1. 네이버 뉴스 API 검색** - 키워드별 뉴스 기사 수집
2. **2-2. 기사 신뢰도 스코어링** - 매체 신뢰도·최신성·중복 기반 점수화
3. **2-3. 상위 5개 출처 선택·저장** - 토픽별 최고 품질 기사 선정
4. **2-4. 임베딩 생성** - OpenAI Embedding API 사용
5. **2-5. 벡터 DB 구축** - ChromaDB 저장
6. **2-6. RAG 리트리버 구성** - LangChain Retrieval 준비

## 모듈 구조

```
source_verifier/
├── fetcher/
│   ├── __init__.py
│   └── naver_news_api.py        # 네이버 뉴스 API 클라이언트
├── scoring/
│   ├── __init__.py
│   └── credibility_score.py     # 신뢰도 점수 계산기
├── vectorstore/
│   ├── __init__.py
│   ├── embedder.py              # OpenAI Embedding 생성
│   └── chroma_client.py         # ChromaDB 클라이언트
├── interface.py                 # 외부 인터페이스 (워크플로우 연결용)
└── service.py                   # 전체 프로세스 오케스트레이션
```

## 주요 기능

### 1. 네이버 뉴스 API 검색 (fetcher/naver_news_api.py)

키워드별로 네이버 뉴스를 검색하고 NewsArticle 객체로 변환합니다.

```python
from modules.source_verifier.fetcher.naver_news_api import NaverNewsAPI

# API 초기화
api = NaverNewsAPI()

# 단일 키워드 검색
articles = api.fetch_articles_for_topic(topic="손흥민", max_count=20)

# 여러 키워드 일괄 검색
results = api.get_trending_news(
    keywords=["손흥민", "비트코인"],
    articles_per_keyword=5
)
```

**기능:**
- 네이버 뉴스 검색 API 연동
- HTML 태그 자동 제거
- 발행일 파싱 (RFC 822 형식)
- URL에서 매체명 자동 추출

### 2. 기사 신뢰도 스코어링 (scoring/credibility_score.py)

매체 신뢰도, 내용 품질, 최신성을 종합하여 0-100점 신뢰도 점수를 계산합니다.

```python
from modules.source_verifier.scoring.credibility_score import CredibilityScorer

# 스코어러 초기화
scorer = CredibilityScorer(min_credibility_score=70)

# 신뢰도 점수 계산
for article in articles:
    score = scorer.calculate_credibility(article)
    article.credibility_score = score

# 상위 5개 선택
top_articles = scorer.get_top_articles(articles, top_n=5)
```

**점수 구성:**
- **매체 신뢰도** (0-40점): KBS/MBC/SBS=40점, 연합뉴스=40점, 주요 일간지=35점
- **내용 품질** (0-40점): 제목/본문 길이, URL 유효성, 중복도
- **최신성** (0-20점): 6시간 이내=20점, 24시간=18점, 3일=15점

**최소 기준:** 70점 이상만 통과

### 3. OpenAI Embedding 생성 (vectorstore/embedder.py)

텍스트를 벡터로 변환하여 의미 기반 검색을 가능하게 합니다.

```python
from modules.source_verifier.vectorstore.embedder import TextEmbedder

# 임베더 초기화
embedder = TextEmbedder(model="text-embedding-3-small")

# 단일 텍스트 임베딩
embedding = embedder.generate_embedding("손흥민 골 기록")

# 여러 텍스트 일괄 임베딩
embeddings = embedder.generate_embeddings([
    "손흥민 프리미어리그 득점",
    "토트넘 경기 결과"
])

# 유사도 계산
similarity = embedder.calculate_similarity(embedding1, embedding2)
```

**모델 옵션:**
- `text-embedding-3-small`: 1536차원 (기본값, 빠름)
- `text-embedding-3-large`: 3072차원 (더 정확)
- `text-embedding-ada-002`: 1536차원 (레거시)

### 4. ChromaDB 벡터 DB 구축 (vectorstore/chroma_client.py)

임베딩을 ChromaDB에 저장하고 의미 기반 검색을 수행합니다.

```python
from modules.source_verifier.vectorstore.chroma_client import ChromaDBClient

# ChromaDB 클라이언트 초기화
chroma = ChromaDBClient(collection_name="news_articles")

# 문서 저장
doc_id = chroma.add_document(
    document="손흥민이 프리미어리그에서 골을 기록했다.",
    embedding=embedding,
    metadata={
        "keyword": "손흥민",
        "title": "손흥민 득점",
        "source": "연합뉴스",
        "credibility_score": 85.5
    }
)

# 유사 문서 검색
results = chroma.search(query_embedding=query_emb, top_k=5)

# 텍스트로 검색 (임베딩 자동 생성)
results = chroma.search_by_text(query_text="손흥민 골", top_k=5)

# 통계 조회
stats = chroma.get_stats()
```

**주요 기능:**
- 문서 저장/검색/삭제
- 메타데이터 필터링
- 키워드별 문서 관리
- 통계 조회

### 5. 전체 프로세스 (service.py)

뉴스 검색부터 벡터 DB 저장까지 전체 프로세스를 자동화합니다.

```python
from modules.source_verifier.service import SourceVerifierService

# 서비스 초기화
service = SourceVerifierService(
    min_credibility_score=70,
    top_n_articles=5
)

# 단일 키워드 처리
result = service.process_keyword(keyword="손흥민", max_fetch=20)

# 여러 키워드 일괄 처리
results = service.process_keywords(
    keywords=["손흥민", "비트코인"],
    max_fetch_per_keyword=20
)

# 벡터 DB에서 검색
articles = service.get_articles_from_vectordb(keyword="손흥민", top_k=5)
```

**프로세스:**
1. 네이버 뉴스 검색 (최대 20개)
2. 신뢰도 점수 계산
3. 상위 5개 선택 (70점 이상)
4. 임베딩 생성
5. ChromaDB 저장

### 6. 외부 인터페이스 (interface.py)

다른 모듈(워크플로우, RAG 생성기)에서 사용하기 위한 간단한 API입니다.

```python
from modules.source_verifier.interface import SourceVerifierInterface

# 인터페이스 초기화
verifier = SourceVerifierInterface()

# 키워드 검증 및 저장
results = verifier.verify_and_store_sources(
    keywords=["손흥민", "비트코인"]
)

# 검증된 기사 조회
articles = verifier.get_verified_articles(keyword="손흥민")

# 통계 조회
stats = verifier.get_vectordb_stats()
```

## 설치 및 설정

### 1. 환경 변수 설정

`.env` 파일에 다음 내용을 추가하세요:

```bash
# 필수: OpenAI API 키
OPENAI_API_KEY=sk-your-openai-api-key

# 필수: 네이버 API 키
NAVER_CLIENT_ID=your-naver-client-id
NAVER_CLIENT_SECRET=your-naver-client-secret
```

### 2. 테스트 실행

```bash
# 프로젝트 루트에서 실행
python test_source_verifier.py
```

### 3. 예상 출력

```
================================================================================
📋 Source Verifier 모듈 테스트
================================================================================

[1] Source Verifier 초기화 중...
✅ 초기화 완료

[2] 테스트 키워드: ['손흥민', '비트코인']

[3] 뉴스 검색 → 신뢰도 스코어링 → 상위 5개 선택 → 벡터 DB 저장 시작...

============================================================
🔍 키워드: '손흥민' 처리 시작
============================================================

[1/4] 뉴스 검색 중...
📰 토픽 '손흥민' 관련 뉴스 검색 중...
✅ 20개 기사 수집 완료

[2/4] 신뢰도 점수 계산 중...
📊 신뢰도 통계:
   - 평균 점수: 72.35
   - 최고 점수: 88.50
   - 최저 점수: 58.20
   - 통과 기사: 15/20 (75.0%)

[3/4] 상위 5개 기사 선택 중...
✅ 5개 기사 선택 완료

📋 선택된 기사 목록:
순위  점수      매체          제목
----------------------------------------------------------------------
1     88.50    연합뉴스      손흥민, 프리미어리그 득점왕 도전 계속
2     85.20    KBS          토트넘 손흥민, 맨시티전 결승골
3     82.70    SBS          손흥민 '멀티골' 토트넘 승리 이끌어
4     79.50    한겨레        손흥민, EPL 역대 아시아 선수 최다 득점
5     76.30    중앙일보      손흥민, 팀 주장으로 리더십 발휘

[4/4] 벡터 DB에 저장 중...
✅ 5개 기사 저장 완료

============================================================
✨ 키워드 '손흥민' 처리 완료!
============================================================

================================================================================
📊 전체 처리 결과 요약
================================================================================
총 키워드 수: 2개
총 수집 기사: 40개
신뢰도 통과: 28개 (70.0%)
선택된 기사: 10개
저장된 기사: 10개
================================================================================
```

## 성능 기준

| 항목 | 목표 | 설명 |
|------|------|------|
| 신뢰도 최소 점수 | 70점 | 매체·내용·최신성 종합 점수 |
| 키워드당 선택 기사 | 5개 | 신뢰도 상위 5개 |
| 키워드당 수집 기사 | 20개 | 네이버 API 최대 수집 |
| 임베딩 모델 | text-embedding-3-small | 1536차원 |
| 벡터 DB | ChromaDB | Persistent 저장 |

## 다른 모듈과의 연동

### RAG Generator 모듈 (3번 담당자)

RAG Generator는 이 모듈이 저장한 벡터 DB를 사용하여 콘텐츠를 생성합니다.

```python
from modules.source_verifier.interface import source_verifier

# 1. Source Verifier가 기사 수집 및 저장
source_verifier.verify_and_store_sources(keywords=["손흥민"])

# 2. RAG Generator가 검증된 기사를 조회하여 콘텐츠 생성
articles = source_verifier.get_verified_articles(keyword="손흥민", top_k=5)
# ... RAG 기반 콘텐츠 생성
```

### 워크플로우 (7번 담당자)

LangGraph 워크플로우에서 Source Verifier 모듈을 호출합니다.

```python
from modules.source_verifier.interface import SourceVerifierInterface

def source_verification_node(state):
    """워크플로우 노드: 출처 검증"""
    verifier = SourceVerifierInterface()

    keywords = state["selected_keywords"]
    results = verifier.verify_and_store_sources(keywords=keywords)

    return {"verification_results": results}
```

## 문제 해결

### API 키 오류
```
ValueError: 네이버 API 키가 설정되지 않았습니다.
```
→ `.env` 파일에 `NAVER_CLIENT_ID`와 `NAVER_CLIENT_SECRET`를 추가하세요.

### OpenAI API 오류
```
ValueError: OpenAI API 키가 설정되지 않았습니다.
```
→ `.env` 파일에 `OPENAI_API_KEY`를 추가하세요.

### ChromaDB 경로 오류
→ `core/config/settings.py`에서 `CHROMA_DB_PATH` 확인

## 라이선스

MIT License
