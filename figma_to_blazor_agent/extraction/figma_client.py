"""Unified Figma client interface supporting both MCP and REST."""

from typing import Any, Dict, Optional, Protocol
from loguru import logger

from figma_to_blazor_agent.extraction.mcp_client import MCPClient, MCPConnectionConfig
from figma_to_blazor_agent.extraction.rest_client import FigmaRestClient
from figma_to_blazor_agent.config.models import FigmaConnectionMode


class FigmaClientProtocol(Protocol):
    """Protocol defining the interface for Figma clients."""
    
    async def connect(self) -> None:
        """Establish connection."""
        ...
    
    async def disconnect(self) -> None:
        """Close connection."""
        ...
    
    async def get_file(self, file_id: str) -> Dict[str, Any]:
        """Retrieve file data."""
        ...
    
    async def get_components(self, file_id: str) -> Dict[str, Any]:
        """Retrieve components."""
        ...
    
    async def get_styles(self, file_id: str) -> Dict[str, Any]:
        """Retrieve styles."""
        ...
    
    async def get_variables(self, file_id: str) -> Dict[str, Any]:
        """Retrieve variables."""
        ...
    
    @property
    def is_connected(self) -> bool:
        """Check connection status."""
        ...


class UnifiedFigmaClient:
    """
    Unified client that can use either MCP or REST API.
    
    This provides a consistent interface regardless of the underlying
    connection method.
    """
    
    def __init__(
        self,
        mode: FigmaConnectionMode,
        mcp_config: Optional[MCPConnectionConfig] = None,
        api_token: Optional[str] = None
    ):
        """
        Initialize unified Figma client.
        
        Args:
            mode: Connection mode (MCP or REST)
            mcp_config: MCP configuration (required if mode is MCP)
            api_token: Figma API token (required if mode is REST)
        """
        self.mode = mode
        self._client: Optional[FigmaClientProtocol] = None
        
        if mode == FigmaConnectionMode.MCP:
            if not mcp_config:
                raise ValueError("mcp_config is required when mode is MCP")
            self._client = MCPClient(config=mcp_config)
            logger.info("Initialized Figma client in MCP mode")
        
        elif mode == FigmaConnectionMode.REST:
            if not api_token:
                raise ValueError("api_token is required when mode is REST")
            self._client = FigmaRestClient(api_token=api_token)
            logger.info("Initialized Figma client in REST mode")
        
        else:
            raise ValueError(f"Unsupported connection mode: {mode}")
    
    async def connect(self) -> None:
        """Establish connection to Figma."""
        logger.info(f"Connecting to Figma using {self.mode.value} mode")
        await self._client.connect()
    
    async def disconnect(self) -> None:
        """Close connection to Figma."""
        logger.info(f"Disconnecting from Figma ({self.mode.value} mode)")
        await self._client.disconnect()
    
    async def get_file(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve Figma file data.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            File data
        """
        return await self._client.get_file(file_id)
    
    async def get_components(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve component definitions.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Component data
        """
        return await self._client.get_components(file_id)
    
    async def get_styles(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve style definitions.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Style data
        """
        return await self._client.get_styles(file_id)
    
    async def get_variables(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve design variables.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Variables data
        """
        return await self._client.get_variables(file_id)
    
    @property
    def is_connected(self) -> bool:
        """Check if client is connected."""
        return self._client.is_connected if self._client else False
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
