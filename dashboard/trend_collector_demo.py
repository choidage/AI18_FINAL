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
from modules.trend_collector.service import TrendCollectorService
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


@st.dialog("📋 원본 데이터", width="large")
def show_source_data_modal(source: str, limit: int, region: str, use_realtime: bool):
    """
    소스별 원본 데이터를 모달창으로 표시합니다.
    
    Args:
        source: 소스 이름 (google_trending_now, naver_realtime, daum_realtime, youtube)
        limit: 수집할 키워드 수
        region: 지역 코드
        use_realtime: 실시간 모드 여부
    """
    source_names = {
        "google_trending_now": "🌐 Google Trending Now",
        "naver_realtime": "🔥 네이버 실시간 검색어",
        "daum_realtime": "⚡ 다음 실시간 검색어"
    }
    
    st.markdown(f"### {source_names.get(source, source)}")
    st.caption("통합 랭킹 계산 전 원본 데이터입니다.")
    
    with st.spinner("데이터 수집 중..."):
        try:
            # 서비스 인스턴스 생성
            service = TrendCollectorService(use_realtime=use_realtime)
            
            # 소스별 트렌드 수집
            if source == "google_trending_now":
                raw_data = service.google_collector.get_trending_searches(
                    limit=limit, region=region
                )
            elif source == "naver_realtime":
                if service.naver_realtime_collector:
                    raw_data = service.naver_realtime_collector.collect_trends(limit=limit)
                else:
                    raw_data = []
            elif source == "daum_realtime":
                if service.daum_realtime_collector:
                    raw_data = service.daum_realtime_collector.collect_trends(limit=limit)
                else:
                    raw_data = []
            else:
                raw_data = []
            
            if raw_data:
                st.success(f"✅ {len(raw_data)}개의 키워드를 수집했습니다.")
                
                # DataFrame으로 변환
                data_list = []
                for idx, item in enumerate(raw_data):
                    if isinstance(item, dict):
                        data_list.append({
                            "순위": idx + 1,
                            "키워드": item.get("keyword", ""),
                            "점수": item.get("score", item.get("search_count", 0)),
                            "메타데이터": str(item.get("metadata", {}))[:50]
                        })
                    else:
                        # TrendKeyword 객체
                        data_list.append({
                            "순위": idx + 1,
                            "키워드": item.keyword,
                            "점수": round(item.score, 2),
                            "메타데이터": str(item.metadata)[:50] if item.metadata else ""
                        })
                
                df = pd.DataFrame(data_list)
                st.dataframe(df, use_container_width=True, height=400)
                
                # CSV 다운로드 버튼
                csv = df.to_csv(index=False).encode('utf-8-sig')
                st.download_button(
                    label="📥 CSV 다운로드",
                    data=csv,
                    file_name=f"{source}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            else:
                st.warning("⚠️ 수집된 데이터가 없습니다.")
                st.info(
                    "**가능한 원인:**\n"
                    "- API 키가 설정되지 않음\n"
                    "- 네트워크 연결 문제\n"
                    "- 해당 소스에서 데이터를 가져오지 못함"
                )
                
        except Exception as e:
            st.error(f"❌ 오류 발생: {str(e)}")
            st.exception(e)
    
    if st.button("닫기"):
        st.rerun()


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
        min_source_count = st.slider("최소 출처 수", min_value=1, max_value=3, value=1, step=1)
        region = st.selectbox("지역 코드", ["KR", "US", "JP"], index=0)
        save_to_db = st.checkbox("데이터베이스 저장", value=False)

        st.markdown("---")
        st.markdown("#### 수집 모드")
        use_realtime = st.checkbox("🔥 실시간 인기 검색어 모드", value=True)
        if use_realtime:
            st.caption("✅ Google Trending Now")
            st.caption("✅ 네이버 실시간 검색어 (크롤링)")
            st.caption("✅ Daum 실시간 검색어 (크롤링)")
            st.info("💡 포털에서 제공하는 실시간 검색어만 수집합니다")
        else:
            st.caption("📊 검색 기반 트렌드 수집")
            st.caption("(키워드 검색 결과 분석)")

        st.markdown("---")
        
        # 카테고리 설정
        st.markdown("#### 📂 관심 카테고리")
        st.caption("카테고리별 트렌드 수집에 사용됩니다")
        
        # 카테고리 목록
        available_categories = ["스포츠", "경제", "정치", "연예", "기술"]
        selected_categories = []
        
        for cat in available_categories:
            if st.checkbox(cat, value=True, key=f"cat_{cat}"):
                selected_categories.append(cat)
        
        # 선택된 카테고리를 세션에 저장
        st.session_state.selected_categories = selected_categories

        st.markdown("---")

        # 실행 버튼
        if st.button("🚀 트렌드 수집 실행", type="primary"):
            st.session_state.run_collection = True

        if st.button("⚡ 빠른 수집 (Top 5)"):
            st.session_state.run_quick = True
        
        if st.button("📂 카테고리별 수집", type="secondary"):
            st.session_state.run_category_collection = True

    # 메인 컨텐츠 - 소스별 원본 데이터 보기 버튼
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### 🌐 Google")
        st.caption("Trending Now")
        if st.button("📋 원본 보기", key="btn_google"):
            st.session_state.show_source = "google_trending_now"

    with col2:
        st.markdown("### 🔥 Naver")
        st.caption("실시간 검색어")
        if st.button("📋 원본 보기", key="btn_naver"):
            st.session_state.show_source = "naver_realtime"

    with col3:
        st.markdown("### ⚡ Daum")
        st.caption("실시간 검색어")
        if st.button("📋 원본 보기", key="btn_daum"):
            st.session_state.show_source = "daum_realtime"

    # 원본 데이터 모달 표시
    if st.session_state.get('show_source'):
        show_source_data_modal(st.session_state.show_source, limit, region, use_realtime)
        st.session_state.show_source = None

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
                            "- API 키가 설정되지 않았거나 유효하지 않음\n"
                            "- 네트워크 연결 문제\n"
                            "- 수집 소스에서 데이터를 가져오지 못함\n\n"
                            "**확인 사항**:\n"
                            "- `.env` 파일에 `SERPAPI_API_KEY`가 올바르게 설정되어 있는지 확인하세요"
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
                        "daum_realtime": "⚡"
                    }

                    for idx, trend in enumerate(trends, 1):
                        emoji = source_emoji.get(trend.source, "❓")
                        st.markdown(f"**{idx}.** `{trend.keyword}` {emoji} *{trend.source}*")
                else:
                    st.warning(
                        "⚠️ 수집된 키워드가 없습니다.\n\n"
                        "**가능한 원인**:\n"
                        "- API 키가 설정되지 않았거나 유효하지 않음\n"
                        "- 네트워크 연결 문제\n"
                        "- 수집 소스에서 데이터를 가져오지 못함\n\n"
                        "**확인 사항**:\n"
                        "- `.env` 파일에 `SERPAPI_API_KEY`가 올바르게 설정되어 있는지 확인하세요"
                    )

            except Exception as e:
                st.error(f"❌ 오류 발생: {str(e)}")

        st.session_state.run_quick = False

    # 카테고리별 수집 실행
    elif st.session_state.get('run_category_collection', False):
        st.markdown('<p class="sub-header">📂 카테고리별 트렌드 수집 중...</p>', unsafe_allow_html=True)

        selected_cats = st.session_state.get('selected_categories', ["스포츠", "경제", "정치", "연예", "기술"])
        
        if not selected_cats:
            st.warning("⚠️ 선택된 카테고리가 없습니다. 사이드바에서 카테고리를 선택해주세요.")
        else:
            with st.spinner("카테고리별 데이터 수집 중입니다..."):
                try:
                    service = TrendCollectorService(use_realtime=use_realtime)
                    category_trends = service.collect_category_trends(
                        categories=selected_cats,
                        limit_per_category=10,
                        region=region
                    )

                    if category_trends:
                        st.success(f"✅ {len(selected_cats)}개 카테고리에서 트렌드를 수집했습니다!")
                        display_category_trends(category_trends)
                    else:
                        st.warning("⚠️ 수집된 카테고리 트렌드가 없습니다.")

                except Exception as e:
                    st.error(f"❌ 오류 발생: {str(e)}")
                    st.exception(e)

        st.session_state.run_category_collection = False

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

            **📊 검색 기반 모드**
            - 키워드 검색 결과를 분석하여 트렌드 추출
            - Google Trends, Naver, YouTube 검색 API 사용

            #### 4. 데이터 저장
            - **데이터베이스 저장** 옵션을 활성화하면 SQLite DB에 저장
            - 저장 위치: `data/sqlite/blog_automation.db`
            """)


def display_category_trends(category_trends: dict):
    """카테고리별, 소스별 트렌드 데이터를 시각화합니다."""
    
    if not category_trends:
        st.warning("표시할 카테고리 트렌드가 없습니다.")
        return
    
    # 카테고리 이모지 매핑
    category_emoji = {
        "스포츠": "⚽",
        "경제": "💰",
        "정치": "🏛️",
        "연예": "🎬",
        "기술": "💻"
    }
    
    # 소스 이모지 매핑
    source_emoji = {
        "google": "🌐",
        "naver": "🟢",
        "daum": "🔵"
    }
    
    st.markdown("### 📂 카테고리별 실시간 트렌드")
    st.caption("구글, 네이버, 다음에서 카테고리 키워드로 검색한 실시간 트렌드 (각 10개)")
    
    # 탭으로 카테고리별 표시
    if category_trends:
        tab_names = [f"{category_emoji.get(cat, '📌')} {cat}" for cat in category_trends.keys()]
        tabs = st.tabs(tab_names)
        
        for idx, (category, sources_data) in enumerate(category_trends.items()):
            with tabs[idx]:
                st.markdown(f"#### {category_emoji.get(category, '📌')} {category} 트렌드")
                
                # 소스별 컬럼으로 표시
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.markdown(f"##### {source_emoji['google']} Google")
                    google_trends = sources_data.get("google", [])
                    if google_trends:
                        for i, t in enumerate(google_trends[:10], 1):
                            st.text(f"{i}. {t.keyword[:30]}...")
                    else:
                        st.caption("데이터 없음")
                
                with col2:
                    st.markdown(f"##### {source_emoji['naver']} Naver")
                    naver_trends = sources_data.get("naver", [])
                    if naver_trends:
                        for i, t in enumerate(naver_trends[:10], 1):
                            st.text(f"{i}. {t.keyword[:30]}...")
                    else:
                        st.caption("데이터 없음")
                
                with col3:
                    st.markdown(f"##### {source_emoji['daum']} Daum")
                    daum_trends = sources_data.get("daum", [])
                    if daum_trends:
                        for i, t in enumerate(daum_trends[:10], 1):
                            st.text(f"{i}. {t.keyword[:30]}...")
                    else:
                        st.caption("데이터 없음")
                
                # 전체 데이터 테이블
                st.markdown("---")
                st.markdown("##### 📋 전체 데이터")
                
                all_trends = []
                for source, trends in sources_data.items():
                    for t in trends:
                        all_trends.append({
                            "소스": source_emoji.get(source, "") + " " + source.upper(),
                            "순위": t.metadata.get("rank", 0) if t.metadata else 0,
                            "키워드": t.keyword,
                            "점수": round(t.score, 1)
                        })
                
                if all_trends:
                    df = pd.DataFrame(all_trends)
                    st.dataframe(df, use_container_width=True, height=300)
                    
                    # CSV 다운로드
                    csv = df.to_csv(index=False).encode('utf-8-sig')
                    st.download_button(
                        label=f"📥 {category} 전체 CSV 다운로드",
                        data=csv,
                        file_name=f"category_{category}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv",
                        key=f"download_{category}"
                    )
    
    # 전체 카테고리 비교 테이블
    st.markdown("---")
    st.markdown("### 📊 카테고리별 Top 5 비교 (구글 기준)")
    
    # 비교 테이블 생성
    max_rows = 5
    comparison_data = {"순위": list(range(1, max_rows + 1))}
    
    for category, sources_data in category_trends.items():
        google_trends = sources_data.get("google", [])
        keywords = []
        for i in range(max_rows):
            if i < len(google_trends):
                kw = google_trends[i].keyword
                keywords.append(kw[:25] + "..." if len(kw) > 25 else kw)
            else:
                keywords.append("-")
        comparison_data[f"{category_emoji.get(category, '')} {category}"] = keywords
    
    comparison_df = pd.DataFrame(comparison_data)
    st.dataframe(comparison_df, use_container_width=True, hide_index=True)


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
            "naver_realtime": "네이버 실시간",
            "daum_realtime": "다음 실시간"
        }
        
        formatted = [source_map.get(s, s) for s in source_list]
        return ", ".join(formatted)
    
    # 가중치 정보
    WEIGHTS = {
        "google_trending_now": 0.4,
        "google_trends": 0.4,
        "naver_realtime": 0.3,
        "naver": 0.3,
        "daum_realtime": 0.3
    }
    
    # 점수 산정식 생성 함수
    def get_score_formula(trend):
        """트렌드의 점수 산정식을 생성합니다."""
        if not trend.metadata or not isinstance(trend.metadata, dict):
            return f"{trend.score:.1f}점"
        
        sources = trend.metadata.get("sources", [])
        if not sources:
            return f"{trend.score:.1f}점"
        
        # 소스 약어
        source_short = {
            "google_trending_now": "G",
            "google_trends": "G",
            "naver_realtime": "N",
            "naver": "N",
            "daum_realtime": "D"
        }
        
        # 단일 소스인 경우 (min_source_count=1)
        if len(sources) == 1:
            source = sources[0]
            short_name = source_short.get(source, source[0].upper())
            rank = trend.metadata.get("rank", 0)
            score = trend.score
            
            # 소스별 실제 점수 계산식 표시
            if source in ["google_trending_now", "google_trends"]:
                # Google: (limit - rank + 1) / limit × 100
                return f"{short_name}[{rank}위]: (10-{rank}+1)/10×100 = {score:.0f}점"
            elif source == "naver_realtime":
                # Naver: (6 - rank) / 5 × 100 또는 순위 기반
                return f"{short_name}[{rank}위]: 순위점수 = {score:.0f}점"
            elif source == "daum_realtime":
                # Daum: (11 - rank) × 10
                return f"{short_name}[{rank}위]: (11-{rank})×10 = {score:.0f}점"
            else:
                return f"{short_name}[{rank}위] = {score:.0f}점"
        
        # 다중 소스인 경우 (통합 점수)
        formula_parts = []
        total_weighted = 0
        for source in sources:
            source_data = trend.metadata.get(source, {})
            if isinstance(source_data, dict):
                orig_score = source_data.get("score", 0)
                weight = WEIGHTS.get(source, 0.1)
                weighted = orig_score * weight
                total_weighted += weighted
                short_name = source_short.get(source, source[0].upper())
                formula_parts.append(f"{short_name}({orig_score:.0f}×{weight:.1f})")
        
        if formula_parts:
            formula_str = " + ".join(formula_parts)
            return f"{formula_str} = {total_weighted:.1f}점"
        
        return f"{trend.score:.1f}점"
    
    # DataFrame 생성
    df = pd.DataFrame([
        {
            "순위": idx + 1,
            "키워드": trend.keyword,
            "점수": round(trend.score, 2),
            "점수 산정식": get_score_formula(trend),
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
        col1, col2, col3 = st.columns(3)

        # 출처별 개수 계산 (metadata의 sources 또는 source 필드에서 추출)
        source_counter = {}
        for trend in trends:
            # 먼저 metadata의 sources 확인
            sources_to_count = []
            
            if hasattr(trend, 'metadata') and isinstance(trend.metadata, dict):
                sources = trend.metadata.get("sources", [])
                if sources and len(sources) > 0:
                    # metadata에 sources가 있으면 사용
                    sources_to_count = sources
                else:
                    # sources가 비어있으면 source 필드 사용
                    source = getattr(trend, 'source', None)
                    if source:
                        sources_to_count = [source]
            else:
                # metadata가 없으면 source 필드 사용
                source = getattr(trend, 'source', None)
                if source:
                    sources_to_count = [source]
            
            # 출처별 카운트 증가
            for source in sources_to_count:
                source_counter[source] = source_counter.get(source, 0) + 1

        with col1:
            google_count = source_counter.get('google_trends', 0) + source_counter.get('google_trending_now', 0)
            st.metric("구글", f"{google_count}개")

        with col2:
            # 네이버 관련 모든 소스 합산
            naver_count = (
                source_counter.get('naver', 0) + 
                source_counter.get('naver_realtime', 0)
            )
            st.metric("네이버", f"{naver_count}개")
        
        with col3:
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
