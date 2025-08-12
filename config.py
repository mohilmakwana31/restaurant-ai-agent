import os
from typing import Optional
from dotenv import load_dotenv
from logger import logger

# Load environment variables
load_dotenv()


class Config:
    """Configuration class for the Restaurant AI Agent application."""

    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini-2024-07-18")
    OPENAI_TEMPERATURE: float = float(os.getenv("OPENAI_TEMPERATURE", "0.1"))

    # Jina Embeddings Configuration
    JINA_API_KEY: str = os.getenv("JINA_API_KEY", "")
    JINA_MODEL: str = os.getenv("JINA_MODEL", "jina-embeddings-v2-base-en")

    # PostgreSQL Database Configuration
    PG_HOST: str = os.getenv("PG_HOST", "localhost")
    PG_PORT: int = int(os.getenv("PG_PORT", "5432"))
    PG_USER: str = os.getenv("PG_USER", "postgres")
    PG_PASSWORD: str = os.getenv("PG_PASSWORD", "")
    PG_DATABASE_ORDERS: str = os.getenv("PG_DATABASE_ORDERS", "restaurant")
    PG_DATABASE_VECTOR: str = os.getenv("PG_DATABASE_VECTOR", "vector_db")

    # Redis Configuration
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")

    # Application Configuration
    COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "documents")
    CHAT_KEY_PREFIX: str = os.getenv("CHAT_KEY_PREFIX", "restaurant_chat:")
    CHAT_TTL: int = int(os.getenv("CHAT_TTL", "86400"))  # 24 hours

    # Streamlit Configuration
    STREAMLIT_SERVER_PORT: int = int(os.getenv("STREAMLIT_SERVER_PORT", "8501"))
    STREAMLIT_SERVER_ADDRESS: str = os.getenv("STREAMLIT_SERVER_ADDRESS", "localhost")

    # Debug Configuration
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "yes")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    @classmethod
    def get_orders_db_url(cls) -> str:
        """Get the orders database connection URL."""
        return f"postgresql://{cls.PG_USER}:{cls.PG_PASSWORD}@{cls.PG_HOST}:{cls.PG_PORT}/{cls.PG_DATABASE_ORDERS}"

    @classmethod
    def get_vector_db_url(cls) -> str:
        """Get the vector database connection URL."""
        return f"postgresql://{cls.PG_USER}:{cls.PG_PASSWORD}@{cls.PG_HOST}:{cls.PG_PORT}/{cls.PG_DATABASE_VECTOR}"

    @classmethod
    def validate_config(cls) -> tuple[bool, list[str]]:
        """
        Validate that all required configuration values are present.

        Returns:
            Tuple of (is_valid, missing_vars)
        """
        required_vars = {
            "OPENAI_API_KEY": cls.OPENAI_API_KEY,
            "JINA_API_KEY": cls.JINA_API_KEY,
            "PG_HOST": cls.PG_HOST,
            "PG_USER": cls.PG_USER,
            "PG_PASSWORD": cls.PG_PASSWORD,
            "REDIS_URL": cls.REDIS_URL,
        }

        missing_vars = [var for var, value in required_vars.items() if not value]
        is_valid = len(missing_vars) == 0

        if is_valid:
            logger.info("✅ All required configuration variables are present")
        else:
            logger.error(
                f"❌ Missing required configuration: {', '.join(missing_vars)}"
            )

        return is_valid, missing_vars

    @classmethod
    def log_config_status(cls):
        """Log the current configuration status (without sensitive values)."""
        logger.info("Configuration Status:")
        logger.info(f"  OpenAI Model: {cls.OPENAI_MODEL}")
        logger.info(f"  Jina Model: {cls.JINA_MODEL}")
        logger.info(f"  Database Host: {cls.PG_HOST}:{cls.PG_PORT}")
        logger.info(f"  Orders Database: {cls.PG_DATABASE_ORDERS}")
        logger.info(f"  Vector Database: {cls.PG_DATABASE_VECTOR}")
        logger.info(f"  Collection Name: {cls.COLLECTION_NAME}")
        logger.info(f"  Debug Mode: {cls.DEBUG}")
        logger.info(f"  Log Level: {cls.LOG_LEVEL}")

    @classmethod
    def get_agent_config(cls) -> dict:
        """Get configuration dictionary for agent initialization."""
        return {
            "openai_api_key": cls.OPENAI_API_KEY,
            "jina_api_key": cls.JINA_API_KEY,
            "orders_db_connection_string": cls.get_orders_db_url(),
            "vector_db_connection_string": cls.get_vector_db_url(),
            "redis_url": cls.REDIS_URL,
            "collection_name": cls.COLLECTION_NAME,
            "key_prefix": cls.CHAT_KEY_PREFIX,
            "ttl": cls.CHAT_TTL,
        }


# Create a global config instance
config = Config()

# Validate configuration on import
is_valid, missing_vars = config.validate_config()

if not is_valid:
    logger.warning(
        f"Configuration validation failed. Missing: {', '.join(missing_vars)}"
    )
    logger.warning("Some features may not work properly. Please check your .env file.")

# Export config and validation results
__all__ = ["config", "Config", "is_valid", "missing_vars"]
