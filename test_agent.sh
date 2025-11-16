#!/bin/bash

# Figma-to-Blazor Agent Test Script
# This script helps you quickly test the agent setup

set -e  # Exit on error

echo "🧪 Figma-to-Blazor Agent Test Script"
echo "===================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check functions
check_command() {
    if command -v $1 &> /dev/null; then
        echo -e "${GREEN}✓${NC} $1 is installed"
        return 0
    else
        echo -e "${RED}✗${NC} $1 is not installed"
        return 1
    fi
}

check_file() {
    if [ -f "$1" ]; then
        echo -e "${GREEN}✓${NC} $1 exists"
        return 0
    else
        echo -e "${RED}✗${NC} $1 not found"
        return 1
    fi
}

check_env_var() {
    if [ -n "${!1}" ]; then
        echo -e "${GREEN}✓${NC} $1 is set"
        return 0
    else
        echo -e "${RED}✗${NC} $1 is not set"
        return 1
    fi
}

# Step 1: Check prerequisites
echo "Step 1: Checking prerequisites..."
echo "--------------------------------"

check_command python3 || echo "  Install: brew install python3"
check_command dotnet || echo "  Install: brew install --cask dotnet-sdk"
check_command pip || echo "  Install: python3 -m ensurepip"

echo ""

# Step 2: Check Python environment
echo "Step 2: Checking Python environment..."
echo "--------------------------------------"

if [ -d "venv" ]; then
    echo -e "${GREEN}✓${NC} Virtual environment exists"
    
    if [ -n "$VIRTUAL_ENV" ]; then
        echo -e "${GREEN}✓${NC} Virtual environment is activated"
    else
        echo -e "${YELLOW}!${NC} Virtual environment not activated"
        echo "  Run: source venv/bin/activate"
    fi
else
    echo -e "${RED}✗${NC} Virtual environment not found"
    echo "  Run: python3 -m venv venv"
fi

echo ""

# Step 3: Check agent installation
echo "Step 3: Checking agent installation..."
echo "--------------------------------------"

if command -v figma-to-blazor &> /dev/null; then
    echo -e "${GREEN}✓${NC} Agent CLI is installed"
    figma-to-blazor --version
else
    echo -e "${RED}✗${NC} Agent CLI not found"
    echo "  Run: pip install -e ."
fi

echo ""

# Step 4: Check configuration files
echo "Step 4: Checking configuration..."
echo "---------------------------------"

check_file ".env" || echo "  Run: cp .env.example .env"
check_file "config.json" || echo "  Run: figma-to-blazor init"
check_file "mapping-rules.json" || echo "  Run: figma-to-blazor init --mapping-rules"

echo ""

# Step 5: Check environment variables
echo "Step 5: Checking environment variables..."
echo "----------------------------------------"

if [ -f ".env" ]; then
    source .env
    check_env_var "FIGMA_ACCESS_TOKEN" || echo "  Add to .env file"
    check_env_var "OPENAI_API_KEY" || echo "  Add to .env file"
else
    echo -e "${YELLOW}!${NC} .env file not found, skipping env var check"
fi

echo ""

# Step 6: Check Sample Blazor App
echo "Step 6: Checking Sample Blazor App..."
echo "-------------------------------------"

if [ -d "SampleBlazorApp" ]; then
    echo -e "${GREEN}✓${NC} SampleBlazorApp directory exists"
    
    if [ -f "SampleBlazorApp/SampleBlazorApp.csproj" ]; then
        echo -e "${GREEN}✓${NC} Project file exists"
        
        echo "  Testing build..."
        if dotnet build SampleBlazorApp/SampleBlazorApp.csproj --nologo --verbosity quiet > /dev/null 2>&1; then
            echo -e "${GREEN}✓${NC} Sample app builds successfully"
        else
            echo -e "${RED}✗${NC} Sample app build failed"
            echo "  Run: cd SampleBlazorApp && dotnet build"
        fi
    else
        echo -e "${RED}✗${NC} Project file not found"
    fi
else
    echo -e "${RED}✗${NC} SampleBlazorApp not found"
    echo "  The sample app should be created first"
fi

echo ""

# Step 7: Check MCP configuration
echo "Step 7: Checking MCP configuration..."
echo "------------------------------------"

MCP_CONFIG="$HOME/.kiro/settings/mcp.json"
if [ -f "$MCP_CONFIG" ]; then
    echo -e "${GREEN}✓${NC} MCP config exists at $MCP_CONFIG"
    
    if grep -q "figma" "$MCP_CONFIG"; then
        echo -e "${GREEN}✓${NC} Figma MCP server configured"
    else
        echo -e "${YELLOW}!${NC} Figma MCP server not found in config"
        echo "  Add Figma MCP server to $MCP_CONFIG"
    fi
else
    echo -e "${YELLOW}!${NC} MCP config not found at $MCP_CONFIG"
    echo "  Check workspace MCP config: .kiro/settings/mcp.json"
fi

echo ""

# Summary
echo "========================================"
echo "Summary"
echo "========================================"
echo ""

if check_command python3 && check_command dotnet && [ -d "venv" ] && [ -f "config.json" ]; then
    echo -e "${GREEN}✓ Basic setup looks good!${NC}"
    echo ""
    echo "Next steps:"
    echo "1. Activate venv: source venv/bin/activate"
    echo "2. Set your Figma file ID in config.json"
    echo "3. Test extraction: figma-to-blazor extract --figma-file YOUR_FILE_ID --output test.json"
    echo "4. Generate components: figma-to-blazor run --figma-file YOUR_FILE_ID --interactive"
else
    echo -e "${YELLOW}⚠ Some setup steps are missing${NC}"
    echo ""
    echo "Please complete the missing steps above, then run this script again."
fi

echo ""
echo "For detailed testing guide, see: TESTING_GUIDE.md"
echo "For quick checklist, see: TEST_CHECKLIST.md"
echo ""
