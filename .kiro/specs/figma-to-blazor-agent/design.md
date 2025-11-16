# Design Document: Figma-to-Blazor Agent

## Overview

The Figma-to-Blazor Agent is an automated system that bridges the gap between design and implementation by extracting design specifications from Figma via the Model Context Protocol (MCP) and generating or adapting Blazor components that wrap MudBlazor. The agent operates as a command-line tool that can be integrated into development workflows to maintain design-code consistency.

### Key Design Principles

1. **Separation of Concerns**: Distinct modules for extraction, mapping, and code generation
2. **Configurability**: User-defined mappings and templates for flexibility
3. **Idempotency**: Running the agent multiple times produces consistent results
4. **Incremental Processing**: Support for updating individual components without full regeneration
5. **Non-Destructive**: Preserve existing code structure when adapting components

## Architecture

### High-Level Architecture

```mermaid
graph TB
    User[User/CLI] --> Agent[Agent Orchestrator]
    Agent --> Config[Configuration Manager]
    Agent --> Extractor[Design Extractor]
    Agent --> Mapper[Component Mapper]
    Agent --> Generator[Code Generator]
    Agent --> Validator[Validator]
    
    Config --> ConfigFile[config.json]
    Extractor --> MCP[Figma MCP Server]
    Mapper --> MappingRules[mapping-rules.json]
    Generator --> Templates[Code Templates]
    Generator --> Analyzer[Code Analyzer]
    
    Extractor --> DesignData[(Design Data Store)]
    Mapper --> DesignData
    Mapper --> ComponentMap[(Component Mappings)]
    Generator --> ComponentMap
    Generator --> Output[Generated/Adapted Code]
    Validator --> Output
    Validator --> Report[Validation Report]
```

### Module Responsibilities

1. **Agent Orchestrator**: Coordinates the workflow between modules
2. **Configuration Manager**: Loads and validates configuration
3. **Design Extractor**: Interfaces with Figma MCP to retrieve design data
4. **Component Mapper**: Maps Figma components to Blazor components
5. **Code Generator**: Generates or adapts Blazor component code
6. **Code Analyzer**: Analyzes existing code patterns for consistency
7. **Validator**: Validates generated code against design specifications

## LLM Integration Architecture

### LLM Client Abstraction

The agent will use an abstraction layer to support multiple LLM providers:

```python
class LLMClient(ABC):
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 4000,
        temperature: float = 0.2
    ) -> LLMResponse:
        """Generate text from prompt"""
        pass

@dataclass
class LLMResponse:
    content: str
    model: str
    tokens_used: int
    finish_reason: str

class OpenAIClient(LLMClient):
    """OpenAI implementation"""
    pass

class AnthropicClient(LLMClient):
    """Anthropic Claude implementation"""
    pass

class OllamaClient(LLMClient):
    """Local Ollama implementation"""
    pass
```

### Prompt Engineering Strategy

**System Prompt**:
```
You are an expert Blazor developer specializing in component development with MudBlazor. 
You generate clean, maintainable, and well-structured Blazor components that follow best practices.
You always output valid Razor syntax and SCSS that compiles without errors.
```

**Context Injection**:
Each generation request will include:
1. Design specifications from Figma
2. Design tokens (colors, spacing, typography)
3. Existing code patterns from the codebase
4. Component mapping rules
5. Specific requirements for the component

**Output Parsing**:
The LLM response will be parsed to extract:
- Razor component code (between ```razor markers)
- SCSS code (between ```scss markers)
- Code-behind if present (between ```csharp markers)

## Components and Interfaces

### 1. Agent Orchestrator

**Purpose**: Main entry point that coordinates the entire workflow

**Interface**:
```python
class AgentOrchestrator:
    def __init__(
        self,
        config: AgentConfiguration,
        llm_client: LLMClient,
        mcp_client: MCPClient
    ):
        self.config = config
        self.llm_client = llm_client
        self.mcp_client = mcp_client
    
    async def execute(self, options: AgentOptions) -> AgentResult:
        """Execute full workflow"""
        pass
    
    async def extract_only(self, figma_file_id: str) -> AgentResult:
        """Only extract design data"""
        pass
    
    async def generate_only(self, design_data_path: str) -> AgentResult:
        """Only generate code from existing design data"""
        pass
    
    async def validate_only(self, component_path: str) -> AgentResult:
        """Only validate existing components"""
        pass

@dataclass
class AgentOptions:
    figma_file_id: str
    config_path: str
    interactive_mode: bool = False
    dry_run: bool = False
    component_filter: Optional[List[str]] = None
    llm_model: str = "gpt-4"
    max_tokens: int = 4000

@dataclass
class AgentResult:
    success: bool
    generated_files: List[str]
    modified_files: List[str]
    errors: List[AgentError]
    warnings: List[AgentWarning]
    validation_report: Optional[ValidationReport]
    llm_usage: Dict[str, int]  # Track token usage
```

### 2. Configuration Manager

**Purpose**: Manages agent configuration including MCP settings, mappings, and LLM settings

**Configuration Schema**:
```json
{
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
    "autoMapByName": true,
    "strictMode": false
  },
  "codeGeneration": {
    "styleFormat": "scss",
    "preserveExistingCode": true,
    "addGeneratedAttribute": true,
    "includeComments": true
  },
  "validation": {
    "enabled": true,
    "compileCheck": true,
    "visualValidation": false
  }
}
```

**Interface**:
```python
class ConfigurationManager:
    async def load_configuration(self, config_path: str) -> AgentConfiguration:
        """Load and validate configuration"""
        pass
    
    async def validate_configuration(self, config: AgentConfiguration) -> None:
        """Validate configuration completeness"""
        pass
    
    async def load_mapping_rules(self, rules_path: str) -> MappingRules:
        """Load component mapping rules"""
        pass

