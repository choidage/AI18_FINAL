#!/usr/bin/env python3
"""
Trend Collector 간단 테스트 스크립트
터미널에서 트렌드 수집 결과를 빠르게 확인할 수 있습니다.
"""

import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from modules.trend_collector.interface import collect_trends, quick_collect
from core.config.settings import settings
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box


console = Console()


def print_header():
    """헤더 출력"""
    console.print()
    console.print(Panel.fit(
        "[bold cyan]Trend Collector Test[/bold cyan]\n"
        "[dim]SerpAPI 기반 트렌드 수집 모듈 테스트[/dim]",
        border_style="cyan"
    ))
    console.print()


def check_api_keys():
    """API 키 상태 확인"""
    console.print("[bold]🔑 API 키 상태 확인[/bold]")
    console.print()

    if settings.SERPAPI_API_KEY and settings.SERPAPI_API_KEY != "your_serpapi_key":
        console.print("  ✅ SerpAPI 키: [green]설정됨[/green]")
    else:
        console.print("  ❌ SerpAPI 키: [red]미설정[/red]")
        console.print("     [yellow].env 파일에 SERPAPI_API_KEY를 설정하세요.[/yellow]")
        return False

    console.print()
    return True


def test_quick_collect():
    """빠른 수집 테스트"""
    console.print("[bold]⚡ 빠른 수집 테스트 (Top 5)[/bold]")
    console.print()

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("트렌드 수집 중...", total=None)

            keywords = quick_collect(limit=5)

            progress.stop()

        if keywords:
            console.print(f"[green]✅ {len(keywords)}개 키워드 수집 완료![/green]")
            console.print()

            for idx, keyword in enumerate(keywords, 1):
                console.print(f"  {idx}. [cyan]{keyword}[/cyan]")

            return True
        else:
            console.print("[yellow]⚠️  수집된 키워드가 없습니다.[/yellow]")
            return False

    except Exception as e:
        console.print(f"[red]❌ 오류 발생: {str(e)}[/red]")
        return False


def test_full_collect(use_realtime: bool = False):
    """전체 수집 테스트"""
    console.print()
    if use_realtime:
        console.print("[bold]🔥 실시간 검색어 포함 수집 테스트[/bold]")
        console.print("[dim]네이버, Daum 실시간 검색어 크롤링 포함 (1-3초 딜레이)[/dim]")
    else:
        console.print("[bold]🚀 전체 수집 테스트[/bold]")
    console.print()

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task_desc = "모든 소스 + 실시간 검색어 수집 중..." if use_realtime else "모든 소스에서 트렌드 수집 중..."
            task = progress.add_task(task_desc, total=None)

            trends = collect_trends(
                limit=10,
                save_to_db=False,
                min_source_count=1,
                region="KR",
                use_realtime=use_realtime
            )

            progress.stop()

        if trends:
            console.print(f"[green]✅ 총 {len(trends)}개 트렌드 수집 완료![/green]")
            console.print()

            # 테이블 생성
            table = Table(
                title="🏆 트렌드 랭킹",
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan"
            )

            table.add_column("순위", justify="center", style="yellow", width=6)
            table.add_column("키워드", style="cyan", width=20)
            table.add_column("점수", justify="right", style="green", width=10)
            table.add_column("출처", justify="center", width=15)
            table.add_column("출처 수", justify="center", width=10)

            # 상위 15개만 표시
            for idx, trend in enumerate(trends[:15], 1):
                source_emoji = {
                    "naver": "🔍",
                    "google_trends": "📈",
                    "google_trending_now": "🌐",
                    "youtube": "🎥",
                    "naver_realtime": "🔥",
                    "daum_realtime": "⚡"
                }.get(trend.source, "❓")

                source_count = trend.metadata.get("source_count", 1) if trend.metadata else 1

                table.add_row(
                    f"{idx}",
                    trend.keyword,
                    f"{trend.score:.2f}",
                    f"{source_emoji} {trend.source}",
                    str(source_count)
                )

            console.print(table)

            # 출처별 통계
            console.print()
            console.print("[bold]📊 출처별 통계[/bold]")

            source_counts = {}
            for trend in trends:
                source_counts[trend.source] = source_counts.get(trend.source, 0) + 1

            stats_table = Table(box=box.SIMPLE, show_header=False)
            stats_table.add_column("출처", style="cyan")
            stats_table.add_column("개수", justify="right", style="green")

            for source, count in sorted(source_counts.items()):
                emoji = {
                    "naver": "🔍",
                    "google_trends": "📈",
                    "google_trending_now": "🌐",
                    "youtube": "🎥",
                    "naver_realtime": "🔥",
                    "daum_realtime": "⚡"
                }.get(source, "❓")
                stats_table.add_row(f"{emoji} {source}", f"{count}개")

            console.print(stats_table)

            return True
        else:
            console.print("[yellow]⚠️  수집된 트렌드가 없습니다.[/yellow]")
            return False

    except Exception as e:
        console.print(f"[red]❌ 오류 발생: {str(e)}[/red]")
        console.print_exception()
        return False


def main():
    """메인 함수"""
    print_header()

    # API 키 확인
    if not check_api_keys():
        console.print()
        console.print("[bold red]API 키를 설정한 후 다시 실행하세요.[/bold red]")
        console.print()
        return

    # 테스트 모드 선택
    console.print("[bold]테스트 모드를 선택하세요:[/bold]")
    console.print("  1. ⚡ 빠른 수집 (Top 5)")
    console.print("  2. 🚀 전체 수집 (All Sources)")
    console.print("  3. 🔥 실시간 검색어 포함 수집 (Naver/Daum 크롤링)")
    console.print("  4. 🔄 모두 실행")
    console.print()

    try:
        choice = console.input("[cyan]선택 (1/2/3/4): [/cyan]")
        console.print()

        if choice == "1":
            test_quick_collect()
        elif choice == "2":
            test_full_collect(use_realtime=False)
        elif choice == "3":
            test_full_collect(use_realtime=True)
        elif choice == "4":
            test_quick_collect()
            test_full_collect(use_realtime=False)
            test_full_collect(use_realtime=True)
        else:
            console.print("[red]잘못된 선택입니다.[/red]")

    except KeyboardInterrupt:
        console.print()
        console.print("[yellow]테스트가 중단되었습니다.[/yellow]")

    console.print()
    console.print("[dim]💡 더 자세한 시각화는 Streamlit 대시보드를 이용하세요:[/dim]")
    console.print("[dim]   python -m streamlit run dashboard/trend_collector_demo.py[/dim]")
    console.print()


if __name__ == "__main__":
    # Rich 라이브러리가 없으면 기본 출력
    try:
        from rich.console import Console
        from rich.table import Table
        from rich.panel import Panel
        from rich.progress import Progress, SpinnerColumn, TextColumn
        from rich import box
    except ImportError:
        print("❌ Rich 라이브러리가 필요합니다:")
        print("   pip install rich")
        sys.exit(1)

    main()
