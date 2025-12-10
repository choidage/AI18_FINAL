# AI 기반 블로그 자동화 시스템

FC Main Project 1 · Team 4

---

## 프로젝트 소개

이 프로젝트는 "**카테고리별 트렌드 수집** → 뉴스 출처 검증 → RAG 기반 콘텐츠 생성 → Humanization → 품질 검증 → 네이버 블로그 자동 발행"까지의 과정을 **완전 자동화**하는 것을 목표로 합니다.

여러 플랫폼에서 **5개 카테고리별** 실시간 이슈를 가져오고, 신뢰도 높은 정보를 걸러낸 뒤, AI가 HTML 구조의 글을 작성합니다. 이후 자연스러운 문장으로 다듬고, SEO 기준과 품질 점수를 통과한 글만 발행합니다.

워크플로우는 LangGraph로 구성해 **안정적인 실행**, **명확한 단계 구분**, **운영 자동화**를 중심으로 설계했습니다.

---

## 🎯 주요 특징

### ✨ 카테고리별 블로그 관리

**5개 카테고리**를 독립적으로 관리하여 전문화된 콘텐츠 생성:

- 🏃 **스포츠** (sports)
- 💰 **경제** (economy) - 비즈니스/금융
- ⚖️ **정치** (politics) - 법률 및 정부
- 🎬 **연예** (entertainment) - 엔터테인먼트
- 💻 **기술** (technology) - IT

각 카테고리별로:
- 전용 트렌드 수집
- 카테고리별 점수 산정
- 독립적인 DB 저장
- 상세 로그 기록

### 📊 다중 소스 트렌드 수집

**공식 API 사용** (신뢰성 높음):
- ✅ **네이버 데이터랩 API** - 검색어 트렌드 (카테고리별)
- ✅ **Google Trends API** - 글로벌 트렌드 (카테고리별)
- ✅ **YouTube Data API** - 동영상 트렌드 (카테고리별)

**실시간 크롤링** (최신 데이터):
- 🔥 **ZUM 실시간 검색어** - 카테고리별 인기 검색어
- 🔥 **다음 실시간 검색어** - 포털 인기 검색어
- 🔥 **네이버 실시간 검색어** - 급상승 검색어

### 📈 점수 산정 시스템

**투명한 점수 계산**:
- 소스별 가중치 적용
- 순위/검색량/증가율 고려
- 다중 소스 보너스
- 카테고리 적합도 평가

**상세 로그 저장**:
- 모든 점수 산정 과정 DB 기록
- score_breakdown으로 세부 점수 추적
- 트렌드별 메타데이터 저장

---

## 주요 기능 요약

### 1. 카테고리별 실시간 트렌드 수집

* **5개 카테고리** 독립 수집 (스포츠, 경제, 정치, 연예, 기술)
* **6개 데이터 소스** 통합 (네이버 데이터랩, Google, YouTube, ZUM, 다음, 네이버)
* 자체 점수 산식으로 상위 키워드 선별
* 점수 산정 로그 자동 저장
* 수집 실패 시 대체 데이터 처리 로직 포함
  (REQ-001 기준)

### 2. 뉴스 출처 검증

* 네이버 뉴스 API 기반 기사 확보
* 매체 신뢰도·내용·최신성으로 점수화
* 70점 미만 기사 자동 제외
  (REQ-002 기준)

### 3. RAG 기반 콘텐츠 생성

* ChromaDB에 저장된 기사 문서 검색
* 상위 문서 기반으로 LLM이 서론–본론–결론 구조 글 생성
* HTML 태그 적용
  (REQ-003 기준)

### 4. Humanization

* AI스러운 문장 구조, 단조로운 리듬 제거
* 자연스러운 어투와 문장 길이 변화 적용
* AI 탐지율 25% 이하 목표
  (REQ-004 기준)

### 5. 품질 검증

* 내부/외부 중복 검사
* SEO 요소 평가(키워드 밀도, 제목 구조 등)
* 논리·가독성·독창성 종합 점수 산출
* 75점 이상만 발행 대상
  (REQ-005 기준)

