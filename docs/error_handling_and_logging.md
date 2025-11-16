# Error Handling and Logging

This document describes the error handling and logging capabilities of the Figma-to-Blazor Agent.

## Error Handling

### Error Handler

The `ErrorHandler` class provides centralized error tracking and reporting:

```python
from figma_to_blazor_agent.utils import ErrorHandler, ErrorCategory

# Create error handler
error_handler = ErrorHandler()

# Handle an error
error_handler.handle_error(
    category=ErrorCategory.GENERATION,
    message="Failed to generate component",
    details="LLM returned invalid response",
    suggested_action="Retry with different prompt",
    component_name="Button"
)

# Get error summary
summary = error_handler.get_summary()
print(f"Total errors: {summary.total_errors}")
print(f"Total warnings: {summary.total_warnings}")

# Generate report
report = error_handler.generate_report()
print(report)
```

### Retry Logic

Use the `@with_retry` decorator to add automatic retry with exponential backoff:

```python
from figma_to_blazor_agent.utils import with_retry, RetryConfig

@with_retry(RetryConfig(max_attempts=3, initial_backoff=1.0))
async def fetch_data():
    # This function will be retried up to 3 times
    # with exponential backoff (1s, 2s, 4s)
    return await some_api_call()
```

### Graceful Degradation

Use `with_graceful_degradation` to provide fallback values:

```python
from figma_to_blazor_agent.utils import with_graceful_degradation

result = await with_graceful_degradation(
    func=risky_operation,
    fallback_value=default_value,
    error_handler=error_handler,
    error_category=ErrorCategory.EXTRACTION
)
```

### Error Categories

Errors are categorized for better tracking and reporting:

- `CONFIGURATION`: Configuration errors
- `MCP_CONNECTION`: MCP connection failures
- `EXTRACTION`: Design extraction errors
- `MAPPING`: Component mapping errors
- `GENERATION`: Code generation errors
- `VALIDATION`: Validation errors
- `LLM_ERROR`: LLM-specific errors
- `FILE_IO`: File I/O errors

### Error Summary Report

The error handler generates comprehensive reports:

```
============================================================
ERROR SUMMARY REPORT
============================================================
Total Errors: 5
Total Warnings: 2

Errors by Category:
  generation: 3
  mapping: 2

Errors by Component:
  Button: 2
  Input: 1
  Card: 2

Critical Errors (1):
  - [mcp_connection] Failed to connect to MCP server
    Action: Verify MCP server is running and accessible

============================================================
```

## Logging

### Setup Logging

Configure logging with various options:

```python
from figma_to_blazor_agent.utils import setup_logging

# Basic setup
setup_logging(log_level="INFO")

# Advanced setup with all options
setup_logging(
    log_level="DEBUG",
    log_file="logs/agent.log",
    enable_console=True,
    enable_file=True,
    enable_json_logs=True,      # JSON structured logs
    enable_debug_file=True,     # Separate debug log
    rotation="10 MB",           # Rotate at 10MB
    retention="7 days",         # Keep logs for 7 days
    compression="zip"           # Compress rotated logs
)
```

### CLI Logging Options

The CLI provides several logging options:

```bash
# Verbose logging
figma-to-blazor run --figma-file abc123 --verbose

# Debug logging with separate debug file
figma-to-blazor run --figma-file abc123 --debug

# JSON structured logging
figma-to-blazor run --figma-file abc123 --json-logs

# Custom log file
figma-to-blazor run --figma-file abc123 --log-file my-logs/agent.log
```

### Structured Logging

Use structured logging helpers for consistent context:

```python
from figma_to_blazor_agent.utils import (
    log_operation_start,
    log_operation_complete,
    log_operation_failed,
    log_component_processing,
    log_metrics
)

# Log operation lifecycle
log_operation_start("extraction", {"file_id": "abc123"})
# ... do work ...
log_operation_complete("extraction", duration=5.2, {"components": 10})

# Log component processing
log_component_processing(
    component_name="Button",
    stage="generation",
    status="completed",
    details={"tokens_used": 1500}
)

# Log metrics
log_metrics(
    metric_name="generation_time",
    value=2.5,
    unit="seconds",
    tags={"component": "Button"}
)
```

### Structured Logger Class

Use the `StructuredLogger` for consistent context across multiple log calls:

