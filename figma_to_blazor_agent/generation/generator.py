"""Code generator for Blazor components using LLM."""

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum

from figma_to_blazor_agent.generation.llm_client import LLMClient, LLMResponse
from figma_to_blazor_agent.generation.prompts import (
    PromptBuilder,
    OutputParser,
    ParsedCodeOutput,
    BLAZOR_SYSTEM_PROMPT,
)
from figma_to_blazor_agent.mapping.models import ComponentMapping
from figma_to_blazor_agent.extraction.models import DesignData


logger = logging.getLogger(__name__)


class CodeGenerationMode(str, Enum):
    """Mode of code generation."""
    NEW = "new"
    ADAPTED = "adapted"


@dataclass
class CodeChange:
    """Represents a change made to code."""
    file_path: str
    change_type: str  # added, modified, deleted
    description: str
    line_numbers: Optional[tuple[int, int]] = None


@dataclass
class GeneratedCode:
    """Result of code generation."""
    file_path: str
    component_name: str
    razor_code: str
    code_behind: Optional[str] = None
    stylesheet: Optional[str] = None
    mode: CodeGenerationMode = CodeGenerationMode.NEW
    changes: List[CodeChange] = field(default_factory=list)
    llm_metadata: Dict[str, Any] = field(default_factory=dict)
    parsing_errors: List[str] = field(default_factory=list)
    generation_errors: List[str] = field(default_factory=list)


@dataclass
class CodeGenerationOptions:
    """Options for code generation."""
    namespace: str = "YourApp.Components"
    include_comments: bool = True
    preserve_structure: bool = True
    style_format: str = "scss"
    add_generated_attribute: bool = True
    code_patterns: Optional[str] = None
    max_retries: int = 2
    fallback_to_simple: bool = True


class CodeGenerationError(Exception):
    """Raised when code generation fails."""
    pass


