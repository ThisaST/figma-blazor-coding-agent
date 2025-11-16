"""Data models for validation."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime


class ValidationErrorSeverity(str, Enum):
    """Severity levels for validation errors."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ValidationErrorCategory(str, Enum):
    """Categories of validation errors."""
    COMPILATION = "compilation"
    DESIGN_MISMATCH = "design_mismatch"
    MISSING_PROPERTY = "missing_property"
    STYLE_MISMATCH = "style_mismatch"
    SYNTAX = "syntax"
    STRUCTURE = "structure"


@dataclass
class ValidationError:
    """Represents a validation error or warning."""
    category: ValidationErrorCategory
    severity: ValidationErrorSeverity
    message: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    details: Optional[str] = None
    suggested_fix: Optional[str] = None
    
    def __str__(self) -> str:
        """String representation of validation error."""
        location = ""
        if self.file_path:
            location = f"{self.file_path}"
            if self.line_number:
                location += f":{self.line_number}"
                if self.column_number:
                    location += f":{self.column_number}"
            location += " - "
        
        return f"[{self.severity.value.upper()}] {location}{self.message}"


@dataclass
class ValidationWarning:
    """Represents a validation warning."""
    message: str
    component_name: Optional[str] = None
    details: Optional[str] = None
    
    def __str__(self) -> str:
        """String representation of validation warning."""
        prefix = f"[{self.component_name}] " if self.component_name else ""
        return f"{prefix}{self.message}"


@dataclass
class CompilationError:
    """Represents a compilation error from dotnet build."""
    file_path: str
    line_number: int
    column_number: int
    error_code: str
    message: str
    severity: str  # "error" or "warning"
    
    def __str__(self) -> str:
        """String representation of compilation error."""
        return f"{self.file_path}({self.line_number},{self.column_number}): {self.severity} {self.error_code}: {self.message}"