```python
from figma_to_blazor_agent.utils import StructuredLogger

# Create logger with base context
logger = StructuredLogger({"component": "Button", "stage": "generation"})

# All logs will include the base context
logger.info("Starting generation")
logger.debug("Building prompt", prompt_length=1500)
logger.error("Generation failed", error="Invalid response")

# Create child logger with additional context
child_logger = logger.bind(attempt=2)
child_logger.info("Retrying generation")
```

### Log Files

The agent creates several log files:

- `logs/agent.log` - Main log file with INFO and above
- `logs/agent_debug.log` - Debug log with all DEBUG messages (if enabled)
- `logs/agent.json` - JSON structured logs for machine parsing (if enabled)

All log files support:
- **Rotation**: Automatically rotate when reaching size limit
- **Retention**: Automatically delete old logs after retention period
- **Compression**: Compress rotated logs to save space

### Log Format

Console logs are colored for readability:

```
2024-01-15 10:30:45 | INFO     | orchestrator:execute:123 - Starting agent execution
2024-01-15 10:30:46 | DEBUG    | extractor:extract_design_data:45 - Fetching file metadata
2024-01-15 10:30:47 | WARNING  | mapper:map_components:78 - Component not found in mapping rules
2024-01-15 10:30:48 | ERROR    | generator:generate_component:156 - LLM generation failed
```

File logs include milliseconds and are not colored:

```
2024-01-15 10:30:45.123 | INFO     | orchestrator:execute:123 | Starting agent execution
```

JSON logs are structured for machine parsing:

```json
{
  "text": "Starting agent execution",
  "record": {
    "elapsed": {"repr": "0:00:00.123456", "seconds": 0.123456},
    "level": {"name": "INFO", "no": 20},
    "time": {"repr": "2024-01-15 10:30:45.123", "timestamp": 1705318245.123},
    "message": "Starting agent execution",
    "name": "orchestrator",
    "function": "execute",
    "line": 123
  }
}
```

## Best Practices

### 1. Use Error Handler in Orchestrator

Always use the error handler in the orchestrator to track all errors:

```python
orchestrator = AgentOrchestrator(
    config=config,
    error_handler=error_handler
)
```

### 2. Log Operation Boundaries

Log the start and completion of major operations:

```python
log_operation_start("extraction", {"file_id": file_id})
try:
    result = await extract_data(file_id)
    log_operation_complete("extraction", duration, {"components": len(result)})
except Exception as e:
    log_operation_failed("extraction", e)
    raise
```

### 3. Use Appropriate Log Levels

- `DEBUG`: Detailed information for troubleshooting
- `INFO`: General informational messages
- `WARNING`: Warning messages for non-critical issues
- `ERROR`: Error messages for failures
- `CRITICAL`: Critical errors that require immediate attention

### 4. Include Context in Logs

Always include relevant context in log messages:

```python
logger.info(
    f"Generated component: {component_name}",
    extra={
        "component": component_name,
        "tokens_used": tokens,
        "duration": duration
    }
)
```

### 5. Generate Error Reports

At the end of execution, generate and log error reports:

```python
if error_handler.get_summary().total_errors > 0:
    report = error_handler.generate_report()
    logger.info("\n" + report)
```

## Monitoring and Debugging

### View Logs in Real-Time

```bash
# Follow main log
tail -f logs/agent.log

# Follow debug log
tail -f logs/agent_debug.log

# Search for errors
grep ERROR logs/agent.log

# Search for specific component
grep "Button" logs/agent.log
```

### Parse JSON Logs

JSON logs can be parsed with tools like `jq`:

```bash
# Extract all error messages
cat logs/agent.json | jq 'select(.record.level.name == "ERROR") | .message'

# Count errors by component
cat logs/agent.json | jq -r '.record.extra.component' | sort | uniq -c

# Get metrics
cat logs/agent.json | jq 'select(.record.extra.metric) | .record.extra'
```

### Error Analysis

Use the error summary to identify patterns:

```python
summary = error_handler.get_summary()

# Find most problematic components
for component, count in summary.errors_by_component.items():
    if count > 3:
        print(f"Component {component} has {count} errors")

# Check for critical errors
if summary.has_critical_errors():
    print("Critical errors detected!")
    for error in summary.critical_errors:
        print(f"  - {error.message}")
        print(f"    Action: {error.suggested_action}")
```
