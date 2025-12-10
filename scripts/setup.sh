#!/bin/bash

# 프로젝트 초기 설정 스크립트
# 이 스크립트는 필요한 패키지와 Playwright 브라우저를 설치합니다.

echo "🚀 프로젝트 초기 설정을 시작합니다..."

# 가상환경 생성 (선택사항)
if [ ! -d ".venv" ]; then
    echo "📦 가상환경을 생성합니다..."
    python3 -m venv .venv
    echo "✅ 가상환경 생성 완료"
    echo "💡 가상환경 활성화: source .venv/bin/activate"
fi

# 패키지 설치
echo "📥 Python 패키지를 설치합니다..."
pip install -r requirements.txt

# Playwright 브라우저 설치
echo "🌐 Playwright 브라우저를 설치합니다..."
playwright install chromium

echo "✅ 설정이 완료되었습니다!"
echo ""
echo "다음 단계:"
echo "1. .env 파일을 생성하고 API 키를 설정하세요"
echo "2. streamlit run dashboard/trend_collector_demo.py 로 대시보드를 실행하세요"

