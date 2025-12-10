# AI 기반 블로그 자동화 시스템

FC Main Project 1 · Team 4

---

## 프로젝트 소개

이 프로젝트는 "트렌드 수집 → 뉴스 출처 검증 → RAG 기반 콘텐츠 생성 → Humanization → 품질 검증 → 네이버 블로그 자동 발행"까지의 과정을 **완전 자동화**하는 것을 목표로 합니다.
여러 플랫폼에서 실시간 이슈를 가져오고, 신뢰도 높은 정보를 걸러낸 뒤, AI가 HTML 구조의 글을 작성합니다. 이후 자연스러운 문장으로 다듬고, SEO 기준과 품질 점수를 통과한 글만 발행합니다.

워크플로우는 LangGraph로 구성해 **안정적인 실행**, **명확한 단계 구분**, **운영 자동화**를 중심으로 설계했습니다.
요구사항 문서에서 정의된 REQ-001 ~ REQ-007 전 과정을 그대로 구현 가능한 구조입니다.
(요구사항 기반: 트렌드 수집~발행 전체 기능 정의 )

---

## 주요 기능 요약

### 1. 실시간 트렌드 수집

* 네이버, 구글 트렌드, 유튜브 등 외부 플랫폼에서 키워드 수집
* 자체 점수 산식으로 상위 키워드 선별
* 수집 실패 시 대체 데이터 처리 로직 포함
  (REQ-001 기준 )

### 2. 뉴스 출처 검증

* 네이버 뉴스 API 기반 기사 확보
* 매체 신뢰도·내용·최신성으로 점수화
* 70점 미만 기사 자동 제외
  (REQ-002 기준 )

### 3. RAG 기반 콘텐츠 생성

* ChromaDB에 저장된 기사 문서 검색
* 상위 문서 기반으로 LLM이 서론–본론–결론 구조 글 생성
* HTML 태그 적용
  (REQ-003 기준 )

### 4. Humanization

* AI스러운 문장 구조, 단조로운 리듬 제거
* 자연스러운 어투와 문장 길이 변화 적용
* AI 탐지율 25% 이하 목표
  (REQ-004 기준 )

### 5. 품질 검증

* 내부/외부 중복 검사
* SEO 요소 평가(키워드 밀도, 제목 구조 등)
* 논리·가독성·독창성 종합 점수 산출
* 75점 이상만 발행 대상
  (REQ-005 기준 )

### 6. 자동 발행

* 제목·요약·태그 자동 생성
* 네이버 블로그 API로 발행
* 발행 간격 제어 및 오류 대비 로직 포함
  (REQ-006 기준 )

### 7. 운영 자동화 & 모니터링

* LangGraph 기반 배치 실행
* Slack 리포팅
* Streamlit 대시보드에서 현황 확인
  (REQ-007 기준 )

---

## 시스템 구조

문서에서 정의된 전체 구조를 바탕으로, 프로젝트는 다음 흐름으로 동작합니다.
(프로젝트 계획서 내 시스템 아키텍처 기반 정리 )

```
트렌드 수집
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

아래 구조는 팀원들이 동시에 작업해도 충돌을 줄이고, 자동화 파이프라인에서 모듈 단위로 조립되도록 설계했습니다.

```
project/
│
├── core/                    # 공통 설정, DB, 유틸리티
│
├── modules/                 # 팀원별 작업 영역
│   ├── trend_collector/     # REQ-001
│   ├── source_verifier/     # REQ-002
│   ├── rag_generator/       # REQ-003
│   ├── humanizer/           # REQ-004
│   ├── quality_checker/     # REQ-005
│   ├── publisher/           # REQ-006
│   └── automation/          # REQ-007 · 전체 orchestrator
│
├── workflows/
│   └── main_workflow.py     # 전체 프로세스 연결 파일
│
├── dashboard/               # Streamlit 관리자 화면
│
├── data/                    # raw/processed/chroma/sqlite 데이터
│
├── scripts/                 # CLI 실행 스크립트
│
└── tests/                   # 모듈 단위 테스트
```

---

## 기술 스택

### Backend

* Python 3.11
* LangChain / LangGraph
* ChromaDB
* SQLite

### Frontend

* Streamlit
* Plotly

### External APIs

* 네이버 검색 API
* 네이버 블로그 API
* SerpAPI (Google Trends)
* YouTube Data API(선택)
* OpenAI / Gemini / Claude LLM API

(출처: 기술 스택 요약 부분 )

---

## 설치 & 실행

### 1. 자동 설치 스크립트 사용 (권장)

**macOS/Linux:**
```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

**Windows:**
```cmd
scripts\setup.bat
```

### 1-1. 수동 설치

**1-1-1. 패키지 설치**
```bash
pip install -r requirements.txt
```

**1-1-2. Playwright 브라우저 설치 (필수)**

네이버 실시간 검색어 크롤링을 위해 Playwright 브라우저 바이너리를 설치해야 합니다:

```bash
playwright install chromium
```

**⚠️ 중요**: `pip install playwright`만으로는 부족하며, 반드시 `playwright install chromium` 명령어를 실행해야 합니다. 이 단계를 건너뛰면 네이버 실시간 검색어 크롤링이 실패합니다.

### 2. 환경 변수 설정(.env)

```
OPENAI_API_KEY=your_openai_api_key_here
SERPAPI_API_KEY=your_serpapi_key
NAVER_BLOG_ID=your_naver_blog_id
SLACK_WEBHOOK_URL=your_slack_webhook_url
```

**주요 API:**
- **OpenAI API**: LLM 기반 콘텐츠 생성
- **SerpAPI**: 통합 검색 API (Google Trends, Naver Search, YouTube 등)
- **Naver Blog API**: 네이버 블로그 자동 발행

### 3. 전체 파이프라인 실행

```
python scripts/run_pipeline.py
```

### 4. 관리자 대시보드 실행

```
streamlit run dashboard/main.py
```

---

## 성능 기준

요구사항에서 정의된 목표 수치를 기준으로 프로젝트를 설계했습니다.
(REQ-008 비기능 기준 기반 정리 )

| 항목             | 목표     |
| -------------- | ------ |
| 전체 10개 글 생성·발행 | 30분 이내 |
| 트렌드 수집 성공률     | ≥ 95%  |
| 콘텐츠 생성 성공률     | ≥ 90%  |
| 품질 점수          | ≥ 75점  |
| AI 탐지율         | ≤ 25%  |
| 발행 성공률         | ≥ 98%  |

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

## 마무리

이 프로젝트는 모듈별 책임이 명확하고, 각 단계가 독립적으로 교체·확장될 수 있도록 설계했습니다.
팀원은 각자 맡은 모듈만 완성해도 전체 시스템은 자동으로 조립되며, 운영자는 대시보드에서 전체 흐름을 확인하고 관리할 수 있습니다.


