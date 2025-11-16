"""Output handler for writing generated code to files."""

import os
import logging
from pathlib import Path
from typing import List, Optional, Dict
from dataclasses import dataclass
from datetime import datetime
import difflib

from figma_to_blazor_agent.generation.generator import GeneratedCode, CodeGenerationMode


logger = logging.getLogger(__name__)


@dataclass
class FileWriteResult:
    """Result of writing a file."""
    file_path: str
    success: bool
    error: Optional[str] = None
    was_created: bool = False
    was_modified: bool = False


@dataclass
class OutputResult:
    """Result of output handling operation."""
    component_name: str
    files_written: List[FileWriteResult]
    diff: Optional[str] = None
    errors: Optional[List[str]] = None
    
    def __post_init__(self):
        """Initialize errors list."""
        if self.errors is None:
            self.errors = []
    
    @property
    def success(self) -> bool:
        """Check if all file writes succeeded."""
        return all(f.success for f in self.files_written) and len(self.errors) == 0


class OutputHandler:
    """Handles writing generated code to files."""
    
    def __init__(
        self,
        output_path: str,
        add_attribution: bool = True,
        create_backup: bool = True
    ):
        """Initialize output handler.
        
        Args:
            output_path: Base path for output files
            add_attribution: Whether to add generation attribution comments
            create_backup: Whether to create backups of existing files
        """
        self.output_path = Path(output_path)
        self.add_attribution = add_attribution
        self.create_backup = create_backup
        logger.info(f"OutputHandler initialized with output path: {output_path}")
    
    async def write_generated_code(
        self,
        generated_code: GeneratedCode,
        namespace: Optional[str] = None
    ) -> OutputResult:
        """Write generated code to files.
        
        Args:
            generated_code: Generated code to write
            namespace: Optional namespace override
            
        Returns:
            OutputResult with write results
        """
        logger.info(f"Writing generated code for: {generated_code.component_name}")
        
        result = OutputResult(
            component_name=generated_code.component_name,
            files_written=[]
        )
        
        # Ensure output directory exists
        try:
            self.output_path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            error_msg = f"Failed to create output directory: {str(e)}"
            logger.error(error_msg)
            result.errors.append(error_msg)
            return result
        
        # Write Razor file
        if generated_code.razor_code:
            razor_result = await self._write_razor_file(
                component_name=generated_code.component_name,
                content=generated_code.razor_code,
                mode=generated_code.mode
            )
            result.files_written.append(razor_result)
        else:
            result.errors.append("No Razor code to write")
        
        # Write code-behind if present
        if generated_code.code_behind:
            cs_result = await self._write_codebehind_file(
                component_name=generated_code.component_name,
                content=generated_code.code_behind,
                mode=generated_code.mode
            )
            result.files_written.append(cs_result)
        
        # Write stylesheet if present
        if generated_code.stylesheet:
            style_result = await self._write_stylesheet_file(
                component_name=generated_code.component_name,
                content=generated_code.stylesheet,
                mode=generated_code.mode
            )
            result.files_written.append(style_result)
        
        # Generate diff for adapted components
        if generated_code.mode == CodeGenerationMode.ADAPTED:
            result.diff = await self._generate_diff(generated_code)
        
        logger.info(
            f"Write completed for {generated_code.component_name}: "
            f"{len(result.files_written)} files, success={result.success}"
        )
        
        return result
    
    async def write_batch(
        self,
        generated_codes: List[GeneratedCode],
        namespace: Optional[str] = None
    ) -> List[OutputResult]:
        """Write multiple generated codes to files.
        
        Args:
            generated_codes: List of generated codes to write
            namespace: Optional namespace override
            
        Returns:
            List of OutputResult for each component
        """
        logger.info(f"Writing batch of {len(generated_codes)} components")
        
        results = []
        for generated_code in generated_codes:
            result = await self.write_generated_code(generated_code, namespace)
            results.append(result)
        
        successful = sum(1 for r in results if r.success)
        logger.info(f"Batch write completed: {successful}/{len(results)} successful")
        
        return results

    async def _write_razor_file(
        self,
        component_name: str,
        content: str,
        mode: CodeGenerationMode
    ) -> FileWriteResult:
        """Write Razor component file.
        
        Args:
            component_name: Name of the component
            content: Razor code content
            mode: Generation mode
            
        Returns:
            FileWriteResult
        """
        file_path = self.output_path / f"{component_name}.razor"
        
        return await self._write_file(
            file_path=file_path,
            content=content,
            mode=mode,
            file_type="Razor"
        )
    
    async def _write_codebehind_file(
        self,
        component_name: str,
        content: str,
        mode: CodeGenerationMode
    ) -> FileWriteResult:
        """Write C# code-behind file.
        
        Args:
            component_name: Name of the component
            content: C# code content
            mode: Generation mode
            
        Returns:
            FileWriteResult
        """
        file_path = self.output_path / f"{component_name}.razor.cs"
        
        return await self._write_file(
            file_path=file_path,
            content=content,
            mode=mode,
            file_type="C# code-behind"
        )
    
    async def _write_stylesheet_file(
        self,
        component_name: str,
        content: str,
        mode: CodeGenerationMode
    ) -> FileWriteResult:
        """Write stylesheet file (SCSS or CSS).
        
        Args:
            component_name: Name of the component
            content: Stylesheet content
            mode: Generation mode
            
        Returns:
            FileWriteResult
        """
        # Determine extension from content or default to .scss
        extension = ".scss" if "@" in content or "$" in content else ".css"
        file_path = self.output_path / f"{component_name}.razor{extension}"
        
        return await self._write_file(
            file_path=file_path,
            content=content,
            mode=mode,
            file_type="Stylesheet"
        )
    
    async def _write_file(
        self,
        file_path: Path,
        content: str,
        mode: CodeGenerationMode,
        file_type: str
    ) -> FileWriteResult:
        """Write content to file with backup if needed.
        
        Args:
            file_path: Path to write to
            content: Content to write
            mode: Generation mode
            file_type: Type of file for logging
            
        Returns:
            FileWriteResult
        """
        file_exists = file_path.exists()
        
        try:
            # Create backup if file exists and backup is enabled
            if file_exists and self.create_backup:
                await self._create_backup(file_path)
            
            # Add attribution comment if enabled
            if self.add_attribution:
                content = self._add_attribution_comment(content, mode, file_type)
            
            # Write file
            file_path.write_text(content, encoding="utf-8")
            
            logger.info(f"Successfully wrote {file_type} file: {file_path}")
            
            return FileWriteResult(
                file_path=str(file_path),
                success=True,
                was_created=not file_exists,
                was_modified=file_exists
            )
            
        except Exception as e:
            error_msg = f"Failed to write {file_type} file {file_path}: {str(e)}"
            logger.error(error_msg)
            
            return FileWriteResult(
                file_path=str(file_path),
                success=False,
                error=error_msg
            )
    
    async def _create_backup(self, file_path: Path) -> None:
        """Create backup of existing file.
        
        Args:
            file_path: Path to file to backup
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = file_path.with_suffix(f"{file_path.suffix}.backup_{timestamp}")
        
        try:
            content = file_path.read_text(encoding="utf-8")
            backup_path.write_text(content, encoding="utf-8")
            logger.info(f"Created backup: {backup_path}")
        except Exception as e:
            logger.warning(f"Failed to create backup for {file_path}: {str(e)}")
    
    def _add_attribution_comment(
        self,
        content: str,
        mode: CodeGenerationMode,
        file_type: str
    ) -> str:
        """Add attribution comment to generated code.
        
        Args:
            content: Original content
            mode: Generation mode
            file_type: Type of file
            
        Returns:
            Content with attribution comment
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mode_text = "Generated" if mode == CodeGenerationMode.NEW else "Adapted"
        
        # Choose comment style based on file type
        if file_type in ["Razor", "C# code-behind"]:
            comment = f"// {mode_text} by Figma-to-Blazor Agent on {timestamp}\n\n"
        elif file_type == "Stylesheet":
            comment = f"/* {mode_text} by Figma-to-Blazor Agent on {timestamp} */\n\n"
        else:
            comment = f"// {mode_text} by Figma-to-Blazor Agent on {timestamp}\n\n"
        
        return comment + content
    
    async def _generate_diff(self, generated_code: GeneratedCode) -> Optional[str]:
        """Generate diff for adapted component.
        
        Args:
            generated_code: Generated code with changes
            
        Returns:
            Diff string or None if original file not found
        """
        file_path = self.output_path / f"{generated_code.component_name}.razor"
        
        if not file_path.exists():
            return None
        
        try:
            # Read original content
            original_content = file_path.read_text(encoding="utf-8")
            
            # Generate unified diff
            original_lines = original_content.splitlines(keepends=True)
            new_lines = generated_code.razor_code.splitlines(keepends=True)
            
            diff = difflib.unified_diff(
                original_lines,
                new_lines,
                fromfile=f"{generated_code.component_name}.razor (original)",
                tofile=f"{generated_code.component_name}.razor (adapted)",
                lineterm=""
            )
            
            diff_text = "".join(diff)
            
            if diff_text:
                logger.info(f"Generated diff for {generated_code.component_name}")
                return diff_text
            else:
                logger.info(f"No changes detected for {generated_code.component_name}")
                return "No changes detected"
            
        except Exception as e:
            logger.warning(f"Failed to generate diff: {str(e)}")
            return None
    
    def get_output_summary(self, results: List[OutputResult]) -> Dict[str, any]:
        """Generate summary of output results.
        
        Args:
            results: List of output results
            
        Returns:
            Summary dictionary
        """
        total = len(results)
        successful = sum(1 for r in results if r.success)
        failed = total - successful
        
        files_created = sum(
            sum(1 for f in r.files_written if f.was_created)
            for r in results
        )
        files_modified = sum(
            sum(1 for f in r.files_written if f.was_modified)
            for r in results
        )
        
        all_errors = []
        for r in results:
            all_errors.extend(r.errors)
            for f in r.files_written:
                if f.error:
                    all_errors.append(f.error)
        
        return {
            "total_components": total,
            "successful": successful,
            "failed": failed,
            "files_created": files_created,
            "files_modified": files_modified,
            "errors": all_errors,
            "success_rate": (successful / total * 100) if total > 0 else 0
        }
