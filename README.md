# Figma-to-Blazor Agent

An AI-powered agent that extracts design tokens and components from Figma design systems and generates or adapts custom Blazor components that wrap MudBlazor.

## Features

- 🎨 **Extract design tokens** (colors, spacing, typography) from Figma via MCP
- 🗺️ **Map Figma components** to Blazor components using configurable rules
- 🤖 **Generate new Blazor components** using LLM-based code generation
- 🔄 **Adapt existing components** to match updated designs
- ✅ **Validate generated code** against design specifications and compilation
- 🤝 **Interactive mode** for reviewing and approving generated code
- 📜 **History tracking** with rollback capabilities

## Installation

### Prerequisites

- **Python 3.11 or higher**
- **Figma MCP server** configured and running
- **LLM API key**: OpenAI, Anthropic, or local Ollama
- **.NET SDK** (for compilation validation)

### Quick Start

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd figma-to-blazor-agent
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install the package**
   ```bash
   pip install -e .
   ```

4. **Initialize configuration**
   ```bash
   figma-to-blazor init --mapping-rules
   ```
   
   This creates `config.json` and `mapping-rules.json` templates.

5. **Configure your settings**
   
   Edit `config.json`:
   - Set your Figma file ID
   - Configure output path and namespace
   - Set LLM provider and model
   
   ```bash
   # Set your API key
   export OPENAI_API_KEY="your-api-key-here"
   ```

6. **Run the agent**
   ```bash
   figma-to-blazor run --figma-file YOUR_FILE_ID
   ```

## Configuration

### Configuration File (config.json)

The agent uses a JSON configuration file. See `config.example.json` for a complete example with all options documented.

**Key sections:**

- **figma**: Figma MCP settings and file ID
- **blazor**: Output path, namespace, and base library
- **llm**: LLM provider, model, and API settings
- **mapping**: Component mapping rules configuration
- **codeGeneration**: Code generation preferences
- **validation**: Validation settings

**Example minimal config.json:**
```json
{
  "figma": {
    "mcpServerName": "figma",
    "fileId": "your-figma-file-id"
  },
  "blazor": {
    "outputPath": "./Components",
    "namespace": "YourApp.Components"
  },
  "llm": {
    "provider": "openai",
    "model": "gpt-4",
    "apiKey": "${OPENAI_API_KEY}"
  },
  "mapping": {
    "rulesPath": "./mapping-rules.json",
    "autoMapByName": true
  }
}
```

### Mapping Rules (mapping-rules.json)

Define how Figma components map to Blazor components. See `mapping-rules.example.json` for examples.

**Example mapping:**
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
        "color": "Color"
      }
    }
  ]
}
```

## Usage

### Command Line Interface

The agent provides several commands for different workflows:

#### 1. Full Workflow (Extract + Generate + Validate)

```bash
figma-to-blazor run --figma-file YOUR_FILE_ID
```

**Options:**
- `--config, -c`: Path to config file (default: config.json)
- `--components, -c`: Filter to specific components (can specify multiple)
- `--interactive, -i`: Enable interactive review mode
- `--dry-run`: Preview without writing files
- `--verbose, -v`: Enable verbose logging
- `--no-cache`: Force fresh extraction

**Examples:**
```bash
# Run with default config
figma-to-blazor run -f abc123xyz

# Generate only specific components
figma-to-blazor run -f abc123xyz --components Button Input

# Interactive mode with dry run
figma-to-blazor run -f abc123xyz --interactive --dry-run

# Verbose logging
figma-to-blazor run -f abc123xyz --verbose
```

#### 2. Extract Only

Extract design data from Figma and cache it for later use:

```bash
figma-to-blazor extract --figma-file YOUR_FILE_ID
```

**Options:**
- `--no-cache`: Force fresh extraction
- `--output, -o`: Custom output path for design data

**Example:**
```bash
figma-to-blazor extract -f abc123xyz --output ./cache/design.json
```

#### 3. Generate Only

Generate components from previously extracted design data:

```bash
figma-to-blazor generate --design-data ./cache/design.json
```

**Options:**
- `--components, -c`: Filter to specific components
- `--interactive, -i`: Enable interactive review

**Example:**
```bash
figma-to-blazor generate -d ./cache/design.json --components Button Card
```

#### 4. Validate Only

Validate existing components:

```bash
figma-to-blazor validate
```

**Options:**
- `--compile`: Check compilation (default: enabled)
- `--no-compile`: Skip compilation check

**Example:**
```bash
figma-to-blazor validate --compile
```

#### 5. Initialize Configuration

Generate configuration templates:

```bash
figma-to-blazor init
```

**Options:**
- `--output, -o`: Output path for config (default: config.json)
- `--mapping-rules`: Also generate mapping rules template

**Example:**
```bash
figma-to-blazor init --output my-config.json --mapping-rules
```

### Interactive Mode

Interactive mode allows you to review and approve each generated component:

```bash
figma-to-blazor run -f YOUR_FILE_ID --interactive
```

For each component, you can:
- **Approve**: Accept and write the component
- **Reject**: Skip this component
- **Modify**: Provide feedback and regenerate
- **Skip**: Skip for now

### Python API

You can also use the agent programmatically:

```python
import asyncio
from figma_to_blazor_agent.config.manager import ConfigurationManager
from figma_to_blazor_agent.orchestrator.orchestrator import AgentOrchestrator
from figma_to_blazor_agent.orchestrator.models import AgentOptions, ExecutionMode

