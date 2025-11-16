# Testing Guide: Figma-to-Blazor Agent with Sample App

This guide walks you through testing your Figma-to-Blazor agent with the sample Blazor app.

## Prerequisites Checklist

- [x] .NET SDK installed
- [x] Sample Blazor app created (`SampleBlazorApp/`)
- [ ] Python 3.11+ installed
- [ ] Figma access token
- [ ] OpenAI API key (or Anthropic)
- [ ] Figma MCP server configured

## Step 1: Set Up Environment Variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

```bash
FIGMA_ACCESS_TOKEN=your-figma-token-here
OPENAI_API_KEY=your-openai-key-here
LOG_LEVEL=INFO
```

**Getting your Figma token:**
1. Go to Figma → Settings → Account
2. Scroll to "Personal Access Tokens"
3. Click "Generate new token"
4. Copy the token

## Step 2: Configure Figma MCP Server

Your MCP config should look like this (in `~/.kiro/settings/mcp.json` or `.kiro/settings/mcp.json`):

```json
{
  "mcpServers": {
    "figma": {
      "command": "uvx",
      "args": ["figma-mcp-server"],
      "env": {
        "FIGMA_ACCESS_TOKEN": "your-figma-token-here"
      }
    }
  }
}
```

**Test MCP connection:**
```bash
# In Kiro, you can test by asking:
# "Can you list the Figma MCP tools available?"
```

## Step 3: Install the Agent

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install the agent
pip install -e .
```

**Verify installation:**
```bash
figma-to-blazor --version
```

## Step 4: Create Configuration Files

Initialize the configuration:

```bash
figma-to-blazor init --mapping-rules
```

This creates:
- `config.json`
- `mapping-rules.json`

## Step 5: Configure for Sample App

Edit `config.json`:

```json
{
  "figma": {
    "mcpServerName": "figma",
    "fileId": "YOUR_FIGMA_FILE_ID",
    "includeComponents": []
  },
  "blazor": {
    "outputPath": "./SampleBlazorApp/Components/Generated",
    "namespace": "SampleBlazorApp.Components.Generated",
    "baseComponentLibrary": "MudBlazor"
  },
  "llm": {
    "provider": "openai",
    "model": "gpt-4",
    "apiKey": "${OPENAI_API_KEY}",
    "temperature": 0.2
  },
  "mapping": {
    "rulesPath": "./mapping-rules.json",
    "autoMapByName": true,
    "strictMode": false
  },
  "validation": {
    "enabled": true,
    "compileCheck": true
  }
}
```

**Finding your Figma File ID:**
- Open your Figma file
- Look at the URL: `https://www.figma.com/file/ABC123XYZ/Design-System`
- The file ID is `ABC123XYZ`

## Step 6: Prepare Your Figma Design

In Figma, make sure you have:

1. **Components** defined (not just frames)
2. **Clear naming** (e.g., "Button", "Input", "Card")
3. **Variants** for different states (optional)
4. **Design tokens** for colors, spacing, etc. (optional)

**Example component structure:**
```
Design System (Page)
├── Components
│   ├── Button (Component)
│   │   ├── Primary (Variant)
│   │   ├── Secondary (Variant)
│   │   └── Outlined (Variant)
│   ├── Input (Component)
│   └── Card (Component)
```

## Step 7: Test Extraction (Dry Run)

First, test if the agent can extract from Figma:

```bash
figma-to-blazor extract \
  --figma-file YOUR_FIGMA_FILE_ID \
  --output ./test-output.json \
  --verbose
```

**Expected output:**
- JSON file with extracted components
- Console output showing found components
- No errors about MCP connection

**If it fails:**
- Check Figma MCP is running
- Verify your Figma token
- Check the file ID is correct

## Step 8: Test Component Generation

Generate components in interactive mode:

```bash
figma-to-blazor run \
  --figma-file YOUR_FIGMA_FILE_ID \
  --interactive \
  --verbose
```

**What happens:**
1. Extracts components from Figma
2. Shows you each component before generating
3. Asks for confirmation
4. Generates Blazor components
5. Validates the code compiles

