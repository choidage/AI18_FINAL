"""
스포츠 카테고리 트렌드 수집 테스트 스크립트

사용법:
    python test_sports_category.py
"""

import sys
from pathlib import Path

# 프로젝트 루트 경로 추가
sys.path.insert(0, str(Path(__file__).parent))

from core.logging.logger import get_logger
from core.schemas.models import Category
from modules.trend_collector.service import TrendCollectorService
from modules.trend_collector.interface import collect_trends

logger = get_logger(__name__)


def test_sports_category_basic():
    """기본 스포츠 카테고리 트렌드 수집 테스트"""
    print("\n" + "=" * 80)
    print("📊 스포츠 카테고리 트렌드 수집 테스트")
    print("=" * 80)

    # TrendCollectorService 초기화 (공식 API 사용)
    service = TrendCollectorService(use_realtime=True, use_official_apis=True)

    # 스포츠 카테고리 트렌드 수집
    print("\n[1] 스포츠 카테고리 트렌드 수집 중...")
    trends = service.get_ranked_trends(
        limit=10,
        min_source_count=1,
        region="KR",
        category=Category.SPORTS
    )

    if not trends:
        print("❌ 트렌드 수집 실패 - 데이터가 없습니다.")
        return

    # 결과 출력
    print(f"\n[2] 수집된 트렌드: {len(trends)}개")
    print("\n" + "-" * 80)
    print(f"{'순위':<5} {'키워드':<25} {'점수':<10} {'소스':<15} {'카테고리'}")
    print("-" * 80)

    for idx, trend in enumerate(trends, 1):
        keyword = trend.keyword[:20] + "..." if len(trend.keyword) > 20 else trend.keyword
        score = f"{trend.score:.2f}"
        source = trend.source[:12] + "..." if len(trend.source) > 12 else trend.source
        category = trend.category.value if trend.category else "N/A"

        print(f"{idx:<5} {keyword:<25} {score:<10} {source:<15} {category}")

    # 통계 출력
    print("\n[3] 통계 정보")
    stats = service.score_calculator.get_keyword_statistics(trends)
    print(f"  - 총 키워드 수: {stats.get('total_keywords', 0)}")
    print(f"  - 평균 점수: {stats.get('avg_score', 0):.2f}")
    print(f"  - 최고 점수: {stats.get('max_score', 0):.2f}")
    print(f"  - 소스 분포: {stats.get('source_distribution', {})}")

    # DB 저장
    print("\n[4] DB에 저장 중...")
    saved_count = service.save_trends_to_db(trends)
    print(f"✅ {saved_count}개 트렌드가 DB에 저장되었습니다.")

    # 점수 산정 로그 저장
    print("\n[5] 점수 산정 로그 저장 중...")
    log_count = service.score_calculator.log_batch_score_calculations(trends)
    print(f"✅ {log_count}개 점수 로그가 저장되었습니다.")

    print("\n" + "=" * 80)
    print("✅ 테스트 완료!")
    print("=" * 80 + "\n")


def test_sports_category_detailed():
    """상세 정보를 포함한 스포츠 카테고리 테스트"""
    print("\n" + "=" * 80)
    print("📊 스포츠 카테고리 상세 트렌드 분석")
    print("=" * 80)

    service = TrendCollectorService(use_realtime=True, use_official_apis=True)

    # 스포츠 카테고리 트렌드 수집
    trends = service.get_ranked_trends(
        limit=5,
        min_source_count=1,
        region="KR",
        category=Category.SPORTS
    )

    if not trends:
        print("❌ 트렌드가 없습니다.")
        return

    print(f"\n수집된 트렌드: {len(trends)}개\n")

    for idx, trend in enumerate(trends, 1):
        print(f"\n{'━' * 80}")
        print(f"[{idx}] {trend.keyword}")
        print(f"{'━' * 80}")
        print(f"📈 점수: {trend.score:.2f}")
        print(f"📍 소스: {trend.source}")
        print(f"🏷️  카테고리: {trend.category.value if trend.category else 'N/A'}")
        print(f"🕐 수집 시간: {trend.collected_at.strftime('%Y-%m-%d %H:%M:%S')}")

        # 메타데이터 출력
        if hasattr(trend, 'metadata') and isinstance(trend.metadata, dict):
            print(f"\n📊 메타데이터:")
            for key, value in trend.metadata.items():
                if key not in ['sources']:  # sources는 별도로 표시
                    print(f"   - {key}: {value}")

        # 점수 상세 정보
        if hasattr(trend, 'score_breakdown') and trend.score_breakdown:
            print(f"\n💯 점수 상세:")
            for key, value in trend.score_breakdown.items():
                print(f"   - {key}: {value:.2f}")

    print(f"\n{'━' * 80}\n")


if __name__ == "__main__":
    print("\n🚀 스포츠 카테고리 트렌드 수집 테스트 시작\n")

    try:
        # 기본 테스트
        test_sports_category_basic()

        # 상세 테스트
        test_sports_category_detailed()

    except KeyboardInterrupt:
        print("\n\n⚠️  테스트 중단됨")
    except Exception as e:
        print(f"\n\n❌ 오류 발생: {e}")
        import traceback
        traceback.print_exc()
