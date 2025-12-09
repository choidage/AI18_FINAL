# 📊 Trend Collector Dashboard

Trend Collector 모듈을 시각적으로 확인할 수 있는 Streamlit 대시보드입니다.

## 🚀 실행 방법

### 1. 필수 패키지 설치 확인

```bash
pip install -r requirements.txt
```

### 2. API 키 설정

`.env` 파일에 다음 API 키를 설정하세요:

```bash
SERPAPI_API_KEY=your_serpapi_api_key_here
```

### 3. 대시보드 실행

프로젝트 루트 디렉토리에서 다음 명령어를 실행하세요:

```bash
streamlit run dashboard/trend_collector_demo.py
```

또는:

```bash
cd dashboard
streamlit run trend_collector_demo.py
```

### 4. 브라우저 접속

자동으로 브라우저가 열리며, 다음 주소로 접속됩니다:

```
http://localhost:8501
```

---

## 📖 주요 기능

### 🔍 트렌드 수집
- **Google Trends**: SerpAPI를 통한 구글 트렌드 데이터
- **Naver Search**: 네이버 검색 트렌드
- **YouTube**: 유튜브 인기 동영상 키워드

### 📊 시각화
- **통합 랭킹**: 모든 소스를 통합한 트렌드 랭킹
- **차트 분석**:
  - 키워드별 점수 막대 그래프
  - 출처별 분포 파이 차트
- **상세 정보**: 개별 키워드의 상세 메타데이터
- **원본 데이터**: DataFrame 형태의 원본 데이터 및 CSV 다운로드

### ⚙️ 옵션 설정
- **키워드 수집 개수**: 5~20개
- **최소 출처 수**: 1~3개 (여러 소스에서 공통으로 나타난 키워드 필터링)
- **지역 코드**: KR, US, JP
- **데이터베이스 저장**: SQLite DB 저장 옵션

---

## 🎯 사용 시나리오

### 시나리오 1: 빠른 트렌드 확인
1. 좌측 사이드바에서 **⚡ 빠른 수집 (Top 5)** 클릭
2. 상위 5개 키워드 즉시 확인

### 시나리오 2: 상세 트렌드 분석
1. 수집 옵션 설정 (키워드 수, 지역 등)
2. **🚀 트렌드 수집 실행** 클릭
3. 4개 탭에서 다양한 분석 결과 확인
   - 📊 통합 랭킹: Top 10 랭킹
   - 📈 차트 분석: 시각화 차트
   - 🔍 상세 정보: 키워드별 메타데이터
   - 📁 원본 데이터: CSV 다운로드

---

## 🐛 문제 해결

### SerpAPI 키 오류
```
❌ SerpAPI 키 미설정
```

**해결 방법**: `.env` 파일에 `SERPAPI_API_KEY` 추가

### 모듈 임포트 오류
```
ModuleNotFoundError: No module named 'modules'
```

**해결 방법**: 프로젝트 루트 디렉토리에서 실행

```bash
# 올바른 실행 위치
cd /path/to/FC_Main-project-1
streamlit run dashboard/trend_collector_demo.py
```

---

## 📸 스크린샷 예시

대시보드를 실행하면 다음과 같은 화면을 볼 수 있습니다:

- **헤더**: Trend Collector Dashboard
- **사이드바**: API 키 상태, 수집 옵션, 실행 버튼
- **메인**: 출처별 트렌드 표시 (Google Trends, Naver, YouTube)
- **탭**: 통합 랭킹, 차트 분석, 상세 정보, 원본 데이터

---

## 💡 추가 기능 아이디어

향후 추가할 수 있는 기능:
- 실시간 자동 업데이트 (주기적 수집)
- 트렌드 히스토리 (시간별 변화 추적)
- 키워드 비교 분석
- 뉴스 기사 연동
- 워드 클라우드 시각화
