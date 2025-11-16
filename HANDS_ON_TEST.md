# Hands-On Testing: Your Agent + SampleBlazorApp + Figma

This guide shows you exactly how to test your Figma-to-Blazor agent with a real Figma file and the SampleBlazorApp.

## What You'll Do

1. Share your Figma design system link
2. Run your agent to extract and generate components
3. See the generated components in SampleBlazorApp
4. Compare Figma design vs. generated Blazor components

## Prerequisites

Before starting, make sure you have:

```bash
# 1. Python environment ready
python3 --version  # Should be 3.11+
source venv/bin/activate  # Activate if not already

# 2. Agent installed
pip install -e .

# 3. Environment variables set
cat .env  # Should have FIGMA_ACCESS_TOKEN and OPENAI_API_KEY

# 4. Sample app builds
cd SampleBlazorApp && dotnet build && cd ..
```

## Step-by-Step Testing Process

### Step 1: Get Your Figma File Ready

**What you need:**
- A Figma file URL (e.g., `https://www.figma.com/file/ABC123XYZ/My-Design-System`)
- The file should have **Components** (not just frames)

**Example Figma structure:**
```
Your Figma File
├── 🎨 Design System (Page)
│   ├── Button (Component)
│   ├── Input (Component)
│   ├── Card (Component)
│   └── Alert (Component)
```

**Extract the File ID from URL:**
```
https://www.figma.com/file/ABC123XYZ/My-Design-System
                            ↑
                    This is your File ID
```

### Step 2: Configure the Agent

Edit `config.json` and update these fields:

```json
{
  "figma": {
    "mcpServerName": "figma",
    "fileId": "YOUR_FIGMA_FILE_ID",  // ← Paste your file ID here
    "includeComponents": []  // Empty = all components
  },
  "blazor": {
    "outputPath": "./SampleBlazorApp/Components/Generated",  // ← Generated files go here
    "namespace": "SampleBlazorApp.Components.Generated",
    "baseComponentLibrary": "MudBlazor"
  },
  "llm": {
    "provider": "openai",
    "model": "gpt-4",
    "apiKey": "${OPENAI_API_KEY}"
  }
}
```

### Step 3: Test Extraction First

Before generating code, let's see what components the agent can find:

```bash
# List all components in your Figma file
figma-to-blazor extract \
  --figma-file YOUR_FIGMA_FILE_ID \
  --output ./test-extraction.json \
  --verbose
```

**Expected output:**
```
✓ Connected to Figma MCP
✓ Extracting from file: YOUR_FIGMA_FILE_ID
✓ Found 5 components:
  - Button
  - Input
  - Card
  - Alert
  - Chip
✓ Saved to test-extraction.json
```

**Check the extracted data:**
```bash
cat test-extraction.json | python3 -m json.tool | head -50
```

You should see component names, properties, styles, etc.

### Step 4: Generate Components (Interactive Mode)

Now generate Blazor components with interactive review:

```bash
figma-to-blazor run \
  --figma-file YOUR_FIGMA_FILE_ID \
  --interactive \
  --verbose
```

**What happens:**
1. Agent extracts components from Figma
2. For each component, shows you:
   - Component name
   - Properties found
   - Proposed MudBlazor mapping
3. Asks: "Generate this component? (y/n)"
4. Generates `.razor`, `.razor.cs`, and `.razor.scss` files
5. Validates the code compiles

**Example interaction:**
```
Component: Button
Properties: text, variant, color, disabled, onClick
Mapping to: MudButton
Generate? (y/n): y
✓ Generated CustomButton.razor
✓ Generated CustomButton.razor.cs
✓ Generated CustomButton.razor.scss

Component: Input
Properties: label, placeholder, value, disabled
Mapping to: MudTextField
Generate? (y/n): y
✓ Generated CustomInput.razor
...
```

### Step 5: Check Generated Files