### 6. 자동 발행

* 제목·요약·태그 자동 생성
* 네이버 블로그 Playwright 자동화
* 발행 간격 제어 및 오류 대비 로직 포함
  (REQ-006 기준)

### 7. 운영 자동화 & 모니터링

* LangGraph 기반 배치 실행
* Slack 리포팅
* Streamlit 대시보드에서 현황 확인
  (REQ-007 기준)

---

## 시스템 구조

```
카테고리별 트렌드 수집 (스포츠/경제/정치/연예/기술)
    ├─ 네이버 데이터랩 API
    ├─ Google Trends API
    ├─ YouTube API
    ├─ ZUM 크롤링
    ├─ 다음 크롤링
    └─ 네이버 크롤링
    ↓
점수 산정 & 로그 저장
    ↓
뉴스 출처 검증
    ↓
RAG 기반 초안 생성
    ↓
Humanization
    ↓
품질 검사
    ↓
네이버 블로그 자동 발행
    ↓
Slack 리포트 & 대시보드 확인
```

각 단계는 독립된 모듈로 나뉘며, PM 또는 자동화 모듈에서 전체를 하나로 묶는 방식입니다.

---

## 프로젝트 구조

```
project/
│
├── core/                          # 공통 설정, DB, 유틸리티
│   ├── config/
│   │   └── settings.py           # 환경 변수 및 설정 관리
│   ├── database/
│   │   └── connection.py         # SQLite & ChromaDB 연결
│   ├── schemas/
│   │   └── models.py             # Category enum, TrendKeyword 등
│   ├── logging/
│   └── utils/
│
├── modules/                       # 팀원별 작업 영역
│   ├── trend_collector/          # REQ-001 (카테고리별 트렌드 수집)
│   │   ├── collectors/
│   │   │   ├── naver_datalab.py  # 네이버 데이터랩 API (신규)
│   │   │   ├── zum_realtime.py   # ZUM 크롤러 (신규)
│   │   │   ├── google_trends.py  # Google Trends (카테고리 지원)
│   │   │   ├── youtube.py        # YouTube (카테고리 지원)
│   │   │   ├── naver_realtime.py
│   │   │   └── daum_realtime.py
│   │   ├── ranking/
│   │   │   └── score_calculator.py  # 점수 산정 + 로그 시스템
│   │   ├── service.py
│   │   └── interface.py
│   │
│   ├── source_verifier/          # REQ-002
│   ├── rag_generator/            # REQ-003
│   ├── humanizer/                # REQ-004
│   ├── quality_checker/          # REQ-005
│   ├── publisher/                # REQ-006
│   │   └── naver_blog/
│   │       └── naver_blog_api.py # Playwright 자동화
│   └── automation/               # REQ-007
│
├── workflows/
│   └── main_workflow.py          # 전체 프로세스 연결 파일
│
├── dashboard/                    # Streamlit 관리자 화면
│
├── data/                         # 데이터 저장소
│   ├── raw/                      # 원본 데이터
│   ├── processed/                # 전처리 데이터
│   ├── chroma/                   # 벡터 DB
│   └── sqlite/                   # SQLite DB
│       └── blog_automation.db    # 메인 DB
│           ├── trends            # 트렌드 (카테고리별)
│           ├── trends_archive    # 년도별 아카이브
│           ├── trend_scoring_logs # 점수 산정 로그
│           └── generated_contents # 생성된 콘텐츠
│
├── scripts/                      # CLI 실행 스크립트
│   ├── run_pipeline.py
│   └── rebuild_vector_db.py
│
├── tests/                        # 모듈 단위 테스트
│   └── test_sports_category.py  # 스포츠 카테고리 테스트
│
├── .env.example                  # 환경 변수 템플릿
└── requirements.txt
```

---

## 기술 스택

### Backend

* Python 3.11+
* LangChain / LangGraph
* ChromaDB (벡터 DB)
* SQLite (메인 DB)
* Playwright (브라우저 자동화)

