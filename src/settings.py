from typing import Optional
from dotenv import load_dotenv

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from redis.asyncio import Redis

load_dotenv()

class PostgresqlSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PSQL_")

    user: str
    password: SecretStr
    host: str
    port: int
    db: str

class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='REDIS_')

    host: str
    port: int
    user: str
    password: SecretStr
    db: int

class Settings(BaseSettings):
    model_config = SettingsConfigDict()

    developer_id: int
    webhooks: bool

    bot_token: SecretStr
    @property
    def bot_id(self) -> int:
        return int(self.bot_token.get_secret_value().split(':')[0])

    webhook_url: Optional[SecretStr]
    webhook_secret_token: Optional[SecretStr]
    
    psql: PostgresqlSettings = PostgresqlSettings()
    redis: RedisSettings = RedisSettings()
    
    def psql_url(self) -> URL:
        return URL.create(
            drivername='postgresql+asyncpg',
            username=self.psql.user,
            password=self.psql.password.get_secret_value(),
            host=self.psql.host,
            port=self.psql.port,
            database=self.psql.db
        )
    
    def redis_dsn(self) -> Redis:
        return Redis.from_url(
            f"redis://{self.redis.user}:{self.redis.password.get_secret_value()}@{self.redis.host}:{self.redis.port}/{self.redis.db}"
        )