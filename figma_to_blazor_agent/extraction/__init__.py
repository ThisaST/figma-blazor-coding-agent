"""Figma design extraction module."""

from .mcp_client import (
    MCPClient,
    MCPConnectionConfig,
    MCPConnectionError,
    MCPToolError,
)
from .extractor import (
    DesignExtractor,
    DesignExtractionError,
)
from .models import (
    DesignData,
    DesignTokens,
    FigmaComponent,
    ColorToken,
    SpacingToken,
    TypographyToken,
    ShadowToken,
    RgbaColor,
    StyleProperties,
    ValidationError,
)

__all__ = [
    # MCP Client
    "MCPClient",
    "MCPConnectionConfig",
    "MCPConnectionError",
    "MCPToolError",
    # Extractor
    "DesignExtractor",
    "DesignExtractionError",
    # Models
    "DesignData",
    "DesignTokens",
    "FigmaComponent",
    "ColorToken",
    "SpacingToken",
    "TypographyToken",
    "ShadowToken",
    "RgbaColor",
    "StyleProperties",
    "ValidationError",
]
