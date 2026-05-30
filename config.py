import os
from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class DatabaseConfig:
    enabled: bool = True
    db_type: str = "sqlite"
    host: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    database: str = "evolution_results.db"

    def to_database_config(self):
        from database import DatabaseConfig as DBC
        return DBC(
            db_type=self.db_type,
            host=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            database=self.database
        )


@dataclass
class SSHConfig:
    host: str = "localhost"
    port: int = 22
    username: str = os.getenv("SSH_USERNAME", "root")
    password: Optional[str] = os.getenv("SSH_PASSWORD")
    key_file: Optional[str] = os.getenv("SSH_KEY_FILE")
    timeout: int = 30


@dataclass
class EvolutionConfig:
    population_size: int = 20
    max_generations: int = 50
    mutation_rate: float = 0.15
    crossover_rate: float = 0.8
    elite_size: int = 3
    tournament_size: int = 5
    min_script_length: int = 3
    max_script_length: int = 30


@dataclass
class FitnessConfig:
    speed_weight: float = 0.4
    accuracy_weight: float = 0.6
    timeout_penalty: float = 100.0
    error_penalty: float = 50.0


@dataclass
class TaskConfig:
    task_type: str = "port_scan"
    target_ports: List[int] = field(default_factory=lambda: [22, 80, 443, 3306, 6379])
    expected_open_ports: List[int] = field(default_factory=lambda: [22, 80])
    target_hosts: List[str] = field(default_factory=lambda: ["localhost"])


@dataclass
class AppConfig:
    ssh: SSHConfig = field(default_factory=SSHConfig)
    evolution: EvolutionConfig = field(default_factory=EvolutionConfig)
    fitness: FitnessConfig = field(default_factory=FitnessConfig)
    task: TaskConfig = field(default_factory=TaskConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    output_dir: str = "./output"
    log_level: str = "INFO"


CONFIG = AppConfig()
