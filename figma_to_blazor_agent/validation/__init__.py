"""
Validation module

Handles validation of generated code against design specifications.
"""

from figma_to_blazor_agent.validation.validator import Validator
from figma_to_blazor_agent.validation.models import (
    ValidationReport,
    ComponentValidationResult,
    ValidationError,
    ValidationWarning,
    ValidationErrorCategory,
    ValidationErrorSeverity,
    CompilationResult,
    CompilationError,
    DesignDiscrepancy
)

__all__ = [
    "Validator",
    "ValidationReport",
    "ComponentValidationResult",
    "ValidationError",
    "ValidationWarning",
    "ValidationErrorCategory",
    "ValidationErrorSeverity",
    "CompilationResult",
    "CompilationError",
    "DesignDiscrepancy"
]
