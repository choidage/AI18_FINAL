@echo off
REM Windows용 프로젝트 초기 설정 스크립트

echo 🚀 프로젝트 초기 설정을 시작합니다...

REM 가상환경 생성 (선택사항)
if not exist ".venv" (
    echo 📦 가상환경을 생성합니다...
    python -m venv .venv
    echo ✅ 가상환경 생성 완료
    echo 💡 가상환경 활성화: .venv\Scripts\activate
)

REM 패키지 설치
echo 📥 Python 패키지를 설치합니다...
pip install -r requirements.txt

REM Playwright 브라우저 설치
echo 🌐 Playwright 브라우저를 설치합니다...
playwright install chromium

echo ✅ 설정이 완료되었습니다!
echo.
echo 다음 단계:
echo 1. .env 파일을 생성하고 API 키를 설정하세요
echo 2. streamlit run dashboard/trend_collector_demo.py 로 대시보드를 실행하세요

pause

