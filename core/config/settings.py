"""
프로젝트 전역 설정 파일
환경 변수 로드 및 기본 설정값을 정의합니다.
"""

import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# 프로젝트 루트 디렉토리
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# .env 파일 로드
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    """전역 설정 클래스"""

    # === API Keys ===
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    SERPAPI_API_KEY: str = os.getenv("SERPAPI_API_KEY", "")
    YOUTUBE_API_KEY: str = os.getenv("YOUTUBE_API_KEY", "")
    SLACK_WEBHOOK_URL: str = os.getenv("SLACK_WEBHOOK_URL", "")

    # === Naver API Keys ===
    NAVER_CLIENT_ID: str = os.getenv("NAVER_CLIENT_ID", "")
    NAVER_CLIENT_SECRET: str = os.getenv("NAVER_CLIENT_SECRET", "")

    # === Naver Blog Credentials ===
    NAVER_BLOG_ID: str = os.getenv("NAVER_BLOG_ID", "")
    NAVER_BLOG_USERNAME: str = os.getenv("NAVER_BLOG_USERNAME", "")
    NAVER_BLOG_PASSWORD: str = os.getenv("NAVER_BLOG_PASSWORD", "")

    # === Database ===
    SQLITE_DB_PATH: Path = Path(os.getenv("SQLITE_DB_PATH", "data/sqlite/blog_automation.db"))
    CHROMA_DB_PATH: Path = Path(os.getenv("CHROMA_DB_PATH", "data/chroma"))

    # === LLM Settings ===
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "2000"))

    # === Content Generation Settings ===
    MIN_QUALITY_SCORE: int = int(os.getenv("MIN_QUALITY_SCORE", "75"))
    MAX_AI_DETECTION_RATE: float = float(os.getenv("MAX_AI_DETECTION_RATE", "0.25"))
    MIN_CREDIBILITY_SCORE: int = int(os.getenv("MIN_CREDIBILITY_SCORE", "70"))

    # === Publishing Settings ===
    PUBLISH_INTERVAL_MINUTES: int = int(os.getenv("PUBLISH_INTERVAL_MINUTES", "30"))
    MAX_POSTS_PER_DAY: int = int(os.getenv("MAX_POSTS_PER_DAY", "10"))

    # === Logging ===
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE_PATH: Path = Path(os.getenv("LOG_FILE_PATH", "logs/app.log"))

    @classmethod
    def validate(cls) -> bool:
        """
        필수 API 키가 설정되었는지 검증합니다.

        Returns:
            bool: 모든 필수 키가 설정되었으면 True
        """
        required_keys = [
            "OPENAI_API_KEY",
        ]

        missing_keys = []
        for key in required_keys:
            if not getattr(cls, key):
                missing_keys.append(key)

        if missing_keys:
            print(f"⚠️  Missing required API keys: {', '.join(missing_keys)}")
            return False

        return True

    @classmethod
    def get_db_path(cls, absolute: bool = True) -> Path:
        """
        SQLite DB 경로를 반환합니다.

        Args:
            absolute: True면 절대 경로, False면 상대 경로

        Returns:
            Path: 데이터베이스 파일 경로
        """
        if absolute:
            return BASE_DIR / cls.SQLITE_DB_PATH
        return cls.SQLITE_DB_PATH

    @classmethod
    def get_chroma_path(cls, absolute: bool = True) -> Path:
        """
        ChromaDB 경로를 반환합니다.

        Args:
            absolute: True면 절대 경로, False면 상대 경로

        Returns:
            Path: ChromaDB 디렉토리 경로
        """
        if absolute:
            return BASE_DIR / cls.CHROMA_DB_PATH
        return cls.CHROMA_DB_PATH

    @classmethod
    def get_log_path(cls, absolute: bool = True) -> Path:
        """
        로그 파일 경로를 반환합니다.

        Args:
            absolute: True면 절대 경로, False면 상대 경로

        Returns:
            Path: 로그 파일 경로
        """
        if absolute:
            return BASE_DIR / cls.LOG_FILE_PATH
        return cls.LOG_FILE_PATH

    @classmethod
    def ensure_directories(cls) -> None:
        """필요한 디렉토리들을 생성합니다."""
        directories = [
            cls.get_db_path(absolute=True).parent,
            cls.get_chroma_path(absolute=True),
            cls.get_log_path(absolute=True).parent,
            BASE_DIR / "data" / "raw",
            BASE_DIR / "data" / "processed",
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)


# 전역 설정 인스턴스
settings = Settings()

# 애플리케이션 시작 시 디렉토리 생성
settings.ensure_directories()
