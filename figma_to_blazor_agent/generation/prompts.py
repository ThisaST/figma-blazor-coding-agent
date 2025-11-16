"""Prompt engineering system for Blazor component generation."""

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from enum import Enum

from figma_to_blazor_agent.extraction.models import DesignTokens, DesignData
from figma_to_blazor_agent.mapping.models import ComponentMapping


class PromptType(str, Enum):
    """Types of prompts for different generation scenarios."""
    NEW_COMPONENT = "new_component"
    ADAPT_COMPONENT = "adapt_component"


# System prompt for Blazor component generation
BLAZOR_SYSTEM_PROMPT = """You are an expert Blazor developer specializing in component development with MudBlazor.
You generate clean, maintainable, and well-structured Blazor components that follow best practices.
You always output valid Razor syntax, C# code, and SCSS that compiles without errors.

Key principles:
- Use MudBlazor components as the base for custom components
- Follow BEM naming convention for CSS classes
- Apply design tokens consistently for colors, spacing, and typography
- Write clear, self-documenting code with appropriate comments
- Ensure components are reusable and maintainable
- Follow existing code patterns and conventions when provided"""


@dataclass
class CodeBlock:
    """Represents a code block extracted from LLM output."""
    language: str
    content: str
    start_index: int
    end_index: int


@dataclass
class ParsedCodeOutput:
    """Parsed code output from LLM response."""
    razor_code: Optional[str] = None
    csharp_code: Optional[str] = None
    scss_code: Optional[str] = None
    css_code: Optional[str] = None
    raw_content: str = ""
    parsing_errors: Optional[List[str]] = None
    
    def __post_init__(self):
        """Initialize parsing errors list."""
        if self.parsing_errors is None:
            self.parsing_errors = []


