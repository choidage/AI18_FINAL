"""
헬퍼 함수 모음
프로젝트 전반에서 사용되는 유틸리티 함수들을 제공합니다.
"""

import re
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from functools import wraps
import requests
from bs4 import BeautifulSoup

from core.logging.logger import get_logger

logger = get_logger(__name__)


# ============================================
# 텍스트 처리 함수
# ============================================

def clean_text(text: str) -> str:
    """
    텍스트를 정리합니다.

    Args:
        text: 입력 텍스트

    Returns:
        str: 정리된 텍스트
    """
    if not text:
        return ""

    # HTML 태그 제거
    text = re.sub(r'<[^>]+>', '', text)

    # 여러 공백을 하나로
    text = re.sub(r'\s+', ' ', text)

    # 양쪽 공백 제거
    text = text.strip()

    return text


def extract_keywords(text: str, min_length: int = 2) -> List[str]:
    """
    텍스트에서 키워드를 추출합니다.

    Args:
        text: 입력 텍스트
        min_length: 최소 키워드 길이

    Returns:
        List[str]: 키워드 리스트
    """
    # 한글, 영문, 숫자만 추출
    words = re.findall(r'[가-힣a-zA-Z0-9]+', text)

    # 최소 길이 필터링
    keywords = [w for w in words if len(w) >= min_length]

    return keywords


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    텍스트를 지정된 길이로 자릅니다.

    Args:
        text: 입력 텍스트
        max_length: 최대 길이
        suffix: 말줄임표

    Returns:
        str: 잘린 텍스트
    """
    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix


def remove_html_tags(html: str) -> str:
    """
    HTML 태그를 제거하고 텍스트만 추출합니다.

    Args:
        html: HTML 문자열

    Returns:
        str: 순수 텍스트
    """
    soup = BeautifulSoup(html, 'html.parser')
    return soup.get_text(separator=' ', strip=True)


def count_words(text: str) -> int:
    """
    텍스트의 단어 수를 계산합니다.

    Args:
        text: 입력 텍스트

    Returns:
        int: 단어 수
    """
    # 한글은 글자 수, 영문은 단어 수
    korean_chars = len(re.findall(r'[가-힣]', text))
    english_words = len(re.findall(r'\b[a-zA-Z]+\b', text))

    return korean_chars + english_words


def estimate_reading_time(text: str, words_per_minute: int = 200) -> int:
    """
    텍스트의 예상 읽기 시간을 계산합니다 (분 단위).

    Args:
        text: 입력 텍스트
        words_per_minute: 분당 읽는 단어 수

    Returns:
        int: 예상 읽기 시간 (분)
    """
    word_count = count_words(text)
    minutes = max(1, word_count // words_per_minute)
    return minutes


# ============================================
# 날짜/시간 유틸리티
# ============================================

def get_current_timestamp() -> str:
    """
    현재 시간을 ISO 형식으로 반환합니다.

    Returns:
        str: ISO 형식 타임스탬프
    """
    return datetime.now().isoformat()


def format_datetime(dt: datetime, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    datetime 객체를 문자열로 포맷합니다.

    Args:
        dt: datetime 객체
        format_str: 포맷 문자열

    Returns:
        str: 포맷된 날짜 문자열
    """
    return dt.strftime(format_str)


def parse_datetime(date_str: str, format_str: str = "%Y-%m-%d %H:%M:%S") -> Optional[datetime]:
    """
    문자열을 datetime 객체로 파싱합니다.

    Args:
        date_str: 날짜 문자열
        format_str: 포맷 문자열

    Returns:
        Optional[datetime]: datetime 객체 또는 None
    """
    try:
        return datetime.strptime(date_str, format_str)
    except ValueError as e:
        logger.warning(f"Failed to parse datetime: {date_str}, error: {e}")
        return None


