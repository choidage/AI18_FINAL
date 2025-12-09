#!/usr/bin/env python3
"""
SerpAPI 연결 테스트 스크립트
API 키가 제대로 작동하는지 빠르게 확인합니다.
"""

import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.config.settings import settings

print("=" * 60)
print("🔑 SerpAPI 연결 테스트")
print("=" * 60)
print()

# 1. API 키 확인
print("1️⃣  API 키 확인")
print("-" * 60)

if settings.SERPAPI_API_KEY:
    key_preview = settings.SERPAPI_API_KEY[:10] + "..." if len(settings.SERPAPI_API_KEY) > 10 else settings.SERPAPI_API_KEY
    print(f"✅ SerpAPI 키 설정됨: {key_preview}")
else:
    print("❌ SerpAPI 키가 설정되지 않았습니다!")
    print("   .env 파일에 SERPAPI_API_KEY를 설정하세요.")
    sys.exit(1)

print()

# 2. SerpAPI 라이브러리 확인
print("2️⃣  SerpAPI 라이브러리 확인")
print("-" * 60)

try:
    from serpapi import GoogleSearch
    print("✅ SerpAPI 라이브러리 임포트 성공")
except ImportError:
    print("❌ SerpAPI 라이브러리가 설치되지 않았습니다!")
    print("   pip install google-search-results")
    sys.exit(1)

print()

# 3. 간단한 검색 테스트
print("3️⃣  실제 API 호출 테스트 (Google Trends)")
print("-" * 60)

try:
    import time
    start_time = time.time()

    search_params = {
        "engine": "google_trends",
        "q": "Python",
        "data_type": "TIMESERIES",
        "api_key": settings.SERPAPI_API_KEY
    }

    print("요청 중...")
    search = GoogleSearch(search_params)
    results = search.get_dict()

    elapsed = time.time() - start_time

    if "error" in results:
        print(f"❌ API 오류: {results['error']}")
        print()
        print("가능한 원인:")
        print("  1. API 키가 잘못되었습니다")
        print("  2. 무료 할당량을 초과했습니다 (월 100회)")
        print("  3. 네트워크 연결 문제")
        print()
        print(f"전체 응답: {results}")
    else:
        print(f"✅ API 호출 성공! (소요 시간: {elapsed:.2f}초)")
        print(f"   응답 키: {list(results.keys())[:5]}")

except Exception as e:
    print(f"❌ 오류 발생: {str(e)}")
    print()
    import traceback
    traceback.print_exc()
    sys.exit(1)

print()

# 4. 할당량 확인
print("4️⃣  SerpAPI 계정 정보")
print("-" * 60)

try:
    account_params = {
        "api_key": settings.SERPAPI_API_KEY
    }

    search = GoogleSearch(account_params)
    account = search.get_account()

    if "error" in account:
        print(f"⚠️  계정 정보 조회 실패: {account['error']}")
    else:
        print(f"📊 계정 정보:")
        print(f"   - 이번 달 검색 수: {account.get('total_searches_this_month', 'N/A')}")
        print(f"   - 플랜: {account.get('plan_name', 'N/A')}")
        print(f"   - 할당량: {account.get('plan_searches_left', 'N/A')} 남음")

        if account.get('total_searches_this_month', 0) >= 100:
            print()
            print("⚠️  무료 플랜 할당량(100회)을 거의 다 사용했습니다!")

except Exception as e:
    print(f"⚠️  계정 정보 조회 중 오류: {str(e)}")

print()
print("=" * 60)
print("✅ 테스트 완료!")
print("=" * 60)
print()
print("💡 다음 단계:")
print("   1. 모든 테스트가 성공했다면 대시보드를 다시 실행하세요")
print("   2. API 오류가 있다면 .env 파일의 SERPAPI_API_KEY를 확인하세요")
print("   3. 할당량 초과라면 SerpAPI 웹사이트에서 플랜을 확인하세요")
print()
