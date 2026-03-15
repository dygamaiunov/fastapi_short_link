from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    redis_url: str
    db_url: str
    jwt_secret: str
    jwt_algorithm: str = 'HS256'
    access_token_expires: int = 60
    inactive_days: int = 30

settings = Settings()