**Review the output:**
```bash
ls -la SampleBlazorApp/Components/Generated/
```

You should see:
- `*.razor` files (component markup)
- `*.razor.cs` files (code-behind)
- `*.razor.scss` files (styles)

## Step 9: Integrate Generated Components

Add the generated components to your app:

1. **Update `_Imports.razor`:**
```razor
@using SampleBlazorApp.Components.Generated
```

2. **Create a test page:**
```bash
# Create SampleBlazorApp/Components/Pages/FigmaTest.razor
```

```razor
@page "/figma-test"

<PageTitle>Figma Components Test</PageTitle>

<MudText Typo="Typo.h3" GutterBottom="true">Figma Generated Components</MudText>

<!-- Use your generated components here -->
<CustomButton Text="Click Me" Variant="Variant.Filled" Color="Color.Primary" />
<CustomInput Label="Enter text" Placeholder="Type here..." />
```

3. **Add to navigation:**

Edit `SampleBlazorApp/Layout/NavMenu.razor`:
```razor
<MudNavLink Href="/figma-test" Icon="@Icons.Material.Filled.Science">Figma Test</MudNavLink>
```

## Step 10: Build and Run

```bash
cd SampleBlazorApp
dotnet build
```

**If build succeeds:**
```bash
dotnet run
```

Open browser to `https://localhost:5001/figma-test`

**If build fails:**
- Check the error messages
- Review generated component code
- Run validation: `figma-to-blazor validate`

## Step 11: Visual Testing

Compare the generated components with your Figma design:

1. Open Figma design side-by-side with browser
2. Check:
   - Colors match
   - Spacing is correct
   - Typography is similar
   - Interactive states work (hover, click, etc.)
   - Responsive behavior

## Troubleshooting

### "MCP connection failed"
```bash
# Check MCP server status in Kiro
# Restart MCP server
# Verify Figma token is valid
```

### "Component not found in Figma"
```bash
# List all components:
figma-to-blazor extract --figma-file YOUR_FILE_ID --list-only

# Check component names match
```

### "Generated code doesn't compile"
```bash
# Run validation:
figma-to-blazor validate --path ./SampleBlazorApp/Components/Generated

# Check logs:
cat logs/agent.log
```

### "Components don't look right"
- Review `mapping-rules.json`
- Adjust property mappings
- Regenerate with `--force` flag

## Advanced Testing

### Test Specific Components Only

```bash
figma-to-blazor run \
  --figma-file YOUR_FILE_ID \
  --components Button Input Card
```

### Test with Different LLM Models

Edit `config.json`:
```json
{
  "llm": {
    "model": "gpt-3.5-turbo"  // Faster, cheaper
  }
}
```

### Test Mapping Rules

Create custom mappings in `mapping-rules.json`:

```json
{
  "mappings": [
    {
      "figmaType": "PrimaryButton",
      "blazorComponent": "CustomPrimaryButton",
      "mudBlazorBase": "MudButton",
      "propertyMappings": {
        "label": "Text",
        "onClick": "OnClick"
      }
    }
  ]
}
```

### Enable Debug Logging

```bash
figma-to-blazor run \
  --figma-file YOUR_FILE_ID \
  --debug \
  --log-file ./test-run.log
```

## Success Criteria

Your agent is working correctly if:

- ✅ Extracts components from Figma without errors
- ✅ Generates valid Blazor/Razor code
- ✅ Generated code compiles successfully
- ✅ Components render in the browser
- ✅ Components match Figma design visually
- ✅ Interactive features work (buttons, inputs, etc.)

## Next Steps

Once basic testing works:

1. Test with more complex components
2. Test with component variants
3. Test with nested components
4. Test with design tokens
5. Test regeneration (updating existing components)
6. Test with different Figma files
7. Performance test with large design systems

## Getting Help

- Check logs: `logs/agent.log`
- Use `--verbose` flag for detailed output
- Review generated code in `SampleBlazorApp/Components/Generated/`
- Check Figma MCP server logs
- Review error messages carefully

Happy testing! 🎨 → 🚀