### Frontend

* Streamlit
* Plotly

### External APIs

#### 필수 API
* **OpenAI API** - LLM 기반 콘텐츠 생성

#### 선택 API (권장)
* **네이버 데이터랩 API** - 카테고리별 검색어 트렌드 (공식 API)
* **YouTube Data API v3** - YouTube 트렌드 수집 (공식 API)
* **Google Trends API** - 실시간 트렌드 (pytrends 라이브러리, API 키 불필요)
* **네이버 블로그 API** - 자동 발행 (Playwright 사용)
* **Slack API** - 배치 작업 알림

---

## 설치 & 실행

### 1. 저장소 클론

```bash
git clone https://github.com/yanggangyiplus/FC_Main-project-1.git
cd FC_Main-project-1
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

**Playwright 브라우저 설치** (네이버 블로그 자동 발행용):
```bash
playwright install chromium
```

### 3. 환경 변수 설정

```bash
# .env.example을 복사하여 .env 파일 생성
cp .env.example .env

# .env 파일을 편집하여 API 키 입력
nano .env  # 또는 vim, code 등
```

**필수 API 키**:
```bash
OPENAI_API_KEY=sk-your-openai-api-key
```

**선택 API 키** (권장):
```bash
# YouTube Data API v3 (YouTube 트렌드 수집)
YOUTUBE_API_KEY=your-youtube-api-key

# 네이버 데이터랩 (카테고리별 트렌드 수집)
NAVER_CLIENT_ID=your-client-id
NAVER_CLIENT_SECRET=your-client-secret

# 네이버 블로그 자동 발행
NAVER_BLOG_ID=your-blog-id
NAVER_BLOG_USERNAME=your-username
NAVER_BLOG_PASSWORD=your-password

# Slack 알림
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

### 4. 스포츠 카테고리 테스트 (권장)

전체 루프를 확인하기 위해 스포츠 카테고리로 먼저 테스트:

```bash
python test_sports_category.py
```

출력 예시:
```
📊 스포츠 카테고리 트렌드 수집 테스트
==================================================
[1] 트렌드 수집 중...
[2] 수집된 트렌드: 10개

순위  키워드                    점수      소스           카테고리
--------------------------------------------------------------------------------
1     프로야구                  95.50     naver_datalab  sports
2     손흥민                    92.30     google_trends  sports
3     김하성                    88.10     youtube        sports
...

[3] 통계 정보
  - 총 키워드 수: 10
  - 평균 점수: 85.23
  - 최고 점수: 95.50
  - 소스 분포: {'naver_datalab': 4, 'google_trends': 3, 'youtube': 3}

[4] DB에 저장 중...
✅ 10개 트렌드가 DB에 저장되었습니다.

[5] 점수 산정 로그 저장 중...
✅ 10개 점수 로그가 저장되었습니다.

✅ 테스트 완료!
```

### 5. 전체 파이프라인 실행

```bash
python scripts/run_pipeline.py
```

### 6. 관리자 대시보드 실행

```bash
streamlit run dashboard/main.py
```

---

## 데이터베이스 스키마

### trends (트렌드 키워드)
```sql
CREATE TABLE trends (
    id INTEGER PRIMARY KEY,
    keyword TEXT NOT NULL,
    score REAL NOT NULL,
    source TEXT NOT NULL,
    category TEXT,              -- 카테고리 (sports, economy, ...)
    score_breakdown TEXT,       -- 점수 상세 (JSON)
    metadata TEXT,              -- 메타데이터 (JSON)
    collected_at TIMESTAMP,
    collected_date TEXT,
    UNIQUE(keyword, source, category, collected_date)
);
```

