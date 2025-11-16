"""Code analyzer for detecting patterns in existing Blazor components."""

import os
import re
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set
from pathlib import Path


logger = logging.getLogger(__name__)


@dataclass
class NamingConventions:
    """Detected naming conventions in codebase."""
    component_name_pattern: str = "PascalCase"
    parameter_name_pattern: str = "PascalCase"
    css_class_pattern: str = "kebab-case"
    file_naming_pattern: str = "PascalCase"
    common_prefixes: List[str] = field(default_factory=list)
    common_suffixes: List[str] = field(default_factory=list)
    examples: List[str] = field(default_factory=list)


@dataclass
class StylePatterns:
    """Detected SCSS/CSS patterns in codebase."""
    uses_bem: bool = False
    uses_scss: bool = False
    uses_css_modules: bool = False
    common_class_prefixes: List[str] = field(default_factory=list)
    variable_naming: str = "kebab-case"
    nesting_depth: int = 2
    example_styles: List[str] = field(default_factory=list)


@dataclass
class CodePatterns:
    """Collection of detected code patterns."""
    naming: NamingConventions = field(default_factory=NamingConventions)
    common_base_classes: List[str] = field(default_factory=list)
    parameter_patterns: Dict[str, str] = field(default_factory=dict)
    styles: StylePatterns = field(default_factory=StylePatterns)
    example_components: List[str] = field(default_factory=list)
    common_imports: List[str] = field(default_factory=list)
    common_directives: List[str] = field(default_factory=list)