class PromptBuilder:
    """Builder for constructing prompts for LLM generation."""
    
    @staticmethod
    def format_design_tokens(tokens: DesignTokens) -> str:
        """Format design tokens for inclusion in prompts.
        
        Args:
            tokens: Design tokens to format
            
        Returns:
            Formatted string representation of design tokens
        """
        lines = ["Design Tokens:"]
        
        # Colors
        if tokens.colors:
            lines.append("\nColors:")
            for name, token in tokens.colors.items():
                lines.append(f"  - {name}: {token.hex_value} (CSS var: {token.css_variable})")
        
        # Spacing
        if tokens.spacing:
            lines.append("\nSpacing:")
            for name, token in tokens.spacing.items():
                lines.append(f"  - {name}: {token.value}{token.unit} (CSS var: {token.css_variable})")
        
        # Typography
        if tokens.typography:
            lines.append("\nTypography:")
            for name, token in tokens.typography.items():
                lines.append(
                    f"  - {name}: {token.font_family}, {token.font_size}px, "
                    f"weight: {token.font_weight}, line-height: {token.line_height}"
                )
        
        # Shadows
        if tokens.shadows:
            lines.append("\nShadows:")
            for name, token in tokens.shadows.items():
                lines.append(f"  - {name}: {token.css_value}")
        
        return "\n".join(lines)
    
    @staticmethod
    def format_component_mapping(mapping: ComponentMapping) -> str:
        """Format component mapping for inclusion in prompts.
        
        Args:
            mapping: Component mapping to format
            
        Returns:
            Formatted string representation of mapping
        """
        lines = [
            "Component Mapping:",
            f"  Figma Component: {mapping.source_component.name} (type: {mapping.source_component.type})",
            f"  Target Blazor Component: {mapping.target_blazor_component}",
            f"  Base MudBlazor Component: {mapping.mud_blazor_base}",
        ]
        
        # Property mappings
        if mapping.property_mappings:
            lines.append("\n  Property Mappings:")
            for figma_prop, prop_mapping in mapping.property_mappings.items():
                lines.append(f"    - {prop_mapping.figma_property} → {prop_mapping.blazor_parameter}")
        
        # Style mappings
        if mapping.style_mappings:
            lines.append("\n  Style Mappings:")
            for figma_style, style_mapping in mapping.style_mappings.items():
                if style_mapping.blazor_parameter:
                    lines.append(
                        f"    - {style_mapping.figma_style} → "
                        f"{style_mapping.blazor_parameter} (CSS: {style_mapping.css_property})"
                    )
                else:
                    lines.append(
                        f"    - {style_mapping.figma_style} → CSS: {style_mapping.css_property}"
                    )
        
        return "\n".join(lines)
    
    @staticmethod
    def format_design_specs(mapping: ComponentMapping) -> str:
        """Format design specifications from component mapping.
        
        Args:
            mapping: Component mapping with design specs
            
        Returns:
            Formatted design specifications
        """
        lines = ["Design Specifications:"]
        
        component = mapping.source_component
        styles = component.styles
        
        # Component properties
        if component.properties:
            lines.append("\n  Component Properties:")
            for key, value in component.properties.items():
                lines.append(f"    - {key}: {value}")
        
        # Visual styles
        lines.append("\n  Visual Styles:")
        if styles.background_color:
            lines.append(f"    - Background Color: {styles.background_color}")
        if styles.text_color:
            lines.append(f"    - Text Color: {styles.text_color}")
        if styles.border_color:
            lines.append(f"    - Border Color: {styles.border_color}")
        if styles.border_width:
            lines.append(f"    - Border Width: {styles.border_width}px")
        if styles.border_radius:
            lines.append(f"    - Border Radius: {styles.border_radius}px")
        if styles.padding:
            padding_str = ", ".join(f"{k}: {v}px" for k, v in styles.padding.items())
            lines.append(f"    - Padding: {padding_str}")
        if styles.font_family:
            lines.append(f"    - Font Family: {styles.font_family}")
        if styles.font_size:
            lines.append(f"    - Font Size: {styles.font_size}px")
        if styles.font_weight:
            lines.append(f"    - Font Weight: {styles.font_weight}")
        if styles.opacity:
            lines.append(f"    - Opacity: {styles.opacity}")
        if styles.shadow:
            lines.append(f"    - Shadow: {styles.shadow}")
        
        return "\n".join(lines)
    
    @staticmethod
    def build_new_component_prompt(
        mapping: ComponentMapping,
        design_data: DesignData,
        code_patterns: Optional[str] = None,
        namespace: str = "YourApp.Components",
        include_comments: bool = True
    ) -> str:
        """Build prompt for generating a new Blazor component.
        
        Args:
            mapping: Component mapping with design specifications
            design_data: Complete design data including tokens
            code_patterns: Optional existing code patterns for consistency
            namespace: Namespace for the component
            include_comments: Whether to include explanatory comments
            
        Returns:
            Complete prompt for new component generation
        """
        prompt_parts = [
            "Generate a new Blazor component that wraps MudBlazor based on the following specifications.",
            "",
            PromptBuilder.format_design_specs(mapping),
            "",
            PromptBuilder.format_component_mapping(mapping),
            "",
            PromptBuilder.format_design_tokens(design_data.tokens),
        ]
        
        # Add code patterns if provided
        if code_patterns:
            prompt_parts.extend([
                "",
                "Existing Code Patterns (for consistency):",
                code_patterns
            ])
        
        # Add requirements
        prompt_parts.extend([
            "",
            "Requirements:",
            f"1. Create a .razor file for the component named {mapping.target_blazor_component}.razor",
            f"2. Use namespace: {namespace}",
            f"3. Base the component on {mapping.mud_blazor_base} from MudBlazor",
            "4. Apply design tokens for colors, spacing, and typography",
            "5. Create proper parameter definitions with [Parameter] attributes",
            "6. Generate corresponding SCSS using BEM naming convention",
            "7. Ensure the component is reusable and follows Blazor best practices",
        ])
        
        if include_comments:
            prompt_parts.append("8. Include explanatory comments in the code")
        
        prompt_parts.extend([
            "",
            "Output format:",
            "Provide the code in the following format:",
            "",
            "```razor",
            "[Razor component code here]",
            "```",
            "",
            "```scss",
            "[SCSS code here]",
            "```",
            "",
            "If a code-behind file is needed, also provide:",
            "```csharp",
            "[C# code-behind here]",
            "```"
        ])
        
        return "\n".join(prompt_parts)
    
    @staticmethod
    def build_adapt_component_prompt(
        mapping: ComponentMapping,
        existing_code: str,
        design_data: DesignData,
        preserve_structure: bool = True,
        include_comments: bool = True
    ) -> str:
        """Build prompt for adapting an existing Blazor component.
        
        Args:
            mapping: Component mapping with updated design specifications
            existing_code: Current component code to adapt
            design_data: Complete design data including tokens
            preserve_structure: Whether to preserve existing structure
            include_comments: Whether to include explanatory comments
            
        Returns:
            Complete prompt for component adaptation
        """
        prompt_parts = [
            "Adapt the following existing Blazor component to match updated design specifications.",
            "",
            "Current Component Code:",
            "```razor",
            existing_code,
            "```",
            "",
            "Updated Design Specifications:",
            PromptBuilder.format_design_specs(mapping),
            "",
            PromptBuilder.format_component_mapping(mapping),
            "",
            PromptBuilder.format_design_tokens(design_data.tokens),
            "",
            "Requirements:",
        ]
        
        if preserve_structure:
            prompt_parts.append("1. Preserve the existing component structure and API")
        else:
            prompt_parts.append("1. Update the component structure as needed")
        
        prompt_parts.extend([
            "2. Only modify properties and styles that differ from design specifications",
            "3. Update SCSS to match new design tokens",
            "4. Maintain backward compatibility where possible",
            "5. Ensure all changes compile without errors",
        ])
        
        if include_comments:
            prompt_parts.append("6. Add comments explaining significant changes")
        
        prompt_parts.extend([
            "",
            "Output format:",
            "Provide the updated code in the following format:",
            "",
            "```razor",
            "[Updated Razor component code]",
            "```",
            "",
            "```scss",
            "[Updated SCSS code]",
            "```",
            "",
            "If code-behind changes are needed:",
            "```csharp",
            "[Updated C# code-behind]",
            "```"
        ])
        
        return "\n".join(prompt_parts)


