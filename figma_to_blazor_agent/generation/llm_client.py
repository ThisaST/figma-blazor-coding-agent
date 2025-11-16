"""LLM client abstraction for code generation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import logging

from openai import AsyncOpenAI
from anthropic import AsyncAnthropic

from figma_to_blazor_agent.config.models import LLMConfig, LLMProvider


logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Structured response from LLM generation."""
    
    content: str
    model: str
    tokens_used: int
    finish_reason: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None


class LLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    def __init__(self, config: LLMConfig):
        """Initialize LLM client with configuration.
        
        Args:
            config: LLM configuration
        """
        self.config = config
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ) -> LLMResponse:
        """Generate text from prompt.
        
        Args:
            prompt: User prompt for generation
            system_prompt: Optional system prompt to guide behavior
            max_tokens: Maximum tokens to generate (overrides config)
            temperature: Temperature for generation (overrides config)
            
        Returns:
            LLMResponse with generated content and metadata
            
        Raises:
            Exception: If generation fails
        """
        pass


class OpenAIClient(LLMClient):
    """OpenAI LLM client implementation."""
    
    def __init__(self, config: LLMConfig):
        """Initialize OpenAI client.
        
        Args:
            config: LLM configuration with OpenAI settings
        """
        super().__init__(config)
        self.client = AsyncOpenAI(api_key=config.api_key)
        logger.info(f"Initialized OpenAI client with model: {config.model}")
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ) -> LLMResponse:
        """Generate text using OpenAI API.
        
        Args:
            prompt: User prompt for generation
            system_prompt: Optional system prompt
            max_tokens: Maximum tokens to generate
            temperature: Temperature for generation
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            Exception: If OpenAI API call fails
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                max_tokens=max_tokens or self.config.max_tokens,
                temperature=temperature if temperature is not None else self.config.temperature
            )
            
            choice = response.choices[0]
            usage = response.usage
            
            llm_response = LLMResponse(
                content=choice.message.content or "",
                model=response.model,
                tokens_used=usage.total_tokens if usage else 0,
                finish_reason=choice.finish_reason or "unknown",
                prompt_tokens=usage.prompt_tokens if usage else None,
                completion_tokens=usage.completion_tokens if usage else None
            )
            
            logger.info(
                f"OpenAI generation completed: {llm_response.tokens_used} tokens used, "
                f"finish_reason: {llm_response.finish_reason}"
            )
            
            return llm_response
            
        except Exception as e:
            logger.error(f"OpenAI generation failed: {str(e)}")
            raise


class AnthropicClient(LLMClient):
    """Anthropic Claude LLM client implementation."""
    
    def __init__(self, config: LLMConfig):
        """Initialize Anthropic client.
        
        Args:
            config: LLM configuration with Anthropic settings
        """
        super().__init__(config)
        self.client = AsyncAnthropic(api_key=config.api_key)
        logger.info(f"Initialized Anthropic client with model: {config.model}")
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ) -> LLMResponse:
        """Generate text using Anthropic API.
        
        Args:
            prompt: User prompt for generation
            system_prompt: Optional system prompt
            max_tokens: Maximum tokens to generate
            temperature: Temperature for generation
            
        Returns:
            LLMResponse with generated content
            
        Raises:
            Exception: If Anthropic API call fails
        """
        try:
            response = await self.client.messages.create(
                model=self.config.model,
                max_tokens=max_tokens or self.config.max_tokens,
                temperature=temperature if temperature is not None else self.config.temperature,
                system=system_prompt or "",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Extract text content from response
            content = ""
            for block in response.content:
                if hasattr(block, "text"):
                    content += block.text
            
            # Calculate total tokens
            tokens_used = response.usage.input_tokens + response.usage.output_tokens
            
            llm_response = LLMResponse(
                content=content,
                model=response.model,
                tokens_used=tokens_used,
                finish_reason=response.stop_reason or "unknown",
                prompt_tokens=response.usage.input_tokens,
                completion_tokens=response.usage.output_tokens
            )
            
            logger.info(
                f"Anthropic generation completed: {llm_response.tokens_used} tokens used, "
                f"finish_reason: {llm_response.finish_reason}"
            )
            
            return llm_response
            
        except Exception as e:
            logger.error(f"Anthropic generation failed: {str(e)}")
            raise


def create_llm_client(config: LLMConfig) -> LLMClient:
    """Factory function to create appropriate LLM client.
    
    Args:
        config: LLM configuration
        
    Returns:
        Appropriate LLMClient implementation
        
    Raises:
        ValueError: If provider is not supported
    """
    if config.provider == LLMProvider.OPENAI:
        return OpenAIClient(config)
    elif config.provider == LLMProvider.ANTHROPIC:
        return AnthropicClient(config)
    elif config.provider == LLMProvider.OLLAMA:
        raise NotImplementedError("Ollama provider not yet implemented")
    else:
        raise ValueError(f"Unsupported LLM provider: {config.provider}")
