"""
Error handling framework with retry logic and error reporting.
"""

import asyncio
import functools
from typing import TypeVar, Callable, Any, Optional, List, Dict
from dataclasses import dataclass, field
from datetime import datetime
from loguru import logger

from figma_to_blazor_agent.orchestrator.models import (
    AgentError,
    AgentWarning,
    ErrorCategory
)


T = TypeVar('T')


@dataclass
class RetryConfig:
    """Configuration for retry logic."""
    max_attempts: int = 3
    initial_backoff: float = 1.0
    max_backoff: float = 10.0
    exponential_base: float = 2.0
    retryable_exceptions: tuple = (Exception,)
    
    def calculate_backoff(self, attempt: int) -> float:
        """Calculate backoff time for given attempt."""
        backoff = self.initial_backoff * (self.exponential_base ** attempt)
        return min(backoff, self.max_backoff)


@dataclass
class ErrorSummary:
    """Summary of errors encountered during execution."""
    total_errors: int = 0
    total_warnings: int = 0
    errors_by_category: Dict[ErrorCategory, int] = field(default_factory=dict)
    errors_by_component: Dict[str, int] = field(default_factory=dict)
    critical_errors: List[AgentError] = field(default_factory=list)
    all_errors: List[AgentError] = field(default_factory=list)
    all_warnings: List[AgentWarning] = field(default_factory=list)
    
    def add_error(self, error: AgentError) -> None:
        """Add an error to the summary."""
        self.total_errors += 1
        self.all_errors.append(error)
        
        # Count by category
        self.errors_by_category[error.category] = \
            self.errors_by_category.get(error.category, 0) + 1
        
        # Count by component
        if error.component_name:
            self.errors_by_component[error.component_name] = \
                self.errors_by_component.get(error.component_name, 0) + 1
        
        # Track critical errors
        if error.category in [
            ErrorCategory.CONFIGURATION,
            ErrorCategory.MCP_CONNECTION
        ]:
            self.critical_errors.append(error)
    
    def add_warning(self, warning: AgentWarning) -> None:
        """Add a warning to the summary."""
        self.total_warnings += 1
        self.all_warnings.append(warning)
    
    def has_critical_errors(self) -> bool:
        """Check if there are any critical errors."""
        return len(self.critical_errors) > 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "totalErrors": self.total_errors,
            "totalWarnings": self.total_warnings,
            "errorsByCategory": {
                cat.value: count
                for cat, count in self.errors_by_category.items()
            },
            "errorsByComponent": self.errors_by_component,
            "criticalErrorCount": len(self.critical_errors),
            "hasCriticalErrors": self.has_critical_errors()
        }
    
    def __str__(self) -> str:
        """Generate formatted error summary report."""
        lines = [
            "=" * 60,
            "ERROR SUMMARY REPORT",
            "=" * 60,
            f"Total Errors: {self.total_errors}",
            f"Total Warnings: {self.total_warnings}",
            ""
        ]
        
        if self.errors_by_category:
            lines.append("Errors by Category:")
            for category, count in sorted(
                self.errors_by_category.items(),
                key=lambda x: x[1],
                reverse=True
            ):
                lines.append(f"  {category.value}: {count}")
            lines.append("")
        
        if self.errors_by_component:
            lines.append("Errors by Component:")
            for component, count in sorted(
                self.errors_by_component.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]:  # Show top 10
                lines.append(f"  {component}: {count}")
            if len(self.errors_by_component) > 10:
                lines.append(f"  ... and {len(self.errors_by_component) - 10} more")
            lines.append("")
        
        if self.critical_errors:
            lines.append(f"Critical Errors ({len(self.critical_errors)}):")
            for error in self.critical_errors[:5]:  # Show first 5
                lines.append(f"  - [{error.category.value}] {error.message}")
                if error.suggested_action:
                    lines.append(f"    Action: {error.suggested_action}")
            if len(self.critical_errors) > 5:
                lines.append(f"  ... and {len(self.critical_errors) - 5} more")
            lines.append("")
        
        if self.all_errors and not self.critical_errors:
            lines.append("Recent Errors:")
            for error in self.all_errors[-5:]:  # Show last 5
                lines.append(f"  - [{error.category.value}] {error.message}")
            lines.append("")
        
        if self.all_warnings:
            lines.append(f"Warnings ({len(self.all_warnings)}):")
            for warning in self.all_warnings[-5:]:  # Show last 5
                lines.append(f"  - {warning.message}")
            if len(self.all_warnings) > 5:
                lines.append(f"  ... and {len(self.all_warnings) - 5} more")
            lines.append("")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)