class OutputParser:
    """Parser for extracting code blocks from LLM output."""
    
    # Regex pattern for code blocks with language specifier
    CODE_BLOCK_PATTERN = re.compile(
        r'```(\w+)\s*\n(.*?)```',
        re.DOTALL | re.MULTILINE
    )
    
    @staticmethod
    def extract_code_blocks(content: str) -> List[CodeBlock]:
        """Extract all code blocks from LLM output.
        
        Args:
            content: Raw LLM output content
            
        Returns:
            List of extracted code blocks
        """
        blocks = []
        
        for match in OutputParser.CODE_BLOCK_PATTERN.finditer(content):
            language = match.group(1).lower()
            code_content = match.group(2).strip()
            
            blocks.append(CodeBlock(
                language=language,
                content=code_content,
                start_index=match.start(),
                end_index=match.end()
            ))
        
        return blocks
    
    @staticmethod
    def parse_generated_code(content: str) -> ParsedCodeOutput:
        """Parse generated code from LLM output.
        
        Args:
            content: Raw LLM output content
            
        Returns:
            ParsedCodeOutput with extracted code sections
        """
        result = ParsedCodeOutput(raw_content=content)
        blocks = OutputParser.extract_code_blocks(content)
        
        if not blocks:
            result.parsing_errors.append("No code blocks found in output")
            return result
        
        # Extract code by language
        for block in blocks:
            if block.language in ['razor', 'cshtml', 'html']:
                if result.razor_code is None:
                    result.razor_code = block.content
                else:
                    result.parsing_errors.append(
                        f"Multiple Razor code blocks found, using first one"
                    )
            
            elif block.language in ['csharp', 'cs', 'c#']:
                if result.csharp_code is None:
                    result.csharp_code = block.content
                else:
                    result.parsing_errors.append(
                        f"Multiple C# code blocks found, using first one"
                    )
            
            elif block.language == 'scss':
                if result.scss_code is None:
                    result.scss_code = block.content
                else:
                    result.parsing_errors.append(
                        f"Multiple SCSS code blocks found, using first one"
                    )
            
            elif block.language == 'css':
                if result.css_code is None:
                    result.css_code = block.content
                else:
                    result.parsing_errors.append(
                        f"Multiple CSS code blocks found, using first one"
                    )
        
        # Validate that we got at least Razor code
        if result.razor_code is None:
            result.parsing_errors.append(
                "No Razor code found in output (expected ```razor block)"
            )
        
        return result
    
    @staticmethod
    def validate_razor_syntax(razor_code: str) -> List[str]:
        """Basic validation of Razor syntax.
        
        Args:
            razor_code: Razor code to validate
            
        Returns:
            List of validation errors (empty if valid)
        """
        errors = []
        
        # Check for balanced @ symbols in code blocks
        if razor_code.count('@{') != razor_code.count('}'):
            errors.append("Unbalanced @{ } code blocks")
        
        # Check for basic Razor structure
        if '@code' in razor_code or '@functions' in razor_code:
            # Ensure they have closing braces
            code_blocks = razor_code.count('@code')
            functions_blocks = razor_code.count('@functions')
            closing_braces = razor_code.count('}')
            
            if code_blocks + functions_blocks > closing_braces:
                errors.append("Missing closing braces for @code or @functions blocks")
        
        # Check for namespace declaration
        if '@namespace' not in razor_code:
            errors.append("Missing @namespace directive")
        
        return errors
