"""
네이버 블로그 API 클라이언트
Playwright를 사용한 네이버 블로그 자동 로그인 및 포스팅
"""

from typing import Dict, Optional
from datetime import datetime
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright, Page, Browser
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger

logger = get_logger(__name__)


class NaverBlogAPI:
    """
    네이버 블로그 자동화 클라이언트
    Playwright를 사용하여 네이버 블로그에 자동 로그인 및 포스팅
    """

    def __init__(
        self,
        blog_id: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        headless: bool = True
    ):
        """
        초기화

        Args:
            blog_id: 네이버 블로그 ID
            username: 네이버 아이디
            password: 네이버 비밀번호
            headless: 브라우저 헤드리스 모드 (True=보이지 않음)
        """
        if not PLAYWRIGHT_AVAILABLE:
            logger.error("Playwright not installed. Run: pip install playwright && playwright install")
            raise ImportError("Playwright is required for NaverBlogAPI")

        self.blog_id = blog_id or settings.NAVER_BLOG_ID
        self.username = username or settings.NAVER_BLOG_USERNAME
        self.password = password or settings.NAVER_BLOG_PASSWORD
        self.headless = headless

        if not all([self.blog_id, self.username, self.password]):
            logger.warning("Naver blog credentials not fully configured")

        self.playwright = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.is_logged_in = False

    def __enter__(self):
        """컨텍스트 매니저 진입"""
        self.start_browser()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """컨텍스트 매니저 종료"""
        self.close_browser()

    def start_browser(self):
        """브라우저 시작"""
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=self.headless)
            self.page = self.browser.new_page()
            logger.info("Browser started successfully")
        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            raise

    def close_browser(self):
        """브라우저 종료"""
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            logger.info("Browser closed")
        except Exception as e:
            logger.error(f"Failed to close browser: {e}")

    def login(self) -> bool:
        """
        네이버 로그인

        Returns:
            bool: 로그인 성공 여부
        """
        if not self.page:
            logger.error("Browser not started")
            return False

        try:
            logger.info("Attempting to login to Naver...")

            # 네이버 로그인 페이지로 이동
            self.page.goto("https://nid.naver.com/nidlogin.login")
            self.page.wait_for_load_state("networkidle")

            # 아이디 입력
            self.page.fill("#id", self.username)
            self.page.wait_for_timeout(500)

            # 비밀번호 입력
            self.page.fill("#pw", self.password)
            self.page.wait_for_timeout(500)

            # 로그인 버튼 클릭
            self.page.click(".btn_login")
            self.page.wait_for_load_state("networkidle")

            # 로그인 성공 확인
            # (URL이 변경되거나 특정 요소가 나타나면 성공)
            if "naver.com" in self.page.url and "nidlogin" not in self.page.url:
                self.is_logged_in = True
                logger.info("✅ Login successful")
                return True
            else:
                logger.warning("Login may have failed - check credentials or CAPTCHA")
                return False

        except Exception as e:
            logger.error(f"Login failed: {e}")
            return False

    def create_post(
        self,
        title: str,
        content: str,
        tags: list = None,
        category: str = None
    ) -> Dict:
        """
        블로그 포스트 작성

        Args:
            title: 제목
            content: 내용 (HTML)
            tags: 태그 리스트
            category: 카테고리

        Returns:
            Dict: 작성 결과
        """
        if not self.is_logged_in:
            logger.warning("Not logged in - attempting login first")
            if not self.login():
                return {"success": False, "error": "Login failed"}

        try:
            logger.info(f"Creating post: {title}")

            # 블로그 글쓰기 페이지로 이동
            write_url = f"https://blog.naver.com/{self.blog_id}/postwrite"
            self.page.goto(write_url)
            self.page.wait_for_load_state("networkidle")

            # iframe으로 전환 (네이버 블로그 에디터는 iframe 사용)
            # 실제 구현 시 iframe selector를 확인해야 함
            # self.page.frame_locator("iframe#editor_frame")

            # 제목 입력
            title_selector = "input[placeholder*='제목']"
            self.page.fill(title_selector, title)
            logger.info("Title entered")

            # 내용 입력 (HTML 에디터)
            # 실제 네이버 블로그는 SmartEditor를 사용하므로
            # HTML 모드로 전환 후 내용 입력이 필요
            # 이 부분은 실제 네이버 블로그 구조에 맞게 수정 필요

            # 임시 구현 (실제로는 더 복잡함)
            content_selector = "div.se-content"
            self.page.evaluate(f"""
                document.querySelector('{content_selector}').innerHTML = `{content}`;
            """)
            logger.info("Content entered")

            # 태그 입력
            if tags:
                tag_input = "input[placeholder*='태그']"
                self.page.fill(tag_input, ", ".join(tags))
                logger.info(f"Tags entered: {tags}")

            # 발행 버튼 클릭
            publish_button = "button:has-text('발행')"
            self.page.click(publish_button)
            self.page.wait_for_load_state("networkidle")

            logger.info("✅ Post published successfully")

            return {
                "success": True,
                "post_url": self.page.url,
                "title": title,
                "published_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Failed to create post: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    def get_post_list(self, limit: int = 10) -> list:
        """
        블로그 포스트 목록 조회

        Args:
            limit: 조회할 포스트 수

        Returns:
            list: 포스트 목록
        """
        # 실제 구현 필요
        logger.warning("get_post_list not implemented yet")
        return []

    def delete_post(self, post_id: str) -> bool:
        """
        블로그 포스트 삭제

        Args:
            post_id: 포스트 ID

        Returns:
            bool: 삭제 성공 여부
        """
        # 실제 구현 필요
        logger.warning("delete_post not implemented yet")
        return False


# 사용 예시
if __name__ == "__main__":
    """
    네이버 블로그 자동 포스팅 테스트

    사용 전 .env 파일에 다음 설정 필요:
    - NAVER_BLOG_ID
    - NAVER_BLOG_USERNAME
    - NAVER_BLOG_PASSWORD
    """

    print("⚠️  주의: 이 스크립트는 실제 네이버 블로그에 포스팅합니다!")
    print("테스트용으로만 사용하세요.\n")

    # 컨텍스트 매니저 사용
    with NaverBlogAPI(headless=False) as api:
        # 로그인
        if api.login():
            print("✅ 로그인 성공!")

            # 테스트 포스트 작성
            result = api.create_post(
                title="테스트 포스트 - 자동 작성",
                content="<p>이 포스트는 자동화 테스트로 작성되었습니다.</p>",
                tags=["테스트", "자동화", "AI"]
            )

            if result["success"]:
                print(f"✅ 포스트 발행 성공: {result['post_url']}")
            else:
                print(f"❌ 포스트 발행 실패: {result.get('error')}")
        else:
            print("❌ 로그인 실패!")
