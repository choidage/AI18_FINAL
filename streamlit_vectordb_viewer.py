"""
ChromaDB 벡터 데이터베이스 Streamlit 대시보드
저장된 뉴스 기사를 시각화하여 확인할 수 있습니다.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import sys
from pathlib import Path
from modules.source_verifier.vectorstore.chroma_client import ChromaDBClient
from modules.source_verifier.vectorstore.embedder import TextEmbedder
from core.config.settings import settings
from datetime import datetime

# 프로젝트 루트를 경로에 추가 (대시보드 실행 환경 정합성 확보)
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


# 페이지 설정
st.set_page_config(
    page_title="ChromaDB 벡터 데이터베이스 조회",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 공통 스타일 (trend_collector_demo와 톤/매너 맞춤)
st.markdown(
    """
    <style>
    .main-header {font-size: 2.2rem; font-weight: 800; color: #1f77b4;}
    .sub-header {font-size: 1.3rem; font-weight: 700; color: #ff7f0e; margin-top: 1.5rem;}
    .metric-card {background: #f6f8fb; padding: 0.75rem 1rem; border-radius: 0.6rem; border-left: 4px solid #1f77b4;}
    .footer {text-align: center; color: gray; margin-top: 1rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_chroma_client():
    """ChromaDB 클라이언트 초기화 (캐시)"""
    return ChromaDBClient()


@st.cache_resource
def get_embedder(model: str = "local"):
    """임베더 초기화 (저장 시 사용한 모델과 동일해야 함)"""
    return TextEmbedder(model=model)


@st.cache_data(ttl=60)
def get_stats():
    """통계 정보 조회 (캐시)"""
    client = get_chroma_client()
    return client.get_stats()


@st.cache_data(ttl=60)
def search_articles(
    query: str,
    top_k: int = 10,
    filter_by_keyword: bool = True,
    embedding_model: str = "local",
):
    """키워드/자유검색으로 기사 검색 (캐시)"""
    client = get_chroma_client()
    embedder = get_embedder(embedding_model)

    # 키워드 필터 적용 여부
    filter_dict = {"keyword": query} if filter_by_keyword else None

    return client.search_by_text(
        query_text=query,
        top_k=top_k,
        filter_dict=filter_dict,
        embedder=embedder,
    )


def main():
    """메인 대시보드"""

    # 통계 미리 로드
    try:
        stats = get_stats()
    except Exception as e:
        st.error(f"통계 로드 실패: {e}")
        stats = None

    st.markdown('<p class="main-header">📊 ChromaDB 벡터 데이터베이스 조회</p>', unsafe_allow_html=True)
    st.markdown("Source Verifier 모듈 (2-1~2-6) · RAG 인덱스 모니터링")
    st.markdown("---")

    # 사이드바
    with st.sidebar:
        st.header("⚙️ 설정")

        if st.button("🔄 데이터/캐시 새로고침", use_container_width=True):
            st.cache_data.clear()
            st.cache_resource.clear()
            st.rerun()

        st.markdown("#### 임베딩 모델")
        embedding_options = ["local", "text-embedding-3-small", "text-embedding-3-large"]
        default_idx = 0
        if settings.OPENAI_API_KEY:
            default_idx = 0  # 비용 보호를 위해 기본은 로컬 유지
        embedding_model = st.selectbox(
            "검색 임베딩 모델",
            options=embedding_options,
            index=default_idx,
            help="저장 시 사용한 모델과 동일하게 선택하세요.",
        )
        if embedding_model != "local" and not settings.OPENAI_API_KEY:
            st.warning("⚠️ OpenAI 키가 없습니다. local 모델을 사용하세요.")

        st.markdown("#### 검색 기본값")
        default_top_k = st.slider("Top-K 결과", min_value=1, max_value=50, value=5, step=1)
        min_score_filter = st.slider("최소 신뢰도", min_value=0, max_value=100, value=70, step=1)

        st.markdown("#### 표/필터")
        keyword_filter = st.selectbox(
            "키워드 필터(표)",
            options=["전체"] + (stats["keywords"] if stats and stats.get("keywords") else []),
            index=0,
        )

        st.markdown("#### 키 상태")
        st.caption(
            "임베딩 모델이 OpenAI일 경우 `OPENAI_API_KEY`가 필요합니다. "
            "local은 무료/키 불필요."
        )
        if settings.OPENAI_API_KEY:
            st.success("✅ OPENAI_API_KEY 설정됨")
        else:
            st.info("ℹ️ OPENAI_API_KEY 미설정 (local 사용 권장)")

    if stats is None or stats["total_documents"] == 0:
        st.warning("⚠️ 저장된 문서가 없습니다. 먼저 `test_source_verifier.py`를 실행하세요.")
        return

    # 상단 메트릭
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("총 문서 수", f"{stats['total_documents']}개")
    col_b.metric("총 키워드 수", f"{stats['total_keywords']}개")
    top_keyword = max(stats["keyword_counts"], key=stats["keyword_counts"].get) if stats["keyword_counts"] else "-"
    col_c.metric("최다 키워드", top_keyword)

    # 탭 구성
    tab1, tab2, tab3 = st.tabs(["📊 통계 대시보드", "🔍 검색", "📋 전체 문서"])

    # 탭 1: 통계
    with tab1:
        st.markdown('<p class="sub-header">통계 대시보드</p>', unsafe_allow_html=True)

        # 키워드별 문서 수
        df_keywords = pd.DataFrame(
            [{"키워드": k, "문서 수": v} for k, v in stats["keyword_counts"].items()]
        )

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### 키워드별 문서 수")
            if not df_keywords.empty:
                fig = px.bar(
                    df_keywords,
                    x="키워드",
                    y="문서 수",
                    color="문서 수",
                    text="문서 수",
                    color_continuous_scale="Blues",
                )
                fig.update_traces(textposition="outside")
                fig.update_layout(showlegend=False, height=400)
                st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("#### 키워드 분포")
            if not df_keywords.empty:
                fig = px.pie(df_keywords, values="문서 수", names="키워드", hole=0.4)
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")
        st.markdown("#### 키워드별 상세 (Top 10)")
        for keyword in stats["keywords"]:
            with st.expander(f"🔍 {keyword} ({stats['keyword_counts'][keyword]}개)", expanded=False):
                try:
                    results = search_articles(
                        query=keyword,
                        top_k=10,
                        filter_by_keyword=True,
                        embedding_model=embedding_model,
                    )
                    if results:
                        scores = [doc["metadata"].get("credibility_score", 0) for doc in results]
                        avg_score = sum(scores) / len(scores) if scores else 0

                        colx, coly, colz = st.columns(3)
                        colx.metric("평균 신뢰도", f"{avg_score:.2f}점")
                        coly.metric("최고 신뢰도", f"{max(scores):.2f}점")
                        colz.metric("최저 신뢰도", f"{min(scores):.2f}점")

                        for i, doc in enumerate(results, 1):
                            metadata = doc["metadata"]
                            st.markdown(f"**{i}. {metadata.get('title', 'N/A')}**")
                            st.markdown(f"- 매체: {metadata.get('source', 'N/A')}")
                            st.markdown(f"- 신뢰도: {metadata.get('credibility_score', 'N/A'):.2f}점")
                            st.markdown(f"- 발행일: {metadata.get('published_at', 'N/A')}")
                            if metadata.get("url"):
                                st.markdown(f"- URL: [{metadata['url']}]({metadata['url']})")
                            st.markdown("---")
                    else:
                        st.info("표시할 기사가 없습니다.")
                except Exception as e:
                    st.error(f"검색 실패: {e}")

    # 탭 2: 자유 검색
    with tab2:
        st.markdown('<p class="sub-header">유사도 검색</p>', unsafe_allow_html=True)

        col1, col2 = st.columns([3, 1])
        with col1:
            search_query = st.text_input(
                "검색어 입력",
                placeholder="예: 손흥민, 비트코인",
                help="임베딩 기반 유사도 검색",
            )
        with col2:
            top_k = st.number_input("결과 수", min_value=1, max_value=50, value=default_top_k, step=1)

        if st.button("🔍 검색 실행", type="primary", use_container_width=True):
            if not search_query:
                st.warning("⚠️ 검색어를 입력하세요.")
            else:
                try:
                    with st.spinner("검색 중..."):
                        results = search_articles(
                            query=search_query,
                            top_k=top_k,
                            filter_by_keyword=False,
                            embedding_model=embedding_model,
                        )

                    if results:
                        st.success(f"✅ {len(results)}개의 결과를 찾았습니다.")

                        scores = [doc["metadata"].get("credibility_score", 0) for doc in results]
                        titles = [doc["metadata"].get("title", "N/A")[:30] + "..." for doc in results]
                        df_scores = pd.DataFrame({"기사": titles, "신뢰도": scores})

                        fig = px.bar(
                            df_scores,
                            x="기사",
                            y="신뢰도",
                            color="신뢰도",
                            text="신뢰도",
                            color_continuous_scale="RdYlGn",
                        )
                        fig.update_traces(texttemplate="%{text:.1f}점")
                        fig.update_layout(xaxis_tickangle=-45, height=400)
                        st.plotly_chart(fig, use_container_width=True)

                        st.markdown("---")
                        st.markdown("#### 검색 결과 상세")
                        for i, doc in enumerate(results, 1):
                            metadata = doc["metadata"]
                            with st.container():
                                st.markdown(f"**{i}. {metadata.get('title', 'N/A')}**")
                                col_a1, col_a2, col_a3 = st.columns(3)
                                col_a1.metric("매체", metadata.get("source", "N/A"))
                                col_a2.metric("신뢰도", f"{metadata.get('credibility_score', 0):.2f}점")
                                col_a3.metric("유사도 거리", f"{doc.get('distance', 0):.4f}")

                                st.markdown(f"**발행일:** {metadata.get('published_at', 'N/A')}")
                                if metadata.get("url"):
                                    st.markdown(f"**URL:** [{metadata['url']}]({metadata['url']})")

                                content = doc.get("document", "")
                                with st.expander("📄 내용 보기"):
                                    st.text_area(
                                        "문서 내용",
                                        value=content,
                                        height=200,
                                        key=f"content_{i}",
                                        disabled=True,
                                    )
                                st.markdown("---")
                    else:
                        st.warning("⚠️ 검색 결과가 없습니다.")
                except Exception as e:
                    st.error(f"❌ 검색 실패: {e}")

    # 탭 3: 전체 문서 목록
    with tab3:
        st.markdown('<p class="sub-header">전체 문서</p>', unsafe_allow_html=True)
        try:
            all_docs = []
            for keyword in stats["keywords"]:
                results = search_articles(
                    query=keyword,
                    top_k=200,
                    filter_by_keyword=True,
                    embedding_model=embedding_model,
                )
                all_docs.extend(results)

            if all_docs:
                df_data = []
                for doc in all_docs:
                    metadata = doc["metadata"]
                    df_data.append(
                        {
                            "키워드": metadata.get("keyword", "N/A"),
                            "제목": metadata.get("title", "N/A"),
                            "매체": metadata.get("source", "N/A"),
                            "신뢰도": metadata.get("credibility_score", 0),
                            "발행일": metadata.get("published_at", "N/A"),
                            "URL": metadata.get("url", "N/A"),
                        }
                    )

                df = pd.DataFrame(df_data)

                # 필터 적용
                if keyword_filter != "전체":
                    df = df[df["키워드"] == keyword_filter]
                df = df[df["신뢰도"] >= min_score_filter]

                st.info(f"📊 총 {len(df)}개의 문서가 표시됩니다.")
                st.dataframe(
                    df,
                    use_container_width=True,
                    height=600,
                    column_config={
                        "URL": st.column_config.LinkColumn("URL"),
                        "신뢰도": st.column_config.NumberColumn("신뢰도", format="%.2f점"),
                    },
                )

                csv = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 CSV 다운로드",
                    data=csv,
                    file_name=f"vectordb_documents_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            else:
                st.warning("표시할 문서가 없습니다.")
        except Exception as e:
            st.error(f"❌ 문서 로드 실패: {e}")

    st.markdown("---")
    st.markdown("<div class='footer'>📊 ChromaDB Viewer · Source Verifier</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
