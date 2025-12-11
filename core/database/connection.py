"""
데이터베이스 연결 관리
SQLite 및 ChromaDB 연결 풀을 관리합니다.
"""

import sqlite3
from pathlib import Path
from typing import Optional, Any, Dict
from contextlib import contextmanager

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False

from core.config.settings import settings
from core.logging.logger import get_logger

logger = get_logger(__name__)


class DatabaseConnection:
    """SQLite 데이터베이스 연결 관리 클래스"""

    _instance: Optional["DatabaseConnection"] = None
    _connection: Optional[sqlite3.Connection] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """데이터베이스 연결 초기화"""
        if self._connection is None:
            self.connect()

    def connect(self) -> sqlite3.Connection:
        """
        SQLite 데이터베이스에 연결합니다.

        Returns:
            sqlite3.Connection: 데이터베이스 연결 객체
        """
        db_path = settings.get_db_path(absolute=True)

        # 데이터베이스 디렉토리 생성
        db_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            self._connection = sqlite3.connect(
                db_path,
                check_same_thread=False,
                isolation_level=None,  # autocommit mode
            )
            self._connection.row_factory = sqlite3.Row  # 딕셔너리 형태로 결과 반환
            logger.info(f"Connected to SQLite database: {db_path}")

            # 초기 테이블 생성
            self._create_tables()

            return self._connection

        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise

    def _create_tables(self) -> None:
        """초기 테이블들을 생성합니다."""
        cursor = self._connection.cursor()

        def _ensure_columns(table: str, required: Dict[str, str]):
            """테이블에 필요한 컬럼이 없으면 추가합니다."""
            cursor.execute(f"PRAGMA table_info({table})")
            existing = {row[1] for row in cursor.fetchall()}  # row[1] == column name
            for col, col_type in required.items():
                if col not in existing:
                    cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")
                    logger.info(f"Added missing column '{col}' to '{table}'")

        # 트렌드 키워드 테이블 (현재 데이터)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                score REAL NOT NULL,
                source TEXT NOT NULL,
                category TEXT,
                score_breakdown TEXT,
                metadata TEXT,
                collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                collected_date TEXT DEFAULT CURRENT_DATE,
                UNIQUE(keyword, source, category, collected_date)
            )
        """)
        _ensure_columns("trends", {
            "category": "TEXT",
            "score_breakdown": "TEXT",
            "metadata": "TEXT"
        })

        # 트렌드 키워드 아카이브 테이블 (년도별 old data)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trends_archive (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                score REAL NOT NULL,
                source TEXT NOT NULL,
                category TEXT,
                score_breakdown TEXT,
                metadata TEXT,
                collected_at TIMESTAMP,
                collected_date TEXT,
                archived_year INTEGER NOT NULL,
                archived_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(keyword, source, category, collected_date, archived_year)
            )
        """)

        # 트렌드 점수 산정 로그 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trend_scoring_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trend_id INTEGER,
                keyword TEXT NOT NULL,
                category TEXT,
                source TEXT NOT NULL,
                raw_score REAL,
                final_score REAL NOT NULL,
                source_weight REAL,
                search_volume REAL,
                growth_rate REAL,
                multi_source_bonus REAL,
                category_relevance REAL,
                calculation_details TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trend_id) REFERENCES trends(id)
            )
        """)

        # 뉴스 기사 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS news_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT,
                url TEXT UNIQUE,
                source TEXT,
                published_at TIMESTAMP,
                credibility_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 생성된 콘텐츠 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS generated_contents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trend_id INTEGER,
                keyword TEXT NOT NULL,
                category TEXT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                draft_content TEXT,
                humanized_content TEXT,
                quality_score REAL,
                ai_detection_rate REAL,
                seo_score REAL,
                status TEXT DEFAULT 'draft',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trend_id) REFERENCES trends(id)
            )
        """)

        # 발행 기록 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS published_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_id INTEGER NOT NULL,
                platform TEXT NOT NULL,
                post_id TEXT,
                url TEXT,
                published_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'success',
                error_message TEXT,
                FOREIGN KEY (content_id) REFERENCES generated_contents(id)
            )
        """)

        # 작업 로그 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS workflow_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id TEXT NOT NULL,
                step_name TEXT NOT NULL,
                status TEXT NOT NULL,
                input_data TEXT,
                output_data TEXT,
                error_message TEXT,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self._connection.commit()
        logger.info("Database tables created successfully")

    @contextmanager
    def get_cursor(self):
        """
        컨텍스트 매니저로 커서를 제공합니다.

        Usage:
            with db.get_cursor() as cursor:
                cursor.execute("SELECT * FROM table")
        """
        cursor = self._connection.cursor()
        try:
            yield cursor
            self._connection.commit()
        except Exception as e:
            self._connection.rollback()
            logger.error(f"Database operation failed: {e}")
            raise
        finally:
            cursor.close()

    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """
        SQL 쿼리를 실행합니다.

        Args:
            query: SQL 쿼리
            params: 쿼리 파라미터

        Returns:
            sqlite3.Cursor: 실행 결과 커서
        """
        cursor = self._connection.cursor()
        try:
            cursor.execute(query, params)
            self._connection.commit()
            return cursor
        except sqlite3.Error as e:
            logger.error(f"Query execution failed: {e}")
            self._connection.rollback()
            raise

    def fetchall(self, query: str, params: tuple = ()) -> list:
        """
        쿼리 결과를 모두 가져옵니다.

        Args:
            query: SQL 쿼리
            params: 쿼리 파라미터

        Returns:
            list: 쿼리 결과 리스트
        """
        cursor = self.execute(query, params)
        return cursor.fetchall()

    def fetchone(self, query: str, params: tuple = ()) -> Optional[Any]:
        """
        쿼리 결과 중 첫 번째 행을 가져옵니다.

        Args:
            query: SQL 쿼리
            params: 쿼리 파라미터

        Returns:
            Optional[Any]: 쿼리 결과 (없으면 None)
        """
        cursor = self.execute(query, params)
        return cursor.fetchone()

    def close(self) -> None:
        """데이터베이스 연결을 닫습니다."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("Database connection closed")


