"""Code generation module for Blazor components."""

from figma_to_blazor_agent.generation.llm_client import (
    LLMClient,
    LLMResponse,
    OpenAIClient,
    AnthropicClient,
    create_llm_client,
)
from figma_to_blazor_agent.generation.prompts import (
    PromptType,
    PromptBuilder,
    OutputParser,
    ParsedCodeOutput,
    CodeBlock,
    BLAZOR_SYSTEM_PROMPT,
)
from figma_to_blazor_agent.generation.generator import (
    CodeGenerator,
    GeneratedCode,
    CodeGenerationMode,
    CodeGenerationOptions,
    CodeChange,
    CodeGenerationError,
)
from figma_to_blazor_agent.generation.analyzer import (
    CodeAnalyzer,
    CodePatterns,
    NamingConventions,
    StylePatterns,
)
from figma_to_blazor_agent.generation.output_handler import (
    OutputHandler,
    OutputResult,
    FileWriteResult,
)

__all__ = [
    "LLMClient",
    "LLMResponse",
    "OpenAIClient",
    "AnthropicClient",
    "create_llm_client",
    "PromptType",
    "PromptBuilder",
    "OutputParser",
    "ParsedCodeOutput",
    "CodeBlock",
    "BLAZOR_SYSTEM_PROMPT",
    "CodeGenerator",
    "GeneratedCode",
    "CodeGenerationMode",
    "CodeGenerationOptions",
    "CodeChange",
    "CodeGenerationError",
    "CodeAnalyzer",
    "CodePatterns",
    "NamingConventions",
    "StylePatterns",
    "OutputHandler",
    "OutputResult",
    "FileWriteResult",
]