def get_date_range(days: int = 7) -> tuple:
    """
    현재부터 과거 N일의 날짜 범위를 반환합니다.

    Args:
        days: 과거 일수

    Returns:
        tuple: (시작일, 종료일)
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    return start_date, end_date


def is_recent(dt: datetime, hours: int = 24) -> bool:
    """
    주어진 datetime이 최근 N시간 이내인지 확인합니다.

    Args:
        dt: 확인할 datetime
        hours: 기준 시간

    Returns:
        bool: 최근이면 True
    """
    now = datetime.now()
    time_diff = now - dt

    return time_diff.total_seconds() <= hours * 3600


# ============================================
# API 호출 헬퍼
# ============================================

def retry_on_failure(max_retries: int = 3, delay: float = 1.0):
    """
    실패 시 재시도하는 데코레이터

    Args:
        max_retries: 최대 재시도 횟수
        delay: 재시도 간격 (초)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_retries} failed for {func.__name__}: {e}"
                    )

                    if attempt < max_retries - 1:
                        time.sleep(delay * (attempt + 1))  # 지수 백오프

            logger.error(f"All {max_retries} attempts failed for {func.__name__}")
            raise last_exception

        return wrapper
    return decorator


@retry_on_failure(max_retries=3, delay=1.0)
def make_api_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    timeout: int = 30,
) -> requests.Response:
    """
    API 요청을 보냅니다.

    Args:
        url: 요청 URL
        method: HTTP 메서드
        headers: 헤더
        params: 쿼리 파라미터
        data: 요청 본문 데이터
        timeout: 타임아웃 (초)

    Returns:
        requests.Response: 응답 객체

    Raises:
        requests.RequestException: 요청 실패 시
    """
    try:
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=data,
            timeout=timeout,
        )
        response.raise_for_status()
        return response

    except requests.RequestException as e:
        logger.error(f"API request failed: {url}, error: {e}")
        raise


def safe_get_json(response: requests.Response, default: Any = None) -> Any:
    """
    응답에서 안전하게 JSON을 파싱합니다.

    Args:
        response: requests.Response 객체
        default: 파싱 실패 시 기본값

    Returns:
        Any: JSON 데이터 또는 기본값
    """
    try:
        return response.json()
    except ValueError as e:
        logger.warning(f"Failed to parse JSON: {e}")
        return default


# ============================================
# 데이터 검증
# ============================================

def is_valid_url(url: str) -> bool:
    """
    유효한 URL인지 확인합니다.

    Args:
        url: 확인할 URL

    Returns:
        bool: 유효하면 True
    """
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)

    return bool(url_pattern.match(url))


def is_valid_email(email: str) -> bool:
    """
    유효한 이메일 주소인지 확인합니다.

    Args:
        email: 확인할 이메일

    Returns:
        bool: 유효하면 True
    """
    email_pattern = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    return bool(email_pattern.match(email))


def sanitize_filename(filename: str) -> str:
    """
    파일명에서 특수문자를 제거합니다.

    Args:
        filename: 원본 파일명

    Returns:
        str: 정리된 파일명
    """
    # 특수문자 제거
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)

    # 공백을 언더스코어로
    filename = filename.replace(' ', '_')

    # 연속된 언더스코어를 하나로
    filename = re.sub(r'_+', '_', filename)

    return filename.strip('_')


# ============================================
# 기타 유틸리티
# ============================================

def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """
    리스트를 지정된 크기의 청크로 나눕니다.

    Args:
        lst: 입력 리스트
        chunk_size: 청크 크기

    Returns:
        List[List[Any]]: 청크 리스트
    """
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """
    여러 딕셔너리를 병합합니다.

    Args:
        *dicts: 병합할 딕셔너리들

    Returns:
        Dict[str, Any]: 병합된 딕셔너리
    """
    result = {}
    for d in dicts:
        result.update(d)
    return result


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    0으로 나누기를 방지하는 안전한 나눗셈입니다.

    Args:
        numerator: 분자
        denominator: 분모
        default: 분모가 0일 때 기본값

    Returns:
        float: 나눗셈 결과
    """
    if denominator == 0:
        return default
    return numerator / denominator