### trend_scoring_logs (점수 산정 로그)
```sql
CREATE TABLE trend_scoring_logs (
    id INTEGER PRIMARY KEY,
    trend_id INTEGER,
    keyword TEXT NOT NULL,
    category TEXT,
    source TEXT NOT NULL,
    raw_score REAL,
    final_score REAL NOT NULL,
    source_weight REAL,
    search_volume REAL,
    growth_rate REAL,
    multi_source_bonus REAL,
    category_relevance REAL,
    calculation_details TEXT,   -- 상세 계산 정보 (JSON)
    created_at TIMESTAMP,
    FOREIGN KEY (trend_id) REFERENCES trends(id)
);
```

### trends_archive (년도별 아카이브)
```sql
CREATE TABLE trends_archive (
    id INTEGER PRIMARY KEY,
    keyword TEXT NOT NULL,
    score REAL NOT NULL,
    source TEXT NOT NULL,
    category TEXT,
    archived_year INTEGER NOT NULL,
    archived_at TIMESTAMP,
    UNIQUE(keyword, source, category, collected_date, archived_year)
);
```

---

## 성능 기준

요구사항에서 정의된 목표 수치를 기준으로 프로젝트를 설계했습니다.

| 항목                  | 목표      |
| ------------------- | ------- |
| 전체 10개 글 생성·발행      | 30분 이내  |
| 트렌드 수집 성공률          | ≥ 95%   |
| 콘텐츠 생성 성공률          | ≥ 90%   |
| 품질 점수               | ≥ 75점   |
| AI 탐지율              | ≤ 25%   |
| 발행 성공률              | ≥ 98%   |
| **카테고리별 트렌드 수집 시간** | **≤ 3분** |
| **점수 산정 로그 저장률**     | **100%** |

---

## 팀 구성

| 역할            | 담당 모듈                    |
| ------------- | ------------------------ |
| 팀원1           | trend_collector          |
| 팀원2           | source_verifier          |
| 팀원3           | rag_generator            |
| 팀원4           | humanizer                |
| 팀원5           | quality_checker          |
| 팀원6           | publisher                |
| PM(또는 전체 관리자) | automation + workflow 통합 |

---

## 최근 업데이트 (2025-12-10)

### ✨ 카테고리별 트렌드 수집 시스템 구현

#### 주요 변경사항:
1. **5개 카테고리 시스템 추가**
   - Category enum (스포츠, 경제, 정치, 연예, 기술)
   - 카테고리별 독립 수집 및 관리

2. **DB 스키마 확장**
   - `category`, `score_breakdown`, `metadata` 필드 추가
   - `trend_scoring_logs` 테이블 추가 (점수 산정 로그)
   - `trends_archive` 테이블 추가 (년도별 아카이브)

3. **새로운 Collectors**
   - 네이버 데이터랩 API collector (공식 API)
   - ZUM 실시간 검색어 크롤러

4. **기존 Collectors 개선**
   - Google Trends: 카테고리별 트렌드 수집 지원
   - YouTube: 카테고리별 검색 키워드 매핑

5. **점수 산정 시스템**
   - 상세 점수 breakdown 기록
   - DB 로그 저장 기능
   - 투명한 점수 계산 과정

6. **테스트 스크립트**
   - `test_sports_category.py` 추가
   - 스포츠 카테고리로 전체 루프 검증 가능

---

## 문서

상세 문서는 `docs/` 디렉토리 참조:

- **요구사항정의서.md** - REQ-001 ~ REQ-008 상세 기능 정의
- **기능명세서.md** - 각 모듈별 상세 기능 명세
- **프로젝트_구조.md** - 디렉토리 구조 및 모듈 설명
- **화면설계서.md** - Streamlit 대시보드 UI 설계

---

## 라이선스

이 프로젝트는 MIT 라이선스를 따릅니다. 자세한 내용은 [LICENSE](LICENSE) 파일을 참조하세요.

---

## 기여

이 프로젝트는 모듈별 책임이 명확하고, 각 단계가 독립적으로 교체·확장될 수 있도록 설계했습니다.
팀원은 각자 맡은 모듈만 완성해도 전체 시스템은 자동으로 조립되며, 운영자는 대시보드에서 전체 흐름을 확인하고 관리할 수 있습니다.

**문의**: FC Main Project 1 Team 4
