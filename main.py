#!/usr/bin/env python3
"""
Main entry point for the Figma-to-Blazor Agent.

This module provides a factory pattern for creating and initializing all
components of the agent system with proper dependency injection.
"""

import sys
import asyncio
import signal
from pathlib import Path
from typing import Optional
from loguru import logger

from figma_to_blazor_agent import __version__
from figma_to_blazor_agent.cli import main as cli_main
from figma_to_blazor_agent.config.manager import ConfigurationManager
from figma_to_blazor_agent.config.models import AgentConfiguration
from figma_to_blazor_agent.extraction.mcp_client import MCPClient
from figma_to_blazor_agent.generation.llm_client import create_llm_client
from figma_to_blazor_agent.orchestrator.orchestrator import AgentOrchestrator
from figma_to_blazor_agent.utils.logging_config import setup_logging
from figma_to_blazor_agent.utils.error_handling import ErrorHandler


class AgentFactory:
    """
    Factory for creating agent components with proper dependency injection.
    """
    
    def __init__(self):
        """Initialize the factory."""
        self.config: Optional[AgentConfiguration] = None
        self.error_handler: Optional[ErrorHandler] = None
        self.mcp_client: Optional[MCPClient] = None
        self.llm_client = None
        self.orchestrator: Optional[AgentOrchestrator] = None
        self._shutdown_handlers = []
    
    async def initialize(self, config_path: str = "config.json") -> AgentOrchestrator:
        """
        Initialize all components and return configured orchestrator.
        
        Args:
            config_path: Path to configuration file
            
        Returns:
            Configured AgentOrchestrator instance
            
        Raises:
            ConfigurationError: If configuration is invalid
            ConnectionError: If MCP connection fails
        """
        logger.info(f"Initializing Figma-to-Blazor Agent v{__version__}")
        
        # Load and validate configuration
        logger.info(f"Loading configuration from {config_path}")
        config_manager = ConfigurationManager()
        self.config = await config_manager.load_configuration(config_path)
        config_manager.validate_configuration(self.config)
        logger.info("Configuration loaded and validated successfully")
        
        # Initialize error handler
        self.error_handler = ErrorHandler()
        logger.debug("Error handler initialized")
        
        # Initialize MCP client
        logger.info(f"Initializing MCP client for server: {self.config.figma.mcp_server_name}")
        self.mcp_client = MCPClient(
            server_name=self.config.figma.mcp_server_name
        )
        # Note: MCP client connects lazily on first use
        logger.debug("MCP client initialized")
        
        # Initialize LLM client
        logger.info(f"Initializing LLM client: {self.config.llm.provider}/{self.config.llm.model}")
        self.llm_client = create_llm_client(self.config.llm)
        logger.debug("LLM client initialized")
        
        # Initialize orchestrator with all dependencies
        logger.info("Initializing agent orchestrator")
        self.orchestrator = AgentOrchestrator(
            config=self.config,
            llm_client=self.llm_client,
            mcp_client=self.mcp_client,
            error_handler=self.error_handler
        )
        logger.info("Agent orchestrator initialized successfully")
        
        return self.orchestrator
    
    async def cleanup(self):
        """
        Cleanup resources and close connections.
        """
        logger.info("Cleaning up agent resources")
        
        # Close MCP client connection
        if self.mcp_client:
            try:
                await self.mcp_client.close()
                logger.debug("MCP client connection closed")
            except Exception as e:
                logger.warning(f"Error closing MCP client: {e}")
        
        # Run any registered shutdown handlers
        for handler in self._shutdown_handlers:
            try:
                await handler()
            except Exception as e:
                logger.warning(f"Error in shutdown handler: {e}")
        
        logger.info("Cleanup completed")
    
    def register_shutdown_handler(self, handler):
        """
        Register a shutdown handler to be called during cleanup.
        
        Args:
            handler: Async callable to execute during cleanup
        """
        self._shutdown_handlers.append(handler)


# Global factory instance for signal handling
_factory: Optional[AgentFactory] = None


def setup_signal_handlers():
    """
    Setup signal handlers for graceful shutdown.
    """
    def signal_handler(signum, frame):
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}, initiating graceful shutdown")
        
        if _factory:
            # Run cleanup in event loop
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(_factory.cleanup())
                else:
                    loop.run_until_complete(_factory.cleanup())
            except Exception as e:
                logger.error(f"Error during cleanup: {e}")
        
        sys.exit(0)
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.debug("Signal handlers registered")


def main():
    """
    Main entry point for the application.
    
    This function sets up logging, signal handlers, and delegates to the CLI.
    """
    global _factory
    
    # Setup basic logging (CLI will configure it further based on options)
    setup_logging(
        log_level="INFO",
        enable_console=True,
        enable_file=False
    )
    
    # Setup signal handlers for graceful shutdown
    setup_signal_handlers()
    
    # Create factory instance
    _factory = AgentFactory()
    
    try:
        # Run CLI
        cli_main(obj={}, standalone_mode=False)
    except SystemExit as e:
        # Normal exit from CLI
        if e.code != 0:
            logger.error(f"Application exited with code {e.code}")
        sys.exit(e.code)
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(130)  # Standard exit code for SIGINT
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)
    finally:
        # Cleanup
        if _factory:
            try:
                asyncio.run(_factory.cleanup())
            except Exception as e:
                logger.error(f"Error during final cleanup: {e}")


if __name__ == "__main__":
    main()
