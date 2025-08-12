import sys
from pathlib import Path
from loguru import logger
import streamlit as st

# Create logs directory if it doesn't exist
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)


def setup_logger():
    """
    Configure loguru logger with file and console outputs.
    """
    # Remove default handler
    logger.remove()

    # Console handler with colored output
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO",
        colorize=True,
    )

    # File handler for all logs
    logger.add(
        LOGS_DIR / "app.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="DEBUG",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
    )

    # Error file handler
    logger.add(
        LOGS_DIR / "errors.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="ERROR",
        rotation="5 MB",
        retention="14 days",
        compression="zip",
    )

    # Chat logs for conversation tracking
    logger.add(
        LOGS_DIR / "chat.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {extra[session_id]} | {extra[role]} | {message}",
        level="INFO",
        rotation="5 MB",
        retention="30 days",
        filter=lambda record: "chat" in record["extra"],
    )

    return logger


def log_chat_message(session_id: str, role: str, message: str):
    """
    Log chat messages with session tracking.

    Args:
        session_id: Unique session identifier
        role: Either 'user' or 'assistant'
        message: The message content
    """
    logger.bind(chat=True, session_id=session_id, role=role).info(message)


def log_agent_action(session_id: str, action: str, details: str = ""):
    """
    Log agent actions and tool usage.

    Args:
        session_id: Unique session identifier
        action: Action being performed
        details: Additional details about the action
    """
    logger.bind(agent=True, session_id=session_id).info(
        f"Action: {action} | Details: {details}"
    )


def log_database_operation(operation: str, table: str, details: str = ""):
    """
    Log database operations.

    Args:
        operation: Type of operation (INSERT, SELECT, UPDATE, DELETE)
        table: Database table name
        details: Additional operation details
    """
    logger.info(f"Database {operation} on {table} | Details: {details}")


def log_vector_operation(operation: str, collection: str, details: str = ""):
    """
    Log vector database operations.

    Args:
        operation: Type of operation (SEARCH, INSERT, DELETE, CLEAR)
        collection: Vector collection name
        details: Additional operation details
    """
    logger.info(f"Vector {operation} on {collection} | Details: {details}")


def log_error_with_context(error: Exception, context: str = "", session_id: str = ""):
    """
    Log errors with additional context.

    Args:
        error: The exception that occurred
        context: Additional context about where the error occurred
        session_id: Session identifier if available
    """
    error_msg = f"Error in {context}: {str(error)}"
    if session_id:
        logger.bind(session_id=session_id).error(error_msg)
    else:
        logger.error(error_msg)


# Initialize logger
setup_logger()

# Export configured logger
__all__ = [
    "logger",
    "log_chat_message",
    "log_agent_action",
    "log_database_operation",
    "log_vector_operation",
    "log_error_with_context",
]
