"""Configuration models using Pydantic for validation."""

import os
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"


class StyleFormat(str, Enum):
    """Supported style formats."""
    SCSS = "scss"
    CSS = "css"


class FigmaConnectionMode(str, Enum):
    """Figma connection mode."""
    MCP = "mcp"
    REST = "rest"


class FigmaConfig(BaseModel):
    """Configuration for Figma integration."""
    
    connection_mode: FigmaConnectionMode = Field(
        default=FigmaConnectionMode.REST,
        description="Connection mode: 'mcp' or 'rest'"
    )
    mcp_server_name: str = Field(
        default="figma",
        description="Name of the Figma MCP server (used when connection_mode is 'mcp')"
    )
    api_token: Optional[str] = Field(
        default=None,
        description="Figma API token (used when connection_mode is 'rest', can use ${ENV_VAR})"
    )
    file_id: str = Field(
        ...,
        description="Figma file identifier",
        min_length=1
    )
    include_components: Optional[List[str]] = Field(
        default=None,
        description="List of component names to include (None means all)"
    )
    exclude_components: Optional[List[str]] = Field(
        default=None,
        description="List of component names to exclude"
    )
    
    @field_validator("api_token", mode="before")
    @classmethod
    def substitute_api_token_env_vars(cls, v: Optional[str]) -> Optional[str]:
        """Substitute environment variables in API token."""
        if v is None:
            return None
        
        # Support ${VAR_NAME} format
        if v.startswith("${") and v.endswith("}"):
            env_var_name = v[2:-1]
            env_value = os.getenv(env_var_name)
            
            if env_value is None:
                # Return None to allow validation to handle it
                return None
            
            return env_value
        
        return v
    
    @field_validator("file_id")
    @classmethod
    def validate_file_id(cls, v: str) -> str:
        """Validate that file_id is not empty."""
        if not v or not v.strip():
            raise ValueError("file_id cannot be empty")
        return v.strip()


class BlazorConfig(BaseModel):
    """Configuration for Blazor code generation."""
    
    output_path: str = Field(
        default="./Components",
        description="Output directory for generated components"
    )
    namespace: str = Field(
        ...,
        description="Namespace for generated components",
        min_length=1
    )
    base_component_library: str = Field(
        default="MudBlazor",
        description="Base component library to wrap"
    )
    
    @field_validator("namespace")
    @classmethod
    def validate_namespace(cls, v: str) -> str:
        """Validate namespace format."""
        if not v or not v.strip():
            raise ValueError("namespace cannot be empty")
        # Basic validation for C# namespace format
        if not all(part.replace("_", "").isalnum() for part in v.split(".")):
            raise ValueError("namespace must be a valid C# namespace format")
        return v.strip()


class LLMConfig(BaseModel):
    """Configuration for LLM integration."""
    
    provider: LLMProvider = Field(
        ...,
        description="LLM provider to use"
    )
    model: str = Field(
        ...,
        description="Model name/identifier",
        min_length=1
    )
    api_key: Optional[str] = Field(
        default=None,
        description="API key (supports environment variable substitution)"
    )
    max_tokens: int = Field(
        default=4000,
        description="Maximum tokens for generation",
        ge=100,
        le=128000
    )
    temperature: float = Field(
        default=0.2,
        description="Temperature for generation",
        ge=0.0,
        le=2.0
    )
    fallback_model: Optional[str] = Field(
        default=None,
        description="Fallback model if primary fails"
    )
    
    @field_validator("api_key", mode="before")
    @classmethod
    def substitute_env_vars(cls, v: Optional[str]) -> Optional[str]:
        """Substitute environment variables in API key."""
        if v is None:
            return None
        
        # Support ${VAR_NAME} format
        if v.startswith("${") and v.endswith("}"):
            env_var_name = v[2:-1]
            env_value = os.getenv(env_var_name)
            if env_value is None:
                # Don't raise error during template generation, just return the template string
                # The error will be raised during validation if actually needed
                return v
            return env_value
        
        return v
    
    @model_validator(mode="after")
    def validate_api_key_required(self) -> "LLMConfig":
        """Validate that API key is provided for cloud providers."""
        if self.provider in [LLMProvider.OPENAI, LLMProvider.ANTHROPIC]:
            if not self.api_key:
                raise ValueError(f"api_key is required for {self.provider.value} provider")
            # Check if it's still a template variable (not substituted)
            if self.api_key.startswith("${") and self.api_key.endswith("}"):
                env_var_name = self.api_key[2:-1]
                raise ValueError(
                    f"Environment variable {env_var_name} not found. "
                    f"Please set it or provide the API key directly in the configuration."
                )
        return self


class MappingConfig(BaseModel):
    """Configuration for component mapping."""
    
    rules_path: str = Field(
        default="./mapping-rules.json",
        description="Path to mapping rules file"
    )
    auto_map_by_name: bool = Field(
        default=True,
        description="Automatically map components by matching names"
    )
    strict_mode: bool = Field(
        default=False,
        description="Fail if any component cannot be mapped"
    )


class CodeGenerationConfig(BaseModel):
    """Configuration for code generation."""
    
    style_format: StyleFormat = Field(
        default=StyleFormat.SCSS,
        description="Style format for generated styles"
    )
    preserve_existing_code: bool = Field(
        default=True,
        description="Preserve existing code when adapting components"
    )
    add_generated_attribute: bool = Field(
        default=True,
        description="Add generated code attribution comments"
    )
    include_comments: bool = Field(
        default=True,
        description="Include explanatory comments in generated code"
    )


class ValidationConfig(BaseModel):
    """Configuration for validation."""
    
    enabled: bool = Field(
        default=True,
        description="Enable validation of generated code"
    )
    compile_check: bool = Field(
        default=True,
        description="Check if generated code compiles"
    )
    visual_validation: bool = Field(
        default=False,
        description="Enable visual validation (screenshots)"
    )


class AgentConfiguration(BaseModel):
    """Main agent configuration."""
    
    figma: FigmaConfig
    blazor: BlazorConfig
    llm: LLMConfig
    mapping: MappingConfig
    code_generation: CodeGenerationConfig = Field(default_factory=CodeGenerationConfig)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    
    @model_validator(mode="after")
    def validate_paths(self) -> "AgentConfiguration":
        """Validate that required paths are accessible."""
        # Additional cross-field validation can be added here
        return self
    
    def model_dump_json_template(self) -> str:
        """Generate a JSON template with all fields and descriptions."""
        template = {
            "figma": {
                "mcpServerName": "figma",
                "fileId": "your-figma-file-id",
                "includeComponents": ["Button", "Input", "Card"],
                "excludeComponents": []
            },
            "blazor": {
                "outputPath": "./Components",
                "namespace": "YourApp.Components",
                "baseComponentLibrary": "MudBlazor"
            },
            "llm": {
                "provider": "openai",
                "model": "gpt-4",
                "apiKey": "${OPENAI_API_KEY}",
                "maxTokens": 4000,
                "temperature": 0.2,
                "fallbackModel": "gpt-3.5-turbo"
            },
            "mapping": {
                "rulesPath": "./mapping-rules.json",
                "autoMapByName": True,
                "strictMode": False
            },
            "codeGeneration": {
                "styleFormat": "scss",
                "preserveExistingCode": True,
                "addGeneratedAttribute": True,
                "includeComments": True
            },
            "validation": {
                "enabled": True,
                "compileCheck": True,
                "visualValidation": False
            }
        }
        
        import json
        return json.dumps(template, indent=2)
