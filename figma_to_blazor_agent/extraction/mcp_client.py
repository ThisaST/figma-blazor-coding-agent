"""MCP client wrapper for Figma integration."""

import asyncio
from typing import Any, Dict, Optional
from dataclasses import dataclass
from loguru import logger
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from figma_to_blazor_agent.utils.error_handling import RetryConfig, with_retry
from figma_to_blazor_agent.orchestrator.models import ErrorCategory


@dataclass
class MCPConnectionConfig:
    """Configuration for MCP connection."""
    
    server_name: str
    command: str = "uvx"
    args: Optional[list[str]] = None
    env: Optional[Dict[str, str]] = None
    max_retries: int = 3
    initial_backoff: float = 1.0
    max_backoff: float = 10.0


class MCPConnectionError(Exception):
    """Raised when MCP connection fails."""
    pass


class MCPToolError(Exception):
    """Raised when MCP tool call fails."""
    pass


class MCPClient:
    """
    Wrapper for python-mcp-sdk that provides connection management
    and retry logic for Figma MCP tools.
    """
    
    def __init__(self, config: MCPConnectionConfig):
        """
        Initialize MCP client.
        
        Args:
            config: MCP connection configuration
        """
        self.config = config
        self._session: Optional[ClientSession] = None
        self._read = None
        self._write = None
        self._connected = False
    
    async def connect(self) -> None:
        """
        Establish connection to MCP server with retry logic.
        
        Raises:
            MCPConnectionError: If connection fails after all retries
        """
        retries = 0
        backoff = self.config.initial_backoff
        
        while retries < self.config.max_retries:
            try:
                logger.info(
                    f"Attempting to connect to MCP server '{self.config.server_name}' "
                    f"(attempt {retries + 1}/{self.config.max_retries})"
                )
                
                # Prepare server parameters
                args = self.config.args or [self.config.server_name]
                server_params = StdioServerParameters(
                    command=self.config.command,
                    args=args,
                    env=self.config.env or {}
                )
                
                # Connect to MCP server
                read, write = await stdio_client(server_params).__aenter__()
                self._read = read
                self._write = write
                
                # Initialize session
                self._session = await ClientSession(read, write).__aenter__()
                await self._session.initialize()
                
                self._connected = True
                logger.info(f"Successfully connected to MCP server '{self.config.server_name}'")
                return
                
            except Exception as e:
                retries += 1
                logger.warning(
                    f"Failed to connect to MCP server (attempt {retries}/{self.config.max_retries}): {str(e)}"
                )
                
                if retries >= self.config.max_retries:
                    raise MCPConnectionError(
                        f"Failed to connect to MCP server '{self.config.server_name}' "
                        f"after {self.config.max_retries} attempts.\n"
                        f"Last error: {str(e)}\n\n"
                        f"Troubleshooting steps:\n"
                        f"1. Verify the MCP server is installed and accessible\n"
                        f"2. Check that environment variables are set correctly\n"
                        f"3. Ensure the server command is correct: {self.config.command} {' '.join(args)}\n"
                        f"4. Review MCP server logs for additional details"
                    ) from e
                
                # Exponential backoff
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self.config.max_backoff)
    
    async def disconnect(self) -> None:
        """Disconnect from MCP server."""
        if self._session:
            try:
                await self._session.__aexit__(None, None, None)
            except Exception as e:
                logger.warning(f"Error closing MCP session: {str(e)}")
            finally:
                self._session = None
                self._connected = False
                logger.info(f"Disconnected from MCP server '{self.config.server_name}'")

    async def call_tool(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Call an MCP tool with retry logic and error handling.
        
        Args:
            tool_name: Name of the MCP tool to call
            arguments: Arguments to pass to the tool
            
        Returns:
            Tool response as dictionary
            
        Raises:
            MCPConnectionError: If not connected to MCP server
            MCPToolError: If tool call fails after retries
        """
        if not self._connected or not self._session:
            raise MCPConnectionError(
                "Not connected to MCP server. Call connect() first."
            )
        
        retries = 0
        backoff = self.config.initial_backoff
        arguments = arguments or {}
        
        while retries < self.config.max_retries:
            try:
                logger.debug(f"Calling MCP tool '{tool_name}' with arguments: {arguments}")
                
                result = await self._session.call_tool(tool_name, arguments)
                
                logger.debug(f"MCP tool '{tool_name}' completed successfully")
                return result
                
            except Exception as e:
                retries += 1
                logger.warning(
                    f"MCP tool '{tool_name}' failed (attempt {retries}/{self.config.max_retries}): {str(e)}"
                )
                
                if retries >= self.config.max_retries:
                    raise MCPToolError(
                        f"MCP tool '{tool_name}' failed after {self.config.max_retries} attempts.\n"
                        f"Last error: {str(e)}\n"
                        f"Arguments: {arguments}"
                    ) from e
                
                # Exponential backoff
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self.config.max_backoff)
        
        # Should never reach here, but for type safety
        raise MCPToolError(f"Unexpected error calling tool '{tool_name}'")
    
    async def get_file(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve Figma file metadata and structure.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            File data including metadata and structure
            
        Raises:
            MCPToolError: If tool call fails
        """
        logger.info(f"Retrieving Figma file: {file_id}")
        return await self.call_tool("get_figma_data", {"fileKey": file_id})
    
    async def get_components(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve component definitions from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Component definitions and properties
            
        Raises:
            MCPToolError: If tool call fails
        """
        logger.info(f"Retrieving components from Figma file: {file_id}")
        return await self.call_tool("figma_get_components", {"file_id": file_id})
    
    async def get_styles(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve style definitions from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Style definitions including colors, typography, effects
            
        Raises:
            MCPToolError: If tool call fails
        """
        logger.info(f"Retrieving styles from Figma file: {file_id}")
        return await self.call_tool("figma_get_styles", {"file_id": file_id})
    
    async def get_variables(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve design tokens/variables from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Design tokens and variables
            
        Raises:
            MCPToolError: If tool call fails
        """
        logger.info(f"Retrieving variables from Figma file: {file_id}")
        return await self.call_tool("figma_get_variables", {"file_id": file_id})
    
    @property
    def is_connected(self) -> bool:
        """Check if client is connected to MCP server."""
        return self._connected
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