class CodeGenerator:
    """Generates Blazor component code using LLM."""
    
    def __init__(self, llm_client: LLMClient):
        """Initialize code generator.
        
        Args:
            llm_client: LLM client for generation
        """
        self.llm_client = llm_client
        self.prompt_builder = PromptBuilder()
        self.output_parser = OutputParser()
        logger.info("CodeGenerator initialized")
    
    async def generate_component(
        self,
        mapping: ComponentMapping,
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> GeneratedCode:
        """Generate new Blazor component using LLM.
        
        Args:
            mapping: Component mapping with design specifications
            design_context: Complete design data including tokens
            options: Code generation options
            
        Returns:
            GeneratedCode with component files
            
        Raises:
            CodeGenerationError: If generation fails after retries
        """
        component_name = mapping.target_blazor_component
        logger.info(f"Generating new component: {component_name}")
        
        # Build prompt for new component
        logger.debug(f"Building prompt for {component_name}")
        prompt = self.prompt_builder.build_new_component_prompt(
            mapping=mapping,
            design_data=design_context,
            code_patterns=options.code_patterns,
            namespace=options.namespace,
            include_comments=options.include_comments
        )
        logger.debug(f"Prompt length: {len(prompt)} characters")
        
        # Generate with retries
        logger.debug(f"Calling LLM for {component_name}")
        llm_response = await self._generate_with_retry(
            prompt=prompt,
            system_prompt=BLAZOR_SYSTEM_PROMPT,
            max_retries=options.max_retries,
            component_name=component_name
        )
        
        # Parse output
        logger.debug(f"Parsing LLM output for {component_name}")
        parsed_output = self.output_parser.parse_generated_code(llm_response.content)
        
        if parsed_output.parsing_errors:
            logger.warning(
                f"Parsing errors for {component_name}: {len(parsed_output.parsing_errors)}"
            )
            for error in parsed_output.parsing_errors:
                logger.debug(f"  - {error}")
        
        # Create GeneratedCode result
        result = self._create_generated_code_result(
            mapping=mapping,
            parsed_output=parsed_output,
            llm_response=llm_response,
            options=options,
            mode=CodeGenerationMode.NEW
        )
        
        logger.info(
            f"Component generation completed: {result.component_name}, "
            f"tokens used: {result.llm_metadata.get('tokens_used', 0)}, "
            f"has_razor: {bool(result.razor_code)}, "
            f"has_stylesheet: {bool(result.stylesheet)}"
        )
        
        return result

    async def adapt_existing_component(
        self,
        mapping: ComponentMapping,
        existing_code: str,
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> GeneratedCode:
        """Adapt existing Blazor component to match updated design.
        
        Args:
            mapping: Component mapping with updated design specifications
            existing_code: Current component code to adapt
            design_context: Complete design data including tokens
            options: Code generation options
            
        Returns:
            GeneratedCode with adapted component
            
        Raises:
            CodeGenerationError: If adaptation fails after retries
        """
        logger.info(f"Adapting existing component: {mapping.target_blazor_component}")
        
        # Build prompt for adaptation
        prompt = self.prompt_builder.build_adapt_component_prompt(
            mapping=mapping,
            existing_code=existing_code,
            design_data=design_context,
            preserve_structure=options.preserve_structure,
            include_comments=options.include_comments
        )
        
        # Generate with retries
        llm_response = await self._generate_with_retry(
            prompt=prompt,
            system_prompt=BLAZOR_SYSTEM_PROMPT,
            max_retries=options.max_retries,
            component_name=mapping.target_blazor_component
        )
        
        # Parse output
        parsed_output = self.output_parser.parse_generated_code(llm_response.content)
        
        # Create GeneratedCode result
        result = self._create_generated_code_result(
            mapping=mapping,
            parsed_output=parsed_output,
            llm_response=llm_response,
            options=options,
            mode=CodeGenerationMode.ADAPTED
        )
        
        # Add change tracking for adapted components
        if result.razor_code:
            result.changes.append(CodeChange(
                file_path=result.file_path,
                change_type="modified",
                description=f"Adapted {mapping.target_blazor_component} to match updated design"
            ))
        
        logger.info(
            f"Component adaptation completed: {result.component_name}, "
            f"tokens used: {result.llm_metadata.get('tokens_used', 0)}"
        )
        
        return result
    
    async def generate_batch(
        self,
        mappings: List[ComponentMapping],
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> List[GeneratedCode]:
        """Generate multiple components in batch.
        
        Args:
            mappings: List of component mappings
            design_context: Complete design data including tokens
            options: Code generation options
            
        Returns:
            List of GeneratedCode results
        """
        logger.info(f"Starting batch generation for {len(mappings)} components")
        
        results = []
        successful = 0
        failed = 0
        total_tokens = 0
        
        for i, mapping in enumerate(mappings, 1):
            component_name = mapping.target_blazor_component
            logger.info(f"Processing component {i}/{len(mappings)}: {component_name}")
            
            try:
                result = await self.generate_component(
                    mapping=mapping,
                    design_context=design_context,
                    options=options
                )
                results.append(result)
                successful += 1
                
                # Track token usage
                tokens = result.llm_metadata.get('tokens_used', 0)
                total_tokens += tokens
                
                logger.debug(
                    f"Component {i}/{len(mappings)} completed: {component_name}, "
                    f"tokens: {tokens}"
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to generate {component_name}: {str(e)}",
                    exc_info=True
                )
                
                # Create error result
                error_result = GeneratedCode(
                    file_path="",
                    component_name=component_name,
                    razor_code="",
                    mode=CodeGenerationMode.NEW,
                    generation_errors=[f"Generation failed: {str(e)}"]
                )
                results.append(error_result)
                failed += 1
        
        logger.info(
            f"Batch generation completed: {successful} successful, {failed} failed, "
            f"total tokens: {total_tokens:,}"
        )
        
        return results
    
    async def _generate_with_retry(
        self,
        prompt: str,
        system_prompt: str,
        max_retries: int,
        component_name: str
    ) -> LLMResponse:
        """Generate with retry logic and fallback strategies.
        
        Args:
            prompt: Generation prompt
            system_prompt: System prompt
            max_retries: Maximum number of retries
            component_name: Name of component being generated
            
        Returns:
            LLMResponse from successful generation
            
        Raises:
            CodeGenerationError: If all retries fail
        """
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                logger.debug(f"Generation attempt {attempt + 1}/{max_retries + 1} for {component_name}")
                
                response = await self.llm_client.generate(
                    prompt=prompt,
                    system_prompt=system_prompt
                )
                
                # Validate response has content
                if not response.content or len(response.content.strip()) == 0:
                    raise CodeGenerationError("LLM returned empty response")
                
                return response
                
            except Exception as e:
                last_error = e
                logger.warning(
                    f"Generation attempt {attempt + 1} failed for {component_name}: {str(e)}"
                )
                
                # If this was the last attempt, raise
                if attempt >= max_retries:
                    break
                
                # Wait before retry (simple exponential backoff)
                import asyncio
                await asyncio.sleep(2 ** attempt)
        
        # All retries failed
        error_msg = f"Code generation failed after {max_retries + 1} attempts: {str(last_error)}"
        logger.error(error_msg)
        raise CodeGenerationError(error_msg)
    
    def _create_generated_code_result(
        self,
        mapping: ComponentMapping,
        parsed_output: ParsedCodeOutput,
        llm_response: LLMResponse,
        options: CodeGenerationOptions,
        mode: CodeGenerationMode
    ) -> GeneratedCode:
        """Create GeneratedCode result from parsed output.
        
        Args:
            mapping: Component mapping
            parsed_output: Parsed LLM output
            llm_response: Raw LLM response
            options: Generation options
            mode: Generation mode
            
        Returns:
            GeneratedCode result
        """
        component_name = mapping.target_blazor_component
        file_path = f"{component_name}.razor"
        
        # Determine stylesheet content
        stylesheet = None
        if options.style_format == "scss" and parsed_output.scss_code:
            stylesheet = parsed_output.scss_code
        elif options.style_format == "css" and parsed_output.css_code:
            stylesheet = parsed_output.css_code
        elif parsed_output.scss_code:
            stylesheet = parsed_output.scss_code
        elif parsed_output.css_code:
            stylesheet = parsed_output.css_code
        
        # Add generated attribute comment if requested
        razor_code = parsed_output.razor_code or ""
        if options.add_generated_attribute and razor_code:
            razor_code = self._add_generation_comment(razor_code, mode)
        
        # Create result
        result = GeneratedCode(
            file_path=file_path,
            component_name=component_name,
            razor_code=razor_code,
            code_behind=parsed_output.csharp_code,
            stylesheet=stylesheet,
            mode=mode,
            llm_metadata={
                "model": llm_response.model,
                "tokens_used": llm_response.tokens_used,
                "prompt_tokens": llm_response.prompt_tokens,
                "completion_tokens": llm_response.completion_tokens,
                "finish_reason": llm_response.finish_reason
            },
            parsing_errors=parsed_output.parsing_errors or []
        )
        
        # Add validation errors if razor code is missing
        if not result.razor_code:
            result.generation_errors.append("No Razor code was generated")
        
        return result
    
    def _add_generation_comment(self, code: str, mode: CodeGenerationMode) -> str:
        """Add generation attribution comment to code.
        
        Args:
            code: Original code
            mode: Generation mode
            
        Returns:
            Code with attribution comment
        """
        from datetime import datetime
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mode_text = "Generated" if mode == CodeGenerationMode.NEW else "Adapted"
        
        comment = f"@* {mode_text} by Figma-to-Blazor Agent on {timestamp} *@\n\n"
        
        return comment + code
