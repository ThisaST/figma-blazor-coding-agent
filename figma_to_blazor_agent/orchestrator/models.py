"""Data models for agent orchestrator."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime


class ExecutionMode(str, Enum):
    """Execution modes for the agent."""
    FULL = "full"
    EXTRACT_ONLY = "extract_only"
    GENERATE_ONLY = "generate_only"
    VALIDATE_ONLY = "validate_only"


class ErrorCategory(str, Enum):
    """Categories of agent errors."""
    CONFIGURATION = "configuration"
    MCP_CONNECTION = "mcp_connection"
    EXTRACTION = "extraction"
    MAPPING = "mapping"
    GENERATION = "generation"
    VALIDATION = "validation"
    LLM_ERROR = "llm_error"
    FILE_IO = "file_io"


@dataclass
class AgentError:
    """Represents an error that occurred during agent execution."""
    category: ErrorCategory
    message: str
    details: str
    suggested_action: str
    component_name: Optional[str] = None
    inner_exception: Optional[Exception] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    def __str__(self) -> str:
        """String representation of agent error."""
        prefix = f"[{self.component_name}] " if self.component_name else ""
        return f"{prefix}[{self.category.value}] {self.message}"


@dataclass
class AgentWarning:
    """Represents a warning during agent execution."""
    message: str
    details: Optional[str] = None
    component_name: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    def __str__(self) -> str:
        """String representation of agent warning."""
        prefix = f"[{self.component_name}] " if self.component_name else ""
        return f"{prefix}{self.message}"


@dataclass
class AgentOptions:
    """Options for agent execution."""
    figma_file_id: str
    config_path: str
    interactive_mode: bool = False
    dry_run: bool = False
    component_filter: Optional[List[str]] = None
    execution_mode: ExecutionMode = ExecutionMode.FULL
    use_cache: bool = True
    check_compilation: bool = True
    continue_on_error: bool = True
    max_concurrent: int = 1


@dataclass
class ProgressUpdate:
    """Progress update during execution."""
    stage: str
    current: int
    total: int
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def percentage(self) -> float:
        """Calculate completion percentage."""
        if self.total == 0:
            return 0.0
        return (self.current / self.total) * 100


@dataclass
class AgentResult:
    """Result of agent execution."""
    success: bool
    execution_mode: ExecutionMode
    started_at: datetime
    completed_at: datetime
    generated_files: List[str] = field(default_factory=list)
    modified_files: List[str] = field(default_factory=list)
    errors: List[AgentError] = field(default_factory=list)
    warnings: List[AgentWarning] = field(default_factory=list)
    validation_report: Optional[Any] = None  # ValidationReport
    llm_usage: Dict[str, int] = field(default_factory=dict)
    design_data_path: Optional[str] = None
    mapping_report: Optional[Any] = None  # MappingReport
    output_summary: Optional[Dict[str, Any]] = None
    
    @property
    def duration(self) -> float:
        """Calculate execution duration in seconds."""
        return (self.completed_at - self.started_at).total_seconds()
    
    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0
    
    def add_error(
        self,
        category: ErrorCategory,
        message: str,
        details: str = "",
        suggested_action: str = "",
        component_name: Optional[str] = None,
        inner_exception: Optional[Exception] = None
    ) -> None:
        """Add an error to the result."""
        error = AgentError(
            category=category,
            message=message,
            details=details,
            suggested_action=suggested_action,
            component_name=component_name,
            inner_exception=inner_exception
        )
        self.errors.append(error)
        self.success = False
    
    def add_warning(
        self,
        message: str,
        details: Optional[str] = None,
        component_name: Optional[str] = None
    ) -> None:
        """Add a warning to the result."""
        warning = AgentWarning(
            message=message,
            details=details,
            component_name=component_name
        )
        self.warnings.append(warning)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "success": self.success,
            "executionMode": self.execution_mode.value,
            "startedAt": self.started_at.isoformat(),
            "completedAt": self.completed_at.isoformat(),
            "duration": self.duration,
            "generatedFiles": self.generated_files,
            "modifiedFiles": self.modified_files,
            "errors": [
                {
                    "category": e.category.value,
                    "message": e.message,
                    "details": e.details,
                    "suggestedAction": e.suggested_action,
                    "componentName": e.component_name
                }
                for e in self.errors
            ],
            "warnings": [
                {
                    "message": w.message,
                    "details": w.details,
                    "componentName": w.component_name
                }
                for w in self.warnings
            ],
            "llmUsage": self.llm_usage,
            "designDataPath": self.design_data_path,
            "outputSummary": self.output_summary,
            "validationReport": self.validation_report.to_dict() if self.validation_report else None
        }
    
    def __str__(self) -> str:
        """String representation of agent result."""
        lines = [
            "=" * 60,
            "AGENT EXECUTION RESULT",
            "=" * 60,
            f"Status: {'SUCCESS' if self.success else 'FAILED'}",
            f"Mode: {self.execution_mode.value}",
            f"Duration: {self.duration:.2f}s",
            f"Started: {self.started_at.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Completed: {self.completed_at.strftime('%Y-%m-%d %H:%M:%S')}",
            ""
        ]
        
        if self.generated_files:
            lines.append(f"Generated Files: {len(self.generated_files)}")
            for file in self.generated_files[:5]:  # Show first 5
                lines.append(f"  - {file}")
            if len(self.generated_files) > 5:
                lines.append(f"  ... and {len(self.generated_files) - 5} more")
            lines.append("")
        
        if self.modified_files:
            lines.append(f"Modified Files: {len(self.modified_files)}")
            for file in self.modified_files[:5]:  # Show first 5
                lines.append(f"  - {file}")
            if len(self.modified_files) > 5:
                lines.append(f"  ... and {len(self.modified_files) - 5} more")
            lines.append("")
        
        if self.llm_usage:
            lines.append("LLM Usage:")
            for key, value in self.llm_usage.items():
                lines.append(f"  {key}: {value}")
            lines.append("")
        
        if self.errors:
            lines.append(f"Errors: {len(self.errors)}")
            for error in self.errors[:5]:  # Show first 5
                lines.append(f"  - {error}")
            if len(self.errors) > 5:
                lines.append(f"  ... and {len(self.errors) - 5} more")
            lines.append("")
        
        if self.warnings:
            lines.append(f"Warnings: {len(self.warnings)}")
            for warning in self.warnings[:5]:  # Show first 5
                lines.append(f"  - {warning}")
            if len(self.warnings) > 5:
                lines.append(f"  ... and {len(self.warnings) - 5} more")
            lines.append("")
        
        if self.output_summary:
            lines.append("Output Summary:")
            for key, value in self.output_summary.items():
                if key != "errors":  # Don't duplicate errors
                    lines.append(f"  {key}: {value}")
            lines.append("")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)
