"""
Trend Collector 시각화 대시보드
카테고리별 트렌드 수집 및 키워드 조회 기능 제공
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
import sys
from pathlib import Path
from typing import List, Dict, Optional

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from modules.trend_collector.service import TrendCollectorService
from modules.trend_collector.ranking.category_scorer import CategoryTrendScorer, ScoredKeyword
from core.config.settings import settings
from core.schemas.models import TrendKeyword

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
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .tab-content {
        padding: 1rem 0;
    }
    </style>
""", unsafe_allow_html=True)


# ============================================================
# 상세보기 모달
# ============================================================
@st.dialog("📋 키워드 상세정보", width="large")
def show_keyword_detail_modal(keyword_data: dict):
    """키워드 상세 정보를 모달로 표시"""
    st.markdown("### 키워드 상세 정보")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown(f"**순위**: {keyword_data.get('순위', '-')}")
        st.markdown(f"**카테고리**: {keyword_data.get('카테고리', '-')}")
        st.markdown(f"**소스**: {keyword_data.get('소스', '-')}")
        st.markdown(f"**키워드**: {keyword_data.get('키워드', '-')}")
        st.markdown(f"**최종점수**: {keyword_data.get('최종점수', '-')}")
    
    with col2:
        st.markdown(f"**수집일시**: {keyword_data.get('수집일시', '-')}")
        st.markdown(f"**순위점수**: {keyword_data.get('순위점수', '-')}")
        st.markdown(f"**유사도점수**: {keyword_data.get('유사도점수', '-')}")
        st.markdown(f"**소스점수**: {keyword_data.get('소스점수', '-')}")
    
    st.markdown("---")
    st.markdown(f"**산정식**: `{keyword_data.get('산정식', '-')}`")
    
    if st.button("닫기", key="modal_close"):
        st.rerun()


# ============================================================
# 카테고리별 트렌드 수집 탭
# ============================================================
def render_category_collection_tab():
    """카테고리별 트렌드 수집 탭"""
    st.markdown('<p class="sub-header">📂 카테고리별 트렌드 수집</p>', unsafe_allow_html=True)
    st.caption("카테고리별로 Google, Naver에서 실시간 트렌드를 수집하고 점수를 계산합니다.")
    
    # 설정 영역
    with st.expander("⚙️ 수집 설정", expanded=True):
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown("##### 카테고리 선택")
            available_categories = ["스포츠", "경제", "정치", "연예", "기술"]
            selected_categories = []
            
            cat_cols = st.columns(5)
            for i, cat in enumerate(available_categories):
                with cat_cols[i]:
                    if st.checkbox(cat, value=True, key=f"collect_cat_{cat}"):
                        selected_categories.append(cat)
        
        with col2:
            st.markdown("##### 지역 설정")
            region = st.selectbox("지역", ["KR", "US", "JP"], index=0, key="collect_region")
    
    # 수집 버튼
    if st.button("🚀 트렌드 수집 시작", type="primary", key="btn_collect_category"):
        if not selected_categories:
            st.warning("⚠️ 최소 1개 이상의 카테고리를 선택해주세요.")
            return
        
        with st.spinner("트렌드 수집 중..."):
            try:
                # 서비스 및 스코어러 초기화
                service = TrendCollectorService(use_realtime=True)
                scorer = CategoryTrendScorer()
                
                # 카테고리별 트렌드 수집
                category_trends = service.collect_category_trends(
                    categories=selected_categories,
                    limit_per_category=10,
                    region=region
                )
                
                if not category_trends:
                    st.warning("⚠️ 수집된 트렌드가 없습니다.")
                    return
                
                # 점수 계산
                scored_by_category = scorer.score_category_trends(category_trends)
                
                # Top 5만 추출
                top5_by_category = scorer.get_top_n_per_category(scored_by_category, top_n=5)
                
                st.success(f"✅ {len(selected_categories)}개 카테고리에서 트렌드를 수집하고 점수를 계산했습니다!")
                
                # 결과 표시
                display_category_results(top5_by_category, scorer)
                
                # DB 저장
                save_count = save_scored_keywords_to_db(top5_by_category, service)
                if save_count > 0:
                    st.info(f"💾 {save_count}건이 DB에 저장되었습니다.")
                
            except Exception as e:
                st.error(f"❌ 오류 발생: {str(e)}")
                st.exception(e)


