"""
Trend Collector 시각화 대시보드
SerpAPI 기반 트렌드 수집 모듈을 시각적으로 확인할 수 있습니다.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from modules.trend_collector.interface import collect_trends, quick_collect
from core.config.settings import settings

# 페이지 설정
st.set_page_config(
    page_title="Trend Collector Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 커스텀 CSS
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.5rem;
        font-weight: bold;
        color: #ff7f0e;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .stAlert {
        margin-top: 1rem;
    }
    </style>
""", unsafe_allow_html=True)


def main():
    # 헤더
    st.markdown('<p class="main-header">📊 Trend Collector Dashboard</p>', unsafe_allow_html=True)
    st.markdown("**포털 실시간 인기 검색어 & 트렌드 수집 대시보드**")

    # API 키 상태 확인
    with st.sidebar:
        st.markdown("### ⚙️ 설정")

        # API 키 상태
        st.markdown("#### API 키 상태")
        if settings.SERPAPI_API_KEY and settings.SERPAPI_API_KEY != "your_serpapi_key":
            st.success("✅ SerpAPI 키 설정됨")
        else:
            st.error("❌ SerpAPI 키 미설정")
            st.info("`.env` 파일에 `SERPAPI_API_KEY`를 설정하세요.")

        st.markdown("---")

        # 수집 옵션
        st.markdown("#### 수집 옵션")
        limit = st.slider("키워드 수집 개수", min_value=5, max_value=20, value=10, step=1)
        min_source_count = st.slider("최소 출처 수", min_value=1, max_value=3, value=2, step=1)
        region = st.selectbox("지역 코드", ["KR", "US", "JP"], index=0)
        save_to_db = st.checkbox("데이터베이스 저장", value=False)

        st.markdown("---")
        st.markdown("#### 수집 모드")
        use_realtime = st.checkbox("🔥 실시간 인기 검색어 모드", value=True)
        if use_realtime:
            st.caption("✅ Google Trending Now")
            st.caption("✅ 네이버 실시간 검색어 (크롤링)")
            st.caption("✅ Daum 실시간 검색어 (크롤링)")
            st.caption("✅ YouTube 인기 차트")
            st.info("💡 포털에서 제공하는 실시간 검색어만 수집합니다")
        else:
            st.caption("📊 검색 기반 트렌드 수집")
            st.caption("(키워드 검색 결과 분석)")

        st.markdown("---")

        # 실행 버튼
        if st.button("🚀 트렌드 수집 실행", type="primary", use_container_width=True):
            st.session_state.run_collection = True

        if st.button("⚡ 빠른 수집 (Top 5)", use_container_width=True):
            st.session_state.run_quick = True

    # 메인 컨텐츠
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown("### 🌐 Google")
        st.caption("Trending Now")

    with col2:
        st.markdown("### 🔥 Naver")
        st.caption("실시간 검색어")

    with col3:
        st.markdown("### ⚡ Daum")
        st.caption("실시간 검색어")

    with col4:
        st.markdown("### 🎥 YouTube")
        st.caption("인기 차트")

    st.markdown("---")

    # 트렌드 수집 실행
    if st.session_state.get('run_collection', False):
        st.markdown('<p class="sub-header">🔄 트렌드 수집 중...</p>', unsafe_allow_html=True)

        with st.spinner("데이터 수집 중입니다..."):
            try:
                trends = collect_trends(
                    limit=limit,
                    save_to_db=save_to_db,
                    min_source_count=min_source_count,
                    region=region,
                    use_realtime=use_realtime
                )

                if trends:
                    st.success(f"✅ 총 {len(trends)}개의 트렌드 키워드를 수집했습니다!")
                    display_trends(trends)
                else:
                    st.warning("⚠️ 수집된 트렌드가 없습니다. API 키를 확인하세요.")

            except Exception as e:
                st.error(f"❌ 오류 발생: {str(e)}")
                st.exception(e)

        st.session_state.run_collection = False

    # 빠른 수집 실행
    elif st.session_state.get('run_quick', False):
        st.markdown('<p class="sub-header">⚡ 빠른 수집 실행 중...</p>', unsafe_allow_html=True)

        with st.spinner("Top 5 실시간 검색어 수집 중..."):
            try:
                trends = quick_collect(limit=5)

                if trends:
                    st.success(f"✅ Top {len(trends)}개 실시간 검색어 수집 완료!")

                    # 키워드 목록 표시 (출처 포함)
                    st.markdown("### 🏆 Top 실시간 검색어")

                    source_emoji = {
                        "google_trending_now": "🌐",
                        "naver_realtime": "🔥",
                        "daum_realtime": "⚡",
                        "youtube": "🎥"
                    }

                    for idx, trend in enumerate(trends, 1):
                        emoji = source_emoji.get(trend.source, "❓")
                        st.markdown(f"**{idx}.** `{trend.keyword}` {emoji} *{trend.source}*")
                else:
                    st.warning("⚠️ 수집된 키워드가 없습니다.")

            except Exception as e:
                st.error(f"❌ 오류 발생: {str(e)}")

        st.session_state.run_quick = False

    else:
        # 초기 화면
        st.info("👈 좌측 사이드바에서 옵션을 설정하고 **트렌드 수집 실행** 버튼을 클릭하세요.")

        # 사용 가이드
        with st.expander("📖 사용 가이드"):
            st.markdown("""
            ### Trend Collector 사용 방법

            #### 1. API 키 설정
            - `.env` 파일에 `SERPAPI_API_KEY` 설정 필요
            - SerpAPI 가입: https://serpapi.com

            #### 2. 수집 옵션 설정
            - **키워드 수집 개수**: 각 소스별로 수집할 키워드 수
            - **최소 출처 수**: 여러 소스에서 공통으로 나타난 키워드만 선택
            - **지역 코드**: KR(한국), US(미국), JP(일본)

            #### 3. 수집 모드 선택

            **🔥 실시간 인기 검색어 모드** (권장, 기본값)
            - 포털에서 제공하는 실시간 검색어 순위 수집
            - Google Trending Now (실시간 급상승)
            - 네이버 실시간 검색어 (크롤링)
            - Daum 실시간 검색어 (크롤링)
            - YouTube 인기 차트

            **📊 검색 기반 모드**
            - 키워드 검색 결과를 분석하여 트렌드 추출
            - Google Trends, Naver, YouTube 검색 API 사용

            #### 4. 데이터 저장
            - **데이터베이스 저장** 옵션을 활성화하면 SQLite DB에 저장
            - 저장 위치: `data/sqlite/blog_automation.db`
            """)


