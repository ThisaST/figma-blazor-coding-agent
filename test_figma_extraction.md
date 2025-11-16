# Testing Figma Extraction with Kiro MCP

Since your agent needs to connect to the Figma MCP server that's already configured in Kiro, let's test the extraction through Kiro first.

## Step 1: Test Figma MCP Connection in Kiro

Ask me (Kiro) to test the Figma MCP connection:

**You can ask:**
> "Can you use the Figma MCP to get information about file QQ4ht2eEqrSRgsKjgX3q1Y?"

This will test if:
- Figma MCP server is running
- Your FIGMA_ACCESS_TOKEN is valid
- The file ID is accessible

## Step 2: Extract Button Components

Once we confirm MCP works, ask me to extract the button components:

**You can ask:**
> "Can you use Figma MCP to list all components in file QQ4ht2eEqrSRgsKjgX3q1Y, specifically looking for button components?"

## Step 3: Get Component Details

For a specific button component, we can get detailed information:

**You can ask:**
> "Can you get the detailed properties and styles for the button components in that Figma file?"

## Alternative: Direct Python Test

If you want to test the agent's MCP connection directly, you need to install `uv` first:

```bash
# Install uv (Python package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Or with homebrew
brew install uv

# Then uvx will be available
uvx --version
```

After installing `uv`, you can run:

```bash
export $(cat .env | grep -v '^#' | xargs)
figma-to-blazor extract --figma-file QQ4ht2eEqrSRgsKjgX3q1Y --output test-extraction.json
```

## Recommended Approach for Now

Since you have Kiro with MCP already configured, let's use that! 

**Just ask me:**
> "Use Figma MCP to extract components from file QQ4ht2eEqrSRgsKjgX3q1Y and show me what button components are available"

I'll use the MCP tools to get the data, and then we can see what your Figma file contains. This will help us understand what components we're working with before running the full agent workflow.

Ready to test?
