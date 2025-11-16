"""Configuration manager for loading and validating agent configuration."""

import json
from pathlib import Path
from typing import Dict, Any, Optional
import aiofiles
from loguru import logger
from pydantic import ValidationError

from .models import AgentConfiguration


class ConfigurationError(Exception):
    """Raised when configuration is invalid or cannot be loaded."""
    pass


class ConfigurationManager:
    """Manages loading, validation, and access to agent configuration."""
    
    def __init__(self):
        """Initialize the configuration manager."""
        self._config: Optional[AgentConfiguration] = None
        self._mapping_rules: Optional[Dict[str, Any]] = None
    
    async def load_configuration(self, config_path: str) -> AgentConfiguration:
        """
        Load and validate configuration from a JSON file.
        
        Args:
            config_path: Path to the configuration JSON file
            
        Returns:
            Validated AgentConfiguration object
            
        Raises:
            ConfigurationError: If configuration cannot be loaded or is invalid
        """
        config_file = Path(config_path)
        
        # Check if file exists
        if not config_file.exists():
            raise ConfigurationError(
                f"Configuration file not found: {config_path}\n"
                f"Use 'generate_default_config()' to create a template."
            )
        
        # Read and parse JSON
        try:
            async with aiofiles.open(config_file, 'r', encoding='utf-8') as f:
                content = await f.read()
                config_data = json.loads(content)
        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"Invalid JSON in configuration file: {config_path}\n"
                f"Error: {str(e)}"
            )
        except Exception as e:
            raise ConfigurationError(
                f"Failed to read configuration file: {config_path}\n"
                f"Error: {str(e)}"
            )
        
        # Convert camelCase keys to snake_case for Pydantic
        config_data = self._convert_keys_to_snake_case(config_data)
        
        # Validate and create configuration object
        try:
            self._config = AgentConfiguration(**config_data)
            logger.info(f"Configuration loaded successfully from {config_path}")
            return self._config
        except ValidationError as e:
            error_messages = []
            for error in e.errors():
                field = " -> ".join(str(loc) for loc in error['loc'])
                message = error['msg']
                error_messages.append(f"  - {field}: {message}")
            
            raise ConfigurationError(
                "Configuration validation failed:\n" + "\n".join(error_messages)
            )
    
    def validate_configuration(self, config: AgentConfiguration) -> None:
        """
        Validate configuration completeness and correctness.
        
        Args:
            config: Configuration object to validate
            
        Raises:
            ConfigurationError: If configuration is invalid
        """
        errors = []
        
        # Validate output path is writable
        output_path = Path(config.blazor.output_path)
        if output_path.exists() and not output_path.is_dir():
            errors.append(f"Output path exists but is not a directory: {output_path}")
        
        # Validate mapping rules path if strict mode is enabled
        if config.mapping.strict_mode:
            mapping_path = Path(config.mapping.rules_path)
            if not mapping_path.exists():
                errors.append(
                    f"Mapping rules file not found: {mapping_path} "
                    f"(required in strict mode)"
                )
        
        # Validate LLM configuration
        if config.llm.provider.value not in ["openai", "anthropic", "ollama"]:
            errors.append(f"Unsupported LLM provider: {config.llm.provider}")
        
        if errors:
            raise ConfigurationError(
                "Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
            )
        
        logger.info("Configuration validation passed")
    
    async def load_mapping_rules(self, rules_path: str) -> Dict[str, Any]:
        """
        Load component mapping rules from a JSON file.
        
        Args:
            rules_path: Path to the mapping rules JSON file
            
        Returns:
            Dictionary containing mapping rules
            
        Raises:
            ConfigurationError: If rules cannot be loaded
        """
        rules_file = Path(rules_path)
        
        # Check if file exists
        if not rules_file.exists():
            logger.warning(f"Mapping rules file not found: {rules_path}")
            # Return empty rules structure
            return {
                "mappings": [],
                "defaultMappings": {}
            }
        
        # Read and parse JSON
        try:
            async with aiofiles.open(rules_file, 'r', encoding='utf-8') as f:
                content = await f.read()
                self._mapping_rules = json.loads(content)
            
            logger.info(f"Mapping rules loaded successfully from {rules_path}")
            return self._mapping_rules
        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"Invalid JSON in mapping rules file: {rules_path}\n"
                f"Error: {str(e)}"
            )
        except Exception as e:
            raise ConfigurationError(
                f"Failed to read mapping rules file: {rules_path}\n"
                f"Error: {str(e)}"
            )
    
    async def generate_default_config(self, output_path: str = "config.json") -> str:
        """
        Generate a default configuration template file.
        
        Args:
            output_path: Path where the template should be written
            
        Returns:
            Path to the generated configuration file
            
        Raises:
            ConfigurationError: If template cannot be written
        """
        # Create template dictionary directly without validation
        config_dict = {
            "figma": {
                "mcp_server_name": "figma",
                "file_id": "your-figma-file-id",
                "include_components": ["Button", "Input", "Card"],
                "exclude_components": []
            },
            "blazor": {
                "output_path": "./Components",
                "namespace": "YourApp.Components",
                "base_component_library": "MudBlazor"
            },
            "llm": {
                "provider": "openai",
                "model": "gpt-4",
                "api_key": "${OPENAI_API_KEY}",
                "max_tokens": 4000,
                "temperature": 0.2,
                "fallback_model": "gpt-3.5-turbo"
            },
            "mapping": {
                "rules_path": "./mapping-rules.json",
                "auto_map_by_name": True,
                "strict_mode": False
            },
            "code_generation": {
                "style_format": "scss",
                "preserve_existing_code": True,
                "add_generated_attribute": True,
                "include_comments": True
            },
            "validation": {
                "enabled": True,
                "compile_check": True,
                "visual_validation": False
            }
        }
        
        # Convert to camelCase keys
        config_dict = self._convert_keys_to_camel_case(config_dict)
        
        # Write to file
        try:
            output_file = Path(output_path)
            async with aiofiles.open(output_file, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(config_dict, indent=2))
            
            logger.info(f"Default configuration template created at {output_path}")
            return str(output_file.absolute())
        except Exception as e:
            raise ConfigurationError(
                f"Failed to write configuration template: {output_path}\n"
                f"Error: {str(e)}"
            )
    
    async def generate_default_mapping_rules(self, output_path: str = "mapping-rules.json") -> str:
        """
        Generate a default mapping rules template file.
        
        Args:
            output_path: Path where the template should be written
            
        Returns:
            Path to the generated mapping rules file
            
        Raises:
            ConfigurationError: If template cannot be written
        """
        default_rules = {
            "mappings": [
                {
                    "figmaType": "Button",
                    "blazorComponent": "CustomButton",
                    "mudBlazorBase": "MudButton",
                    "propertyMappings": {
                        "text": "Text",
                        "variant": "Variant",
                        "color": "Color",
                        "disabled": "Disabled"
                    },
                    "styleMapping": {
                        "backgroundColor": "BackgroundColor",
                        "borderRadius": "BorderRadius"
                    }
                },
                {
                    "figmaType": "Input",
                    "blazorComponent": "CustomInput",
                    "mudBlazorBase": "MudTextField",
                    "propertyMappings": {
                        "placeholder": "Placeholder",
                        "label": "Label",
                        "disabled": "Disabled",
                        "required": "Required"
                    },
                    "styleMapping": {}
                }
            ],
            "defaultMappings": {
                "color": "ColorToken",
                "spacing": "SpacingValue",
                "typography": "TypographyStyle"
            }
        }
        
        # Write to file
        try:
            output_file = Path(output_path)
            async with aiofiles.open(output_file, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(default_rules, indent=2))
            
            logger.info(f"Default mapping rules template created at {output_path}")
            return str(output_file.absolute())
        except Exception as e:
            raise ConfigurationError(
                f"Failed to write mapping rules template: {output_path}\n"
                f"Error: {str(e)}"
            )
    
    @property
    def config(self) -> Optional[AgentConfiguration]:
        """Get the currently loaded configuration."""
        return self._config
    
    @property
    def mapping_rules(self) -> Optional[Dict[str, Any]]:
        """Get the currently loaded mapping rules."""
        return self._mapping_rules
    
    @staticmethod
    def _convert_keys_to_snake_case(data: Any) -> Any:
        """Convert dictionary keys from camelCase to snake_case recursively."""
        if isinstance(data, dict):
            return {
                ConfigurationManager._camel_to_snake(key): 
                ConfigurationManager._convert_keys_to_snake_case(value)
                for key, value in data.items()
            }
        elif isinstance(data, list):
            return [ConfigurationManager._convert_keys_to_snake_case(item) for item in data]
        else:
            return data
    
    @staticmethod
    def _convert_keys_to_camel_case(data: Any) -> Any:
        """Convert dictionary keys from snake_case to camelCase recursively."""
        if isinstance(data, dict):
            return {
                ConfigurationManager._snake_to_camel(key): 
                ConfigurationManager._convert_keys_to_camel_case(value)
                for key, value in data.items()
            }
        elif isinstance(data, list):
            return [ConfigurationManager._convert_keys_to_camel_case(item) for item in data]
        else:
            return data
    
    @staticmethod
    def _camel_to_snake(name: str) -> str:
        """Convert camelCase to snake_case."""
        import re
        name = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', name).lower()
    
    @staticmethod
    def _snake_to_camel(name: str) -> str:
        """Convert snake_case to camelCase."""
        components = name.split('_')
        return components[0] + ''.join(x.title() for x in components[1:])