def display_category_results(
    top5_by_category: Dict[str, List[ScoredKeyword]],
    scorer: CategoryTrendScorer
):
    """카테고리별 결과 표시"""
    
    category_emoji = {
        "스포츠": "⚽", "경제": "💰", "정치": "🏛️", "연예": "🎬", "기술": "💻"
    }
    
    # 카테고리별 탭 생성
    tab_names = [f"{category_emoji.get(cat, '📌')} {cat}" for cat in top5_by_category.keys()]
    
    if not tab_names:
        st.info("표시할 결과가 없습니다.")
        return
    
    tabs = st.tabs(tab_names)
    
    for idx, (category, keywords) in enumerate(top5_by_category.items()):
        with tabs[idx]:
            st.markdown(f"#### {category_emoji.get(category, '📌')} {category} Top 5")
            
            if not keywords:
                st.caption("데이터가 없습니다.")
                continue
            
            # 데이터프레임 생성
            rows = [kw.to_dict() for kw in keywords]
            df = pd.DataFrame(rows)
            
            # 컬럼 순서 조정
            display_cols = ["순위", "카테고리", "소스", "키워드", "최종점수", 
                           "순위점수", "유사도점수", "소스점수", "산정식"]
            df = df[[c for c in display_cols if c in df.columns]]
            
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            # 차트
            col1, col2 = st.columns(2)
            with col1:
                fig_bar = px.bar(
                    df, x="키워드", y="최종점수", color="소스",
                    title=f"{category} Top 5 점수 비교",
                    color_discrete_map={"google": "#4285F4", "naver": "#03C75A"}
                )
                fig_bar.update_layout(xaxis_tickangle=-45, height=300)
                st.plotly_chart(fig_bar, use_container_width=True, key=f"bar_{category}")
            
            with col2:
                # 점수 구성 분석
                score_breakdown = {
                    "순위점수": sum(kw.rank_score for kw in keywords),
                    "소스점수": sum(kw.source_score for kw in keywords),
                    "유사도점수": sum(kw.similarity_score for kw in keywords)
                }
                fig_pie = px.pie(
                    names=list(score_breakdown.keys()),
                    values=list(score_breakdown.values()),
                    title="점수 구성 비율"
                )
                fig_pie.update_layout(height=300)
                st.plotly_chart(fig_pie, use_container_width=True, key=f"pie_{category}")


def save_scored_keywords_to_db(
    top5_by_category: Dict[str, List[ScoredKeyword]],
    service: TrendCollectorService
) -> int:
    """점수 계산된 키워드를 DB에 저장"""
    scorer = CategoryTrendScorer()
    saved_count = 0
    
    for category, keywords in top5_by_category.items():
        # ScoredKeyword를 TrendKeyword로 변환
        trend_keywords = scorer.to_trend_keywords(keywords)
        
        # DB 저장
        count = service.save_trends_to_db(trend_keywords)
        saved_count += count
    
    return saved_count


