"""
트렌드 수집 서비스
수집 → 랭킹 → 저장의 전체 프로세스를 관리하는 핵심 로직입니다.
"""

from typing import List, Dict, Optional
from datetime import datetime
import json

from core.logging.logger import get_logger
from core.database.connection import db
from core.schemas.models import TrendKeyword, Category

from modules.trend_collector.collectors.google_trends import GoogleTrendsCollector
from modules.trend_collector.collectors.youtube import YouTubeTrendCollector
from modules.trend_collector.collectors.naver_realtime import NaverRealtimeCollector
from modules.trend_collector.collectors.daum_realtime import DaumRealtimeCollector
from modules.trend_collector.collectors.naver_datalab import NaverDatalabCollector
from modules.trend_collector.collectors.zum_realtime import ZumRealtimeCollector
from modules.trend_collector.ranking.score_calculator import TrendScoreCalculator

logger = get_logger(__name__)


class TrendCollectorService:
    """트렌드 수집 서비스"""

    def __init__(self, use_realtime: bool = False, use_official_apis: bool = True):
        """
        초기화

        Args:
            use_realtime: 실시간 검색어 수집 사용 여부 (크롤링 포함)
            use_official_apis: 공식 API 사용 여부 (네이버 데이터랩, ZUM 등)
        """
        # 공식 API collectors
        self.google_collector = GoogleTrendsCollector()
        self.youtube_collector = YouTubeTrendCollector()

        # 새로운 공식 API collectors
        self.use_official_apis = use_official_apis
        if use_official_apis:
            self.naver_datalab_collector = NaverDatalabCollector()
            self.zum_collector = ZumRealtimeCollector()
        else:
            self.naver_datalab_collector = None
            self.zum_collector = None

        # 실시간 검색어 크롤러 (선택적)
        self.use_realtime = use_realtime
        if use_realtime:
            self.naver_realtime_collector = NaverRealtimeCollector()
            self.daum_realtime_collector = DaumRealtimeCollector()
            if not use_official_apis:
                self.zum_collector = ZumRealtimeCollector()
            logger.info("TrendCollectorService initialized with realtime collectors")
        else:
            self.naver_realtime_collector = None
            self.daum_realtime_collector = None
            if not use_official_apis:
                self.zum_collector = None
            logger.info("TrendCollectorService initialized")

        self.score_calculator = TrendScoreCalculator()

    def collect_all_trends(
        self,
        limit_per_source: int = 10,
        region: str = "KR",
        category: Optional[Category] = None
    ) -> Dict[str, List[TrendKeyword]]:
        """
        모든 소스에서 트렌드를 수집합니다.

        Args:
            limit_per_source: 소스당 수집할 키워드 수
            region: 지역 코드
            category: 카테고리 (선택)

        Returns:
            Dict[str, List[TrendKeyword]]: 소스별 트렌드 딕셔너리
        """
        if category:
            logger.info(f"Collecting trends for category: {category.value} (limit={limit_per_source}, region={region})...")
        elif self.use_realtime:
            logger.info(f"Collecting REALTIME trending searches only (limit={limit_per_source}, region={region})...")
        else:
            logger.info(f"Collecting trends from all sources (limit={limit_per_source}, region={region})...")

        trends_by_source = {}

        if self.use_realtime:
            # ========== 실시간 검색어 모드 ==========

            if category:
                # 카테고리가 지정된 경우: 카테고리를 지원하는 소스만 사용
                logger.info(f"Category filtering enabled: {category.value}. Using category-aware sources only.")

                # YouTube 인기 동영상 차트 (카테고리 지원)
                try:
                    youtube_trends = self.youtube_collector.collect_trends(
                        limit=limit_per_source,
                        region_code=region,
                        category=category
                    )
                    trends_by_source["youtube"] = youtube_trends
                    logger.info(f"Collected {len(youtube_trends)} trending videos from YouTube (category: {category.value})")
                except Exception as e:
                    logger.error(f"Failed to collect from YouTube: {e}")
                    trends_by_source["youtube"] = []

                # Google Trends (카테고리 지원)
                try:
                    google_trends = self.google_collector.collect_trends(
                        limit=limit_per_source,
                        region=region,
                        category=category
                    )
                    trends_by_source["google_trends"] = google_trends
                    logger.info(f"Collected {len(google_trends)} trends from Google Trends (category: {category.value})")
                except Exception as e:
                    logger.error(f"Failed to collect from Google Trends: {e}")
                    trends_by_source["google_trends"] = []

                # Naver Datalab (카테고리 지원, 공식 API 사용 시에만)
                if self.use_official_apis and self.naver_datalab_collector:
                    try:
                        naver_datalab = self.naver_datalab_collector.collect_trends(
                            category=category,
                            limit=limit_per_source
                        )
                        trends_by_source["naver_datalab"] = naver_datalab
                        logger.info(f"Collected {len(naver_datalab)} trends from Naver Datalab (category: {category.value})")
                    except Exception as e:
                        logger.error(f"Failed to collect from Naver Datalab: {e}")
                        trends_by_source["naver_datalab"] = []

            else:
                # 카테고리 미지정: 포털에서 제공하는 실시간 인기 검색어만 수집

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

                # Daum 실시간 검색어
                try:
                    daum_realtime = self.daum_realtime_collector.collect_trends(
                        limit=limit_per_source
                    )
                    trends_by_source["daum_realtime"] = daum_realtime
                    logger.info(f"Collected {len(daum_realtime)} realtime trends from Daum")
                except Exception as e:
                    logger.error(f"Failed to collect Daum realtime: {e}")
                    trends_by_source["daum_realtime"] = []

                # YouTube 인기 동영상 차트
                try:
                    youtube_trends = self.youtube_collector.collect_trends(
                        limit=limit_per_source,
                        region_code=region,
                        category=category
                    )
                    trends_by_source["youtube"] = youtube_trends
                    logger.info(f"Collected {len(youtube_trends)} trending videos from YouTube")
                except Exception as e:
                    logger.error(f"Failed to collect from YouTube: {e}")
                    trends_by_source["youtube"] = []

        else:
            # ========== 기존 검색 기반 모드 ==========
            # 키워드 검색 결과 기반 트렌드 수집

            # 구글 트렌드 검색
            try:
                google_trends = self.google_collector.collect_trends(
                    limit=limit_per_source,
                    region=region,
                    category=category
                )
                trends_by_source["google_trends"] = google_trends
                logger.info(f"Collected {len(google_trends)} trends from Google Trends")
            except Exception as e:
                logger.error(f"Failed to collect from Google Trends: {e}")
                trends_by_source["google_trends"] = []

            # 유튜브 트렌딩
            try:
                youtube_trends = self.youtube_collector.collect_trends(
                    limit=limit_per_source,
                    region_code=region,
                    category=category
                )
                trends_by_source["youtube"] = youtube_trends
                logger.info(f"Collected {len(youtube_trends)} trends from YouTube")
            except Exception as e:
                logger.error(f"Failed to collect from YouTube: {e}")
                trends_by_source["youtube"] = []

        return trends_by_source

    def get_ranked_trends(
        self,
        limit: int = 10,
        min_source_count: int = 1,
        region: str = "KR",
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        랭킹된 트렌드를 반환합니다.

        Args:
            limit: 반환할 트렌드 수
            min_source_count: 최소 소스 개수
            region: 지역 코드
            category: 카테고리 (선택)

        Returns:
            List[TrendKeyword]: 랭킹된 트렌드 리스트
        """
        logger.info("Getting ranked trends...")

        # 모든 소스에서 트렌드 수집
        trends_by_source = self.collect_all_trends(
            limit_per_source=limit * 2,  # 더 많이 수집
            region=region,
            category=category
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
                        # metadata에 sources 정보가 없으면 추가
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
                # 카테고리 정보
                category = trend.category.value if hasattr(trend, 'category') and trend.category else None

                # 중복 체크 (같은 키워드, 소스, 카테고리, 날짜)
                today = datetime.now().strftime('%Y-%m-%d')
                existing = db.fetchone(
                    """
                    SELECT id FROM trends
                    WHERE keyword = ? AND source = ? AND category = ? AND collected_date = ?
                    """,
                    (trend.keyword, trend.source, category, today)
                )

                if existing:
                    logger.debug(f"Trend already exists: {trend.keyword} ({category})")
                    continue

                # 점수 상세 정보와 메타데이터 JSON 직렬화
                score_breakdown_json = json.dumps(
                    trend.score_breakdown if hasattr(trend, 'score_breakdown') else {},
                    ensure_ascii=False
                )
                metadata_json = json.dumps(trend.metadata, ensure_ascii=False)

                # 저장
                cursor = db.execute(
                    """
                    INSERT INTO trends (
                        keyword, score, source, category,
                        score_breakdown, metadata,
                        collected_at, collected_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        trend.keyword,
                        trend.score,
                        trend.source,
                        category,
                        score_breakdown_json,
                        metadata_json,
                        trend.collected_at.isoformat(),
                        trend.collected_at.strftime('%Y-%m-%d')
                    )
                )

                # 점수 산정 로그 저장 (trend_id 포함)
                trend_id = cursor.lastrowid
                self.score_calculator.log_score_calculation(trend, trend_id=trend_id)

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
            SELECT keyword, score, source, collected_at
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
                trend = TrendKeyword(
                    keyword=row["keyword"],
                    score=row["score"],
                    source=row["source"],
                    collected_at=datetime.fromisoformat(row["collected_at"])
                )
                trends.append(trend)

            logger.info(f"Retrieved {len(trends)} trends from database")
            return trends

        except Exception as e:
            logger.error(f"Failed to retrieve trends from database: {e}")
            return []

    def run(
        self,
        limit: int = 10,
        save_to_db: bool = True,
        min_source_count: int = 1,
        region: str = "KR",
        category: Optional[Category] = None
    ) -> List[TrendKeyword]:
        """
        전체 트렌드 수집 프로세스를 실행합니다.

        Args:
            limit: 수집할 트렌드 수
            save_to_db: DB 저장 여부
            min_source_count: 최소 소스 개수
            region: 지역 코드
            category: 카테고리 (선택)

        Returns:
            List[TrendKeyword]: 수집된 트렌드 리스트
        """
        logger.info("=== Starting Trend Collection Process ===")

        # 랭킹된 트렌드 가져오기
        trends = self.get_ranked_trends(
            limit=limit,
            min_source_count=min_source_count,
            region=region,
            category=category
        )

        # 데이터베이스 저장
        if save_to_db and trends:
            self.save_trends_to_db(trends)

        # 통계 출력
        stats = self.score_calculator.get_keyword_statistics(trends)
        logger.info(f"Trend Statistics: {stats}")

        logger.info(f"=== Trend Collection Complete: {len(trends)} trends ===")
        return trends