class ErrorHandler:
    """
    Centralized error handler for the agent.
    Provides error tracking, categorization, and reporting.
    """
    
    def __init__(self):
        """Initialize error handler."""
        self.error_summary = ErrorSummary()
        self._error_callbacks: List[Callable[[AgentError], None]] = []
        self._warning_callbacks: List[Callable[[AgentWarning], None]] = []
    
    def register_error_callback(
        self,
        callback: Callable[[AgentError], None]
    ) -> None:
        """Register a callback to be called when an error occurs."""
        self._error_callbacks.append(callback)
    
    def register_warning_callback(
        self,
        callback: Callable[[AgentWarning], None]
    ) -> None:
        """Register a callback to be called when a warning occurs."""
        self._warning_callbacks.append(callback)
    
    def handle_error(
        self,
        category: ErrorCategory,
        message: str,
        details: str = "",
        suggested_action: str = "",
        component_name: Optional[str] = None,
        inner_exception: Optional[Exception] = None,
        log_level: str = "error"
    ) -> AgentError:
        """
        Handle an error by logging, tracking, and notifying callbacks.
        
        Args:
            category: Error category
            message: Error message
            details: Detailed error information
            suggested_action: Suggested action to resolve the error
            component_name: Optional component name
            inner_exception: Optional inner exception
            log_level: Logging level (error, warning, critical)
            
        Returns:
            AgentError instance
        """
        error = AgentError(
            category=category,
            message=message,
            details=details,
            suggested_action=suggested_action,
            component_name=component_name,
            inner_exception=inner_exception,
            timestamp=datetime.now()
        )
        
        # Add to summary
        self.error_summary.add_error(error)
        
        # Log the error
        log_message = f"[{category.value}] {message}"
        if component_name:
            log_message = f"[{component_name}] {log_message}"
        
        if log_level == "critical":
            logger.critical(log_message)
        elif log_level == "warning":
            logger.warning(log_message)
        else:
            logger.error(log_message)
        
        if details:
            logger.debug(f"Error details: {details}")
        if suggested_action:
            logger.info(f"Suggested action: {suggested_action}")
        if inner_exception:
            logger.debug(f"Inner exception: {str(inner_exception)}")
        
        # Notify callbacks
        for callback in self._error_callbacks:
            try:
                callback(error)
            except Exception as e:
                logger.warning(f"Error callback failed: {str(e)}")
        
        return error
    
    def handle_warning(
        self,
        message: str,
        details: Optional[str] = None,
        component_name: Optional[str] = None
    ) -> AgentWarning:
        """
        Handle a warning by logging, tracking, and notifying callbacks.
        
        Args:
            message: Warning message
            details: Optional detailed information
            component_name: Optional component name
            
        Returns:
            AgentWarning instance
        """
        warning = AgentWarning(
            message=message,
            details=details,
            component_name=component_name,
            timestamp=datetime.now()
        )
        
        # Add to summary
        self.error_summary.add_warning(warning)
        
        # Log the warning
        log_message = message
        if component_name:
            log_message = f"[{component_name}] {log_message}"
        
        logger.warning(log_message)
        
        if details:
            logger.debug(f"Warning details: {details}")
        
        # Notify callbacks
        for callback in self._warning_callbacks:
            try:
                callback(warning)
            except Exception as e:
                logger.warning(f"Warning callback failed: {str(e)}")
        
        return warning
    
    def get_summary(self) -> ErrorSummary:
        """Get the current error summary."""
        return self.error_summary
    
    def reset(self) -> None:
        """Reset error tracking."""
        self.error_summary = ErrorSummary()
    
    def generate_report(self) -> str:
        """Generate a formatted error report."""
        return str(self.error_summary)


