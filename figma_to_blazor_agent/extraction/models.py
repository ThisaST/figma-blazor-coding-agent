"""Data models for design extraction."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum


class TokenType(str, Enum):
    """Types of design tokens."""
    COLOR = "color"
    SPACING = "spacing"
    TYPOGRAPHY = "typography"
    SHADOW = "shadow"
    BORDER_RADIUS = "border_radius"
    OPACITY = "opacity"


@dataclass
class RgbaColor:
    """RGBA color representation."""
    r: float  # 0-255
    g: float  # 0-255
    b: float  # 0-255
    a: float = 1.0  # 0-1
    
    def to_hex(self) -> str:
        """Convert to hex color string."""
        return f"#{int(self.r):02x}{int(self.g):02x}{int(self.b):02x}"
    
    def to_rgba_string(self) -> str:
        """Convert to CSS rgba string."""
        return f"rgba({int(self.r)}, {int(self.g)}, {int(self.b)}, {self.a})"


@dataclass
class ColorToken:
    """Design token for colors."""
    name: str
    hex_value: str
    rgba: RgbaColor
    css_variable: str
    description: Optional[str] = None


@dataclass
class SpacingToken:
    """Design token for spacing values."""
    name: str
    value: float
    unit: str = "px"  # px, rem, em
    css_variable: str = ""
    description: Optional[str] = None


@dataclass
class TypographyToken:
    """Design token for typography styles."""
    name: str
    font_family: str
    font_size: float
    font_weight: str
    line_height: float
    letter_spacing: float = 0.0
    css_variable: str = ""
    description: Optional[str] = None


@dataclass
class ShadowToken:
    """Design token for shadow effects."""
    name: str
    offset_x: float
    offset_y: float
    blur_radius: float
    spread_radius: float
    color: RgbaColor
    css_value: str
    description: Optional[str] = None


@dataclass
class StyleProperties:
    """Style properties for a component."""
    background_color: Optional[str] = None
    text_color: Optional[str] = None
    border_color: Optional[str] = None
    border_width: Optional[float] = None
    border_radius: Optional[float] = None
    padding: Optional[Dict[str, float]] = None
    margin: Optional[Dict[str, float]] = None
    font_family: Optional[str] = None
    font_size: Optional[float] = None
    font_weight: Optional[str] = None
    opacity: Optional[float] = None
    shadow: Optional[str] = None
    raw_styles: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FigmaComponent:
    """Representation of a Figma component."""
    id: str
    name: str
    type: str
    properties: Dict[str, Any] = field(default_factory=dict)
    children: List['FigmaComponent'] = field(default_factory=list)
    styles: StyleProperties = field(default_factory=StyleProperties)
    description: Optional[str] = None
    
    def __post_init__(self):
        """Ensure children are FigmaComponent instances."""
        if self.children:
            self.children = [
                child if isinstance(child, FigmaComponent) else FigmaComponent(**child)
                for child in self.children
            ]


@dataclass
class DesignTokens:
    """Collection of design tokens extracted from Figma."""
    colors: Dict[str, ColorToken] = field(default_factory=dict)
    spacing: Dict[str, SpacingToken] = field(default_factory=dict)
    typography: Dict[str, TypographyToken] = field(default_factory=dict)
    shadows: Dict[str, ShadowToken] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "colors": {k: v.__dict__ for k, v in self.colors.items()},
            "spacing": {k: v.__dict__ for k, v in self.spacing.items()},
            "typography": {k: v.__dict__ for k, v in self.typography.items()},
            "shadows": {k: v.__dict__ for k, v in self.shadows.items()},
        }


@dataclass
class DesignData:
    """Complete design data extracted from Figma."""
    file_id: str
    file_name: str
    extracted_at: datetime
    tokens: DesignTokens
    components: List[FigmaComponent] = field(default_factory=list)
    raw_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "file_id": self.file_id,
            "file_name": self.file_name,
            "extracted_at": self.extracted_at.isoformat(),
            "tokens": self.tokens.to_dict(),
            "components": [
                {
                    "id": c.id,
                    "name": c.name,
                    "type": c.type,
                    "properties": c.properties,
                    "description": c.description,
                }
                for c in self.components
            ],
        }


class DesignExtractionError(Exception):
    """Raised when design extraction fails."""
    pass


class ValidationError(Exception):
    """Raised when extracted data validation fails."""
    pass
