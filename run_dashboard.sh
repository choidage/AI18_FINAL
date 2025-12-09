#!/bin/bash
# Trend Collector Dashboard 실행 스크립트

echo "🚀 Starting Trend Collector Dashboard..."
echo ""
echo "📊 Dashboard will open in your browser at http://localhost:8501"
echo ""

# 프로젝트 루트 디렉토리로 이동
cd "$(dirname "$0")"

# Streamlit 실행
streamlit run dashboard/trend_collector_demo.py
