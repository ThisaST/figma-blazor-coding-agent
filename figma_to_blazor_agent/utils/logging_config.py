"""
Logging configuration using loguru with comprehensive structured logging.
"""

import sys
import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from loguru import logger


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    enable_console: bool = True,
    enable_file: bool = True,
    enable_json_logs: bool = False,
    enable_debug_file: bool = False,
    rotation: str = "10 MB",
    retention: str = "7 days",
    compression: str = "zip",
):
    """
    Configure comprehensive logging for the agent.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file (defaults to logs/agent.log)
        enable_console: Enable console logging
        enable_file: Enable file logging
        enable_json_logs: Enable JSON structured logging to separate file
        enable_debug_file: Enable separate debug log file
        rotation: Log rotation policy (e.g., "10 MB", "1 day")
        retention: Log retention policy (e.g., "7 days", "1 week")
        compression: Compression format for rotated logs (e.g., "zip", "gz")
    """
    # Remove default handler
    logger.remove()
    
    # Console handler with colored output
    if enable_console:
        console_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        )
        
        logger.add(
            sys.stderr,
            level=log_level,
            format=console_format,
            colorize=True,
            backtrace=True,
            diagnose=True,
        )
    
    # Main file handler
    if enable_file:
        if log_file is None:
            log_file = "logs/agent.log"
        
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_format = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
            "{level: <8} | "
            "{name}:{function}:{line} | "
            "{message}"
        )
        
        logger.add(
            log_file,
            level=log_level,
            format=file_format,
            rotation=rotation,
            retention=retention,
            compression=compression,
            backtrace=True,
            diagnose=True,
            enqueue=True,  # Thread-safe logging
        )
    
    # JSON structured logging for machine parsing
    if enable_json_logs:
        json_log_file = "logs/agent.json"
        json_log_path = Path(json_log_file)
        json_log_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.add(
            json_log_file,
            level=log_level,
            format="{message}",
            rotation=rotation,
            retention=retention,
            compression=compression,
            serialize=True,  # Output as JSON
            enqueue=True,
        )
    
    # Separate debug log file with all debug information
    if enable_debug_file:
        debug_log_file = "logs/agent_debug.log"
        debug_log_path = Path(debug_log_file)
        debug_log_path.parent.mkdir(parents=True, exist_ok=True)
        
        debug_format = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
            "{level: <8} | "
            "{process.name}:{thread.name} | "
            "{name}:{function}:{line} | "
            "{message}"
        )
        
        logger.add(
            debug_log_file,
            level="DEBUG",
            format=debug_format,
            rotation=rotation,
            retention=retention,
            compression=compression,
            backtrace=True,
            diagnose=True,
            enqueue=True,
        )
    
    logger.info(f"Logging configured with level: {log_level}")
    logger.debug(f"Log file: {log_file if enable_file else 'disabled'}")
    logger.debug(f"JSON logs: {'enabled' if enable_json_logs else 'disabled'}")
    logger.debug(f"Debug file: {'enabled' if enable_debug_file else 'disabled'}")
    logger.debug(f"Rotation: {rotation}, Retention: {retention}")
    
    return logger


def get_logger():
    """Get the configured logger instance."""
    return logger


def log_operation_start(
    operation: str,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log the start of a major operation with structured context.
    
    Args:
        operation: Name of the operation
        details: Optional details dictionary
    """
    context = {"operation": operation, "status": "started"}
    if details:
        context.update(details)
    
    logger.info(f"Starting operation: {operation}", extra=context)


def log_operation_complete(
    operation: str,
    duration: Optional[float] = None,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log the completion of a major operation with structured context.
    
    Args:
        operation: Name of the operation
        duration: Optional duration in seconds
        details: Optional details dictionary
    """
    context = {"operation": operation, "status": "completed"}
    if duration is not None:
        context["duration_seconds"] = duration
    if details:
        context.update(details)
    
    message = f"Completed operation: {operation}"
    if duration is not None:
        message += f" (took {duration:.2f}s)"
    
    logger.info(message, extra=context)


def log_operation_failed(
    operation: str,
    error: Exception,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log the failure of a major operation with structured context.
    
    Args:
        operation: Name of the operation
        error: Exception that caused the failure
        details: Optional details dictionary
    """
    context = {
        "operation": operation,
        "status": "failed",
        "error_type": type(error).__name__,
        "error_message": str(error)
    }
    if details:
        context.update(details)
    
    logger.error(
        f"Operation failed: {operation} - {str(error)}",
        extra=context
    )


def log_component_processing(
    component_name: str,
    stage: str,
    status: str,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """
    Log component processing with structured context.
    
    Args:
        component_name: Name of the component
        stage: Processing stage (extraction, mapping, generation, validation)
        status: Status (started, completed, failed)
        details: Optional details dictionary
    """
    context = {
        "component": component_name,
        "stage": stage,
        "status": status
    }
    if details:
        context.update(details)
    
    message = f"[{component_name}] {stage}: {status}"
    
    if status == "failed":
        logger.error(message, extra=context)
    elif status == "completed":
        logger.info(message, extra=context)
    else:
        logger.debug(message, extra=context)


def log_metrics(
    metric_name: str,
    value: Any,
    unit: Optional[str] = None,
    tags: Optional[Dict[str, str]] = None
) -> None:
    """
    Log metrics with structured context for monitoring.
    
    Args:
        metric_name: Name of the metric
        value: Metric value
        unit: Optional unit of measurement
        tags: Optional tags for categorization
    """
    context = {
        "metric": metric_name,
        "value": value,
        "timestamp": datetime.now().isoformat()
    }
    if unit:
        context["unit"] = unit
    if tags:
        context["tags"] = tags
    
    logger.info(f"Metric: {metric_name} = {value}", extra=context)


class StructuredLogger:
    """
    Wrapper for structured logging with consistent context.
    """
    
    def __init__(self, context: Optional[Dict[str, Any]] = None):
        """
        Initialize structured logger with context.
        
        Args:
            context: Base context to include in all log messages
        """
        self.context = context or {}
        self.logger = logger
    
    def bind(self, **kwargs) -> 'StructuredLogger':
        """
        Create a new logger with additional context.
        
        Args:
            **kwargs: Additional context fields
            
        Returns:
            New StructuredLogger with merged context
        """
        new_context = {**self.context, **kwargs}
        return StructuredLogger(new_context)
    
    def _log(self, level: str, message: str, **kwargs) -> None:
        """Internal logging method with context."""
        extra = {**self.context, **kwargs}
        getattr(self.logger, level)(message, extra=extra)
    
    def debug(self, message: str, **kwargs) -> None:
        """Log debug message with context."""
        self._log("debug", message, **kwargs)
    
    def info(self, message: str, **kwargs) -> None:
        """Log info message with context."""
        self._log("info", message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> None:
        """Log warning message with context."""
        self._log("warning", message, **kwargs)
    
    def error(self, message: str, **kwargs) -> None:
        """Log error message with context."""
        self._log("error", message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> None:
        """Log critical message with context."""
        self._log("critical", message, **kwargs)