```bash
# List generated files
ls -la SampleBlazorApp/Components/Generated/

# Should see:
# CustomButton.razor
# CustomButton.razor.cs
# CustomButton.razor.scss
# CustomInput.razor
# CustomInput.razor.cs
# CustomInput.razor.scss
# ... etc
```

**Inspect a generated component:**
```bash
cat SampleBlazorApp/Components/Generated/CustomButton.razor
```

### Step 6: Build the App

```bash
cd SampleBlazorApp
dotnet build
```

**If build succeeds:** ✅ Your generated components are valid!

**If build fails:** Check the error messages and logs:
```bash
# View detailed errors
dotnet build --verbosity detailed

# Check agent logs
cat ../logs/agent.log
```

### Step 7: Add Generated Components to Test Page

Edit `SampleBlazorApp/Components/Pages/Demo.razor` and add your generated components:

```razor
@page "/demo"

<PageTitle>Demo</PageTitle>

<MudText Typo="Typo.h3" GutterBottom="true">MudBlazor Demo Page</MudText>

<!-- Add a section for Figma-generated components -->
<MudDivider Class="my-4" />

<MudText Typo="Typo.h4" GutterBottom="true">Figma Generated Components</MudText>

<MudGrid>
    <MudItem xs="12" md="6">
        <MudPaper Class="pa-4">
            <MudText Typo="Typo.h6" GutterBottom="true">Generated Button</MudText>
            <CustomButton Text="Click Me" Variant="Variant.Filled" Color="Color.Primary" />
        </MudPaper>
    </MudItem>

    <MudItem xs="12" md="6">
        <MudPaper Class="pa-4">
            <MudText Typo="Typo.h6" GutterBottom="true">Generated Input</MudText>
            <CustomInput Label="Enter text" Placeholder="Type here..." />
        </MudPaper>
    </MudItem>
</MudGrid>

<!-- Rest of existing demo content -->
```

Make sure to add the import at the top of `_Imports.razor`:
```razor
@using SampleBlazorApp.Components.Generated
```

### Step 8: Run and Visual Test

```bash
# From SampleBlazorApp directory
dotnet run
```

**Open browser:**
- Navigate to `https://localhost:5001/demo` (or the port shown)
- You should see your generated components!

### Step 9: Compare with Figma

**Side-by-side comparison:**

1. **Open Figma** in one window with your design
2. **Open Browser** in another window with `localhost:5001/demo`
3. **Compare:**
   - ✓ Colors match?
   - ✓ Spacing correct?
   - ✓ Typography similar?
   - ✓ Button sizes match?
   - ✓ Interactive states work?

**Take screenshots for documentation:**
```bash
# Create a comparison folder
mkdir -p test-results/comparison
# Save screenshots of Figma and browser side-by-side
```

## Testing Different Scenarios

### Scenario 1: Test Specific Components Only

```bash
figma-to-blazor run \
  --figma-file YOUR_FIGMA_FILE_ID \
  --components Button Input \
  --verbose
```

### Scenario 2: Regenerate with Changes

If you update your Figma design:

```bash
# Force regenerate (overwrites existing)
figma-to-blazor run \
  --figma-file YOUR_FIGMA_FILE_ID \
  --force \
  --verbose
```

### Scenario 3: Test with Custom Mapping

Edit `mapping-rules.json` to customize how Figma maps to MudBlazor:

```json
{
  "mappings": [
    {
      "figmaType": "PrimaryButton",
      "blazorComponent": "CustomPrimaryButton",
      "mudBlazorBase": "MudButton",
      "propertyMappings": {
        "label": "Text",
        "variant": "Variant",
        "color": "Color"
      }
    }
  ]
}
```

Then regenerate:
```bash
figma-to-blazor run --figma-file YOUR_FIGMA_FILE_ID --force
```

### Scenario 4: Test with Different Pages

Create a dedicated test page for each Figma component:

