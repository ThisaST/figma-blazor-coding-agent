"""Validator for generated Blazor components."""

import logging
import re
import subprocess
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime
import time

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
from figma_to_blazor_agent.generation.output_handler import GeneratedCode
from figma_to_blazor_agent.extraction.models import DesignData, FigmaComponent
from figma_to_blazor_agent.mapping.models import ComponentMapping


logger = logging.getLogger(__name__)


class Validator:
    """Validates generated Blazor components against design specifications."""
    
    def __init__(
        self,
        project_path: Optional[str] = None,
        dotnet_command: str = "dotnet",
        strict_mode: bool = False
    ):
        """Initialize validator.
        
        Args:
            project_path: Path to Blazor project for compilation checking
            dotnet_command: Command to run dotnet CLI
            strict_mode: If True, warnings are treated as errors
        """
        self.project_path = Path(project_path) if project_path else None
        self.dotnet_command = dotnet_command
        self.strict_mode = strict_mode
        logger.info(f"Validator initialized (strict_mode={strict_mode})")
    
    async def validate_generated_code(
        self,
        generated_codes: List[GeneratedCode],
        design_data: DesignData,
        component_mappings: Optional[List[ComponentMapping]] = None,
        check_compilation: bool = True
    ) -> ValidationReport:
        """Validate generated code against design specifications.
        
        Args:
            generated_codes: List of generated code to validate
            design_data: Original design data from Figma
            component_mappings: Optional component mappings for validation
            check_compilation: Whether to check compilation
            
        Returns:
            ValidationReport with validation results
        """
        logger.info(f"Starting validation of {len(generated_codes)} components")
        
        report = ValidationReport(
            is_valid=True,
            validated_at=datetime.now()
        )
        
        # Validate each component
        for generated_code in generated_codes:
            component_result = await self._validate_component(
                generated_code=generated_code,
                design_data=design_data,
                component_mappings=component_mappings
            )
            report.add_component_result(component_result)
        
        # Check compilation if enabled and project path is set
        if check_compilation and self.project_path:
            logger.info("Running compilation check")
            compilation_result = await self.validate_compilation(
                file_paths=[gc.file_path for gc in generated_codes if gc.file_path]
            )
            report.compilation_result = compilation_result
            
            # Add compilation errors to report validity
            if not compilation_result.success:
                report.is_valid = False
        
        logger.info(
            f"Validation completed: {report.summary['valid_components']}/{report.summary['total_components']} valid"
        )
        
        return report
    
    async def _validate_component(
        self,
        generated_code: GeneratedCode,
        design_data: DesignData,
        component_mappings: Optional[List[ComponentMapping]] = None
    ) -> ComponentValidationResult:
        """Validate a single component.
        
        Args:
            generated_code: Generated code to validate
            design_data: Design data
            component_mappings: Component mappings
            
        Returns:
            ComponentValidationResult
        """
        result = ComponentValidationResult(
            component_name=generated_code.component_name,
            is_valid=True
        )
        
        # Find corresponding Figma component
        figma_component = self._find_figma_component(
            component_name=generated_code.component_name,
            design_data=design_data
        )
        
        if not figma_component:
            result.add_warning(
                f"No matching Figma component found for {generated_code.component_name}"
            )
        
        # Validate Razor code syntax
        if generated_code.razor_code:
            await self._validate_razor_syntax(generated_code.razor_code, result)
        else:
            result.add_error(
                category=ValidationErrorCategory.STRUCTURE,
                message="Missing Razor code"
            )
        
        # Validate code-behind syntax if present
        if generated_code.code_behind:
            await self._validate_csharp_syntax(generated_code.code_behind, result)
        
        # Validate stylesheet syntax if present
        if generated_code.stylesheet:
            await self._validate_stylesheet_syntax(generated_code.stylesheet, result)
        
        # Compare with design if Figma component found
        if figma_component:
            discrepancies = await self.compare_with_design(
                generated_code=generated_code,
                figma_component=figma_component,
                component_mappings=component_mappings
            )
            for discrepancy in discrepancies:
                result.add_discrepancy(discrepancy)
        
        return result
    
    async def validate_compilation(
        self,
        file_paths: Optional[List[str]] = None
    ) -> CompilationResult:
        """Validate that code compiles using dotnet build.
        
        Args:
            file_paths: Optional list of specific files to check (not used directly,
                       but logged for context)
            
        Returns:
            CompilationResult with compilation status and errors
        """
        if not self.project_path:
            logger.warning("No project path set, skipping compilation check")
            return CompilationResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr="No project path configured"
            )
        
        if not self.project_path.exists():
            logger.error(f"Project path does not exist: {self.project_path}")
            return CompilationResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=f"Project path does not exist: {self.project_path}"
            )
        
        logger.info(f"Running dotnet build in {self.project_path}")
        if file_paths:
            logger.debug(f"Checking files: {file_paths}")
        
        start_time = time.time()
        
        try:
            # Run dotnet build
            process = await asyncio.create_subprocess_exec(
                self.dotnet_command,
                "build",
                "--no-restore",
                cwd=str(self.project_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            build_time = time.time() - start_time
            
            stdout_str = stdout.decode('utf-8') if stdout else ""
            stderr_str = stderr.decode('utf-8') if stderr else ""
            
            # Parse build output for errors and warnings
            errors, warnings = self._parse_build_output(stdout_str + stderr_str)
            
            result = CompilationResult(
                success=process.returncode == 0 and len(errors) == 0,
                exit_code=process.returncode,
                stdout=stdout_str,
                stderr=stderr_str,
                errors=errors,
                warnings=warnings,
                build_time=build_time
            )
            
            if result.success:
                logger.info(f"Compilation successful ({build_time:.2f}s)")
            else:
                logger.error(
                    f"Compilation failed with {len(errors)} errors, "
                    f"{len(warnings)} warnings ({build_time:.2f}s)"
                )
            
            return result
            
        except FileNotFoundError:
            error_msg = f"dotnet command not found: {self.dotnet_command}"
            logger.error(error_msg)
            return CompilationResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=error_msg
            )
        except Exception as e:
            error_msg = f"Compilation check failed: {str(e)}"
            logger.error(error_msg)
            return CompilationResult(
                success=False,
                exit_code=-1,
                stdout="",
                stderr=error_msg
            )
    
    def _parse_build_output(self, output: str) -> tuple[List[CompilationError], List[CompilationError]]:
        """Parse dotnet build output to extract errors and warnings.
        
        Args:
            output: Build output text
            
        Returns:
            Tuple of (errors, warnings)
        """
        errors = []
        warnings = []
        
        # Pattern for MSBuild error/warning format:
        # path/to/file.cs(line,col): error CS1234: message
        # or
        # path/to/file.cs(line,col): warning CS1234: message
        pattern = r'(.+?)\((\d+),(\d+)\):\s+(error|warning)\s+(\w+):\s+(.+?)(?:\n|$)'
        
        for match in re.finditer(pattern, output, re.MULTILINE):
            file_path = match.group(1).strip()
            line_number = int(match.group(2))
            column_number = int(match.group(3))
            severity = match.group(4).lower()
            error_code = match.group(5)
            message = match.group(6).strip()
            
            compilation_error = CompilationError(
                file_path=file_path,
                line_number=line_number,
                column_number=column_number,
                error_code=error_code,
                message=message,
                severity=severity
            )
            
            if severity == "error":
                errors.append(compilation_error)
            else:
                warnings.append(compilation_error)
        
        return errors, warnings
    
    async def compare_with_design(
        self,
        generated_code: GeneratedCode,
        figma_component: FigmaComponent,
        component_mappings: Optional[List[ComponentMapping]] = None
    ) -> List[DesignDiscrepancy]:
        """Compare generated component with Figma design to identify discrepancies.
        
        Args:
            generated_code: Generated code
            figma_component: Original Figma component
            component_mappings: Component mappings for context
            
        Returns:
            List of design discrepancies
        """
        discrepancies = []
        
        # Find the component mapping if available
        component_mapping = None
        if component_mappings:
            component_mapping = next(
                (m for m in component_mappings 
                 if m.source_component.id == figma_component.id),
                None
            )
        
        # Check for style discrepancies
        if figma_component.styles:
            style_discrepancies = await self._check_style_discrepancies(
                generated_code=generated_code,
                figma_styles=figma_component.styles,
                component_mapping=component_mapping
            )
            discrepancies.extend(style_discrepancies)
        
        # Check for property discrepancies
        if figma_component.properties:
            property_discrepancies = await self._check_property_discrepancies(
                generated_code=generated_code,
                figma_properties=figma_component.properties,
                component_mapping=component_mapping
            )
            discrepancies.extend(property_discrepancies)
        
        return discrepancies
    
    async def _check_style_discrepancies(
        self,
        generated_code: GeneratedCode,
        figma_styles: Any,
        component_mapping: Optional[ComponentMapping]
    ) -> List[DesignDiscrepancy]:
        """Check for style discrepancies between generated code and design.
        
        Args:
            generated_code: Generated code
            figma_styles: Figma style properties
            component_mapping: Component mapping
            
        Returns:
            List of style discrepancies
        """
        discrepancies = []
        
        # Extract styles from generated stylesheet
        generated_styles = self._extract_styles_from_code(generated_code.stylesheet)
        
        # Check background color
        if hasattr(figma_styles, 'background_color') and figma_styles.background_color:
            if not self._style_exists_in_code(
                'background-color',
                figma_styles.background_color,
                generated_styles
            ):
                discrepancies.append(DesignDiscrepancy(
                    component_name=generated_code.component_name,
                    property_name="background-color",
                    expected_value=figma_styles.background_color,
                    actual_value=generated_styles.get('background-color', 'not found'),
                    discrepancy_type="mismatch",
                    severity=ValidationErrorSeverity.WARNING,
                    details="Background color does not match design specification"
                ))
        
        # Check border radius
        if hasattr(figma_styles, 'border_radius') and figma_styles.border_radius:
            if not self._style_exists_in_code(
                'border-radius',
                str(figma_styles.border_radius),
                generated_styles
            ):
                discrepancies.append(DesignDiscrepancy(
                    component_name=generated_code.component_name,
                    property_name="border-radius",
                    expected_value=f"{figma_styles.border_radius}px",
                    actual_value=generated_styles.get('border-radius', 'not found'),
                    discrepancy_type="mismatch",
                    severity=ValidationErrorSeverity.WARNING
                ))
        
        return discrepancies
    
    async def _check_property_discrepancies(
        self,
        generated_code: GeneratedCode,
        figma_properties: Dict[str, Any],
        component_mapping: Optional[ComponentMapping]
    ) -> List[DesignDiscrepancy]:
        """Check for property discrepancies.
        
        Args:
            generated_code: Generated code
            figma_properties: Figma component properties
            component_mapping: Component mapping
            
        Returns:
            List of property discrepancies
        """
        discrepancies = []
        
        # Extract parameters from Razor code
        razor_parameters = self._extract_parameters_from_razor(generated_code.razor_code)
        
        # If we have a component mapping, check mapped properties
        if component_mapping:
            for figma_prop, prop_mapping in component_mapping.property_mappings.items():
                expected_param = prop_mapping.blazor_parameter
                
                if expected_param not in razor_parameters:
                    discrepancies.append(DesignDiscrepancy(
                        component_name=generated_code.component_name,
                        property_name=expected_param,
                        expected_value=figma_properties.get(figma_prop, "defined in mapping"),
                        actual_value=None,
                        discrepancy_type="missing",
                        severity=ValidationErrorSeverity.WARNING,
                        details=f"Mapped property {expected_param} (from {figma_prop}) not found in generated code"
                    ))
        
        return discrepancies
    
    async def _validate_razor_syntax(
        self,
        razor_code: str,
        result: ComponentValidationResult
    ) -> None:
        """Validate Razor syntax.
        
        Args:
            razor_code: Razor code to validate
            result: Component validation result to update
        """
        # Check for basic Razor syntax issues
        
        # Check for unclosed tags
        tag_pattern = r'<(\w+)[^>]*>'
        closing_tag_pattern = r'</(\w+)>'
        
        open_tags = re.findall(tag_pattern, razor_code)
        close_tags = re.findall(closing_tag_pattern, razor_code)
        
        # Filter out self-closing tags
        self_closing_pattern = r'<\w+[^>]*/>'
        self_closing_tags = re.findall(self_closing_pattern, razor_code)
        
        # Simple check (not perfect but catches obvious issues)
        if len(open_tags) - len(self_closing_tags) != len(close_tags):
            result.add_warning(
                "Possible unclosed HTML/Razor tags detected",
                details=f"Open tags: {len(open_tags)}, Close tags: {len(close_tags)}"
            )
        
        # Check for @code blocks
        if '@code' in razor_code:
            # Check for balanced braces in @code blocks
            code_blocks = re.findall(r'@code\s*{([^}]*)}', razor_code, re.DOTALL)
            if not code_blocks and '@code' in razor_code:
                result.add_error(
                    category=ValidationErrorCategory.SYNTAX,
                    message="@code block appears to be malformed"
                )
        
        # Check for @using directives
        if '@using' not in razor_code and 'MudBlazor' in razor_code:
            result.add_warning(
                "MudBlazor components used but no @using directive found"
            )
    
    async def _validate_csharp_syntax(
        self,
        csharp_code: str,
        result: ComponentValidationResult
    ) -> None:
        """Validate C# syntax.
        
        Args:
            csharp_code: C# code to validate
            result: Component validation result to update
        """
        # Check for balanced braces
        open_braces = csharp_code.count('{')
        close_braces = csharp_code.count('}')
        
        if open_braces != close_braces:
            result.add_error(
                category=ValidationErrorCategory.SYNTAX,
                message=f"Unbalanced braces in C# code (open: {open_braces}, close: {close_braces})"
            )
        
        # Check for namespace declaration
        if 'namespace' not in csharp_code:
            result.add_warning(
                "No namespace declaration found in code-behind"
            )
        
        # Check for class declaration
        if 'class' not in csharp_code and 'partial class' not in csharp_code:
            result.add_error(
                category=ValidationErrorCategory.STRUCTURE,
                message="No class declaration found in code-behind"
            )
    
    async def _validate_stylesheet_syntax(
        self,
        stylesheet: str,
        result: ComponentValidationResult
    ) -> None:
        """Validate stylesheet syntax.
        
        Args:
            stylesheet: Stylesheet code to validate
            result: Component validation result to update
        """
        # Check for balanced braces
        open_braces = stylesheet.count('{')
        close_braces = stylesheet.count('}')
        
        if open_braces != close_braces:
            result.add_error(
                category=ValidationErrorCategory.SYNTAX,
                message=f"Unbalanced braces in stylesheet (open: {open_braces}, close: {close_braces})"
            )
        
        # Check for SCSS-specific syntax if present
        if '$' in stylesheet or '@mixin' in stylesheet or '@include' in stylesheet:
            # This is SCSS, check for common SCSS issues
            if '@import' in stylesheet:
                result.add_warning(
                    "SCSS @import found - consider using @use instead (SCSS best practice)"
                )
    
    def _find_figma_component(
        self,
        component_name: str,
        design_data: DesignData
    ) -> Optional[FigmaComponent]:
        """Find Figma component by name.
        
        Args:
            component_name: Name of component to find
            design_data: Design data to search
            
        Returns:
            FigmaComponent if found, None otherwise
        """
        for component in design_data.components:
            if component.name == component_name:
                return component
            # Try case-insensitive match
            if component.name.lower() == component_name.lower():
                return component
        
        return None
    
    def _extract_styles_from_code(self, stylesheet: str) -> Dict[str, str]:
        """Extract CSS properties from stylesheet.
        
        Args:
            stylesheet: Stylesheet code
            
        Returns:
            Dictionary of CSS properties
        """
        styles = {}
        
        if not stylesheet:
            return styles
        
        # Simple CSS property extraction
        property_pattern = r'([a-z-]+)\s*:\s*([^;]+);'
        matches = re.findall(property_pattern, stylesheet, re.IGNORECASE)
        
        for prop, value in matches:
            styles[prop.strip()] = value.strip()
        
        return styles
    
    def _style_exists_in_code(
        self,
        property_name: str,
        expected_value: str,
        generated_styles: Dict[str, str]
    ) -> bool:
        """Check if a style property exists with expected value.
        
        Args:
            property_name: CSS property name
            expected_value: Expected value
            generated_styles: Generated styles dictionary
            
        Returns:
            True if style exists with similar value
        """
        if property_name not in generated_styles:
            return False
        
        actual_value = generated_styles[property_name]
        
        # Normalize values for comparison
        expected_normalized = expected_value.lower().replace(' ', '')
        actual_normalized = actual_value.lower().replace(' ', '')
        
        return expected_normalized in actual_normalized or actual_normalized in expected_normalized
    
    def _extract_parameters_from_razor(self, razor_code: str) -> List[str]:
        """Extract parameter names from Razor code.
        
        Args:
            razor_code: Razor code
            
        Returns:
            List of parameter names
        """
        parameters = []
        
        # Look for [Parameter] attributes
        parameter_pattern = r'\[Parameter\]\s+public\s+\w+\s+(\w+)\s*{'
        matches = re.findall(parameter_pattern, razor_code)
        parameters.extend(matches)
        
        return parameters
