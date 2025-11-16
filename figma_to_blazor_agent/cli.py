"""
CLI interface for the Figma-to-Blazor Agent
"""

import sys
import asyncio
import json
from pathlib import Path
from typing import Optional, List
import click
from loguru import logger

from figma_to_blazor_agent import __version__
from figma_to_blazor_agent.config.manager import ConfigurationManager, ConfigurationError
from figma_to_blazor_agent.orchestrator.orchestrator import AgentOrchestrator
from figma_to_blazor_agent.orchestrator.models import AgentOptions, ExecutionMode, ProgressUpdate
from figma_to_blazor_agent.utils.logging_config import setup_logging


# Global options that apply to all commands
@click.group()
@click.version_option(version=__version__)
@click.option(
    '--config',
    '-c',
    'config_path',
    type=click.Path(),
    default='config.json',
    help='Path to configuration file (default: config.json)'
)
@click.option(
    '--dry-run',
    is_flag=True,
    help='Run without writing any files'
)
@click.option(
    '--verbose',
    '-v',
    is_flag=True,
    help='Enable verbose logging'
)
@click.option(
    '--debug',
    is_flag=True,
    help='Enable debug logging with separate debug file'
)
@click.option(
    '--json-logs',
    is_flag=True,
    help='Enable JSON structured logging'
)
@click.option(
    '--log-file',
    type=click.Path(),
    help='Custom log file path (default: logs/agent.log)'
)
@click.pass_context
def main(ctx, config_path: str, dry_run: bool, verbose: bool, debug: bool, json_logs: bool, log_file: Optional[str]):
    """
    Figma-to-Blazor Agent - Extract designs from Figma and generate Blazor components.
    
    This tool automates the process of extracting design tokens and components from Figma
    design systems and generating or adapting custom Blazor components that wrap MudBlazor.
    
    \b
    Examples:
        # Run full workflow
        figma-to-blazor run --figma-file YOUR_FILE_ID
        
        # Extract design data only
        figma-to-blazor extract --figma-file YOUR_FILE_ID
        
        # Generate from cached design data
        figma-to-blazor generate --design-data ./cache/design.json
        
        # Validate existing components
        figma-to-blazor validate --compile
    """
    # Ensure context object exists
    ctx.ensure_object(dict)
    
    # Store global options in context
    ctx.obj['config_path'] = config_path
    ctx.obj['dry_run'] = dry_run
    ctx.obj['verbose'] = verbose
    
    # Setup logging with enhanced options
    log_level = "DEBUG" if (verbose or debug) else "INFO"
    setup_logging(
        log_level=log_level,
        log_file=log_file,
        enable_console=True,
        enable_file=True,
        enable_json_logs=json_logs,
        enable_debug_file=debug,
        rotation="10 MB",
        retention="7 days",
        compression="zip"
    )