@dataclass
class CompilationResult:
    """Result of compilation check."""
    success: bool
    exit_code: int
    stdout: str
    stderr: str
    errors: List[CompilationError] = field(default_factory=list)
    warnings: List[CompilationError] = field(default_factory=list)
    build_time: Optional[float] = None
    
    @property
    def has_errors(self) -> bool:
        """Check if there are compilation errors."""
        return len(self.errors) > 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if there are compilation warnings."""
        return len(self.warnings) > 0
    
    def __str__(self) -> str:
        """String representation of compilation result."""
        status = "SUCCESS" if self.success else "FAILED"
        lines = [
            f"=== Compilation Result: {status} ===",
            f"Exit Code: {self.exit_code}",
            f"Errors: {len(self.errors)}",
            f"Warnings: {len(self.warnings)}",
        ]
        
        if self.build_time:
            lines.append(f"Build Time: {self.build_time:.2f}s")
        
        if self.errors:
            lines.append("\nErrors:")
            for error in self.errors:
                lines.append(f"  {error}")
        
        if self.warnings:
            lines.append("\nWarnings:")
            for warning in self.warnings:
                lines.append(f"  {warning}")
        
        return "\n".join(lines)


@dataclass
class DesignDiscrepancy:
    """Represents a discrepancy between generated code and design specs."""
    component_name: str
    property_name: str
    expected_value: Any
    actual_value: Any
    discrepancy_type: str  # "missing", "mismatch", "extra"
    severity: ValidationErrorSeverity = ValidationErrorSeverity.WARNING
    details: Optional[str] = None
    
    def __str__(self) -> str:
        """String representation of design discrepancy."""
        if self.discrepancy_type == "missing":
            return f"{self.component_name}.{self.property_name}: Missing (expected: {self.expected_value})"
        elif self.discrepancy_type == "mismatch":
            return f"{self.component_name}.{self.property_name}: Mismatch (expected: {self.expected_value}, actual: {self.actual_value})"
        elif self.discrepancy_type == "extra":
            return f"{self.component_name}.{self.property_name}: Extra property not in design (value: {self.actual_value})"
        return f"{self.component_name}.{self.property_name}: {self.discrepancy_type}"


@dataclass
class ComponentValidationResult:
    """Validation result for a single component."""
    component_name: str
    is_valid: bool
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationWarning] = field(default_factory=list)
    design_discrepancies: List[DesignDiscrepancy] = field(default_factory=list)
    compilation_result: Optional[CompilationResult] = None
    
    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0
    
    @property
    def has_discrepancies(self) -> bool:
        """Check if there are design discrepancies."""
        return len(self.design_discrepancies) > 0
    
    def add_error(
        self,
        category: ValidationErrorCategory,
        message: str,
        severity: ValidationErrorSeverity = ValidationErrorSeverity.ERROR,
        **kwargs
    ) -> None:
        """Add a validation error."""
        error = ValidationError(
            category=category,
            severity=severity,
            message=message,
            **kwargs
        )
        self.errors.append(error)
        if severity == ValidationErrorSeverity.ERROR:
            self.is_valid = False
    
    def add_warning(self, message: str, **kwargs) -> None:
        """Add a validation warning."""
        warning = ValidationWarning(
            message=message,
            component_name=self.component_name,
            **kwargs
        )
        self.warnings.append(warning)
    
    def add_discrepancy(self, discrepancy: DesignDiscrepancy) -> None:
        """Add a design discrepancy."""
        self.design_discrepancies.append(discrepancy)
        if discrepancy.severity == ValidationErrorSeverity.ERROR:
            self.is_valid = False


@dataclass
class ValidationReport:
    """Comprehensive validation report for all components."""
    is_valid: bool
    validated_at: datetime
    component_results: List[ComponentValidationResult] = field(default_factory=list)
    compilation_result: Optional[CompilationResult] = None
    summary: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Initialize summary after creation."""
        if not self.summary:
            self._update_summary()
    
    def add_component_result(self, result: ComponentValidationResult) -> None:
        """Add a component validation result."""
        self.component_results.append(result)
        if not result.is_valid:
            self.is_valid = False
        self._update_summary()
    
    def _update_summary(self) -> None:
        """Update the validation summary."""
        total_components = len(self.component_results)
        valid_components = sum(1 for r in self.component_results if r.is_valid)
        invalid_components = total_components - valid_components
        
        total_errors = sum(len(r.errors) for r in self.component_results)
        total_warnings = sum(len(r.warnings) for r in self.component_results)
        total_discrepancies = sum(len(r.design_discrepancies) for r in self.component_results)
        
        self.summary = {
            "total_components": total_components,
            "valid_components": valid_components,
            "invalid_components": invalid_components,
            "total_errors": total_errors,
            "total_warnings": total_warnings,
            "total_discrepancies": total_discrepancies,
            "compilation_success": self.compilation_result.success if self.compilation_result else None,
            "validation_rate": (valid_components / total_components * 100) if total_components > 0 else 0
        }
    
    def get_all_errors(self) -> List[ValidationError]:
        """Get all validation errors across all components."""
        errors = []
        for result in self.component_results:
            errors.extend(result.errors)
        return errors
    
    def get_all_warnings(self) -> List[ValidationWarning]:
        """Get all validation warnings across all components."""
        warnings = []
        for result in self.component_results:
            warnings.extend(result.warnings)
        return warnings
    
    def get_all_discrepancies(self) -> List[DesignDiscrepancy]:
        """Get all design discrepancies across all components."""
        discrepancies = []
        for result in self.component_results:
            discrepancies.extend(result.design_discrepancies)
        return discrepancies
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "isValid": self.is_valid,
            "validatedAt": self.validated_at.isoformat(),
            "summary": self.summary,
            "componentResults": [
                {
                    "componentName": r.component_name,
                    "isValid": r.is_valid,
                    "errorCount": len(r.errors),
                    "warningCount": len(r.warnings),
                    "discrepancyCount": len(r.design_discrepancies),
                    "errors": [str(e) for e in r.errors],
                    "warnings": [str(w) for w in r.warnings],
                    "discrepancies": [str(d) for d in r.design_discrepancies]
                }
                for r in self.component_results
            ],
            "compilationResult": {
                "success": self.compilation_result.success,
                "errorCount": len(self.compilation_result.errors),
                "warningCount": len(self.compilation_result.warnings),
                "errors": [str(e) for e in self.compilation_result.errors],
                "warnings": [str(w) for w in self.compilation_result.warnings]
            } if self.compilation_result else None
        }
    
    def __str__(self) -> str:
        """String representation of validation report."""
        lines = [
            "=" * 60,
            "VALIDATION REPORT",
            "=" * 60,
            f"Validated At: {self.validated_at.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Overall Status: {'VALID' if self.is_valid else 'INVALID'}",
            "",
            "Summary:",
            f"  Total Components: {self.summary['total_components']}",
            f"  Valid: {self.summary['valid_components']}",
            f"  Invalid: {self.summary['invalid_components']}",
            f"  Validation Rate: {self.summary['validation_rate']:.1f}%",
            f"  Total Errors: {self.summary['total_errors']}",
            f"  Total Warnings: {self.summary['total_warnings']}",
            f"  Total Discrepancies: {self.summary['total_discrepancies']}",
            ""
        ]
        
        if self.compilation_result:
            lines.append("Compilation:")
            lines.append(f"  Status: {'SUCCESS' if self.compilation_result.success else 'FAILED'}")
            lines.append(f"  Errors: {len(self.compilation_result.errors)}")
            lines.append(f"  Warnings: {len(self.compilation_result.warnings)}")
            lines.append("")
        
        # Show component details
        if self.component_results:
            lines.append("Component Details:")
            for result in self.component_results:
                status = "✓" if result.is_valid else "✗"
                lines.append(f"  {status} {result.component_name}")
                if result.errors:
                    for error in result.errors:
                        lines.append(f"      ERROR: {error.message}")
                if result.warnings:
                    for warning in result.warnings:
                        lines.append(f"      WARNING: {warning.message}")
                if result.design_discrepancies:
                    for disc in result.design_discrepancies:
                        lines.append(f"      DISCREPANCY: {disc}")
            lines.append("")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)