class CodeAnalyzer:
    """Analyzes existing Blazor components to detect patterns."""
    
    def __init__(self):
        """Initialize code analyzer."""
        self.razor_extensions = {".razor", ".cshtml"}
        self.style_extensions = {".scss", ".css"}
        self.csharp_extensions = {".cs"}
        logger.info("CodeAnalyzer initialized")
    
    async def analyze_existing_components(
        self,
        component_path: str,
        max_examples: int = 5
    ) -> CodePatterns:
        """Analyze existing components to extract patterns.
        
        Args:
            component_path: Path to directory containing components
            max_examples: Maximum number of example components to include
            
        Returns:
            CodePatterns with detected patterns
        """
        logger.info(f"Analyzing components in: {component_path}")
        
        patterns = CodePatterns()
        
        # Check if path exists
        path = Path(component_path)
        if not path.exists():
            logger.warning(f"Component path does not exist: {component_path}")
            return patterns
        
        # Find all component files
        razor_files = self._find_files(path, self.razor_extensions)
        style_files = self._find_files(path, self.style_extensions)
        
        logger.info(f"Found {len(razor_files)} Razor files and {len(style_files)} style files")
        
        # Analyze naming conventions
        patterns.naming = await self.detect_naming_conventions(component_path)
        
        # Analyze style patterns
        patterns.styles = await self.analyze_style_patterns(component_path)
        
        # Extract common patterns from Razor files
        patterns = await self._analyze_razor_files(razor_files, patterns, max_examples)
        
        logger.info("Component analysis completed")
        
        return patterns
    
    async def detect_naming_conventions(
        self,
        component_path: str
    ) -> NamingConventions:
        """Detect naming patterns in existing code.
        
        Args:
            component_path: Path to directory containing components
            
        Returns:
            NamingConventions with detected patterns
        """
        logger.info("Detecting naming conventions")
        
        conventions = NamingConventions()
        path = Path(component_path)
        
        if not path.exists():
            return conventions
        
        # Find all Razor files
        razor_files = self._find_files(path, self.razor_extensions)
        
        component_names = []
        prefixes: Set[str] = set()
        suffixes: Set[str] = set()
        
        for file_path in razor_files:
            # Extract component name from filename
            component_name = file_path.stem
            component_names.append(component_name)
            
            # Detect common prefixes (first 2-4 chars if uppercase)
            if len(component_name) > 4:
                potential_prefix = component_name[:3]
                if potential_prefix.isupper():
                    prefixes.add(potential_prefix)
            
            # Detect common suffixes
            common_suffix_patterns = ["Button", "Input", "Card", "Panel", "Dialog", "Modal"]
            for suffix in common_suffix_patterns:
                if component_name.endswith(suffix):
                    suffixes.add(suffix)
        
        # Determine naming pattern
        if component_names:
            # Check if PascalCase (starts with uppercase)
            pascal_case_count = sum(1 for name in component_names if name[0].isupper())
            if pascal_case_count > len(component_names) * 0.8:
                conventions.component_name_pattern = "PascalCase"
            
            conventions.examples = component_names[:5]
        
        conventions.common_prefixes = list(prefixes)
        conventions.common_suffixes = list(suffixes)
        
        logger.info(
            f"Detected naming: {conventions.component_name_pattern}, "
            f"prefixes: {conventions.common_prefixes}, suffixes: {conventions.common_suffixes}"
        )
        
        return conventions

    async def analyze_style_patterns(
        self,
        component_path: str
    ) -> StylePatterns:
        """Analyze SCSS/CSS patterns and conventions.
        
        Args:
            component_path: Path to directory containing components
            
        Returns:
            StylePatterns with detected patterns
        """
        logger.info("Analyzing style patterns")
        
        patterns = StylePatterns()
        path = Path(component_path)
        
        if not path.exists():
            return patterns
        
        # Find all style files
        style_files = self._find_files(path, self.style_extensions)
        
        if not style_files:
            logger.info("No style files found")
            return patterns
        
        # Determine if SCSS is used
        scss_files = [f for f in style_files if f.suffix == ".scss"]
        patterns.uses_scss = len(scss_files) > 0
        
        # Analyze style file contents
        bem_indicators = 0
        class_prefixes: Set[str] = set()
        max_nesting = 0
        
        for style_file in style_files[:10]:  # Analyze first 10 files
            try:
                content = style_file.read_text(encoding="utf-8")
                
                # Check for BEM naming (double underscore or double dash)
                if "__" in content or "--" in content:
                    bem_indicators += 1
                
                # Extract class prefixes (first part before -)
                class_matches = re.findall(r'\.([a-z]+(?:-[a-z]+)*)', content)
                for match in class_matches:
                    if "-" in match:
                        prefix = match.split("-")[0]
                        class_prefixes.add(prefix)
                
                # Estimate nesting depth (count consecutive spaces/tabs)
                lines = content.split("\n")
                for line in lines:
                    if line.strip().startswith(".") or line.strip().startswith("&"):
                        indent = len(line) - len(line.lstrip())
                        nesting_level = indent // 2  # Assume 2-space indent
                        max_nesting = max(max_nesting, nesting_level)
                
                # Store example (first 20 lines)
                example_lines = lines[:20]
                patterns.example_styles.append("\n".join(example_lines))
                
            except Exception as e:
                logger.warning(f"Failed to read style file {style_file}: {str(e)}")
        
        # Determine if BEM is used
        patterns.uses_bem = bem_indicators > len(style_files) * 0.5
        patterns.common_class_prefixes = list(class_prefixes)[:10]
        patterns.nesting_depth = min(max_nesting, 4)  # Cap at 4
        
        logger.info(
            f"Style patterns: SCSS={patterns.uses_scss}, BEM={patterns.uses_bem}, "
            f"prefixes={patterns.common_class_prefixes[:3]}"
        )
        
        return patterns
    
    def create_pattern_context_for_llm(
        self,
        patterns: CodePatterns
    ) -> str:
        """Format patterns as context for LLM prompts.
        
        Args:
            patterns: Detected code patterns
            
        Returns:
            Formatted string for LLM context
        """
        lines = ["Existing Code Patterns and Conventions:"]
        
        # Naming conventions
        lines.append("\nNaming Conventions:")
        lines.append(f"  - Component names: {patterns.naming.component_name_pattern}")
        lines.append(f"  - Parameter names: {patterns.naming.parameter_name_pattern}")
        lines.append(f"  - CSS classes: {patterns.naming.css_class_pattern}")
        
        if patterns.naming.common_prefixes:
            lines.append(f"  - Common prefixes: {', '.join(patterns.naming.common_prefixes)}")
        if patterns.naming.common_suffixes:
            lines.append(f"  - Common suffixes: {', '.join(patterns.naming.common_suffixes)}")
        
        if patterns.naming.examples:
            lines.append(f"  - Example names: {', '.join(patterns.naming.examples[:3])}")
        
        # Style patterns
        lines.append("\nStyle Conventions:")
        lines.append(f"  - Style format: {'SCSS' if patterns.styles.uses_scss else 'CSS'}")
        lines.append(f"  - Uses BEM naming: {'Yes' if patterns.styles.uses_bem else 'No'}")
        
        if patterns.styles.common_class_prefixes:
            lines.append(f"  - Common class prefixes: {', '.join(patterns.styles.common_class_prefixes[:5])}")
        
        lines.append(f"  - Typical nesting depth: {patterns.styles.nesting_depth}")
        
        # Common base classes
        if patterns.common_base_classes:
            lines.append("\nCommon Base Components:")
            for base_class in patterns.common_base_classes[:5]:
                lines.append(f"  - {base_class}")
        
        # Common imports
        if patterns.common_imports:
            lines.append("\nCommon Imports:")
            for import_stmt in patterns.common_imports[:5]:
                lines.append(f"  - {import_stmt}")
        
        # Common directives
        if patterns.common_directives:
            lines.append("\nCommon Directives:")
            for directive in patterns.common_directives[:5]:
                lines.append(f"  - {directive}")
        
        # Example components
        if patterns.example_components:
            lines.append("\nExample Component Structure:")
            # Include first example (truncated)
            example = patterns.example_components[0]
            example_lines = example.split("\n")[:30]
            lines.append("```razor")
            lines.extend(example_lines)
            if len(example.split("\n")) > 30:
                lines.append("... (truncated)")
            lines.append("```")
        
        # Example styles
        if patterns.styles.example_styles:
            lines.append("\nExample Style Structure:")
            example = patterns.styles.example_styles[0]
            example_lines = example.split("\n")[:20]
            style_ext = "scss" if patterns.styles.uses_scss else "css"
            lines.append(f"```{style_ext}")
            lines.extend(example_lines)
            if len(example.split("\n")) > 20:
                lines.append("... (truncated)")
            lines.append("```")
        
        return "\n".join(lines)
    
    async def _analyze_razor_files(
        self,
        razor_files: List[Path],
        patterns: CodePatterns,
        max_examples: int
    ) -> CodePatterns:
        """Analyze Razor files to extract patterns.
        
        Args:
            razor_files: List of Razor file paths
            patterns: CodePatterns to update
            max_examples: Maximum examples to include
            
        Returns:
            Updated CodePatterns
        """
        base_classes: Set[str] = set()
        imports: Set[str] = set()
        directives: Set[str] = set()
        
        for i, file_path in enumerate(razor_files):
            if i >= max_examples * 2:  # Analyze more files than examples
                break
            
            try:
                content = file_path.read_text(encoding="utf-8")
                
                # Extract @using directives
                using_matches = re.findall(r'@using\s+([\w.]+)', content)
                imports.update(using_matches)
                
                # Extract @namespace, @inherits, etc.
                directive_matches = re.findall(r'@(namespace|inherits|inject|implements)\s+([\w.<>]+)', content)
                for directive_type, directive_value in directive_matches:
                    directives.add(f"@{directive_type} {directive_value}")
                
                # Extract base component (from @inherits or component tags)
                inherits_matches = re.findall(r'@inherits\s+([\w<>]+)', content)
                base_classes.update(inherits_matches)
                
                # Look for MudBlazor components
                mud_components = re.findall(r'<(Mud\w+)', content)
                base_classes.update(mud_components)
                
                # Store as example if within limit
                if len(patterns.example_components) < max_examples:
                    patterns.example_components.append(content)
                
            except Exception as e:
                logger.warning(f"Failed to read Razor file {file_path}: {str(e)}")
        
        patterns.common_base_classes = list(base_classes)[:10]
        patterns.common_imports = list(imports)[:10]
        patterns.common_directives = list(directives)[:10]
        
        return patterns
    
    def _find_files(
        self,
        root_path: Path,
        extensions: Set[str]
    ) -> List[Path]:
        """Find all files with given extensions in directory tree.
        
        Args:
            root_path: Root directory to search
            extensions: Set of file extensions to find (e.g., {'.razor', '.cs'})
            
        Returns:
            List of file paths
        """
        files = []
        
        try:
            for ext in extensions:
                files.extend(root_path.rglob(f"*{ext}"))
        except Exception as e:
            logger.warning(f"Error finding files in {root_path}: {str(e)}")
        
        return files
