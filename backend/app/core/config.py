from functools import lru_cache

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

REQUIRED_DRIVER = "postgresql+asyncpg"


class ConfigurationError(RuntimeError):
    """Raised at startup when settings are missing or invalid.

    Messages never include the database password.
    """


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError:
            # Do not chain or echo the input: it may contain a password.
            raise ValueError(
                f"DATABASE_URL is not a valid URL; expected "
                f"{REQUIRED_DRIVER}://user:password@host:port/dbname"
            ) from None
        if url.drivername != REQUIRED_DRIVER:
            raise ValueError(f"DATABASE_URL must use the '{REQUIRED_DRIVER}' driver")
        if not url.host or not url.database:
            raise ValueError("DATABASE_URL must include a host and a database name")
        return value


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']).upper()}: {err['msg']}"
            for err in exc.errors()
        )
        raise ConfigurationError(f"Invalid configuration: {problems}") from None
