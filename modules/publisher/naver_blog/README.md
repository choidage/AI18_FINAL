# 네이버 블로그 자동 포스팅 모듈

Playwright를 사용한 네이버 블로그 자동 로그인 및 포스팅 모듈입니다.

---

## ⚠️ 중요 사항

### 네이버 블로그 공식 API 부재
- **네이버는 블로그 자동 포스팅 공식 API를 제공하지 않습니다**
- 따라서 Playwright를 사용한 **브라우저 자동화** 방식 사용
- 네이버의 서비스 약관을 확인하고 사용하세요

### 제한사항
- CAPTCHA가 뜰 경우 자동 로그인 실패 가능
- 네이버 블로그 UI 변경 시 셀렉터 수정 필요
- 2단계 인증 활성화 시 추가 처리 필요

---

## 🔧 설치 및 설정

### 1. Playwright 설치

```bash
# Playwright 패키지 설치
pip install playwright

# 브라우저 바이너리 설치 (필수!)
playwright install chromium
```

### 2. 환경 변수 설정 (.env)

```bash
# 네이버 블로그 계정 정보
NAVER_BLOG_ID=your_blog_id          # 블로그 URL의 ID 부분
NAVER_BLOG_USERNAME=your_naver_id   # 네이버 아이디
NAVER_BLOG_PASSWORD=your_password    # 네이버 비밀번호
```

**예시:**
- 블로그 URL이 `https://blog.naver.com/my_blog`인 경우
- `NAVER_BLOG_ID=my_blog`

---

## 📝 사용 방법

### 기본 사용

```python
from modules.publisher.naver_blog.naver_blog_api import NaverBlogAPI

# 컨텍스트 매니저 사용 (권장)
with NaverBlogAPI(headless=False) as api:
    # 로그인
    if api.login():
        print("✅ 로그인 성공!")

        # 포스트 작성
        result = api.create_post(
            title="제목",
            content="<p>HTML 내용</p>",
            tags=["태그1", "태그2"]
        )

        if result["success"]:
            print(f"발행 완료: {result['post_url']}")
```

### 헤드리스 모드 (백그라운드 실행)

```python
# headless=True (기본값) - 브라우저가 보이지 않음
with NaverBlogAPI(headless=True) as api:
    if api.login():
        result = api.create_post(
            title="자동 포스팅",
            content="<h1>제목</h1><p>내용</p>"
        )
```

### 직접 초기화

```python
api = NaverBlogAPI(
    blog_id="my_blog",
    username="my_id",
    password="my_password",
    headless=False
)

api.start_browser()
api.login()
api.create_post(...)
api.close_browser()
```

---

## 🎯 API 메서드

### `login() -> bool`
네이버에 로그인합니다.

**Returns:** 로그인 성공 여부

**주의사항:**
- CAPTCHA 발생 시 실패 가능
- 2단계 인증 활성화 시 추가 처리 필요

---

### `create_post(title, content, tags=None, category=None) -> Dict`
블로그 포스트를 작성합니다.

**Parameters:**
- `title` (str): 포스트 제목
- `content` (str): HTML 형식의 본문 내용
- `tags` (List[str], optional): 태그 리스트
- `category` (str, optional): 카테고리 (미구현)

**Returns:**
```python
{
    "success": True,
    "post_url": "https://blog.naver.com/...",
    "title": "포스트 제목",
    "published_at": "2025-12-09T10:30:00"
}
```

---

## ⚙️ 네이버 블로그 UI 변경 대응

네이버 블로그의 UI가 변경되면 셀렉터를 수정해야 합니다.

### 현재 사용 중인 셀렉터

```python
# 제목 입력
title_selector = "input[placeholder*='제목']"

# 내용 입력
content_selector = "div.se-content"

# 태그 입력
tag_input = "input[placeholder*='태그']"

# 발행 버튼
publish_button = "button:has-text('발행')"
```

### 셀렉터 확인 방법

1. 네이버 블로그 글쓰기 페이지 접속
2. F12 개발자 도구 열기
3. Elements 탭에서 요소 확인
4. Selector를 `naver_blog_api.py`에서 수정

---

## 🔐 보안 고려사항

### 비밀번호 보관
- `.env` 파일을 절대 Git에 커밋하지 마세요
- `.gitignore`에 `.env` 추가 확인

### 2단계 인증
- 네이버 2단계 인증 활성화 시 자동 로그인 어려움
- 테스트용 계정 사용 권장

### CAPTCHA 문제
- 반복 로그인 시 CAPTCHA 발생 가능
- IP 변경 또는 시간 간격 두고 실행

---

## 🐛 문제 해결

### 1. Playwright 미설치 오류
```
ImportError: Playwright is required
```

**해결:**
```bash
pip install playwright
playwright install chromium
```

---

### 2. 로그인 실패
```
Login may have failed - check credentials or CAPTCHA
```

**원인:**
- 잘못된 아이디/비밀번호
- CAPTCHA 발생
- 2단계 인증 활성화

**해결:**
- `.env` 파일 확인
- `headless=False`로 실행하여 화면 확인
- 수동으로 CAPTCHA 입력

---

### 3. 셀렉터 오류
```
Element not found: input[placeholder*='제목']
```

**원인:** 네이버 블로그 UI 변경

**해결:**
1. 개발자 도구로 새로운 셀렉터 확인
2. `naver_blog_api.py`에서 셀렉터 수정

---

## 📌 테스트 스크립트 실행

```bash
# 네이버 블로그 자동 포스팅 테스트
python -m modules.publisher.naver_blog.naver_blog_api
```

**주의:** 실제 블로그에 포스팅되므로 테스트용 계정 사용 권장

---

## 🚀 향후 개선 사항

### 구현 예정
- [ ] SmartEditor iframe 처리 개선
- [ ] 카테고리 선택 기능
- [ ] 공개 범위 설정 (전체공개/이웃공개/비공개)
- [ ] 포스트 목록 조회
- [ ] 포스트 수정/삭제
- [ ] 예약 발행

### 고려 사항
- 쿠키 재사용으로 로그인 빈도 감소
- 에러 핸들링 강화
- 재시도 로직 추가

---

## ⚖️ 라이선스 및 책임

- 이 코드는 **교육 목적**으로 제공됩니다
- 네이버 서비스 약관을 준수하여 사용하세요
- 자동화 남용으로 인한 계정 제재는 사용자 책임입니다
