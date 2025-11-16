# Quick Start Guide

Get up and running with Figma-to-Blazor Agent in 5 minutes!

## Prerequisites

- Python 3.11+
- Figma access token
- OpenAI API key (or Anthropic/Ollama)
- .NET SDK (for validation)

## Step 1: Install

```bash
# Clone the repository
git clone <repository-url>
cd figma-to-blazor-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install
pip install -e .
```

## Step 2: Configure Figma MCP

Add to your MCP configuration (e.g., in Kiro):

```json
{
  "mcpServers": {
    "figma": {
      "command": "uvx",
      "args": ["figma-mcp-server"],
      "env": {
        "FIGMA_ACCESS_TOKEN": "your-figma-token"
      }
    }
  }
}
```

Get your Figma token: Figma → Settings → Account → Personal Access Tokens

## Step 3: Initialize Configuration

```bash
figma-to-blazor init --mapping-rules
```

This creates:
- `config.json` - Main configuration
- `mapping-rules.json` - Component mappings

## Step 4: Configure Settings

Edit `config.json`:

```json
{
  "figma": {
    "mcpServerName": "figma",
    "fileId": "YOUR_FIGMA_FILE_ID"  // ← Change this
  },
  "blazor": {
    "outputPath": "./Components",    // ← Change if needed
    "namespace": "YourApp.Components" // ← Change this
  },
  "llm": {
    "provider": "openai",
    "model": "gpt-4",
    "apiKey": "${OPENAI_API_KEY}"
  }
}
```

Set your API key:
```bash
export OPENAI_API_KEY="your-key-here"
```

## Step 5: Run!

```bash
# Full workflow
figma-to-blazor run --figma-file YOUR_FILE_ID

# Or step by step:
figma-to-blazor extract --figma-file YOUR_FILE_ID
figma-to-blazor generate --design-data ./cache/design.json
figma-to-blazor validate
```

## Step 6: Review Output

Generated files will be in your configured output path (default: `./Components`):

```
Components/
├── CustomButton.razor
├── CustomButton.razor.cs
├── CustomButton.razor.scss
├── CustomInput.razor
└── ...
```

## Common Options

```bash
# Interactive mode (review each component)
figma-to-blazor run -f YOUR_FILE_ID --interactive

# Dry run (preview without writing)
figma-to-blazor run -f YOUR_FILE_ID --dry-run

# Specific components only
figma-to-blazor run -f YOUR_FILE_ID --components Button Input

# Verbose logging
figma-to-blazor run -f YOUR_FILE_ID --verbose
```

## Troubleshooting

**"MCP connection failed"**
- Check Figma MCP is configured correctly
- Verify your Figma access token

**"Configuration error"**
- Run `figma-to-blazor init` to create template
- Check all required fields are set

**"LLM API error"**
- Verify API key: `echo $OPENAI_API_KEY`
- Check you have API credits

**"Component not mapped"**
- Add mapping in `mapping-rules.json`
- Or enable `autoMapByName: true` in config

## Next Steps

- Customize `mapping-rules.json` for your components
- Try interactive mode: `--interactive`
- Explore advanced options in `config.example.json`
- Read the full README for detailed documentation

## Getting Help

- Check logs: `logs/agent.log`
- Use `--verbose` for detailed output
- Use `--debug` for debug logs
- Review error messages for suggestions

Happy coding! 🚀