def with_retry(
    config: Optional[RetryConfig] = None,
    error_handler: Optional[ErrorHandler] = None,
    error_category: ErrorCategory = ErrorCategory.GENERATION,
    component_name: Optional[str] = None
):
    """
    Decorator to add retry logic with exponential backoff to async functions.
    
    Args:
        config: Retry configuration
        error_handler: Optional error handler for tracking
        error_category: Error category for tracking
        component_name: Optional component name for tracking
        
    Example:
        @with_retry(RetryConfig(max_attempts=3))
        async def my_function():
            # Function that might fail
            pass
    """
    if config is None:
        config = RetryConfig()
    
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            
            for attempt in range(config.max_attempts):
                try:
                    logger.debug(
                        f"Attempt {attempt + 1}/{config.max_attempts} for {func.__name__}"
                    )
                    result = await func(*args, **kwargs)
                    
                    # Success - log if this wasn't the first attempt
                    if attempt > 0:
                        logger.info(
                            f"{func.__name__} succeeded on attempt {attempt + 1}"
                        )
                    
                    return result
                    
                except config.retryable_exceptions as e:
                    last_exception = e
                    
                    # Log the failure
                    logger.warning(
                        f"{func.__name__} failed on attempt {attempt + 1}: {str(e)}"
                    )
                    
                    # If this was the last attempt, don't wait
                    if attempt >= config.max_attempts - 1:
                        break
                    
                    # Calculate backoff and wait
                    backoff = config.calculate_backoff(attempt)
                    logger.debug(f"Waiting {backoff:.2f}s before retry")
                    await asyncio.sleep(backoff)
            
            # All attempts failed
            error_msg = (
                f"{func.__name__} failed after {config.max_attempts} attempts: "
                f"{str(last_exception)}"
            )
            logger.error(error_msg)
            
            # Track error if handler provided
            if error_handler:
                error_handler.handle_error(
                    category=error_category,
                    message=f"Operation failed after {config.max_attempts} retries",
                    details=error_msg,
                    suggested_action="Check logs and verify configuration",
                    component_name=component_name,
                    inner_exception=last_exception
                )
            
            # Re-raise the last exception
            raise last_exception
        
        return wrapper
    return decorator


async def with_graceful_degradation(
    func: Callable[..., T],
    fallback_value: T,
    error_handler: Optional[ErrorHandler] = None,
    error_category: ErrorCategory = ErrorCategory.GENERATION,
    component_name: Optional[str] = None,
    *args,
    **kwargs
) -> T:
    """
    Execute a function with graceful degradation.
    If the function fails, return a fallback value instead of raising.
    
    Args:
        func: Async function to execute
        fallback_value: Value to return if function fails
        error_handler: Optional error handler for tracking
        error_category: Error category for tracking
        component_name: Optional component name for tracking
        *args: Arguments to pass to function
        **kwargs: Keyword arguments to pass to function
        
    Returns:
        Function result or fallback value
    """
    try:
        return await func(*args, **kwargs)
    except Exception as e:
        logger.warning(
            f"Function {func.__name__} failed, using fallback value: {str(e)}"
        )
        
        # Track error if handler provided
        if error_handler:
            error_handler.handle_error(
                category=error_category,
                message=f"Operation failed, using fallback",
                details=str(e),
                suggested_action="Review logs for details",
                component_name=component_name,
                inner_exception=e,
                log_level="warning"
            )
        
        return fallback_value


def categorize_exception(exception: Exception) -> ErrorCategory:
    """
    Categorize an exception into an ErrorCategory.
    
    Args:
        exception: Exception to categorize
        
    Returns:
        ErrorCategory
    """
    exception_name = type(exception).__name__
    exception_msg = str(exception).lower()
    
    # Check for specific exception types
    if "mcp" in exception_name.lower() or "connection" in exception_msg:
        return ErrorCategory.MCP_CONNECTION
    elif "config" in exception_name.lower() or "configuration" in exception_msg:
        return ErrorCategory.CONFIGURATION
    elif "extraction" in exception_name.lower() or "figma" in exception_msg:
        return ErrorCategory.EXTRACTION
    elif "mapping" in exception_name.lower():
        return ErrorCategory.MAPPING
    elif "generation" in exception_name.lower() or "llm" in exception_msg:
        return ErrorCategory.GENERATION
    elif "validation" in exception_name.lower() or "compile" in exception_msg:
        return ErrorCategory.VALIDATION
    elif "file" in exception_msg or "io" in exception_msg or "permission" in exception_msg:
        return ErrorCategory.FILE_IO
    else:
        return ErrorCategory.GENERATION  # Default category