async def main():
    # Load configuration
    config_manager = ConfigurationManager()
    config = await config_manager.load_configuration("config.json")
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(config=config)
    
    # Create options
    options = AgentOptions(
        figma_file_id="your-file-id",
        config_path="config.json",
        execution_mode=ExecutionMode.FULL,
        interactive_mode=False,
        dry_run=False
    )
    
    # Execute
    result = await orchestrator.execute(options)
    
    # Check results
    if result.success:
        print(f"Generated {len(result.generated_files)} files")
    else:
        print(f"Failed with {len(result.errors)} errors")

asyncio.run(main())
```

## Configuration

## Figma MCP Setup

The agent requires a Figma MCP server to extract design data. 

### Installing Figma MCP

1. **Install the Figma MCP server** (if not already installed):
   ```bash
   # Using uvx (recommended)
   uvx figma-mcp-server
   ```

2. **Get your Figma access token**:
   - Go to Figma → Settings → Account → Personal Access Tokens
   - Generate a new token with read access
   - Save it securely

3. **Configure MCP in Kiro** (or your MCP client):
   
   Add to your MCP configuration:
   ```json
   {
     "mcpServers": {
       "figma": {
         "command": "uvx",
         "args": ["figma-mcp-server"],
         "env": {
           "FIGMA_ACCESS_TOKEN": "your-token-here"
         }
       }
     }
   }
   ```

4. **Test the connection**:
   ```bash
   figma-to-blazor extract -f YOUR_FILE_ID --no-cache
   ```

## Troubleshooting

### Common Issues

**MCP Connection Failed**
- Verify Figma MCP server is configured correctly
- Check your Figma access token is valid
- Ensure the MCP server name matches your config

**LLM API Errors**
- Verify your API key is set: `echo $OPENAI_API_KEY`
- Check you have sufficient API credits
- Try the fallback model if configured

**Compilation Errors**
- Ensure .NET SDK is installed: `dotnet --version`
- Check the output path exists and is writable
- Review generated code for syntax errors

**Component Not Mapped**
- Add mapping rules in `mapping-rules.json`
- Enable `autoMapByName` in config for automatic mapping
- Use `--verbose` to see mapping details

### Debug Mode

Enable detailed logging:
```bash
figma-to-blazor run -f YOUR_FILE_ID --debug
```

This creates a separate debug log file with detailed information.

### Getting Help

- Check the logs in `logs/agent.log`
- Use `--verbose` flag for detailed output
- Review error messages for suggested actions

## Advanced Usage

### Custom LLM Providers

**Using Anthropic Claude:**
```json
{
  "llm": {
    "provider": "anthropic",
    "model": "claude-3-opus-20240229",
    "apiKey": "${ANTHROPIC_API_KEY}"
  }
}
```

**Using Local Ollama:**
```json
{
  "llm": {
    "provider": "ollama",
    "model": "llama2",
    "apiKey": null
  }
}
```

### Filtering Components

**Include specific components:**
```json
{
  "figma": {
    "includeComponents": ["Button", "Input", "Card"]
  }
}
```

**Exclude components:**
```json
{
  "figma": {
    "excludeComponents": ["InternalComponent", "Deprecated*"]
  }
}
```

### Code Generation Options

**Preserve existing code:**
```json
{
  "codeGeneration": {
    "preserveExistingCode": true,
    "addGeneratedAttribute": true,
    "includeComments": true
  }
}
```

### History and Rollback

The agent tracks all generations and supports rollback:

```python
from figma_to_blazor_agent.orchestrator.history import HistoryManager

history = HistoryManager()

# View history
sessions = history.get_session_history(limit=10)

# Rollback a component
history.rollback_component("CustomButton")

# Rollback entire session
history.rollback_session(session_id)
```

## Project Structure

```
figma-to-blazor-agent/
├── figma_to_blazor_agent/
│   ├── config/           # Configuration management
│   ├── extraction/       # Figma MCP integration
│   ├── mapping/          # Component mapping
│   ├── generation/       # LLM-based code generation
│   ├── validation/       # Code validation
│   ├── orchestrator/     # Workflow orchestration
│   ├── utils/            # Utilities and error handling
│   └── cli.py            # Command-line interface
├── main.py               # Application entry point
├── config.example.json   # Example configuration
├── mapping-rules.example.json  # Example mapping rules
├── tests/                # Test suite
└── README.md             # This file
```

## Development

### Setting Up Development Environment

1. **Clone and install in development mode:**
   ```bash
   git clone <repository-url>
   cd figma-to-blazor-agent
   python -m venv venv
   source venv/bin/activate
   pip install -e ".[dev]"
   ```

2. **Install pre-commit hooks:**
   ```bash
   pre-commit install
   ```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=figma_to_blazor_agent

# Run specific test file
pytest tests/test_extractor.py
```

### Code Quality

```bash
# Format code
black .

# Lint code
ruff check .

# Type checking
mypy figma_to_blazor_agent
```

### Building Documentation

```bash
cd docs
make html
```

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Run the test suite
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Acknowledgments

- Built with [MCP (Model Context Protocol)](https://modelcontextprotocol.io/)
- Uses [MudBlazor](https://mudblazor.com/) as the base component library
- Powered by LLMs from OpenAI, Anthropic, or local models
