"""
트렌드 수집 서비스
수집 → 랭킹 → 저장의 전체 프로세스를 관리하는 핵심 로직입니다.
"""

from typing import List, Dict, Optional
import json
from datetime import datetime

from core.logging.logger import get_logger
from core.database.connection import db
from core.schemas.models import TrendKeyword

from modules.trend_collector.collectors.naver import NaverTrendCollector
from modules.trend_collector.collectors.google_trends import GoogleTrendsCollector
from modules.trend_collector.collectors.naver_realtime import NaverRealtimeCollector
from modules.trend_collector.ranking.score_calculator import TrendScoreCalculator

logger = get_logger(__name__)


class TrendCollectorService:
    """트렌드 수집 서비스"""

    def __init__(self, use_realtime: bool = False, use_official_apis: bool = True):
        """
        초기화

        Args:
            use_realtime: 실시간 검색어 수집 사용 여부 (크롤링 포함)
            use_official_apis: 공식 API 사용 여부 (호환성 유지용)
        """
        self.naver_collector = NaverTrendCollector()
        self.google_collector = GoogleTrendsCollector()
        self.score_calculator = TrendScoreCalculator()
        self.use_official_apis = use_official_apis

        # 실시간 검색어 크롤러 (선택적)
        self.use_realtime = use_realtime
        if use_realtime:
            self.naver_realtime_collector = NaverRealtimeCollector()
            logger.info("TrendCollectorService initialized with realtime collectors")
        else:
            self.naver_realtime_collector = None
            logger.info("TrendCollectorService initialized")

    def collect_all_trends(
        self,
        limit_per_source: int = 10,
        region: str = "KR"
    ) -> Dict[str, List[TrendKeyword]]:
        """
        모든 소스에서 트렌드를 수집합니다.

        Args:
            limit_per_source: 소스당 수집할 키워드 수
            region: 지역 코드

        Returns:
            Dict[str, List[TrendKeyword]]: 소스별 트렌드 딕셔너리
        """
        if self.use_realtime:
            logger.info(f"Collecting REALTIME trending searches only (limit={limit_per_source}, region={region})...")
        else:
            logger.info(f"Collecting trends from all sources (limit={limit_per_source}, region={region})...")

        trends_by_source = {}

        if self.use_realtime:
            # ========== 실시간 검색어 모드 ==========
            # 포털에서 제공하는 실시간 인기 검색어만 수집

            # Google Trends Trending Now (실시간 급상승 검색어)
            try:
                google_trending_raw = self.google_collector.get_trending_searches(
                    limit=limit_per_source,
                    region=region
                )
                # 딕셔너리를 TrendKeyword 객체로 변환
                google_trending = []
                for idx, item in enumerate(google_trending_raw, 1):
                    if isinstance(item, dict):
                        trend = TrendKeyword(
                            keyword=item.get("keyword", ""),
                            score=item.get("search_count", 0) or (limit_per_source - idx + 1) / limit_per_source * 100,
                            source="google_trending_now",
                            collected_at=datetime.now(),
                            metadata={
                                "rank": idx,
                                "type": "trending",
                                "search_count": item.get("search_count", 0),
                                "articles_count": item.get("articles_count", 0),
                                "sources": ["google_trending_now"],
                                "source_count": 1
                            }
                        )
                        google_trending.append(trend)
                    else:
                        google_trending.append(item)
                trends_by_source["google_trending_now"] = google_trending
                logger.info(f"Collected {len(google_trending)} trending searches from Google")
            except Exception as e:
                logger.error(f"Failed to collect Google Trending Now: {e}")
                trends_by_source["google_trending_now"] = []

            # 네이버 실시간 검색어
            try:
                naver_realtime = self.naver_realtime_collector.collect_trends(
                    limit=limit_per_source
                )
                trends_by_source["naver_realtime"] = naver_realtime
                logger.info(f"Collected {len(naver_realtime)} realtime trends from Naver")
            except Exception as e:
                logger.error(f"Failed to collect Naver realtime: {e}")
                trends_by_source["naver_realtime"] = []

        else:
            # ========== 기존 검색 기반 모드 ==========
            # 키워드 검색 결과 기반 트렌드 수집

            # 네이버 검색 트렌드
            try:
                naver_trends = self.naver_collector.collect_trends(limit=limit_per_source)
                trends_by_source["naver"] = naver_trends
                logger.info(f"Collected {len(naver_trends)} trends from Naver")
            except Exception as e:
                logger.error(f"Failed to collect from Naver: {e}")
                trends_by_source["naver"] = []

            # 구글 트렌드 검색
            try:
                google_trends = self.google_collector.collect_trends(
                    limit=limit_per_source,
                    region=region
                )
                trends_by_source["google_trends"] = google_trends
                logger.info(f"Collected {len(google_trends)} trends from Google Trends")
            except Exception as e:
                logger.error(f"Failed to collect from Google Trends: {e}")
                trends_by_source["google_trends"] = []

        return trends_by_source

    def get_ranked_trends(
        self,
        limit: int = 10,
        min_source_count: int = 1,
        region: str = "KR"
    ) -> List[TrendKeyword]:
        """
        랭킹된 트렌드를 반환합니다.

        Args:
            limit: 반환할 트렌드 수
            min_source_count: 최소 소스 개수
            region: 지역 코드

        Returns:
            List[TrendKeyword]: 랭킹된 트렌드 리스트
        """
        logger.info("Getting ranked trends...")

        # 모든 소스에서 트렌드 수집
        trends_by_source = self.collect_all_trends(
            limit_per_source=limit * 2,  # 더 많이 수집
            region=region
        )

        # 종합 점수 계산
        all_trends = self.score_calculator.calculate_scores(trends_by_source)
        
        if not all_trends:
            logger.warning("No trends calculated. Check if any sources returned data.")
            return []

        # min_source_count가 1이면 각 소스별로 5개씩 표시
        if min_source_count == 1:
            logger.info("min_source_count=1, returning 5 trends from each source")
            return self._get_top_trends_by_source(trends_by_source, per_source=5)

        # 상위 트렌드 선택
        top_trends = self.score_calculator.get_top_keywords(
            trends=all_trends,
            top_n=limit,
            min_source_count=min_source_count
        )

        # 필터링 결과가 없을 때, 각 소스별로 상위 5개씩 반환
        # (최소 출처 수가 높아서 공통 키워드가 없는 경우)
        if not top_trends and all_trends:
            logger.info(
                f"No trends passed the filter (min_source_count >= {min_source_count}). "
                f"Returning top 5 trends from each source instead."
            )
            return self._get_top_trends_by_source(trends_by_source, per_source=5)

        logger.info(f"Ranked {len(top_trends)} trends")
        return top_trends

    def _get_top_trends_by_source(
        self,
        trends_by_source: Dict[str, List],
        per_source: int = 5
    ) -> List[TrendKeyword]:
        """
        각 소스별로 상위 N개씩 트렌드를 반환합니다.

        Args:
            trends_by_source: 소스별 트렌드 딕셔너리 (TrendKeyword 객체 또는 딕셔너리)
            per_source: 소스당 반환할 트렌드 수

        Returns:
            List[TrendKeyword]: 소스별 상위 트렌드 리스트
        """
        result_trends = []
        
        # 각 소스별 데이터 수 확인
        source_counts = {source: len(trends) for source, trends in trends_by_source.items() if trends}
        logger.info(f"Source data counts: {source_counts}")
        
        for source, trends in trends_by_source.items():
            if not trends:
                logger.debug(f"No trends from {source}")
                continue
            
            # 각 소스별로 상위 N개 선택
            top_from_source = trends[:per_source]
            logger.debug(f"Processing {len(top_from_source)} trends from {source} (total: {len(trends)})")
            
            # 딕셔너리 형태인 경우 TrendKeyword 객체로 변환
            for trend in top_from_source:
                try:
                    if isinstance(trend, dict):
                        # 딕셔너리를 TrendKeyword 객체로 변환
                        keyword = trend.get("keyword", "")
                        if not keyword:
                            continue
                            
                        trend_obj = TrendKeyword(
                            keyword=keyword,
                            score=trend.get("score", trend.get("search_count", 0)),
                            source=source,
                            collected_at=datetime.now(),
                            metadata={
                                "rank": trend.get("rank", 0),
                                "type": "realtime" if "realtime" in source else "trending",
                                "sources": [source],  # 출처 정보 추가
                                "source_count": 1
                            }
                        )
                        result_trends.append(trend_obj)
                    else:
                        # 이미 TrendKeyword 객체인 경우
                        # source 필드와 metadata의 sources 정보를 업데이트
                        trend.source = source  # 소스 필드 업데이트
                        if not hasattr(trend, 'metadata') or not isinstance(trend.metadata, dict):
                            trend.metadata = {}
                        if "sources" not in trend.metadata or not trend.metadata["sources"]:
                            trend.metadata["sources"] = [source]
                            trend.metadata["source_count"] = 1
                        result_trends.append(trend)
                except Exception as e:
                    logger.warning(f"Error processing trend from {source}: {e}")
                    continue
            
            logger.debug(f"Added {len([t for t in result_trends if (isinstance(t, TrendKeyword) and t.source == source) or (isinstance(t, dict) and t.get('source') == source)])} trends from {source}")

        # 점수순으로 정렬
        result_trends.sort(key=lambda x: x.score if hasattr(x, 'score') else x.get('score', 0), reverse=True)
        
        logger.info(f"Returned {len(result_trends)} trends from {len([s for s in trends_by_source.values() if s])} sources")
        return result_trends

    def save_trends_to_db(self, trends: List[TrendKeyword]) -> int:
        """
        트렌드를 데이터베이스에 저장합니다.

        Args:
            trends: 저장할 트렌드 리스트

        Returns:
            int: 저장된 개수
        """
        logger.info(f"Saving {len(trends)} trends to database...")

        saved_count = 0

        for trend in trends:
            try:
                # 중복 체크 (같은 키워드, 소스, 날짜)
                today = datetime.now().strftime('%Y-%m-%d')
                existing = db.fetchone(
                    """
                    SELECT id FROM trends
                    WHERE keyword = ? AND source = ? AND collected_date = ?
                    """,
                    (trend.keyword, trend.source, today)
                )

                if existing:
                    logger.debug(f"Trend already exists: {trend.keyword}")
                    continue

                # 저장
                # 부가 정보 추출
                category_val = None
                metadata_dict = {}
                score_breakdown = None
                if hasattr(trend, "metadata") and isinstance(trend.metadata, dict):
                    metadata_dict = trend.metadata
                    category_val = trend.metadata.get("category")
                    score_breakdown = trend.metadata.get("score_breakdown")

                metadata_json = json.dumps(metadata_dict, ensure_ascii=False) if metadata_dict else None

                db.execute(
                    """
                    INSERT INTO trends (keyword, score, source, category, score_breakdown, metadata, collected_at, collected_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        trend.keyword,
                        trend.score,
                        trend.source,
                        category_val,
                        json.dumps(score_breakdown, ensure_ascii=False) if isinstance(score_breakdown, (dict, list)) else score_breakdown,
                        metadata_json,
                        trend.collected_at.isoformat(),
                        trend.collected_at.strftime('%Y-%m-%d')
                    )
                )

                saved_count += 1

            except Exception as e:
                logger.error(f"Failed to save trend '{trend.keyword}': {e}")

        logger.info(f"Saved {saved_count}/{len(trends)} trends to database")
        return saved_count

    def get_trends_from_db(
        self,
        limit: int = 10,
        source: Optional[str] = None,
        days: int = 1
    ) -> List[TrendKeyword]:
        """
        데이터베이스에서 트렌드를 조회합니다.

        Args:
            limit: 조회할 개수
            source: 소스 필터 (선택)
            days: 조회할 일수

        Returns:
            List[TrendKeyword]: 트렌드 리스트
        """
        query = """
            SELECT keyword, score, source, category, metadata, collected_at
            FROM trends
            WHERE DATE(collected_at) >= DATE('now', '-{} days')
        """.format(days)

        params = []

        if source:
            query += " AND source = ?"
            params.append(source)

        query += " ORDER BY score DESC LIMIT ?"
        params.append(limit)

        try:
            rows = db.fetchall(query, tuple(params))

            trends = []
            for row in rows:
                meta = json.loads(row["metadata"]) if row["metadata"] else {}
                trend = TrendKeyword(
                    keyword=row["keyword"],
                    score=row["score"],
                    source=row["source"],
                    collected_at=datetime.fromisoformat(row["collected_at"]),
                    metadata=meta
                )
                # category 보정
                if row["category"]:
                    trend.metadata = trend.metadata or {}
                    trend.metadata["category"] = row["category"]
                trends.append(trend)

            logger.info(f"Retrieved {len(trends)} trends from database")
            return trends

        except Exception as e:
            logger.error(f"Failed to retrieve trends from database: {e}")
            return []

    def get_trends_by_date(
        self,
        target_date: str,
        limit: int = 100,
        source: Optional[str] = None,
        category: Optional[str] = None
    ) -> List[TrendKeyword]:
        """
        특정 날짜의 트렌드를 조회합니다.
        """
        query = """
            SELECT keyword, score, source, category, metadata, collected_at
            FROM trends
            WHERE DATE(collected_at) = DATE(?)
        """
        params = [target_date]

        if source:
            query += " AND source = ?"
            params.append(source)

        if category:
            query += " AND category = ?"
            params.append(category)

        query += " ORDER BY score DESC LIMIT ?"
        params.append(limit)

        try:
            rows = db.fetchall(query, tuple(params))
            trends = []
            for row in rows:
                meta = json.loads(row["metadata"]) if row["metadata"] else {}
                trend = TrendKeyword(
                    keyword=row["keyword"],
                    score=row["score"],
                    source=row["source"],
                    collected_at=datetime.fromisoformat(row["collected_at"]),
                    metadata=meta
                )
                if row["category"]:
                    trend.metadata = trend.metadata or {}
                    trend.metadata["category"] = row["category"]
                trends.append(trend)
            logger.info(f"Retrieved {len(trends)} trends for {target_date}")
            return trends
        except Exception as e:
            logger.error(f"Failed to retrieve trends for {target_date}: {e}")
            return []

    def search_trends_from_db(
        self,
        keyword: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        source_filter: Optional[str] = None,
        data_type: str = "all",
        limit: int = 100
    ) -> List[TrendKeyword]:
        """
        DB에서 트렌드를 검색합니다.

        Args:
            keyword: 검색할 키워드 (부분 일치)
            start_date: 시작 날짜 (YYYY-MM-DD)
            end_date: 종료 날짜 (YYYY-MM-DD)
            source_filter: 소스 필터 (google_trending_now, naver_realtime, category_combined 등)
            data_type: 데이터 타입 (all, category, trend)
            limit: 조회 개수

        Returns:
            List[TrendKeyword]: 검색된 트렌드 리스트
        """
        query = """
            SELECT keyword, score, source, category, score_breakdown, metadata, collected_at
            FROM trends
            WHERE 1=1
        """
        params = []

        # 키워드 검색 (부분 일치)
        if keyword and keyword.strip():
            query += " AND keyword LIKE ?"
            params.append(f"%{keyword.strip()}%")

        # 날짜 범위 필터
        if start_date:
            query += " AND DATE(collected_at) >= DATE(?)"
            params.append(start_date)
        if end_date:
            query += " AND DATE(collected_at) <= DATE(?)"
            params.append(end_date)

        # 소스 필터
        if source_filter and source_filter != "all":
            query += " AND source = ?"
            params.append(source_filter)

        # 데이터 타입 필터
        if data_type == "category":
            query += " AND source = 'category_combined'"
        elif data_type == "trend":
            query += " AND source != 'category_combined'"

        query += " ORDER BY collected_at DESC, score DESC LIMIT ?"
        params.append(limit)

        try:
            rows = db.fetchall(query, tuple(params))
            trends = []
            for row in rows:
                meta = json.loads(row["metadata"]) if row["metadata"] else {}
                score_breakdown = json.loads(row["score_breakdown"]) if row["score_breakdown"] else {}
                trend = TrendKeyword(
                    keyword=row["keyword"],
                    score=row["score"],
                    source=row["source"],
                    collected_at=datetime.fromisoformat(row["collected_at"]),
                    metadata=meta,
                    score_breakdown=score_breakdown
                )
                if row["category"]:
                    trend.metadata = trend.metadata or {}
                    trend.metadata["category"] = row["category"]
                trends.append(trend)
            logger.info(f"Search found {len(trends)} trends (keyword={keyword}, dates={start_date}~{end_date})")
            return trends
        except Exception as e:
            logger.error(f"Failed to search trends: {e}")
            return []

    def get_available_sources(self) -> List[str]:
        """DB에 저장된 소스 목록을 반환합니다."""
        try:
            rows = db.fetchall("SELECT DISTINCT source FROM trends ORDER BY source")
            return [row["source"] for row in rows]
        except Exception as e:
            logger.error(f"Failed to get sources: {e}")
            return []

    def get_available_dates(self) -> List[str]:
        """DB에 저장된 날짜 목록을 반환합니다."""
        try:
            rows = db.fetchall("SELECT DISTINCT collected_date FROM trends ORDER BY collected_date DESC LIMIT 30")
            return [row["collected_date"] for row in rows]
        except Exception as e:
            logger.error(f"Failed to get dates: {e}")
            return []

    def collect_category_trends(
        self,
        categories: List[str],
        limit_per_category: int = 10,
        region: str = "KR"
    ) -> Dict[str, Dict[str, List[TrendKeyword]]]:
        """
        카테고리별 트렌드를 구글, 네이버에서 수집합니다.

        Args:
            categories: 카테고리 리스트 (스포츠, 경제, 정치, 연예, 기술)
            limit_per_category: 카테고리당 수집할 키워드 수 (소스당)
            region: 지역 코드

        Returns:
            Dict[str, Dict[str, List[TrendKeyword]]]: 카테고리별, 소스별 트렌드 딕셔너리
            예: {"스포츠": {"google": [...], "naver": [...]}, ...}
        """
        logger.info(f"Collecting category trends for {categories} from Google, Naver...")

        category_trends = {}

        for category in categories:
            category_trends[category] = {
                "google": [],
                "naver": []
            }

            # 구글에서 수집
            try:
                google_trends = self.google_collector.get_category_trends(
                    category=category,
                    limit=limit_per_category,
                    region=region
                )
                category_trends[category]["google"] = google_trends
                logger.info(f"Collected {len(google_trends)} {category} trends from Google")
            except Exception as e:
                logger.error(f"Failed to collect {category} trends from Google: {e}")

            # 네이버에서 수집
            try:
                naver_trends = self.naver_collector.get_category_trends(
                    category=category,
                    limit=limit_per_category,
                    days=2,
                )
                category_trends[category]["naver"] = naver_trends
                logger.info(f"Collected {len(naver_trends)} {category} trends from Naver")
            except Exception as e:
                logger.error(f"Failed to collect {category} trends from Naver: {e}")

        logger.info(f"Category trends collection complete: {len(category_trends)} categories")
        return category_trends

    def run(
        self,
        limit: int = 10,
        save_to_db: bool = True,
        min_source_count: int = 1,
        region: str = "KR",
        category: Optional[str] = None
    ) -> List[TrendKeyword]:
        """
        전체 트렌드 수집 프로세스를 실행합니다.

        Args:
            limit: 수집할 트렌드 수
            save_to_db: DB 저장 여부
            min_source_count: 최소 소스 개수

        Returns:
            List[TrendKeyword]: 수집된 트렌드 리스트
        """
        logger.info("=== Starting Trend Collection Process ===")

        # 랭킹된 트렌드 가져오기
        trends = self.get_ranked_trends(
            limit=limit,
            min_source_count=min_source_count,
            region=region
        )

        # 데이터베이스 저장
        if save_to_db and trends:
            self.save_trends_to_db(trends)

        # 통계 출력
        stats = self.score_calculator.get_keyword_statistics(trends)
        logger.info(f"Trend Statistics: {stats}")

        logger.info(f"=== Trend Collection Complete: {len(trends)} trends ===")
        return trends