# Using Pydantic for validation
class AgentConfiguration(BaseModel):
    figma: FigmaConfig
    blazor: BlazorConfig
    llm: LLMConfig
    mapping: MappingConfig
    code_generation: CodeGenerationConfig
    validation: ValidationConfig

class LLMConfig(BaseModel):
    provider: str  # openai, anthropic, ollama
    model: str
    api_key: Optional[str] = None
    max_tokens: int = 4000
    temperature: float = 0.2
    fallback_model: Optional[str] = None
```

### 3. Design Extractor

**Purpose**: Extracts design tokens and component specifications from Figma via MCP

**Interface**:
```python
class DesignExtractor:
    def __init__(self, mcp_client: MCPClient):
        self.mcp_client = mcp_client
    
    async def extract_design_data(self, figma_file_id: str) -> DesignData:
        """Extract complete design data from Figma"""
        pass
    
    async def extract_design_tokens(self, figma_file_id: str) -> DesignTokens:
        """Extract only design tokens"""
        pass
    
    async def extract_components(self, figma_file_id: str) -> List[FigmaComponent]:
        """Extract only component definitions"""
        pass

@dataclass
class DesignData:
    file_id: str
    file_name: str
    extracted_at: datetime
    tokens: DesignTokens
    components: List[FigmaComponent]

@dataclass
class DesignTokens:
    colors: Dict[str, ColorToken]
    spacing: Dict[str, SpacingToken]
    typography: Dict[str, TypographyToken]
    shadows: Dict[str, ShadowToken]

@dataclass
class FigmaComponent:
    id: str
    name: str
    type: str
    properties: Dict[str, Any]
    children: List['FigmaComponent']
    styles: StyleProperties
```

**MCP Integration**:
The Design Extractor will use MCP tools to interact with Figma. Expected MCP tools:
- `figma_get_file`: Retrieve file metadata and structure
- `figma_get_components`: Get component definitions
- `figma_get_styles`: Extract style definitions
- `figma_get_variables`: Get design tokens/variables

**Python MCP Client Usage**:
```python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def connect_to_figma_mcp():
    server_params = StdioServerParameters(
        command="uvx",
        args=["figma-mcp-server"],
        env={"FIGMA_ACCESS_TOKEN": os.getenv("FIGMA_ACCESS_TOKEN")}
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            # Use session to call MCP tools
            return session
```

### 4. Component Mapper

**Purpose**: Maps Figma components to Blazor components using configurable rules

**Mapping Rules Schema**:
```json
{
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
    }
  ],
  "defaultMappings": {
    "color": "ColorToken",
    "spacing": "SpacingValue",
    "typography": "TypographyStyle"
  }
}
```

**Interface**:
```python
class ComponentMapper:
    async def map_components(
        self,
        figma_components: List[FigmaComponent],
        rules: MappingRules
    ) -> List[ComponentMapping]:
        """Map multiple Figma components to Blazor components"""
        pass
    
    async def map_single_component(
        self,
        figma_component: FigmaComponent,
        rules: MappingRules
    ) -> ComponentMapping:
        """Map a single Figma component"""
        pass

@dataclass
class ComponentMapping:
    source_component: FigmaComponent
    target_blazor_component: str
    mud_blazor_base: str
    property_mappings: Dict[str, PropertyMapping]
    style_mappings: Dict[str, str]
    is_fully_mapped: bool
    unmapped_properties: List[str]
