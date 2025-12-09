"""
로거 설정 및 초기화
각 모듈별 로거 인스턴스를 생성하고 설정합니다.
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


class Logger:
    """통합 로거 클래스"""

    _loggers = {}

    @classmethod
    def get_logger(
        cls,
        name: str,
        log_file: Optional[Path] = None,
        level: str = "INFO",
        console_output: bool = True,
    ) -> logging.Logger:
        """
        로거 인스턴스를 생성하거나 가져옵니다.

        Args:
            name: 로거 이름 (일반적으로 모듈 이름)
            log_file: 로그 파일 경로 (None이면 파일 출력 비활성화)
            level: 로그 레벨 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            console_output: 콘솔 출력 여부

        Returns:
            logging.Logger: 설정된 로거 인스턴스
        """
        # 이미 생성된 로거가 있으면 반환
        if name in cls._loggers:
            return cls._loggers[name]

        # 새 로거 생성
        logger = logging.getLogger(name)
        logger.setLevel(getattr(logging, level.upper()))

        # 기존 핸들러 제거 (중복 방지)
        logger.handlers.clear()

        # 포맷터 설정
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 콘솔 핸들러
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(getattr(logging, level.upper()))
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        # 파일 핸들러
        if log_file:
            # 로그 디렉토리 생성
            log_file.parent.mkdir(parents=True, exist_ok=True)

            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(getattr(logging, level.upper()))
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        # 로거 캐싱
        cls._loggers[name] = logger

        return logger

    @classmethod
    def setup_default_logger(cls, log_file: Path, level: str = "INFO") -> logging.Logger:
        """
        기본 로거를 설정합니다.

        Args:
            log_file: 로그 파일 경로
            level: 로그 레벨

        Returns:
            logging.Logger: 기본 로거
        """
        return cls.get_logger(
            name="blog_automation",
            log_file=log_file,
            level=level,
            console_output=True,
        )

    @classmethod
    def get_module_logger(cls, module_name: str, log_file: Optional[Path] = None) -> logging.Logger:
        """
        모듈별 로거를 생성합니다.

        Args:
            module_name: 모듈 이름
            log_file: 로그 파일 경로

        Returns:
            logging.Logger: 모듈 로거
        """
        logger_name = f"blog_automation.{module_name}"
        return cls.get_logger(
            name=logger_name,
            log_file=log_file,
            level="INFO",
            console_output=True,
        )


def get_logger(name: str = "blog_automation") -> logging.Logger:
    """
    간편하게 로거를 가져오는 헬퍼 함수

    Args:
        name: 로거 이름

    Returns:
        logging.Logger: 로거 인스턴스
    """
    from core.config.settings import settings

    return Logger.get_logger(
        name=name,
        log_file=settings.get_log_path(absolute=True),
        level=settings.LOG_LEVEL,
        console_output=True,
    )


# 기본 로거 인스턴스 (다른 모듈에서 바로 import 가능)
try:
    from core.config.settings import settings

    default_logger = Logger.setup_default_logger(
        log_file=settings.get_log_path(absolute=True),
        level=settings.LOG_LEVEL,
    )
except Exception as e:
    # 설정 로드 실패 시 기본 콘솔 로거 사용
    default_logger = Logger.get_logger(
        name="blog_automation",
        log_file=None,
        level="INFO",
        console_output=True,
    )
    default_logger.warning(f"Failed to load settings for logger: {e}")