# ============================================================
# 키워드 검색 및 조회 탭
# ============================================================
def render_keyword_search_tab():
    """수집한 키워드 검색 및 조회 탭"""
    st.markdown('<p class="sub-header">🔍 수집한 키워드 검색</p>', unsafe_allow_html=True)
    st.caption("DB에 저장된 트렌드 키워드를 검색하고 조회합니다.")
    
    # 검색 필터 영역
    with st.container():
        col1, col2, col3 = st.columns([2, 2, 1])
        
        with col1:
            # 키워드 검색
            search_keyword = st.text_input(
                "🔍 키워드 검색",
                value="",
                placeholder="검색할 키워드 입력...",
                key="search_keyword"
            )
        
        with col2:
            # 날짜 범위
            date_col1, date_col2 = st.columns(2)
            with date_col1:
                start_date = st.date_input(
                    "시작 날짜",
                    value=datetime.now().date() - timedelta(days=7),
                    key="search_start_date"
                )
            with date_col2:
                end_date = st.date_input(
                    "종료 날짜",
                    value=datetime.now().date(),
                    key="search_end_date"
                )
        
        with col3:
            search_limit = st.selectbox(
                "표시 개수",
                options=[20, 50, 100],
                index=1,
                key="search_limit"
            )
    
    # 필터 옵션
    filter_col1, filter_col2 = st.columns(2)
    
    with filter_col1:
        # 소스 필터 (Google, Naver만)
        st.markdown("##### 소스 필터")
        source_options = ["전체", "google", "naver"]
        source_filter = st.radio(
            "소스 선택",
            options=source_options,
            horizontal=True,
            key="search_source_filter",
            label_visibility="collapsed"
        )
    
    with filter_col2:
        # 카테고리 필터 (복수 선택)
        st.markdown("##### 카테고리 필터")
        available_categories = ["스포츠", "경제", "정치", "연예", "기술"]
        cat_cols = st.columns(5)
        selected_categories = []
        for i, cat in enumerate(available_categories):
            with cat_cols[i]:
                if st.checkbox(cat, value=True, key=f"search_cat_{cat}"):
                    selected_categories.append(cat)
    
    st.markdown("---")
    
    # 검색 버튼
    if st.button("🔎 검색", type="primary", key="btn_search"):
        with st.spinner("검색 중..."):
            try:
                service = TrendCollectorService(use_realtime=False)
                
                # 소스 필터 처리
                src_filter = None if source_filter == "전체" else source_filter
                
                # 검색 실행
                trends = service.search_trends_from_db(
                    keyword=search_keyword if search_keyword.strip() else None,
                    start_date=str(start_date),
                    end_date=str(end_date),
                    source_filter=src_filter,
                    data_type="all",
                    limit=search_limit
                )
                
                # 카테고리 필터 적용
                if selected_categories:
                    trends = [
                        t for t in trends 
                        if t.metadata.get("category") in selected_categories
                    ]
                
                if trends:
                    st.success(f"✅ {len(trends)}건 검색됨")
                    display_search_results(trends)
                else:
                    st.info("검색 결과가 없습니다.")
                    display_empty_table()
                    
            except Exception as e:
                st.error(f"❌ 검색 오류: {e}")