class ChromaDBConnection:
    """ChromaDB 연결 관리 클래스"""

    _instance: Optional["ChromaDBConnection"] = None
    _client: Optional[Any] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """ChromaDB 연결 초기화"""
        if not CHROMADB_AVAILABLE:
            logger.warning("ChromaDB is not installed. Vector operations will not be available.")
            return

        if self._client is None:
            self.connect()

    def connect(self) -> Any:
        """
        ChromaDB에 연결합니다.

        Returns:
            chromadb.Client: ChromaDB 클라이언트
        """
        if not CHROMADB_AVAILABLE:
            raise ImportError("ChromaDB is not installed. Run: pip install chromadb")

        chroma_path = settings.get_chroma_path(absolute=True)
        chroma_path.mkdir(parents=True, exist_ok=True)

        try:
            self._client = chromadb.PersistentClient(
                path=str(chroma_path),
                settings=ChromaSettings(
                    anonymized_telemetry=False,
                    allow_reset=True,
                )
            )
            logger.info(f"Connected to ChromaDB: {chroma_path}")
            return self._client

        except Exception as e:
            logger.error(f"Failed to connect to ChromaDB: {e}")
            raise

    def get_or_create_collection(self, name: str, metadata: Optional[dict] = None) -> Any:
        """
        컬렉션을 가져오거나 생성합니다.

        Args:
            name: 컬렉션 이름
            metadata: 컬렉션 메타데이터

        Returns:
            chromadb.Collection: ChromaDB 컬렉션
        """
        if not self._client:
            raise RuntimeError("ChromaDB client is not initialized")

        try:
            collection = self._client.get_or_create_collection(
                name=name,
                metadata=metadata or {}
            )
            logger.info(f"Collection '{name}' ready")
            return collection

        except Exception as e:
            logger.error(f"Failed to get/create collection '{name}': {e}")
            raise

    def delete_collection(self, name: str) -> None:
        """
        컬렉션을 삭제합니다.

        Args:
            name: 컬렉션 이름
        """
        if not self._client:
            raise RuntimeError("ChromaDB client is not initialized")

        try:
            self._client.delete_collection(name=name)
            logger.info(f"Collection '{name}' deleted")
        except Exception as e:
            logger.error(f"Failed to delete collection '{name}': {e}")
            raise

    def list_collections(self) -> list:
        """
        모든 컬렉션 목록을 가져옵니다.

        Returns:
            list: 컬렉션 목록
        """
        if not self._client:
            raise RuntimeError("ChromaDB client is not initialized")

        try:
            collections = self._client.list_collections()
            return [col.name for col in collections]
        except Exception as e:
            logger.error(f"Failed to list collections: {e}")
            raise


# 전역 인스턴스
db = DatabaseConnection()
chroma_db = ChromaDBConnection() if CHROMADB_AVAILABLE else None

