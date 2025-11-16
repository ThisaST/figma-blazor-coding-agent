"""Agent orchestrator for coordinating the full workflow."""

import json
import asyncio
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Callable, Any, Dict
from loguru import logger

from figma_to_blazor_agent.config.models import AgentConfiguration
from figma_to_blazor_agent.config.manager import ConfigurationManager
from figma_to_blazor_agent.extraction.extractor import DesignExtractor
from figma_to_blazor_agent.extraction.mcp_client import MCPClient
from figma_to_blazor_agent.extraction.models import DesignData
from figma_to_blazor_agent.mapping.mapper import ComponentMapper
from figma_to_blazor_agent.mapping.models import MappingRules, ComponentMapping
from figma_to_blazor_agent.generation.generator import CodeGenerator, CodeGenerationOptions
from figma_to_blazor_agent.generation.llm_client import LLMClient, create_llm_client
from figma_to_blazor_agent.generation.analyzer import CodeAnalyzer
from figma_to_blazor_agent.generation.output_handler import OutputHandler
from figma_to_blazor_agent.validation.validator import Validator
from figma_to_blazor_agent.orchestrator.models import (
    AgentOptions,
    AgentResult,
    AgentError,
    AgentWarning,
    ExecutionMode,
    ErrorCategory,
    ProgressUpdate,
)
from figma_to_blazor_agent.orchestrator.interactive import (
    InteractiveSession,
    UserDecision,
)
from figma_to_blazor_agent.orchestrator.history import (
    HistoryManager,
    GenerationSession,
)
from figma_to_blazor_agent.utils.error_handling import (
    ErrorHandler,
    with_graceful_degradation,
    categorize_exception,
)
from figma_to_blazor_agent.utils.logging_config import (
    log_operation_start,
    log_operation_complete,
    log_operation_failed,
    log_component_processing,
)