def display_search_results(trends: List[TrendKeyword]):
    """검색 결과 표시"""
    
    # 데이터프레임 생성
    rows = []
    for idx, t in enumerate(trends):
        meta = t.metadata or {}
        row = {
            "순위": idx + 1,
            "키워드": t.keyword,
            "소스": t.source,
            "카테고리": meta.get("category", "-"),
            "최종점수": round(t.score, 1),
            "순위점수": meta.get("rank_score", 0),
            "소스점수": meta.get("source_score", 0),
            "유사도점수": meta.get("similarity_score", 0),
            "수집일시": t.collected_at.strftime("%Y-%m-%d %H:%M") if t.collected_at else "-",
            # 상세보기용 숨김 데이터
            "_산정식": meta.get("formula", "-")
        }
        rows.append(row)
    
    df = pd.DataFrame(rows)
    
    # 표시용 컬럼 (점수 상세 포함)
    display_cols = ["순위", "키워드", "소스", "카테고리", "최종점수", "순위점수", "소스점수", "유사도점수", "수집일시"]
    display_df = df[display_cols].copy()
    
    # 검색 결과 테이블
    st.markdown("##### 📋 검색 결과")
    st.caption("순위점수(1~10위=10~1점) + 소스점수(네이버=1, 구글=0) + 유사도점수(≥0.85=1점)")
    
    # 데이터프레임 표시
    st.dataframe(display_df, use_container_width=True, hide_index=True, height=350)
    
    # 유사도 검증 테이블
    st.markdown("---")
    st.markdown("##### 🔍 유사도 검증 테이블")
    st.caption("유사도점수가 1점인 키워드 (Google↔Naver 유사도 ≥ 0.85)")
    
    # 유사도 1점인 키워드만 필터링
    similarity_df = df[df["유사도점수"] == 1][["순위", "키워드", "소스", "카테고리", "유사도점수"]].copy()
    
    if not similarity_df.empty:
        st.dataframe(similarity_df, use_container_width=True, hide_index=True, height=200)
        st.info(f"📊 전체 {len(df)}건 중 {len(similarity_df)}건이 유사도 기준 충족 (유사도 ≥ 0.85)")
    else:
        empty_sim_df = pd.DataFrame(columns=["순위", "키워드", "소스", "카테고리", "유사도점수"])
        st.dataframe(empty_sim_df, use_container_width=True, height=100)
        st.info("유사도 기준을 충족하는 키워드가 없습니다.")
    
    # 상세보기 (Expander 방식 - 버튼 초기화 문제 해결)
    st.markdown("---")
    st.markdown("##### 📝 키워드 상세보기")
    
    keyword_options = df["키워드"].tolist()
    if keyword_options:
        selected_keyword = st.selectbox(
            "키워드 선택",
            options=keyword_options,
            key="detail_keyword_select"
        )
        
        # 선택된 키워드 데이터 찾기
        selected_row = df[df["키워드"] == selected_keyword].iloc[0]
        
        # Expander로 상세 정보 표시 (버튼 대신 - rerun 문제 해결)
        with st.expander("📋 상세 정보 펼치기", expanded=False):
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown(f"**순위**: {selected_row['순위']}")
                st.markdown(f"**카테고리**: {selected_row['카테고리']}")
                st.markdown(f"**소스**: {selected_row['소스']}")
                st.markdown(f"**키워드**: {selected_row['키워드']}")
                st.markdown(f"**최종점수**: {selected_row['최종점수']}")
            
            with col2:
                st.markdown(f"**수집일시**: {selected_row['수집일시']}")
                st.markdown(f"**순위점수**: {selected_row['순위점수']}")
                st.markdown(f"**소스점수**: {selected_row['소스점수']}")
                st.markdown(f"**유사도점수**: {selected_row['유사도점수']}")
            
            st.markdown("---")
            st.markdown(f"**산정식**: `{selected_row['_산정식']}`")
    
    # CSV 다운로드
    st.markdown("---")
    csv = display_df.to_csv(index=False).encode('utf-8-sig')
    st.download_button(
        label="📥 CSV 다운로드",
        data=csv,
        file_name=f"trend_keywords_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
        key="download_search_result"
    )


def display_empty_table():
    """빈 테이블 표시"""
    empty_df = pd.DataFrame(columns=["순위", "키워드", "소스", "카테고리", "최종점수", "순위점수", "소스점수", "유사도점수", "수집일시"])
    st.dataframe(empty_df, use_container_width=True, height=100)


# ============================================================
# 메인 함수
# ============================================================
def main():
    """메인 함수"""
    
    # 헤더
    st.markdown('<p class="main-header">📊 Trend Collector Dashboard</p>', unsafe_allow_html=True)
    st.caption("카테고리별 트렌드 수집 및 키워드 관리")
    
    # 사이드바
    with st.sidebar:
        st.markdown("### ⚙️ 설정")
        
        # API 상태 표시
        api_key = settings.SERPAPI_API_KEY
        if api_key:
            st.success("✅ SerpAPI 키 설정됨")
        else:
            st.warning("⚠️ SerpAPI 키 미설정")
            st.info("`.env` 파일에 `SERPAPI_API_KEY`를 설정하세요.")
        
        st.markdown("---")
        
        # 점수 계산 방식 안내
        with st.expander("📖 점수 계산 방식"):
            st.markdown("""
            **최종점수 = 순위점수 + 소스점수 + 유사도점수**
            
            ① **순위점수**
            - 1위 = 10점
            - 2위 = 9점
            - ...
            - 10위 = 1점
            
            ② **소스점수**
            - 네이버: +1점
            - 구글: +0점
            
            ③ **유사도점수**
            - 동일 카테고리 내 Google↔Naver 키워드 비교
            - 유사도 ≥ 0.85: +1점
            """)
        
        st.markdown("---")
        st.caption("© 2025 Trend Collector")
    
    # 메인 컨텐츠 - 2개 탭으로 분리
    tab1, tab2 = st.tabs(["📂 카테고리별 트렌드 수집", "🔍 수집한 키워드 검색"])
    
    with tab1:
        render_category_collection_tab()
    
    with tab2:
        render_keyword_search_tab()


if __name__ == "__main__":
    main()
