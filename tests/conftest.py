"""
Pytest configuration and shared fixtures
"""

import pytest


@pytest.fixture
def sample_config():
    """Sample configuration for testing"""
    return {
        "figma": {
            "mcpServerName": "figma",
            "fileId": "test-file-id",
            "includeComponents": ["Button", "Input"],
            "excludeComponents": []
        },
        "blazor": {
            "outputPath": "./Components",
            "namespace": "TestApp.Components",
            "baseComponentLibrary": "MudBlazor"
        },
        "llm": {
            "provider": "openai",
            "model": "gpt-4",
            "apiKey": "test-key",
            "maxTokens": 4000,
            "temperature": 0.2
        }
    }