@main.command()
@click.option(
    '--figma-file',
    '-f',
    'figma_file_id',
    required=True,
    help='Figma file ID to extract design data from'
)
@click.option(
    '--no-cache',
    is_flag=True,
    help='Force fresh extraction, ignore cached data'
)
@click.option(
    '--output',
    '-o',
    'output_path',
    type=click.Path(),
    help='Custom output path for extracted design data'
)
@click.pass_context
def extract(ctx, figma_file_id: str, no_cache: bool, output_path: Optional[str]):
    """
    Extract design data from Figma.
    
    This command connects to Figma via MCP and extracts design tokens (colors, spacing,
    typography) and component definitions. The extracted data is cached for use in
    subsequent generation commands.
    
    \b
    Examples:
        figma-to-blazor extract --figma-file abc123xyz
        figma-to-blazor extract -f abc123xyz --no-cache
    """
    config_path = ctx.obj['config_path']
    dry_run = ctx.obj['dry_run']
    
    click.echo(f"🎨 Extracting design data from Figma file: {figma_file_id}")
    
    try:
        # Run async extraction
        result = asyncio.run(_run_extract(
            config_path=config_path,
            figma_file_id=figma_file_id,
            use_cache=not no_cache,
            dry_run=dry_run
        ))
        
        # Display results
        if result.success:
            click.echo(f"\n✅ Extraction completed successfully!")
            if result.design_data_path:
                click.echo(f"📁 Design data saved to: {result.design_data_path}")
            _display_result_summary(result)
        else:
            click.echo(f"\n❌ Extraction failed!")
            _display_errors(result)
            sys.exit(1)
            
    except ConfigurationError as e:
        click.echo(f"❌ Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        logger.exception("Extract command failed")
        sys.exit(1)


@main.command()
@click.option(
    '--design-data',
    '-d',
    'design_data_path',
    type=click.Path(exists=True),
    help='Path to cached design data file'
)
@click.option(
    '--components',
    '-c',
    'component_filter',
    multiple=True,
    help='Specific component names to generate (can be specified multiple times)'
)
@click.option(
    '--interactive',
    '-i',
    is_flag=True,
    help='Enable interactive mode for reviewing generated code'
)
@click.pass_context
def generate(
    ctx,
    design_data_path: Optional[str],
    component_filter: tuple,
    interactive: bool
):
    """
    Generate Blazor components from design data.
    
    This command generates Blazor component code from previously extracted design data.
    It maps Figma components to Blazor components and uses LLM to generate code that
    matches the design specifications.
    
    \b
    Examples:
        figma-to-blazor generate --design-data ./cache/design.json
        figma-to-blazor generate -d ./cache/design.json --components Button Input
        figma-to-blazor generate -d ./cache/design.json --interactive
    """
    config_path = ctx.obj['config_path']
    dry_run = ctx.obj['dry_run']
    
    if not design_data_path:
        click.echo("❌ Error: --design-data is required for generate command", err=True)
        click.echo("Hint: Run 'extract' command first to create design data", err=True)
        sys.exit(1)
    
    click.echo(f"🔨 Generating Blazor components from: {design_data_path}")
    
    # Convert component filter tuple to list
    component_list = list(component_filter) if component_filter else None
    
    if component_list:
        click.echo(f"📋 Filtering to components: {', '.join(component_list)}")
    
    if interactive:
        click.echo("🤝 Interactive mode enabled - you'll review each component")
    
    try:
        # Run async generation
        result = asyncio.run(_run_generate(
            config_path=config_path,
            design_data_path=design_data_path,
            component_filter=component_list,
            interactive=interactive,
            dry_run=dry_run
        ))
        
        # Display results
        if result.success:
            click.echo(f"\n✅ Generation completed successfully!")
            _display_result_summary(result)
        else:
            click.echo(f"\n❌ Generation failed!")
            _display_errors(result)
            sys.exit(1)
            
    except ConfigurationError as e:
        click.echo(f"❌ Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        logger.exception("Generate command failed")
        sys.exit(1)


@main.command()
@click.option(
    '--compile',
    is_flag=True,
    default=True,
    help='Check if generated code compiles (default: enabled)'
)
@click.option(
    '--no-compile',
    is_flag=True,
    help='Skip compilation check'
)
@click.pass_context
def validate(ctx, compile: bool, no_compile: bool):
    """
    Validate generated components.
    
    This command validates existing Blazor components by checking compilation and
    comparing against design specifications. Useful for verifying that generated
    code is correct and compiles without errors.
    
    \b
    Examples:
        figma-to-blazor validate
        figma-to-blazor validate --no-compile
    """
    config_path = ctx.obj['config_path']
    
    # Handle compile flag logic
    check_compilation = compile and not no_compile
    
    click.echo("🔍 Validating generated components...")
    
    try:
        # Run async validation
        result = asyncio.run(_run_validate(
            config_path=config_path,
            check_compilation=check_compilation
        ))
        
        # Display results
        if result.success:
            click.echo(f"\n✅ Validation completed successfully!")
            _display_validation_results(result)
        else:
            click.echo(f"\n❌ Validation failed!")
            _display_errors(result)
            sys.exit(1)
            
    except ConfigurationError as e:
        click.echo(f"❌ Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        logger.exception("Validate command failed")
        sys.exit(1)


@main.command()
@click.option(
    '--figma-file',
    '-f',
    'figma_file_id',
    required=True,
    help='Figma file ID to process'
)
@click.option(
    '--components',
    '-c',
    'component_filter',
    multiple=True,
    help='Specific component names to process (can be specified multiple times)'
)
@click.option(
    '--interactive',
    '-i',
    is_flag=True,
    help='Enable interactive mode for reviewing generated code'
)
@click.option(
    '--no-cache',
    is_flag=True,
    help='Force fresh extraction, ignore cached data'
)
@click.option(
    '--skip-validation',
    is_flag=True,
    help='Skip validation step'
)
@click.pass_context
def run(
    ctx,
    figma_file_id: str,
    component_filter: tuple,
    interactive: bool,
    no_cache: bool,
    skip_validation: bool
):
    """
    Run the full end-to-end workflow.
    
    This command executes the complete workflow: extract design data from Figma,
    map components, generate Blazor code, and validate the output. This is the
    most common command for day-to-day usage.
    
    \b
    Examples:
        figma-to-blazor run --figma-file abc123xyz
        figma-to-blazor run -f abc123xyz --components Button Input
        figma-to-blazor run -f abc123xyz --interactive --dry-run
    """
    config_path = ctx.obj['config_path']
    dry_run = ctx.obj['dry_run']
    
    click.echo(f"🚀 Running full workflow for Figma file: {figma_file_id}")
    
    # Convert component filter tuple to list
    component_list = list(component_filter) if component_filter else None
    
    if component_list:
        click.echo(f"📋 Filtering to components: {', '.join(component_list)}")
    
    if interactive:
        click.echo("🤝 Interactive mode enabled")
    
    if dry_run:
        click.echo("🔍 Dry run mode - no files will be written")
    
    try:
        # Run async full workflow
        result = asyncio.run(_run_full_workflow(
            config_path=config_path,
            figma_file_id=figma_file_id,
            component_filter=component_list,
            interactive=interactive,
            use_cache=not no_cache,
            skip_validation=skip_validation,
            dry_run=dry_run
        ))
        
        # Display results
        if result.success:
            click.echo(f"\n✅ Workflow completed successfully!")
            _display_result_summary(result)
        else:
            click.echo(f"\n⚠️  Workflow completed with errors")
            _display_errors(result)
            sys.exit(1)
            
    except ConfigurationError as e:
        click.echo(f"❌ Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        logger.exception("Run command failed")
        sys.exit(1)


@main.command()
@click.option(
    '--output',
    '-o',
    'output_path',
    type=click.Path(),
    default='config.json',
    help='Output path for configuration template (default: config.json)'
)
@click.option(
    '--mapping-rules',
    is_flag=True,
    help='Also generate mapping rules template'
)
def init(output_path: str, mapping_rules: bool):
    """
    Initialize configuration files.
    
    This command generates template configuration files to help you get started.
    It creates a config.json with all available options and optionally a
    mapping-rules.json for component mappings.
    
    \b
    Examples:
        figma-to-blazor init
        figma-to-blazor init --output my-config.json
        figma-to-blazor init --mapping-rules
    """
    click.echo("📝 Initializing configuration files...")
    
    try:
        # Generate config template
        config_manager = ConfigurationManager()
        config_file = asyncio.run(config_manager.generate_default_config(output_path))
        click.echo(f"✅ Created configuration template: {config_file}")
        
        # Generate mapping rules if requested
        if mapping_rules:
            rules_file = asyncio.run(config_manager.generate_default_mapping_rules())
            click.echo(f"✅ Created mapping rules template: {rules_file}")
        
        click.echo("\n📖 Next steps:")
        click.echo(f"  1. Edit {output_path} with your Figma file ID and settings")
        click.echo(f"  2. Set your API key: export OPENAI_API_KEY=your-key-here")
        if mapping_rules:
            click.echo(f"  3. Customize mapping-rules.json for your components")
        click.echo(f"  4. Run: figma-to-blazor run --figma-file YOUR_FILE_ID")
        
    except Exception as e:
        click.echo(f"❌ Failed to create configuration: {e}", err=True)
        sys.exit(1)


# Async helper functions

async def _run_extract(
    config_path: str,
    figma_file_id: str,
    use_cache: bool,
    dry_run: bool  # Reserved for future use
):
    """Run extract workflow."""
    # Load configuration
    config_manager = ConfigurationManager()
    config = await config_manager.load_configuration(config_path)
    config_manager.validate_configuration(config)
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(
        config=config,
        progress_callback=_progress_callback
    )
    
    # Execute extraction
    result = await orchestrator.extract_only(
        figma_file_id=figma_file_id,
        use_cache=use_cache
    )
    
    return result


async def _run_generate(
    config_path: str,
    design_data_path: str,
    component_filter: Optional[List[str]],
    interactive: bool,  # Reserved for future use
    dry_run: bool  # Reserved for future use
):
    """Run generate workflow."""
    # Load configuration
    config_manager = ConfigurationManager()
    config = await config_manager.load_configuration(config_path)
    config_manager.validate_configuration(config)
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(
        config=config,
        progress_callback=_progress_callback
    )
    
    # Execute generation
    result = await orchestrator.generate_only(
        design_data_path=design_data_path,
        component_filter=component_filter
    )
    
    return result


async def _run_validate(
    config_path: str,
    check_compilation: bool
):
    """Run validate workflow."""
    # Load configuration
    config_manager = ConfigurationManager()
    config = await config_manager.load_configuration(config_path)
    config_manager.validate_configuration(config)
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(
        config=config,
        progress_callback=_progress_callback
    )
    
    # Execute validation
    result = await orchestrator.validate_only(
        check_compilation=check_compilation
    )
    
    return result


async def _run_full_workflow(
    config_path: str,
    figma_file_id: str,
    component_filter: Optional[List[str]],
    interactive: bool,
    use_cache: bool,
    skip_validation: bool,
    dry_run: bool
):
    """Run full workflow."""
    # Load configuration
    config_manager = ConfigurationManager()
    config = await config_manager.load_configuration(config_path)
    config_manager.validate_configuration(config)
    
    # Override validation setting if skip requested
    if skip_validation:
        config.validation.enabled = False
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(
        config=config,
        progress_callback=_progress_callback
    )
    
    # Create options
    options = AgentOptions(
        figma_file_id=figma_file_id,
        config_path=config_path,
        interactive_mode=interactive,
        dry_run=dry_run,
        component_filter=component_filter,
        execution_mode=ExecutionMode.FULL,
        use_cache=use_cache,
        check_compilation=not skip_validation
    )
    
    # Execute full workflow
    result = await orchestrator.execute(options)
    
    return result


def _progress_callback(update: ProgressUpdate):
    """Display progress updates."""
    percentage = update.percentage
    click.echo(f"[{update.stage}] {percentage:.0f}% - {update.message}")


def _display_result_summary(result):
    """Display result summary."""
    click.echo(f"\n📊 Summary:")
    click.echo(f"  Duration: {result.duration:.2f}s")
    
    if result.generated_files:
        click.echo(f"  Generated files: {len(result.generated_files)}")
    
    if result.modified_files:
        click.echo(f"  Modified files: {len(result.modified_files)}")
    
    if result.llm_usage:
        total_tokens = result.llm_usage.get('total_tokens', 0)
        if total_tokens > 0:
            click.echo(f"  LLM tokens used: {total_tokens:,}")
    
    if result.mapping_report:
        click.echo(f"  Mapped components: {result.mapping_report.fully_mapped_count}")
        if result.mapping_report.partially_mapped_count > 0:
            click.echo(f"  Partially mapped: {result.mapping_report.partially_mapped_count}")
        if result.mapping_report.unmapped_count > 0:
            click.echo(f"  Unmapped: {result.mapping_report.unmapped_count}")
    
    if result.warnings:
        click.echo(f"\n⚠️  Warnings: {len(result.warnings)}")
        for warning in result.warnings[:3]:
            click.echo(f"  - {warning.message}")
        if len(result.warnings) > 3:
            click.echo(f"  ... and {len(result.warnings) - 3} more")


def _display_validation_results(result):
    """Display validation results."""
    if result.validation_report:
        report = result.validation_report
        click.echo(f"\n📋 Validation Report:")
        click.echo(f"  Status: {'✅ Valid' if report.is_valid else '❌ Invalid'}")
        
        if report.compilation_result:
            comp = report.compilation_result
            click.echo(f"  Compilation: {'✅ Success' if comp.success else '❌ Failed'}")
            if comp.errors:
                click.echo(f"  Errors: {len(comp.errors)}")
                for error in comp.errors[:3]:
                    click.echo(f"    - {error}")
                if len(comp.errors) > 3:
                    click.echo(f"    ... and {len(comp.errors) - 3} more")


def _display_errors(result):
    """Display errors."""
    if result.errors:
        click.echo(f"\n❌ Errors ({len(result.errors)}):")
        for error in result.errors:
            click.echo(f"  [{error.category.value}] {error.message}")
            if error.details:
                click.echo(f"    Details: {error.details}")
            if error.suggested_action:
                click.echo(f"    💡 Suggestion: {error.suggested_action}")


if __name__ == "__main__":
    main(obj={})
