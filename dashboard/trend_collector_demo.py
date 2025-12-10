"""
Trend Collector 시각화 대시보드
공식 API 기반 트렌드 수집 모듈을 시각적으로 확인할 수 있습니다.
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
from core.schemas.models import Category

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

        # OpenAI (필수)
        if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY != "sk-your-openai-api-key":
            st.success("✅ OpenAI 키 설정됨")
        else:
            st.warning("⚠️ OpenAI 키 미설정")

        # YouTube (선택)
        if settings.YOUTUBE_API_KEY and settings.YOUTUBE_API_KEY != "your-youtube-api-key":
            st.success("✅ YouTube API 키 설정됨")
        else:
            st.info("ℹ️ YouTube API 키 미설정 (선택)")

        # Naver Datalab (선택)
        if settings.NAVER_CLIENT_ID and settings.NAVER_CLIENT_SECRET:
            st.success("✅ 네이버 데이터랩 API 설정됨")
        else:
            st.info("ℹ️ 네이버 데이터랩 API 미설정 (선택)")

        st.markdown("---")

        # 수집 옵션
        st.markdown("#### 수집 옵션")

        # 카테고리 선택
        category_options = {
            "전체": None,
            "스포츠": Category.SPORTS,
            "경제": Category.ECONOMY,
            "정치": Category.POLITICS,
            "연예": Category.ENTERTAINMENT,
            "기술": Category.TECHNOLOGY
        }
        selected_category_name = st.selectbox(
            "카테고리",
            options=list(category_options.keys()),
            index=0
        )
        selected_category = category_options[selected_category_name]

        limit = st.slider("키워드 수집 개수", min_value=5, max_value=20, value=10, step=1)
        min_source_count = st.slider("최소 출처 수", min_value=1, max_value=3, value=1, step=1)
        region = st.selectbox("지역 코드", ["KR", "US", "JP"], index=0)
        save_to_db = st.checkbox("데이터베이스 저장", value=False)

        st.markdown("---")
        st.markdown("#### 수집 모드")
        use_realtime = st.checkbox("🔥 실시간 인기 검색어 모드", value=True)
        use_official_apis = st.checkbox("📡 공식 API 사용", value=True)

        if use_realtime:
            st.caption("✅ Google Trending Now (pytrends)")
            st.caption("✅ 네이버 실시간 검색어 (크롤링)")
            st.caption("✅ Daum 실시간 검색어 (크롤링)")
            if use_official_apis:
                st.caption("✅ YouTube Data API v3 (공식)")
                st.caption("✅ 네이버 데이터랩 API (공식)")
            st.info("💡 포털에서 제공하는 실시간 검색어만 수집합니다")
        else:
            st.caption("📊 검색 기반 트렌드 수집")
            st.caption("(키워드 검색 결과 분석)")
            if use_official_apis:
                st.caption("✅ Google Trends (pytrends)")
                st.caption("✅ YouTube Data API v3")

        st.markdown("---")

        # 실행 버튼
        if st.button("🚀 트렌드 수집 실행", type="primary"):
            st.session_state.run_collection = True

        if st.button("⚡ 빠른 수집 (Top 5)"):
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
                    use_realtime=use_realtime,
                    use_official_apis=use_official_apis,
                    category=selected_category
                )

                if trends:
                    # min_source_count가 1일 때는 필터링 없이 모든 트렌드 표시
                    # min_source_count > 1일 때만 각 소스별 표시 메시지 표시
                    if min_source_count > 1:
                        # trends의 source를 확인하여 "aggregated"가 아닌 경우 각 소스별 표시로 판단
                        has_multiple_sources = any(
                            trend.source != "aggregated" 
                            for trend in trends[:min(5, len(trends))]
                        )
                        
                        if has_multiple_sources:
                            st.info(
                                f"ℹ️ `최소 출처 수`가 {min_source_count}로 설정되어 있어, "
                                f"여러 소스에서 공통으로 나타난 키워드가 없습니다.\n\n"
                                f"**대신 각 소스별로 상위 5개씩 총 {len(trends)}개의 트렌드를 표시합니다.**"
                            )
                        else:
                            st.success(f"✅ 총 {len(trends)}개의 트렌드 키워드를 수집했습니다!")
                    else:
                        st.success(f"✅ 총 {len(trends)}개의 트렌드 키워드를 수집했습니다!")
                    display_trends(trends)
                else:
                    # 필터링으로 인한 빈 결과인지 확인
                    if min_source_count > 1:
                        st.warning(
                            f"⚠️ 수집된 트렌드가 없습니다.\n\n"
                            f"**원인**: `최소 출처 수`가 {min_source_count}로 설정되어 있어, "
                            f"여러 소스에서 공통으로 나타난 키워드만 선택됩니다.\n\n"
                            f"**참고**: 필터링 결과가 없을 때는 각 소스별로 상위 5개씩 자동으로 표시됩니다.\n"
                            f"하지만 현재 수집된 데이터가 없거나 모든 소스에서 데이터를 가져오지 못했습니다.\n\n"
                            f"**해결 방법**:\n"
                            f"- API 키가 올바르게 설정되어 있는지 확인하세요\n"
                            f"- 네트워크 연결을 확인하세요\n"
                            f"- `최소 출처 수`를 1로 낮춰보세요 (현재: {min_source_count})"
                        )
                    else:
                        st.warning(
                            "⚠️ 수집된 트렌드가 없습니다.\n\n"
                            "**가능한 원인**:\n"
                            "- API 키가 설정되지 않았거나 유효하지 않음 (YouTube, Naver Datalab 등)\n"
                            "- 네트워크 연결 문제\n"
                            "- 수집 소스에서 데이터를 가져오지 못함\n\n"
                            "**확인 사항**:\n"
                            "- `.env` 파일에 API 키가 올바르게 설정되어 있는지 확인하세요\n"
                            "- OpenAI API 키는 필수, YouTube/Naver는 선택사항입니다"
                        )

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
                    st.warning(
                        "⚠️ 수집된 키워드가 없습니다.\n\n"
                        "**가능한 원인**:\n"
                        "- 네트워크 연결 문제\n"
                        "- 수집 소스에서 데이터를 가져오지 못함\n\n"
                        "**확인 사항**:\n"
                        "- 인터넷 연결을 확인하세요\n"
                        "- 선택 API 키(YouTube, Naver)는 없어도 기본 수집은 가능합니다"
                    )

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

            **필수 API (콘텐츠 생성용)**
            - `.env` 파일에 `OPENAI_API_KEY` 설정 필요

            **선택 API (트렌드 수집 향상)**
            - `YOUTUBE_API_KEY`: YouTube Data API v3 (https://console.cloud.google.com/apis/credentials)
            - `NAVER_CLIENT_ID/SECRET`: 네이버 데이터랩 (https://developers.naver.com/)
            - **선택 API 없이도 Google Trends(pytrends)와 웹 크롤링으로 기본 수집 가능**

            #### 2. 수집 옵션 설정
            - **카테고리**: 전체 또는 특정 카테고리(스포츠, 경제, 정치, 연예, 기술)
            - **키워드 수집 개수**: 각 소스별로 수집할 키워드 수
            - **최소 출처 수**: 여러 소스에서 공통으로 나타난 키워드만 선택
            - **지역 코드**: KR(한국), US(미국), JP(일본)

            #### 3. 수집 모드 선택

            **🔥 실시간 인기 검색어 모드** (권장, 기본값)
            - 포털에서 제공하는 실시간 검색어 순위 수집
            - Google Trending Now (pytrends, API 키 불필요)
            - 네이버 실시간 검색어 (크롤링)
            - Daum 실시간 검색어 (크롤링)
            - YouTube Data API v3 (API 키 필요, 선택)
            - 네이버 데이터랩 API (API 키 필요, 선택)

            **📊 검색 기반 모드**
            - 키워드 검색 결과를 분석하여 트렌드 추출
            - Google Trends (pytrends), YouTube Data API 사용

            **📡 공식 API 사용**
            - 활성화: 네이버 데이터랩, YouTube Data API v3 사용
            - 비활성화: 크롤링만 사용 (API 키 불필요)

            #### 4. 데이터 저장
            - **데이터베이스 저장** 옵션을 활성화하면 SQLite DB에 저장
            - 저장 위치: `data/sqlite/blog_automation.db`
            """)


