"""REST API client for Figma integration."""

import httpx
from typing import Any, Dict, Optional
from loguru import logger


class FigmaRestClient:
    """
    REST API client for Figma.
    
    Uses Figma's official REST API for data extraction.
    """
    
    def __init__(self, api_token: str):
        """
        Initialize Figma REST client.
        
        Args:
            api_token: Figma personal access token
        """
        self.api_token = api_token
        self.base_url = "https://api.figma.com/v1"
        self._client: Optional[httpx.AsyncClient] = None
    
    async def connect(self) -> None:
        """Establish HTTP client connection."""
        if not self._client:
            self._client = httpx.AsyncClient(
                headers={
                    "X-Figma-Token": self.api_token,
                    "User-Agent": "Figma-to-Blazor-Agent/1.0"
                },
                timeout=30.0,
                follow_redirects=True
            )
            logger.info("Figma REST API client initialized")
    
    async def disconnect(self) -> None:
        """Close HTTP client connection."""
        if self._client:
            await self._client.aclose()
            self._client = None
            logger.info("Figma REST API client closed")
    
    async def get_file(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve Figma file data.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            File data including document structure
            
        Raises:
            httpx.HTTPError: If API request fails
        """
        if not self._client:
            await self.connect()
        
        logger.info(f"Fetching Figma file via REST API: {file_id}")
        
        try:
            response = await self._client.get(f"{self.base_url}/files/{file_id}")
            response.raise_for_status()
            
            data = response.json()
            logger.debug(f"Retrieved file: {data.get('name', 'Unknown')}")
            
            return data
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP {e.response.status_code}: {e.response.text[:200]}")
            raise
    
    async def get_file_nodes(self, file_id: str, node_ids: list[str]) -> Dict[str, Any]:
        """
        Retrieve specific nodes from a Figma file.
        
        Args:
            file_id: Figma file identifier
            node_ids: List of node IDs to retrieve
            
        Returns:
            Node data
            
        Raises:
            httpx.HTTPError: If API request fails
        """
        if not self._client:
            await self.connect()
        
        logger.info(f"Fetching {len(node_ids)} nodes from file {file_id}")
        
        ids_param = ",".join(node_ids)
        response = await self._client.get(
            f"{self.base_url}/files/{file_id}/nodes",
            params={"ids": ids_param}
        )
        response.raise_for_status()
        
        return response.json()
    
    async def get_components(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve component definitions from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Component metadata
            
        Raises:
            httpx.HTTPError: If API request fails
        """
        if not self._client:
            await self.connect()
        
        logger.info(f"Fetching components from file {file_id}")
        
        response = await self._client.get(f"{self.base_url}/files/{file_id}/components")
        response.raise_for_status()
        
        return response.json()
    
    async def get_styles(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve style definitions from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Style metadata
            
        Raises:
            httpx.HTTPError: If API request fails
        """
        if not self._client:
            await self.connect()
        
        logger.info(f"Fetching styles from file {file_id}")
        
        response = await self._client.get(f"{self.base_url}/files/{file_id}/styles")
        response.raise_for_status()
        
        return response.json()
    
    async def get_variables(self, file_id: str) -> Dict[str, Any]:
        """
        Retrieve design variables from Figma file.
        
        Args:
            file_id: Figma file identifier
            
        Returns:
            Variables data
            
        Raises:
            httpx.HTTPError: If API request fails
        """
        if not self._client:
            await self.connect()
        
        logger.info(f"Fetching variables from file {file_id}")
        
        response = await self._client.get(
            f"{self.base_url}/files/{file_id}/variables/local"
        )
        response.raise_for_status()
        
        return response.json()
    
    @property
    def is_connected(self) -> bool:
        """Check if client is initialized."""
        return self._client is not None
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
