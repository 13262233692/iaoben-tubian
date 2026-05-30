import logging
from datetime import datetime
from typing import Optional, List
from dataclasses import dataclass
from sqlalchemy import create_engine, Column, Integer, DateTime, Text, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import SQLAlchemyError


logger = logging.getLogger(__name__)

Base = declarative_base()


class UnicornProHistory(Base):
    __tablename__ = "unicorn_pro_history"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    create_time = Column(DateTime, nullable=False, default=datetime.utcnow)
    script_content = Column(Text, nullable=False)


@dataclass
class DatabaseConfig:
    db_type: str = "sqlite"
    host: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    database: str = "evolution_results.db"

    def get_connection_url(self) -> str:
        if self.db_type == "mysql":
            if not all([self.host, self.username, self.database]):
                raise ValueError("MySQL requires host, username, and database")
            port = self.port or 3306
            password = f":{self.password}" if self.password else ""
            return f"mysql+pymysql://{self.username}{password}@{self.host}:{port}/{self.database}?charset=utf8mb4"
        elif self.db_type == "sqlite":
            return f"sqlite:///{self.database}"
        else:
            raise ValueError(f"Unsupported database type: {self.db_type}")


class HistoryDatabase:
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.engine = None
        self.Session = None

    def connect(self) -> None:
        url = self.config.get_connection_url()
        logger.info(f"Connecting to {self.config.db_type} database...")

        self.engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=3600,
            echo=False
        )

        self._create_table_if_not_exists()
        self.Session = sessionmaker(bind=self.engine)
        logger.info("Database connection established")

    def _create_table_if_not_exists(self) -> None:
        table_name = "unicorn_pro_history"

        with self.engine.connect() as conn:
            if self.config.db_type == "mysql":
                check_sql = text(
                    f"SELECT COUNT(*) FROM information_schema.tables "
                    f"WHERE table_schema = DATABASE() AND table_name = '{table_name}'"
                )
            else:
                check_sql = text(
                    f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}'"
                )

            result = conn.execute(check_sql).fetchone()

            if not result or (result[0] if isinstance(result[0], int) else not result[0]):
                logger.info(f"Creating table '{table_name}' with required schema...")

                if self.config.db_type == "mysql":
                    create_sql = text(f"""
                        CREATE TABLE {table_name} (
                            id INT NOT NULL AUTO_INCREMENT,
                            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            script_content TEXT NOT NULL,
                            PRIMARY KEY (id)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """)
                else:
                    create_sql = text(f"""
                        CREATE TABLE {table_name} (
                            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                            create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            script_content TEXT NOT NULL
                        )
                    """)

                conn.execute(create_sql)
                conn.commit()
                logger.info(f"Table '{table_name}' created successfully with schema: id, create_time, script_content")
            else:
                logger.info(f"Table '{table_name}' already exists")

    def insert_script(self, script_content: str, create_time: Optional[datetime] = None) -> int:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            if create_time is None:
                create_time = datetime.utcnow()

            record = UnicornProHistory(
                create_time=create_time,
                script_content=script_content
            )

            session.add(record)
            session.commit()
            session.refresh(record)

            logger.info(f"Script saved to database with id={record.id}")
            return record.id

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to insert script: {e}")
            raise
        finally:
            session.close()

    def get_by_id(self, record_id: int) -> Optional[UnicornProHistory]:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            record = session.query(UnicornProHistory).filter_by(id=record_id).first()
            return record
        finally:
            session.close()

    def get_recent(self, limit: int = 10) -> List[UnicornProHistory]:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            records = (
                session.query(UnicornProHistory)
                .order_by(UnicornProHistory.create_time.desc())
                .limit(limit)
                .all()
            )
            return records
        finally:
            session.close()

    def get_all(self) -> List[UnicornProHistory]:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            records = (
                session.query(UnicornProHistory)
                .order_by(UnicornProHistory.create_time.desc())
                .all()
            )
            return records
        finally:
            session.close()

    def count(self) -> int:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            return session.query(UnicornProHistory).count()
        finally:
            session.close()

    def delete_by_id(self, record_id: int) -> bool:
        if self.Session is None:
            self.connect()

        session = self.Session()
        try:
            record = session.query(UnicornProHistory).filter_by(id=record_id).first()
            if record:
                session.delete(record)
                session.commit()
                logger.info(f"Record id={record_id} deleted")
                return True
            return False
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to delete record: {e}")
            raise
        finally:
            session.close()

    def close(self) -> None:
        if self.engine:
            self.engine.dispose()
            logger.info("Database connection closed")

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