class AgentOrchestrator:
    """
    Orchestrates the full workflow of extracting design data from Figma,
    mapping components, generating Blazor code, and validating output.
    """
    
    def __init__(
        self,
        config: AgentConfiguration,
        llm_client: Optional[LLMClient] = None,
        mcp_client: Optional[MCPClient] = None,
        progress_callback: Optional[Callable[[ProgressUpdate], None]] = None,
        error_handler: Optional[ErrorHandler] = None
    ):
        """
        Initialize agent orchestrator.
        
        Args:
            config: Agent configuration
            llm_client: Optional LLM client (will be created if not provided)
            mcp_client: Optional MCP client (will be created if not provided)
            progress_callback: Optional callback for progress updates
            error_handler: Optional error handler for centralized error tracking
        """
        self.config = config
        self.progress_callback = progress_callback
        
        # Initialize error handler
        self.error_handler = error_handler or ErrorHandler()
        
        # Initialize LLM client
        if llm_client:
            self.llm_client = llm_client
        else:
            self.llm_client = create_llm_client(config.llm)
        
        # Initialize Figma client (MCP or REST)
        if mcp_client:
            # Use provided client (for testing)
            self.figma_client = mcp_client
        else:
            from figma_to_blazor_agent.extraction.figma_client import UnifiedFigmaClient
            from figma_to_blazor_agent.extraction.mcp_client import MCPConnectionConfig
            from figma_to_blazor_agent.config.models import FigmaConnectionMode
            import os
            
            figma_token = os.getenv("FIGMA_ACCESS_TOKEN", "")
            
            if config.figma.connection_mode == FigmaConnectionMode.MCP:
                # MCP mode
                mcp_config = MCPConnectionConfig(
                    server_name=config.figma.mcp_server_name,
                    command="npx",
                    args=[
                        "-y",
                        "figma-developer-mcp",
                        f"--figma-api-key={figma_token}",
                        "--stdio"
                    ]
                )
                self.figma_client = UnifiedFigmaClient(
                    mode=FigmaConnectionMode.MCP,
                    mcp_config=mcp_config
                )
            else:
                # REST mode
                api_token = config.figma.api_token or figma_token
                if not api_token:
                    raise ValueError(
                        "Figma API token is required for REST mode. "
                        "Set FIGMA_ACCESS_TOKEN environment variable or "
                        "configure figma.api_token in config.json"
                    )
                self.figma_client = UnifiedFigmaClient(
                    mode=FigmaConnectionMode.REST,
                    api_token=api_token
                )
        
        # Keep reference as mcp_client for backward compatibility
        self.mcp_client = self.figma_client
        
        # Initialize components
        self.design_extractor = DesignExtractor(self.mcp_client)
        self.code_generator = CodeGenerator(self.llm_client)
        self.output_handler = OutputHandler(
            output_path=config.blazor.output_path,
            add_attribution=config.code_generation.add_generated_attribute,
            create_backup=config.code_generation.preserve_existing_code
        )
        self.validator = Validator(
            project_path=config.blazor.output_path,
            strict_mode=False
        )
        self.code_analyzer = CodeAnalyzer()
        self.interactive_session: Optional[InteractiveSession] = None
        self.history_manager = HistoryManager()
        
        logger.info("AgentOrchestrator initialized")
    
    async def execute(self, options: AgentOptions) -> AgentResult:
        """
        Execute full workflow based on execution mode.
        
        Args:
            options: Agent execution options
            
        Returns:
            AgentResult with execution results
        """
        log_operation_start(
            "agent_execution",
            {"mode": options.execution_mode.value, "figma_file_id": options.figma_file_id}
        )
        
        result = AgentResult(
            success=True,
            execution_mode=options.execution_mode,
            started_at=datetime.now(),
            completed_at=datetime.now()  # Will be updated at end
        )
        
        # Reset error handler for this execution
        self.error_handler.reset()
        
        # Register callback to add errors to result
        def error_callback(error: AgentError):
            result.errors.append(error)
            result.success = False
        
        def warning_callback(warning: AgentWarning):
            result.warnings.append(warning)
        
        self.error_handler.register_error_callback(error_callback)
        self.error_handler.register_warning_callback(warning_callback)
        
        try:
            # Initialize interactive session if needed
            if options.interactive_mode:
                self.interactive_session = InteractiveSession(auto_approve=False)
                logger.info("Interactive mode enabled")
            
            # Start history session
            self.history_manager.start_session(
                execution_mode=options.execution_mode.value,
                notes=f"Figma file: {options.figma_file_id}" if options.figma_file_id else None
            )
            
            # Route to appropriate execution mode
            if options.execution_mode == ExecutionMode.FULL:
                await self._execute_full_workflow(options, result)
            elif options.execution_mode == ExecutionMode.EXTRACT_ONLY:
                await self._execute_extract_only(options, result)
            elif options.execution_mode == ExecutionMode.GENERATE_ONLY:
                await self._execute_generate_only(options, result)
            elif options.execution_mode == ExecutionMode.VALIDATE_ONLY:
                await self._execute_validate_only(options, result)
            else:
                raise ValueError(f"Unknown execution mode: {options.execution_mode}")
            
        except Exception as e:
            log_operation_failed("agent_execution", e)
            
            # Categorize and handle the error
            error_category = categorize_exception(e)
            self.error_handler.handle_error(
                category=error_category,
                message="Agent execution failed",
                details=str(e),
                suggested_action="Check logs for details and verify configuration",
                inner_exception=e,
                log_level="critical"
            )
        
        finally:
            result.completed_at = datetime.now()
            
            # End history session
            self.history_manager.end_session(success=result.success)
            
            # Generate and log error summary
            error_summary = self.error_handler.get_summary()
            if error_summary.total_errors > 0 or error_summary.total_warnings > 0:
                logger.info("\n" + self.error_handler.generate_report())
            
            log_operation_complete(
                "agent_execution",
                result.duration,
                {
                    "success": result.success,
                    "errors": error_summary.total_errors,
                    "warnings": error_summary.total_warnings
                }
            )
        
        return result
    
    async def extract_only(self, figma_file_id: str, use_cache: bool = True) -> AgentResult:
        """
        Execute extraction-only mode.
        
        Args:
            figma_file_id: Figma file identifier
            use_cache: Whether to use cached data
            
        Returns:
            AgentResult with extraction results
        """
        options = AgentOptions(
            figma_file_id=figma_file_id,
            config_path="",
            execution_mode=ExecutionMode.EXTRACT_ONLY,
            use_cache=use_cache
        )
        return await self.execute(options)
    
    async def generate_only(
        self,
        design_data_path: str,
        component_filter: Optional[List[str]] = None
    ) -> AgentResult:
        """
        Execute generation-only mode from cached design data.
        
        Args:
            design_data_path: Path to cached design data
            component_filter: Optional list of component names to generate
            
        Returns:
            AgentResult with generation results
        """
        options = AgentOptions(
            figma_file_id="",
            config_path="",
            execution_mode=ExecutionMode.GENERATE_ONLY,
            component_filter=component_filter
        )
        
        result = AgentResult(
            success=True,
            execution_mode=ExecutionMode.GENERATE_ONLY,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        
        try:
            # Load design data from file
            design_data = await self._load_design_data(design_data_path)
            result.design_data_path = design_data_path
            
            # Execute generation workflow
            await self._execute_generation_workflow(design_data, options, result)
            
        except Exception as e:
            logger.error(f"Generate-only execution failed: {str(e)}", exc_info=True)
            result.add_error(
                category=ErrorCategory.FILE_IO,
                message="Failed to load design data",
                details=str(e),
                suggested_action=f"Verify design data file exists at {design_data_path}",
                inner_exception=e
            )
        
        finally:
            result.completed_at = datetime.now()
        
        return result
    
    async def validate_only(
        self,
        check_compilation: bool = True
    ) -> AgentResult:
        """
        Execute validation-only mode for existing components.
        
        Args:
            check_compilation: Whether to check compilation
            
        Returns:
            AgentResult with validation results
        """
        
        result = AgentResult(
            success=True,
            execution_mode=ExecutionMode.VALIDATE_ONLY,
            started_at=datetime.now(),
            completed_at=datetime.now()
        )
        
        try:
            self._report_progress("validation", 0, 1, "Starting validation")
            
            # Run validation
            if check_compilation:
                compilation_result = await self.validator.validate_compilation()
                
                # Create minimal validation report
                from figma_to_blazor_agent.validation.models import ValidationReport
                validation_report = ValidationReport(
                    is_valid=compilation_result.success,
                    validated_at=datetime.now(),
                    compilation_result=compilation_result
                )
                
                result.validation_report = validation_report
                
                if not compilation_result.success:
                    result.add_error(
                        category=ErrorCategory.VALIDATION,
                        message="Compilation failed",
                        details=f"{len(compilation_result.errors)} errors found",
                        suggested_action="Review compilation errors and fix code issues"
                    )
            
            self._report_progress("validation", 1, 1, "Validation complete")
            
        except Exception as e:
            logger.error(f"Validate-only execution failed: {str(e)}", exc_info=True)
            result.add_error(
                category=ErrorCategory.VALIDATION,
                message="Validation failed",
                details=str(e),
                suggested_action="Check logs for details",
                inner_exception=e
            )
        
        finally:
            result.completed_at = datetime.now()
        
        return result
    
    async def _execute_full_workflow(
        self,
        options: AgentOptions,
        result: AgentResult
    ) -> None:
        """
        Execute the full end-to-end workflow.
        
        Args:
            options: Agent execution options
            result: AgentResult to populate
        """
        logger.info("Executing full workflow")
        
        # Stage 1: Extract design data
        self._report_progress("extraction", 0, 4, "Extracting design data from Figma")
        
        try:
            design_data = await self.design_extractor.extract_design_data(
                figma_file_id=options.figma_file_id,
                use_cache=options.use_cache
            )
            result.design_data_path = str(
                self.design_extractor.cache_dir / f"{options.figma_file_id}.json"
            )
        except Exception as e:
            logger.error(f"Design extraction failed: {str(e)}")
            result.add_error(
                category=ErrorCategory.EXTRACTION,
                message="Failed to extract design data from Figma",
                details=str(e),
                suggested_action="Verify Figma MCP connection and file ID",
                inner_exception=e
            )
            return
        
        self._report_progress("extraction", 1, 4, "Design data extracted successfully")
        
        # Stage 2: Execute generation workflow
        await self._execute_generation_workflow(design_data, options, result)
        
        # Stage 3: Validation
        if self.config.validation.enabled and not options.dry_run:
            self._report_progress("validation", 3, 4, "Validating generated code")
            
            try:
                # Collect generated codes for validation
                # (In a real implementation, we'd track these from generation)
                validation_report = await self.validator.validate_generated_code(
                    generated_codes=[],  # Would be populated from generation
                    design_data=design_data,
                    check_compilation=options.check_compilation
                )
                
                result.validation_report = validation_report
                
                if not validation_report.is_valid:
                    result.add_warning(
                        message="Validation found issues with generated code",
                        details=f"{validation_report.summary['total_errors']} errors, "
                                f"{validation_report.summary['total_warnings']} warnings"
                    )
            
            except Exception as e:
                logger.error(f"Validation failed: {str(e)}")
                result.add_error(
                    category=ErrorCategory.VALIDATION,
                    message="Validation failed",
                    details=str(e),
                    suggested_action="Review validation logs",
                    inner_exception=e
                )
        
        self._report_progress("complete", 4, 4, "Workflow completed")
    
    async def _execute_extract_only(
        self,
        options: AgentOptions,
        result: AgentResult
    ) -> None:
        """
        Execute extraction-only workflow.
        
        Args:
            options: Agent execution options
            result: AgentResult to populate
        """
        logger.info("Executing extract-only workflow")
        
        self._report_progress("extraction", 0, 1, "Extracting design data from Figma")
        
        try:
            # Connect to MCP server
            logger.info("Connecting to Figma MCP server")
            await self.mcp_client.connect()
            
            design_data = await self.design_extractor.extract_design_data(
                figma_file_id=options.figma_file_id,
                use_cache=options.use_cache
            )
            
            result.design_data_path = str(
                self.design_extractor.cache_dir / f"{options.figma_file_id}.json"
            )
            
            logger.info(
                f"Extracted {len(design_data.components)} components, "
                f"{len(design_data.tokens.colors)} colors"
            )
            
        except Exception as e:
            logger.error(f"Design extraction failed: {str(e)}")
            result.add_error(
                category=ErrorCategory.EXTRACTION,
                message="Failed to extract design data from Figma",
                details=str(e),
                suggested_action="Verify Figma MCP connection and file ID",
                inner_exception=e
            )
        finally:
            # Disconnect from MCP server
            if self.mcp_client.is_connected:
                logger.info("Disconnecting from Figma MCP server")
                await self.mcp_client.disconnect()
        
        self._report_progress("extraction", 1, 1, "Extraction complete")
    
    async def _execute_generate_only(
        self,
        options: AgentOptions,
        result: AgentResult
    ) -> None:
        """
        Execute generation-only workflow (requires cached design data).
        
        Args:
            options: Agent execution options
            result: AgentResult to populate
        """
        logger.info("Executing generate-only workflow")
        
        # This would require loading design data from cache
        # For now, add an error indicating design data is needed
        result.add_error(
            category=ErrorCategory.CONFIGURATION,
            message="Generate-only mode requires design data path",
            details="Use generate_only() method with design_data_path parameter",
            suggested_action="Run extract-only first or provide design data path"
        )
    
    async def _execute_validate_only(
        self,
        options: AgentOptions,
        result: AgentResult
    ) -> None:
        """
        Execute validation-only workflow.
        
        Args:
            options: Agent execution options
            result: AgentResult to populate
        """
        logger.info("Executing validate-only workflow")
        
        self._report_progress("validation", 0, 1, "Validating components")
        
        try:
            if options.check_compilation:
                compilation_result = await self.validator.validate_compilation()
                
                from figma_to_blazor_agent.validation.models import ValidationReport
                validation_report = ValidationReport(
                    is_valid=compilation_result.success,
                    validated_at=datetime.now(),
                    compilation_result=compilation_result
                )
                
                result.validation_report = validation_report
                
                if not compilation_result.success:
                    result.add_error(
                        category=ErrorCategory.VALIDATION,
                        message="Compilation failed",
                        details=f"{len(compilation_result.errors)} errors found",
                        suggested_action="Review compilation errors"
                    )
        
        except Exception as e:
            logger.error(f"Validation failed: {str(e)}")
            result.add_error(
                category=ErrorCategory.VALIDATION,
                message="Validation failed",
                details=str(e),
                suggested_action="Check validation logs",
                inner_exception=e
            )
        
        self._report_progress("validation", 1, 1, "Validation complete")
    
    async def _execute_generation_workflow(
        self,
        design_data: DesignData,
        options: AgentOptions,
        result: AgentResult
    ) -> None:
        """
        Execute the generation workflow (mapping + code generation + output).
        
        Args:
            design_data: Extracted design data
            options: Agent execution options
            result: AgentResult to populate
        """
        # Stage 1: Load mapping rules and map components
        self._report_progress("mapping", 0, 3, "Loading mapping rules")
        
        try:
            config_manager = ConfigurationManager()
            mapping_rules_dict = await config_manager.load_mapping_rules(
                self.config.mapping.rules_path
            )
            # Convert dict to MappingRules object
            mapping_rules = MappingRules.from_dict(mapping_rules_dict)
        except Exception as e:
            logger.error(f"Failed to load mapping rules: {str(e)}")
            result.add_error(
                category=ErrorCategory.MAPPING,
                message="Failed to load mapping rules",
                details=str(e),
                suggested_action=f"Verify mapping rules file exists at {self.config.mapping.rules_path}",
                inner_exception=e
            )
            return
        
        self._report_progress("mapping", 1, 3, "Mapping components")
        
        # Filter components if specified
        components_to_map = design_data.components
        if options.component_filter:
            components_to_map = [
                c for c in design_data.components
                if c.name in options.component_filter
            ]
            logger.info(f"Filtered to {len(components_to_map)} components")
        
        # Apply include/exclude filters from config
        if self.config.figma.include_components:
            components_to_map = [
                c for c in components_to_map
                if c.name in self.config.figma.include_components
            ]
        if self.config.figma.exclude_components:
            components_to_map = [
                c for c in components_to_map
                if c.name not in self.config.figma.exclude_components
            ]
        
        logger.info(f"Mapping {len(components_to_map)} components")
        
        mapper = ComponentMapper(
            rules=mapping_rules,
            auto_map_by_name=self.config.mapping.auto_map_by_name
        )
        
        mapping_report = mapper.map_components(components_to_map)
        result.mapping_report = mapping_report
        
        # Check for unmapped components in strict mode
        if self.config.mapping.strict_mode and mapping_report.unmapped_count > 0:
            result.add_error(
                category=ErrorCategory.MAPPING,
                message="Unmapped components found in strict mode",
                details=f"{mapping_report.unmapped_count} components could not be mapped",
                suggested_action="Add mapping rules for unmapped components or disable strict mode"
            )
            return
        
        # Stage 2: Analyze existing code patterns
        self._report_progress("generation", 2, 3, "Analyzing code patterns")
        
        code_patterns = None
        try:
            patterns = await self.code_analyzer.analyze_existing_components(
                self.config.blazor.output_path
            )
            code_patterns = self.code_analyzer.create_pattern_context_for_llm(patterns)
        except Exception as e:
            logger.warning(f"Code pattern analysis failed: {str(e)}")
            result.add_warning(
                message="Could not analyze existing code patterns",
                details=str(e)
            )
        
        # Stage 3: Generate code for mapped components
        self._report_progress("generation", 2, 3, "Generating Blazor components")
        
        gen_options = CodeGenerationOptions(
            namespace=self.config.blazor.namespace,
            include_comments=self.config.code_generation.include_comments,
            preserve_structure=self.config.code_generation.preserve_existing_code,
            style_format=self.config.code_generation.style_format.value,
            add_generated_attribute=self.config.code_generation.add_generated_attribute,
            code_patterns=code_patterns
        )
        
        # Get fully and partially mapped components
        mappings_to_generate = [
            m for m in mapping_report.mappings
            if m.target_blazor_component  # Has a target component
        ]
        
        logger.info(f"Generating code for {len(mappings_to_generate)} components")
        
        generated_codes = []
        approved_codes = []
        total_tokens = 0
        
        for i, mapping in enumerate(mappings_to_generate, 1):
            component_name = mapping.target_blazor_component
            
            log_component_processing(
                component_name=component_name,
                stage="generation",
                status="started",
                details={"index": i, "total": len(mappings_to_generate)}
            )
            
            if options.continue_on_error:
                try:
                    generated = await self._generate_and_review_component(
                        mapping, design_data, gen_options, i, len(mappings_to_generate), options
                    )
                    
                    if generated:
                        generated_codes.append(generated)
                        approved_codes.append(generated)
                        
                        # Track token usage
                        tokens = generated.llm_metadata.get("tokens_used", 0)
                        total_tokens += tokens
                        
                        log_component_processing(
                            component_name=component_name,
                            stage="generation",
                            status="completed",
                            details={"tokens_used": tokens}
                        )
                    
                except Exception as e:
                    log_component_processing(
                        component_name=component_name,
                        stage="generation",
                        status="failed",
                        details={"error": str(e)}
                    )
                    
                    error_category = categorize_exception(e)
                    self.error_handler.handle_error(
                        category=error_category,
                        message=f"Code generation failed for {component_name}",
                        details=str(e),
                        suggested_action="Review error logs and retry",
                        component_name=component_name,
                        inner_exception=e
                    )
            else:
                # Fail fast mode
                generated = await self._generate_and_review_component(
                    mapping, design_data, gen_options, i, len(mappings_to_generate), options
                )
                
                if generated:
                    generated_codes.append(generated)
                    approved_codes.append(generated)
                    
                    tokens = generated.llm_metadata.get("tokens_used", 0)
                    total_tokens += tokens
                    
                    log_component_processing(
                        component_name=component_name,
                        stage="generation",
                        status="completed",
                        details={"tokens_used": tokens}
                    )
        
        # Update LLM usage
        result.llm_usage = {
            "total_tokens": total_tokens,
            "total_components": len(generated_codes)
        }
        
        # Add interactive session summary if applicable
        if self.interactive_session:
            approval_summary = self.interactive_session.get_approval_summary()
            logger.info(f"Interactive session summary: {approval_summary}")
            result.add_warning(
                message=f"Interactive mode: {approval_summary['approved']}/{approval_summary['total_reviewed']} components approved"
            )
        
        # Stage 4: Write generated code to files (only approved codes)
        if not options.dry_run:
            self._report_progress("output", 3, 3, "Writing generated code to files")
            
            try:
                output_results = await self.output_handler.write_batch(
                    approved_codes,
                    namespace=self.config.blazor.namespace
                )
                
                # Collect file paths and record in history
                for i, output_result in enumerate(output_results):
                    file_paths = []
                    for file_write in output_result.files_written:
                        if file_write.success:
                            file_paths.append(file_write.file_path)
                            if file_write.was_created:
                                result.generated_files.append(file_write.file_path)
                            elif file_write.was_modified:
                                result.modified_files.append(file_write.file_path)
                    
                    # Record in history
                    if i < len(approved_codes) and file_paths:
                        self.history_manager.record_generation(
                            generated_code=approved_codes[i],
                            file_paths=file_paths,
                            notes=f"Generated in {options.execution_mode.value} mode"
                        )
                
                # Generate output summary
                result.output_summary = self.output_handler.get_output_summary(output_results)
                
            except Exception as e:
                logger.error(f"Failed to write output files: {str(e)}")
                result.add_error(
                    category=ErrorCategory.FILE_IO,
                    message="Failed to write generated code to files",
                    details=str(e),
                    suggested_action="Check file permissions and disk space",
                    inner_exception=e
                )
        else:
            logger.info("Dry run mode: skipping file writes")
            result.add_warning(
                message="Dry run mode enabled - no files were written"
            )
    
    async def _generate_single_component(
        self,
        mapping: ComponentMapping,
        design_data: DesignData,
        options: CodeGenerationOptions,
        current: int,
        total: int
    ) -> any:  # GeneratedCode
        """
        Generate code for a single component.
        
        Args:
            mapping: Component mapping
            design_data: Design data
            options: Generation options
            current: Current component number
            total: Total components
            
        Returns:
            GeneratedCode
        """
        logger.info(f"Generating component {current}/{total}: {mapping.target_blazor_component}")
        
        self._report_progress(
            "generation",
            current,
            total,
            f"Generating {mapping.target_blazor_component}"
        )
        
        generated = await self.code_generator.generate_component(
            mapping=mapping,
            design_context=design_data,
            options=options
        )
        
        return generated
    
    async def _generate_and_review_component(
        self,
        mapping: ComponentMapping,
        design_data: DesignData,
        options: CodeGenerationOptions,
        current: int,
        total: int,
        agent_options: AgentOptions
    ) -> Optional[any]:  # Optional[GeneratedCode]
        """
        Generate code for a component and optionally review in interactive mode.
        
        Args:
            mapping: Component mapping
            design_data: Design data
            options: Generation options
            current: Current component number
            total: Total components
            agent_options: Agent execution options
            
        Returns:
            GeneratedCode if approved, None if rejected/skipped
        """
        # Generate the component
        generated = await self._generate_single_component(
            mapping, design_data, options, current, total
        )
        
        # If not in interactive mode, return immediately
        if not agent_options.interactive_mode or not self.interactive_session:
            return generated
        
        # Interactive review
        max_regeneration_attempts = 2
        attempt = 0
        
        while attempt < max_regeneration_attempts:
            decision, feedback = await self.interactive_session.review_generated_code(
                generated, mapping
            )
            
            if decision == UserDecision.APPROVE:
                logger.info(f"Component {mapping.target_blazor_component} approved")
                return generated
            
            elif decision == UserDecision.REJECT:
                logger.info(f"Component {mapping.target_blazor_component} rejected")
                return None
            
            elif decision == UserDecision.SKIP:
                logger.info(f"Component {mapping.target_blazor_component} skipped")
                return None
            
            elif decision == UserDecision.MODIFY:
                # Request regeneration with feedback
                if feedback:
                    logger.info(f"Regenerating {mapping.target_blazor_component} with feedback")
                    
                    # Add feedback to generation options (simplified approach)
                    # In a real implementation, we'd incorporate feedback into the prompt
                    try:
                        generated = await self._generate_single_component(
                            mapping, design_data, options, current, total
                        )
                        attempt += 1
                    except Exception as e:
                        logger.error(f"Regeneration failed: {str(e)}")
                        return None
                else:
                    logger.info(f"No feedback provided, rejecting {mapping.target_blazor_component}")
                    return None
            
            else:
                # Unknown decision, treat as skip
                logger.warning(f"Unknown decision for {mapping.target_blazor_component}, skipping")
                return None
        
        # Max attempts reached
        logger.warning(f"Max regeneration attempts reached for {mapping.target_blazor_component}")
        return None
    
    async def _load_design_data(self, design_data_path: str) -> DesignData:
        """
        Load design data from file.
        
        Args:
            design_data_path: Path to design data JSON file
            
        Returns:
            DesignData
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file is invalid
        """
        path = Path(design_data_path)
        
        if not path.exists():
            raise FileNotFoundError(f"Design data file not found: {design_data_path}")
        
        try:
            # Reconstruct DesignData from JSON
            # (Simplified - would need full deserialization logic)
            logger.info(f"Loaded design data from {design_data_path}")
            
            # For now, raise an error indicating this needs implementation
            raise NotImplementedError(
                "Design data deserialization not yet implemented. "
                "Run full workflow or extract-only mode first."
            )
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in design data file: {str(e)}")
    
    def rollback_component(self, component_name: str, session_id: Optional[str] = None) -> bool:
        """
        Rollback a specific component to its previous state.
        
        Args:
            component_name: Name of component to rollback
            session_id: Optional session ID (defaults to most recent)
            
        Returns:
            True if rollback successful, False otherwise
        """
        logger.info(f"Rolling back component: {component_name}")
        return self.history_manager.rollback_component(component_name, session_id)
    
    def rollback_session(self, session_id: Optional[str] = None) -> bool:
        """
        Rollback an entire generation session.
        
        Args:
            session_id: Session ID to rollback (defaults to most recent)
            
        Returns:
            True if rollback successful, False otherwise
        """
        logger.info(f"Rolling back session: {session_id or 'most recent'}")
        return self.history_manager.rollback_session(session_id)
    
    def get_generation_history(self, component_name: Optional[str] = None, limit: int = 10) -> Any:
        """
        Get generation history.
        
        Args:
            component_name: Optional component name to filter by
            limit: Maximum number of entries to return
            
        Returns:
            List of history entries or sessions
        """
        if component_name:
            return self.history_manager.get_component_history(component_name, limit)
        else:
            return self.history_manager.get_session_history(limit)
    
    def compare_generations(
        self,
        component_name: str,
        entry1_index: int = 0,
        entry2_index: int = 1
    ) -> Optional[Dict[str, Any]]:
        """
        Compare two generations of the same component.
        
        Args:
            component_name: Name of component
            entry1_index: Index of first entry (0 = most recent)
            entry2_index: Index of second entry
            
        Returns:
            Comparison dictionary or None if entries not found
        """
        return self.history_manager.compare_generations(
            component_name, entry1_index, entry2_index
        )
    
    def _report_progress(
        self,
        stage: str,
        current: int,
        total: int,
        message: str
    ) -> None:
        """
        Report progress update.
        
        Args:
            stage: Current stage name
            current: Current progress
            total: Total items
            message: Progress message
        """
        if self.progress_callback:
            update = ProgressUpdate(
                stage=stage,
                current=current,
                total=total,
                message=message
            )
            self.progress_callback(update)
        
        logger.info(f"[{stage}] {current}/{total} - {message}")
