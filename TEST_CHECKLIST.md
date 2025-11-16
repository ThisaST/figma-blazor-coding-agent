# Quick Test Checklist

Use this checklist to quickly test your Figma-to-Blazor agent.

## Pre-Test Setup

- [ ] Python 3.11+ installed: `python --version`
- [ ] .NET SDK installed: `dotnet --version`
- [ ] Sample Blazor app created and builds: `cd SampleBlazorApp && dotnet build`
- [ ] Virtual environment created: `python -m venv venv`
- [ ] Virtual environment activated: `source venv/bin/activate`
- [ ] Agent installed: `pip install -e .`
- [ ] Agent CLI works: `figma-to-blazor --version`

## Configuration

- [ ] `.env` file created with:
  - [ ] `FIGMA_ACCESS_TOKEN`
  - [ ] `OPENAI_API_KEY`
- [ ] Figma MCP server configured in MCP settings
- [ ] MCP server is running (check in Kiro)
- [ ] `config.json` created: `figma-to-blazor init`
- [ ] `mapping-rules.json` created: `figma-to-blazor init --mapping-rules`
- [ ] `config.json` updated with:
  - [ ] Your Figma file ID
  - [ ] Output path: `./SampleBlazorApp/Components/Generated`
  - [ ] Namespace: `SampleBlazorApp.Components.Generated`

## Figma Preparation

- [ ] Figma file has components (not just frames)
- [ ] Components have clear names
- [ ] You have the file ID from the URL
- [ ] Your Figma token has access to the file

## Test 1: MCP Connection

```bash
# In Kiro or your terminal, test MCP:
# Ask Kiro: "Can you list available Figma MCP tools?"
```

- [ ] MCP connection successful
- [ ] Can see Figma tools listed

## Test 2: Extract Components

```bash
figma-to-blazor extract --figma-file YOUR_FILE_ID --output test.json --verbose
```

- [ ] Command runs without errors
- [ ] `test.json` file created
- [ ] File contains component data
- [ ] Component names look correct

## Test 3: Generate Components (Dry Run)

```bash
figma-to-blazor run --figma-file YOUR_FILE_ID --dry-run --verbose
```

- [ ] Shows what would be generated
- [ ] No errors in mapping
- [ ] Component names make sense

## Test 4: Generate Components (Real)

```bash
figma-to-blazor run --figma-file YOUR_FILE_ID --interactive
```

- [ ] Extraction successful
- [ ] Shows component preview
- [ ] Generates files in `SampleBlazorApp/Components/Generated/`
- [ ] Creates `.razor`, `.razor.cs`, and `.razor.scss` files

## Test 5: Validate Generated Code

```bash
cd SampleBlazorApp
dotnet build
```

- [ ] Build succeeds
- [ ] No compilation errors
- [ ] Generated components compile

## Test 6: Visual Test

1. Add to `_Imports.razor`:
```razor
@using SampleBlazorApp.Components.Generated
```

2. Create test page or add to `/demo`

3. Run app:
```bash
dotnet run
```

- [ ] App starts without errors
- [ ] Can navigate to test page
- [ ] Generated components render
- [ ] Components look similar to Figma
- [ ] No console errors

## Test 7: Interactive Features

- [ ] Buttons are clickable
- [ ] Inputs accept text
- [ ] Styles apply correctly
- [ ] Hover states work (if applicable)

## Common Issues & Quick Fixes

### MCP Connection Failed
```bash
# Check MCP config
cat ~/.kiro/settings/mcp.json

# Verify token
echo $FIGMA_ACCESS_TOKEN
```

### No Components Found
```bash
# List components in Figma file
figma-to-blazor extract --figma-file YOUR_FILE_ID --list-only
```

### Build Errors
```bash
# Check generated code
ls -la SampleBlazorApp/Components/Generated/

# View logs
cat logs/agent.log

# Validate
figma-to-blazor validate
```

### Components Don't Look Right
- Review `mapping-rules.json`
- Check Figma component properties
- Regenerate with `--force`

## Success! ✅

If all checkboxes are checked, your agent is working correctly!

## Next: Advanced Testing

- [ ] Test with multiple components
- [ ] Test with component variants
- [ ] Test with nested components
- [ ] Test regeneration (update existing)
- [ ] Test with different Figma files
- [ ] Test with custom mapping rules

## Notes

Use this space to track issues or observations:

```
Date: ___________
Issue: 
Solution:

Date: ___________
Issue:
Solution:
```
