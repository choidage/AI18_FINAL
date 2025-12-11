# Source Verifier 사용 가이드

## 🚀 빠른 시작

### 1. 패키지 설치

```bash
cd /Users/yanggangyi/Desktop/Fastcampus/FC_Main-project-1
pip install -r requirements.txt
```

### 2. 환경 변수 설정

`.env` 파일에 네이버 API 키 추가:

```bash
# 필수
NAVER_CLIENT_ID=your-naver-client-id
NAVER_CLIENT_SECRET=your-naver-client-secret

# 선택 (OpenAI 임베딩 사용 시에만 필요)
OPENAI_API_KEY=sk-your-openai-api-key
```

### 3. 테스트 실행

```bash
python test_source_verifier.py
```

## 💡 임베딩 모델 선택

### ⭐ 로컬 모델 (무료, 기본값, 추천!)

**장점:**
- 💰 **완전 무료** - API 비용 없음
- 🚀 **빠른 속도** - 로컬에서 즉시 실행
- 🔒 **데이터 보안** - 외부 전송 없음
- ✅ **API 키 불필요**

**단점:**
- 정확도가 OpenAI보다 약간 낮을 수 있음 (대부분의 경우 충분함)
- 384차원 (OpenAI는 1536차원)

**사용법:**
```python
from modules.source_verifier.vectorstore.embedder import TextEmbedder

# 로컬 모델 사용 (기본값)
embedder = TextEmbedder(model="local")
```

**모델 정보:**
- 이름: `sentence-transformers/all-MiniLM-L6-v2`
- 차원: 384
- 성능: 대부분의 일반 텍스트 검색에 충분
- 크기: 약 80MB

### 💳 OpenAI 모델 (유료, 선택)

**장점:**
- 더 높은 정확도
- 1536차원 (더 세밀한 표현)

**단점:**
- 💸 유료 (API 호출당 비용)
- API 키 필요
- 할당량 제한

**사용법:**
```python
from modules.source_verifier.vectorstore.embedder import TextEmbedder

# OpenAI 모델 사용
embedder = TextEmbedder(model="text-embedding-3-small")
```

## 📝 전체 예제

```python
from modules.source_verifier.interface import SourceVerifierInterface

# 1. 초기화 (로컬 임베딩 사용)
verifier = SourceVerifierInterface()

# 2. 키워드로 뉴스 수집 → 검증 → 벡터 DB 저장
results = verifier.verify_and_store_sources(
    keywords=["손흥민", "비트코인"],
    max_fetch_per_keyword=20
)

# 3. 결과 확인
for keyword, result in results.items():
    print(f"키워드: {keyword}")
    print(f"  수집: {result['fetched_count']}개")
    print(f"  저장: {result['saved_count']}개")

# 4. 벡터 DB에서 검색
articles = verifier.get_verified_articles(keyword="손흥민", top_k=5)

for article in articles:
    print(f"- {article['metadata']['title']}")
    print(f"  신뢰도: {article['metadata']['credibility_score']}점")
```

## 🔧 고급 설정

### OpenAI 임베딩으로 변경

```python
from modules.source_verifier.service import SourceVerifierService
from modules.source_verifier.vectorstore.embedder import TextEmbedder

# OpenAI 임베딩 사용
embedder = TextEmbedder(model="text-embedding-3-small")

# 서비스에 적용하려면 service.py의 __init__에서 embedder 파라미터 추가 필요
```

### 신뢰도 점수 기준 변경

```python
from modules.source_verifier.interface import SourceVerifierInterface

# 최소 신뢰도 점수를 80점으로 상향
verifier = SourceVerifierInterface(
    min_credibility_score=80,
    top_n_articles=5
)
```

## 📊 성능 비교

| 항목 | 로컬 모델 | OpenAI |
|------|-----------|--------|
| 비용 | 무료 | 유료 ($0.02/1M 토큰) |
| 속도 | 빠름 (로컬) | 보통 (API 호출) |
| 정확도 | 우수 | 매우 우수 |
| 차원 | 384 | 1536 |
| API 키 | 불필요 | 필요 |
| 할당량 | 무제한 | 제한 있음 |

**권장사항:** 
- 개발/테스트: 로컬 모델 사용 (무료)
- 프로덕션: 로컬 모델 먼저 시도, 필요시 OpenAI 고려

## 🎯 테스트 결과 예시

```
총 키워드 수: 2개
총 수집 기사: 40개
신뢰도 통과: 40개 (100.0%)
선택된 기사: 10개
저장된 기사: 10개 ✅

벡터 DB 통계:
- 총 문서 수: 10개
- 총 키워드 수: 2개
- 키워드별 문서 수:
  - 손흥민: 5개
  - 비트코인: 5개
```

## ❓ FAQ

### Q: OpenAI API 할당량 초과 오류가 발생합니다
**A:** 로컬 모델을 사용하세요. 기본값이 로컬 모델이므로 별도 설정 없이 사용 가능합니다.

### Q: 로컬 모델 성능이 충분한가요?
**A:** 대부분의 경우 충분합니다. 뉴스 기사 검색 정도는 로컬 모델로 충분히 정확합니다.

### Q: ChromaDB 저장 경로는?
**A:** `data/chroma/` (자동 생성됨)

### Q: 신뢰도 점수 계산 기준은?
**A:** 매체 신뢰도(40점) + 내용 품질(40점) + 최신성(20점) = 총 100점