```bash
# Create a new page
cat > SampleBlazorApp/Components/Pages/FigmaComponents.razor << 'EOF'
@page "/figma-components"
@using SampleBlazorApp.Components.Generated

<PageTitle>Figma Components</PageTitle>

<MudText Typo="Typo.h3" GutterBottom="true">Figma Design System</MudText>
<MudText Class="mb-4">Components generated from Figma</MudText>

<MudGrid>
    <!-- Add all your generated components here -->
</MudGrid>
EOF
```

Add to navigation in `Layout/NavMenu.razor`:
```razor
<MudNavLink Href="/figma-components" Icon="@Icons.Material.Filled.Palette">Figma Components</MudNavLink>
```

## Troubleshooting Common Issues

### Issue: "MCP connection failed"

**Check:**
```bash
# Verify MCP config
cat ~/.kiro/settings/mcp.json | grep figma

# Test MCP manually (in Kiro)
# Ask: "List Figma MCP tools"
```

**Fix:**
- Restart MCP server in Kiro
- Verify FIGMA_ACCESS_TOKEN in .env
- Check token has access to the file

### Issue: "Component not found"

**Check:**
```bash
# List all components
figma-to-blazor extract --figma-file YOUR_FILE_ID --list-only
```

**Fix:**
- Make sure you're using Components in Figma (not just frames)
- Check component names match what you expect
- Try with `--include-all` flag

### Issue: "Generated code doesn't compile"

**Check:**
```bash
# View build errors
cd SampleBlazorApp
dotnet build --verbosity detailed

# Check generated files
cat Components/Generated/CustomButton.razor
```

**Fix:**
- Review generated code for syntax errors
- Check if MudBlazor components are used correctly
- Run validation: `figma-to-blazor validate`
- Check logs: `cat ../logs/agent.log`

### Issue: "Components look different from Figma"

**Check:**
- Review `mapping-rules.json`
- Check if Figma styles are being extracted correctly
- Look at generated `.razor.scss` files

**Fix:**
- Adjust mapping rules
- Regenerate with `--force`
- Manually tweak generated styles if needed

## Success Checklist

Your test is successful if:

- ✅ Agent connects to Figma MCP
- ✅ Extracts components from your Figma file
- ✅ Generates valid Blazor/Razor code
- ✅ Code compiles without errors
- ✅ Components render in browser
- ✅ Components look similar to Figma design
- ✅ Interactive features work (buttons click, inputs accept text, etc.)

## Example Test Session

Here's what a complete test session looks like:

```bash
# 1. Activate environment
source venv/bin/activate

# 2. Set your Figma file ID
export FIGMA_FILE_ID="ABC123XYZ"

# 3. Test extraction
figma-to-blazor extract --figma-file $FIGMA_FILE_ID --output test.json --verbose

# 4. Generate components
figma-to-blazor run --figma-file $FIGMA_FILE_ID --interactive

# 5. Build app
cd SampleBlazorApp
dotnet build

# 6. Run app
dotnet run

# 7. Open browser to https://localhost:5001/demo
```

## Next Steps After Successful Test

1. **Document results:**
   - Take screenshots
   - Note any discrepancies
   - Document what works well

2. **Test edge cases:**
   - Complex nested components
   - Component variants
   - Responsive behavior
   - Dark mode (if applicable)

3. **Iterate on mapping rules:**
   - Refine `mapping-rules.json`
   - Test regeneration
   - Compare results

4. **Scale up:**
   - Test with larger design systems
   - Test with multiple Figma files
   - Test with team workflows

## Share Your Results

When sharing your Figma link and testing, include:

1. **Figma file URL**
2. **What components you want to test**
3. **Any specific requirements or expectations**
4. **Screenshots of Figma design**

Then we can:
- Run the agent together
- Review generated code
- Compare visual results
- Iterate on improvements

Ready to test! Share your Figma link and let's see your agent in action! 🚀