def display_trends(trends):
    """트렌드 데이터를 시각화합니다."""

    if not trends:
        st.warning("표시할 트렌드가 없습니다.")
        return

    # DataFrame 생성
    df = pd.DataFrame([
        {
            "순위": idx + 1,
            "키워드": trend.keyword,
            "점수": round(trend.score, 2),
            "출처": trend.source,
            "수집시간": trend.collected_at.strftime("%H:%M:%S"),
            "출처수": trend.metadata.get("source_count", 1) if trend.metadata else 1
        }
        for idx, trend in enumerate(trends)
    ])

    # 탭 생성
    tab1, tab2, tab3, tab4 = st.tabs(["📊 통합 랭킹", "📈 차트 분석", "🔍 상세 정보", "📁 원본 데이터"])

    with tab1:
        st.markdown("### 🏆 통합 트렌드 랭킹")

        # Top 10 강조 표시
        top10 = df.head(10).copy()

        # 색상 맵핑
        def color_rank(val):
            if val <= 3:
                return 'background-color: #FFD700'  # Gold
            elif val <= 5:
                return 'background-color: #C0C0C0'  # Silver
            elif val <= 10:
                return 'background-color: #CD7F32'  # Bronze
            return ''

        styled_df = top10.style.applymap(
            color_rank,
            subset=['순위']
        ).format({
            '점수': '{:.2f}'
        })

        st.dataframe(styled_df, use_container_width=True, height=400)

        # 출처별 통계
        st.markdown("### 📊 출처별 통계")
        col1, col2, col3 = st.columns(3)

        source_counts = df['출처'].value_counts()

        with col1:
            naver_count = source_counts.get('naver', 0)
            st.metric("Naver", f"{naver_count}개")

        with col2:
            google_count = source_counts.get('google_trends', 0)
            st.metric("Google Trends", f"{google_count}개")

        with col3:
            youtube_count = source_counts.get('youtube', 0)
            st.metric("YouTube", f"{youtube_count}개")

    with tab2:
        st.markdown("### 📈 점수 분포")

        # 점수 분포 차트
        fig1 = px.bar(
            df.head(15),
            x='키워드',
            y='점수',
            color='출처',
            title='Top 15 키워드별 점수',
            labels={'점수': '트렌드 점수', '키워드': '키워드'},
            color_discrete_map={
                'naver': '#2DB400',
                'google_trends': '#4285F4',
                'youtube': '#FF0000'
            }
        )
        fig1.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig1, use_container_width=True)

        # 출처별 분포 파이 차트
        st.markdown("### 🥧 출처별 분포")
        fig2 = px.pie(
            df,
            names='출처',
            title='트렌드 출처 분포',
            color='출처',
            color_discrete_map={
                'naver': '#2DB400',
                'google_trends': '#4285F4',
                'youtube': '#FF0000'
            }
        )
        st.plotly_chart(fig2, use_container_width=True)

    with tab3:
        st.markdown("### 🔍 키워드 상세 정보")

        # 키워드 선택
        selected_keyword = st.selectbox(
            "키워드 선택",
            df['키워드'].tolist()
        )

        if selected_keyword:
            selected_trend = [t for t in trends if t.keyword == selected_keyword][0]

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("#### 기본 정보")
                st.markdown(f"**키워드**: `{selected_trend.keyword}`")
                st.markdown(f"**점수**: {selected_trend.score:.2f}")
                st.markdown(f"**출처**: {selected_trend.source}")
                st.markdown(f"**수집 시간**: {selected_trend.collected_at.strftime('%Y-%m-%d %H:%M:%S')}")

            with col2:
                st.markdown("#### 메타데이터")
                if selected_trend.metadata:
                    for key, value in selected_trend.metadata.items():
                        st.markdown(f"**{key}**: {value}")
                else:
                    st.info("메타데이터가 없습니다.")

    with tab4:
        st.markdown("### 📁 원본 데이터 (DataFrame)")
        st.dataframe(df, use_container_width=True, height=500)

        # CSV 다운로드
        csv = df.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            label="📥 CSV 다운로드",
            data=csv,
            file_name=f"trends_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
