from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置：字段会自动从环境变量或 .env 文件读取。"""

    app_name: str = "KnowPilot"
    environment: str = "local"

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_port: int = 5432
    redis_port: int = 6379

    # 告诉 pydantic-settings 去哪里读配置
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env 里有多余的变量不报错
    )

    @property
    def postgres_dsn(self) -> str:
        """Postgres 连接串（libpq 格式），给 psycopg 用。"""
        return (
            f"host=localhost port={self.postgres_port} dbname={self.postgres_db} "
            f"user={self.postgres_user} password={self.postgres_password}"
        )

    @property
    def redis_url(self) -> str:
        """Redis 连接地址，给 redis 客户端用。"""
        return f"redis://localhost:{self.redis_port}/0"


@lru_cache
def get_settings() -> Settings:
    """全局只创建一个 Settings 实例，避免每次都重新读 .env。"""
    return Settings()
