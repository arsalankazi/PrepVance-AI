import os
from pathlib import Path
from dotenv import load_dotenv

# Ensure .env is loaded without overriding real environment variables.
# In production (Render/Docker), env vars must take precedence over .env.
load_dotenv(override=False)

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Insecure fallback value — only allowed in development/testing.
# Production MUST provide a real SECRET_KEY via environment.
_INSECURE_DEFAULT_SECRET = 'dev-insecure-secret-key-change-in-production'


def _get_database_uri(default_sqlite_path):
    """Resolve database URI from DATABASE_URL environment variable or fallback to SQLite."""
    database_url = os.environ.get('DATABASE_URL')
    if database_url and database_url.strip():
        # SQLAlchemy requires postgresql:// instead of postgres://
        if database_url.startswith('postgres://'):
            database_url = database_url.replace('postgres://', 'postgresql://', 1)
        return database_url.strip()
    return f"sqlite:///{default_sqlite_path}"


class Config:
    """Base configuration class with default settings."""
    SECRET_KEY = os.environ.get('SECRET_KEY', _INSECURE_DEFAULT_SECRET)
    INSTANCE_PATH = BASE_DIR / 'instance'
    DATABASE_PATH = os.environ.get('DATABASE_PATH', str(BASE_DIR / 'instance' / 'interview_coach.db'))
    SQLALCHEMY_DATABASE_URI = _get_database_uri(DATABASE_PATH)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', str(BASE_DIR / 'static' / 'uploads' / 'resumes'))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}


class DevelopmentConfig(Config):
    """Development environment configuration."""
    DEBUG = True
    TESTING = False


class TestingConfig(Config):
    """Testing environment configuration."""
    DEBUG = True
    TESTING = True
    DATABASE_PATH = ':memory:'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


class ProductionConfig(Config):
    """Production environment configuration."""
    DEBUG = False
    TESTING = False
    # SECRET_KEY intentionally NOT overridden here.
    # get_config() enforces that a real, non-default SECRET_KEY is provided
    # via the environment before production config is returned.


config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}


def get_config(config_name=None):
    """
    Retrieve configuration object by environment name.

    In production, fail fast if SECRET_KEY is missing or still set to the
    insecure development default. This prevents accidentally running a
    production server with a publicly-known session signing key.
    """
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    resolved_name = config_name if config_name in config_by_name else 'default'
    config_class = config_by_name.get(resolved_name, DevelopmentConfig)

    if resolved_name == 'production':
        secret = os.environ.get('SECRET_KEY')
        if not secret or not secret.strip() or secret == _INSECURE_DEFAULT_SECRET:
            raise RuntimeError(
                "Production requires a secure SECRET_KEY environment variable. "
                "Set SECRET_KEY to a long random string (e.g. `python -c \"import secrets; print(secrets.token_hex(32))\"`)."
            )

    return config_class