```

### 5. Code Generator (LLM-Based)

**Purpose**: Generates or adapts Blazor component code and SCSS using LLM

**Interface**:
```python
class CodeGenerator:
    async def generate_component(
        self,
        mapping: ComponentMapping,
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> GeneratedCode:
        """Generate new component using LLM"""
        pass
    
    async def adapt_existing_component(
        self,
        mapping: ComponentMapping,
        existing_code: str,
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> GeneratedCode:
        """Adapt existing component using LLM"""
        pass
    
    async def generate_batch(
        self,
        mappings: List[ComponentMapping],
        design_context: DesignData,
        options: CodeGenerationOptions
    ) -> List[GeneratedCode]:
        """Generate multiple components in batch"""
        pass

@dataclass
class GeneratedCode:
    file_path: str
    component_name: str
    razor_code: str
    code_behind: Optional[str]
    stylesheet: str
    mode: CodeGenerationMode  # NEW or ADAPTED
    changes: List[CodeChange]
    llm_metadata: Dict[str, Any]  # tokens used, model, etc.

class CodeGenerationMode(Enum):
    NEW = "new"
    ADAPTED = "adapted"
```

**LLM Prompt Strategy**:

The Code Generator will use structured prompts to guide the LLM:

```python
# Example prompt structure for new component generation
COMPONENT_GENERATION_PROMPT = """
You are a Blazor component expert. Generate a Blazor component that wraps MudBlazor.

Design Specifications:
{design_specs}

Component Mapping:
- Figma Component: {figma_component_name}
- Target Blazor Component: {blazor_component_name}
- Base MudBlazor Component: {mud_component}

Design Tokens:
{design_tokens}

Existing Code Patterns (for consistency):
{code_patterns}

Requirements:
1. Create a .razor file with the component markup
2. Use MudBlazor components as the base
3. Apply design tokens for colors, spacing, typography
4. Follow the existing code patterns shown above
5. Include proper parameter definitions
6. Generate corresponding SCSS with BEM naming convention

Output format:
```razor
[Component code here]
```

```scss
[SCSS code here]
```
"""

# Example prompt for adapting existing component
COMPONENT_ADAPTATION_PROMPT = """
You are a Blazor component expert. Adapt an existing Blazor component to match updated design specifications.

Current Component Code:
{existing_code}

Updated Design Specifications:
{design_specs}

Design Changes:
{design_changes}

Requirements:
1. Preserve the existing component structure and API
2. Only modify properties that differ from design specifications
3. Update SCSS to match new design tokens
4. Maintain backward compatibility
5. Add comments explaining changes

Output the modified component code and SCSS.
"""
```

### 6. Code Analyzer

**Purpose**: Analyzes existing codebase to understand patterns and conventions, providing context to the LLM

**Interface**:
```python
class CodeAnalyzer:
    async def analyze_existing_components(
        self,
        component_path: str
    ) -> CodePatterns:
        """Analyze existing components to extract patterns"""
        pass
    
    async def detect_naming_conventions(
        self,
        component_path: str
    ) -> NamingConventions:
        """Detect naming patterns in existing code"""
        pass
    
    async def analyze_style_patterns(
        self,
        component_path: str
    ) -> StylePatterns:
        """Analyze SCSS patterns and conventions"""
        pass
    
    def create_pattern_context_for_llm(
        self,
        patterns: CodePatterns
    ) -> str:
        """Format patterns as context for LLM prompts"""
        pass

@dataclass
class CodePatterns:
    naming: NamingConventions
    common_base_classes: List[str]
    parameter_patterns: Dict[str, str]
    styles: StylePatterns
    example_components: List[str]  # Sample code for LLM context
```

### 7. Validator

**Purpose**: Validates generated code against design specifications and compilation requirements

**Interface**:
```python
class Validator:
    async def validate_generated_code(
        self,
        generated_code: List[GeneratedCode],
        design_data: DesignData
    ) -> ValidationReport:
        """Validate generated code against design specs"""
        pass
    
    async def validate_compilation(
        self,
        file_paths: List[str]
    ) -> CompilationResult:
        """Validate that code compiles (using dotnet build)"""
        pass
    
    async def compare_with_design(
        self,
        component_path: str,
        figma_component: FigmaComponent
    ) -> List[DesignDiscrepancy]:
        """Compare component with Figma design"""
        pass

@dataclass
class ValidationReport:
    is_valid: bool
    errors: List[ValidationError]
    warnings: List[ValidationWarning]
    compilation_result: Optional[CompilationResult]
    design_discrepancies: List[DesignDiscrepancy]
```

## Data Models

### Design Token Models

```python
@dataclass
class ColorToken:
    name: str
    hex_value: str
    rgba: RgbaColor
    css_variable: str

@dataclass
class SpacingToken:
    name: str
    value: float
    unit: str  # px, rem, em

@dataclass
class TypographyToken:
    name: str
    font_family: str
    font_size: float
    font_weight: str
    line_height: float
    letter_spacing: float
```

## Error Handling

### Error Categories

1. **Configuration Errors**: Invalid or missing configuration
2. **MCP Connection Errors**: Figma MCP unavailable or authentication issues
3. **Extraction Errors**: Failed to retrieve design data
4. **Mapping Errors**: Unable to map Figma components to Blazor components
5. **Generation Errors**: Code generation failures
6. **Validation Errors**: Generated code doesn't compile or match design

### Error Handling Strategy

```python
@dataclass
class AgentError:
    category: ErrorCategory
    message: str
    details: str
    suggested_action: str
    inner_exception: Optional[Exception] = None

class ErrorCategory(Enum):
    CONFIGURATION = "configuration"
    MCP_CONNECTION = "mcp_connection"
    EXTRACTION = "extraction"
    MAPPING = "mapping"
    GENERATION = "generation"
    VALIDATION = "validation"
    LLM_ERROR = "llm_error"
```

**Retry Logic**:
- MCP connection failures: 3 retries with exponential backoff (1s, 2s, 4s)
- Transient errors: 2 retries with 1s delay
- Fatal errors: Immediate failure with detailed error message

**Graceful Degradation**:
- Continue processing remaining components if one fails
- Generate partial results with error report
- Provide rollback capability for adapted components

## Testing Strategy

### Unit Testing

**Test Coverage Areas**:
1. Configuration loading and validation
2. Design token extraction and parsing
3. Component mapping logic
4. LLM prompt construction
5. Validation rules

**Test Framework**: pytest with pytest-asyncio and pytest-mock

**Example Test**:
```python
@pytest.mark.asyncio
async def test_extract_design_tokens_valid_file_id(mock_mcp_client):
    # Arrange
    extractor = DesignExtractor(mock_mcp_client)
    mock_mcp_client.call_tool.return_value = {
        "colors": {"primary": "#007bff"}
    }
    
    # Act
    tokens = await extractor.extract_design_tokens("test-file-id")
    
    # Assert
    assert tokens is not None
    assert len(tokens.colors) > 0
    assert "primary" in tokens.colors
```

### Integration Testing

**Test Scenarios**:
1. End-to-end workflow from Figma extraction to code generation
2. MCP integration with actual Figma files (using test fixtures)
3. Code compilation validation
4. Adaptation of existing components

### Manual Testing

**Test Cases**:
1. Visual comparison of generated components with Figma designs
2. Interactive mode workflow
3. Error handling and recovery
4. Configuration variations

## Implementation Phases

### Phase 1: Core Infrastructure
- Agent orchestrator
- Configuration manager
- Basic CLI interface

### Phase 2: Design Extraction
- Figma MCP integration
- Design token extraction
- Component structure extraction

### Phase 3: Mapping Engine
- Component mapper implementation
- Mapping rules engine
- Auto-mapping by name

### Phase 4: Code Generation
- Template engine
- Code generator for new components
- SCSS generation

### Phase 5: Code Adaptation
- Code analyzer
- Existing component adaptation
- Diff generation

### Phase 6: Validation & Polish
- Validator implementation
- Compilation checking
- Interactive mode
- Error handling refinement

## Technology Stack

- **Language**: Python 3.11+
- **CLI Framework**: Click or Typer
- **MCP Client**: Python MCP SDK
- **LLM Integration**: OpenAI API, Anthropic API, or local models via Ollama
- **Code Generation**: LLM-based generation with prompt engineering
- **Testing**: pytest, pytest-asyncio
- **Logging**: Python logging module or loguru
- **Configuration**: Pydantic for validation, JSON/YAML for config files

## Security Considerations

1. **MCP Authentication**: Secure storage of Figma credentials
2. **File System Access**: Validate output paths to prevent directory traversal
3. **Code Injection**: Sanitize all inputs used in code generation
4. **Dependency Management**: Regular security updates for NuGet packages

## Performance Considerations

1. **Caching**: Cache extracted design data to avoid repeated MCP calls
2. **Parallel Processing**: Process multiple components concurrently
3. **Incremental Updates**: Only regenerate changed components
4. **Memory Management**: Stream large design files instead of loading entirely in memory

## Future Enhancements

1. **Visual Diff Tool**: Side-by-side comparison of Figma design and rendered component
2. **CI/CD Integration**: GitHub Actions workflow for automated design sync
3. **Design System Versioning**: Track design system changes over time
4. **Multi-Framework Support**: Extend beyond Blazor to React, Vue, etc.
5. **AI-Powered Mapping**: Use LLM to suggest component mappings
6. **Real-time Sync**: Watch Figma files for changes and auto-regenerate