def display_trends(trends):
    """트렌드 데이터를 시각화합니다."""

    if not trends:
        st.warning("표시할 트렌드가 없습니다.")
        return

    # 소스 이름 매핑 함수
    def format_source_name(source_list):
        """소스 리스트를 읽기 쉬운 형식으로 변환"""
        if not source_list:
            return "알 수 없음"
        
        source_map = {
            "naver": "네이버",
            "google_trends": "구글",
            "google_trending_now": "구글 트렌딩",
            "youtube": "유튜브",
            "naver_realtime": "네이버 실시간",
            "daum_realtime": "다음 실시간"
        }
        
        formatted = [source_map.get(s, s) for s in source_list]
        return ", ".join(formatted)
    
    # DataFrame 생성
    df = pd.DataFrame([
        {
            "순위": idx + 1,
            "키워드": trend.keyword,
            "점수": round(trend.score, 2),
            "출처": format_source_name(trend.metadata.get("sources", [])) if trend.metadata and isinstance(trend.metadata, dict) else trend.source,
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

        styled_df = top10.style.map(
            color_rank,
            subset=['순위']
        ).format({
            '점수': '{:.2f}'
        })

        st.dataframe(styled_df, width='stretch', height=400)

        # 출처별 통계
        st.markdown("### 📊 출처별 통계")
        col1, col2, col3, col4 = st.columns(4)

        # 출처별 개수 계산 (metadata의 sources 또는 source 필드에서 추출)
        source_counter = {}
        for trend in trends:
            # metadata의 sources 사용
            if hasattr(trend, 'metadata') and isinstance(trend.metadata, dict):
                sources = trend.metadata.get("sources", [])
                if sources:
                    for source in sources:
                        source_counter[source] = source_counter.get(source, 0) + 1
                else:
                    # sources가 없으면 source 필드 사용
                    source = getattr(trend, 'source', None)
                    if source:
                        source_counter[source] = source_counter.get(source, 0) + 1
            else:
                # metadata가 없으면 source 필드 사용
                source = getattr(trend, 'source', None)
                if source:
                    source_counter[source] = source_counter.get(source, 0) + 1

        with col1:
            naver_count = source_counter.get('naver', 0) + source_counter.get('naver_realtime', 0)
            st.metric("네이버", f"{naver_count}개")

        with col2:
            google_count = source_counter.get('google_trends', 0) + source_counter.get('google_trending_now', 0)
            st.metric("구글", f"{google_count}개")

        with col3:
            youtube_count = source_counter.get('youtube', 0)
            st.metric("유튜브", f"{youtube_count}개")
        
        with col4:
            daum_count = source_counter.get('daum_realtime', 0)
            st.metric("다음", f"{daum_count}개")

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
                '네이버': '#2DB400',
                '구글': '#4285F4',
                '구글 트렌딩': '#4285F4',
                '유튜브': '#FF0000',
                '다음 실시간': '#FF6600',
                '네이버 실시간': '#2DB400'
            }
        )
        fig1.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig1, width='stretch')

        # 출처별 분포 파이 차트
        st.markdown("### 🥧 출처별 분포")
        fig2 = px.pie(
            df,
            names='출처',
            title='트렌드 출처 분포',
            color='출처',
            color_discrete_map={
                '네이버': '#2DB400',
                '구글': '#4285F4',
                '구글 트렌딩': '#4285F4',
                '유튜브': '#FF0000',
                '다음 실시간': '#FF6600',
                '네이버 실시간': '#2DB400'
            }
        )
        st.plotly_chart(fig2, width='stretch')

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
                
                # 출처 정보 표시 (metadata의 sources 사용)
                if selected_trend.metadata and isinstance(selected_trend.metadata, dict):
                    sources = selected_trend.metadata.get("sources", [])
                    if sources:
                        source_names = format_source_name(sources)
                        st.markdown(f"**출처**: {source_names}")
                        st.markdown(f"**출처 수**: {len(sources)}개")
                    else:
                        st.markdown(f"**출처**: {selected_trend.source}")
                else:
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
        st.dataframe(df, width='stretch', height=500)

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
