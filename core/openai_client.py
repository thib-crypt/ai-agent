"""
OpenAI Client wrapper with enhanced functionality
"""
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, AsyncIterator, Iterator, Union
from dataclasses import dataclass
from openai import OpenAI, AsyncOpenAI
from openai.types.chat import ChatCompletion, ChatCompletionChunk
from openai.types.chat.chat_completion import Choice
from openai.types.chat.chat_completion_message import ChatCompletionMessage
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import config

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Represents a chat message"""
    role: str
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict] = None
    tool_calls: Optional[List[Dict]] = None


@dataclass
class CompletionResult:
    """Result from completion API"""
    content: str
    usage: Dict[str, int]
    model: str
    finish_reason: str
    function_calls: Optional[List[Dict]] = None
    tool_calls: Optional[List[Dict]] = None


class RateLimiter:
    """Simple rate limiter for API calls"""
    
    def __init__(self, calls_per_minute: int = 60):
        self.calls_per_minute = calls_per_minute
        self.calls = []
    
    def can_call(self) -> bool:
        """Check if we can make a call"""
        now = time.time()
        # Remove calls older than 1 minute
        self.calls = [call_time for call_time in self.calls if now - call_time < 60]
        return len(self.calls) < self.calls_per_minute
    
    def register_call(self):
        """Register a call"""
        self.calls.append(time.time())
    
    async def wait_if_needed(self):
        """Wait if rate limit exceeded"""
        while not self.can_call():
            await asyncio.sleep(1)
        self.register_call()


class OpenAIClient:
    """Enhanced OpenAI client with retry logic, rate limiting, and caching"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = "gpt-4.1-mini",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        timeout: int = 30,
        max_retries: int = 3,
        rate_limit: int = 60
    ):
        self.api_key = api_key or config.get("openai.api_key")
        self.base_url = base_url or config.get("openai.base_url")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries
        
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        # Initialize clients
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=timeout,
            max_retries=max_retries
        )
        
        self.async_client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=timeout,
            max_retries=max_retries
        )
        
        # Rate limiter
        self.rate_limiter = RateLimiter(rate_limit)
        
        # Usage tracking
        self.total_tokens_used = 0
        self.total_requests = 0
        self.request_history = []
    
    def _prepare_messages(self, messages: List[Union[Message, Dict]]) -> List[Dict]:
        """Prepare messages for API call"""
        prepared_messages = []
        
        for msg in messages:
            if isinstance(msg, Message):
                msg_dict = {"role": msg.role, "content": msg.content}
                if msg.name:
                    msg_dict["name"] = msg.name
                if msg.function_call:
                    msg_dict["function_call"] = msg.function_call
                if msg.tool_calls:
                    msg_dict["tool_calls"] = msg.tool_calls
                prepared_messages.append(msg_dict)
            else:
                prepared_messages.append(msg)
        
        return prepared_messages
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((Exception,))
    )
    def complete(
        self,
        messages: List[Union[Message, Dict]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[str] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[CompletionResult, Iterator[str]]:
        """Complete a chat conversation"""
        
        prepared_messages = self._prepare_messages(messages)
        
        params = {
            "model": model or self.model,
            "messages": prepared_messages,
            "temperature": temperature or self.temperature,
            "max_tokens": max_tokens or self.max_tokens,
            "stream": stream,
            **kwargs
        }
        # Inject OpenRouter recommended headers if configured
        extra_headers = config.get("openai.extra_headers", {}) or {}
        extra_headers = {k: v for k, v in extra_headers.items() if v}
        if extra_headers:
            params["extra_headers"] = extra_headers
        # Inject OpenRouter recommended headers if configured
        extra_headers = config.get("openai.extra_headers", {}) or {}
        # Remove empty headers
        extra_headers = {k: v for k, v in extra_headers.items() if v}
        if extra_headers:
            params["extra_headers"] = extra_headers
        
        if tools:
            params["tools"] = tools
            if tool_choice:
                params["tool_choice"] = tool_choice
        
        try:
            start_time = time.time()
            
            if stream:
                return self._stream_completion(params)
            else:
                response = self.client.chat.completions.create(**params)
                return self._parse_completion_response(response, start_time)
                
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise
    
    def _stream_completion(self, params: Dict) -> Iterator[str]:
        """Stream completion response"""
        response = self.client.chat.completions.create(**params)
        
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    def _parse_completion_response(self, response: ChatCompletion, start_time: float) -> CompletionResult:
        """Parse completion response"""
        choice = response.choices[0]
        message = choice.message
        
        # Track usage
        if response.usage:
            self.total_tokens_used += response.usage.total_tokens
        self.total_requests += 1
        
        # Store request history
        self.request_history.append({
            "timestamp": start_time,
            "model": response.model,
            "usage": response.usage.dict() if response.usage else None,
            "duration": time.time() - start_time
        })
        
        # Keep only last 100 requests
        self.request_history = self.request_history[-100:]
        
        result = CompletionResult(
            content=message.content or "",
            usage=response.usage.dict() if response.usage else {},
            model=response.model,
            finish_reason=choice.finish_reason
        )
        
        # Handle function calls
        if message.function_call:
            result.function_calls = [message.function_call.dict()]
        
        # Handle tool calls
        if message.tool_calls:
            result.tool_calls = [call.dict() for call in message.tool_calls]
        
        return result
    
    async def acomplete(
        self,
        messages: List[Union[Message, Dict]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[str] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[CompletionResult, AsyncIterator[str]]:
        """Async complete a chat conversation"""
        
        await self.rate_limiter.wait_if_needed()
        
        prepared_messages = self._prepare_messages(messages)
        
        params = {
            "model": model or self.model,
            "messages": prepared_messages,
            "temperature": temperature or self.temperature,
            "max_tokens": max_tokens or self.max_tokens,
            "stream": stream,
            **kwargs
        }
        
        if tools:
            params["tools"] = tools
            if tool_choice:
                params["tool_choice"] = tool_choice
        
        try:
            start_time = time.time()
            
            if stream:
                return self._astream_completion(params)
            else:
                response = await self.async_client.chat.completions.create(**params)
                return self._parse_completion_response(response, start_time)
                
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise
    
    async def _astream_completion(self, params: Dict) -> AsyncIterator[str]:
        """Async stream completion response"""
        response = await self.async_client.chat.completions.create(**params)
        
        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    def get_available_models(self) -> List[str]:
        """Get list of available models"""
        try:
            models = self.client.models.list()
            return [model.id for model in models.data if 'gpt' in model.id]
        except Exception as e:
            logger.error(f"Error fetching models: {e}")
            return ["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo"]
    
    def count_tokens(self, text: str, model: Optional[str] = None) -> int:
        """Estimate token count for text"""
        # Simple estimation: ~4 characters per token for most models
        # For more accurate counting, consider using tiktoken library
        return len(text) // 4
    
    def get_usage_stats(self) -> Dict[str, Any]:
        """Get usage statistics"""
        return {
            "total_tokens_used": self.total_tokens_used,
            "total_requests": self.total_requests,
            "recent_requests": len(self.request_history),
            "average_tokens_per_request": (
                self.total_tokens_used / max(1, self.total_requests)
            )
        }
    
    def clear_history(self):
        """Clear request history"""
        self.request_history = []
    
    def export_usage_data(self) -> Dict[str, Any]:
        """Export detailed usage data"""
        return {
            "stats": self.get_usage_stats(),
            "history": self.request_history,
            "client_config": {
                "model": self.model,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens
            }
        }


class OpenAIClientFactory:
    """Factory for creating OpenAI clients with different configurations"""
    
    _clients: Dict[str, OpenAIClient] = {}
    
    @classmethod
    def get_client(
        cls,
        name: str = "default",
        **kwargs
    ) -> OpenAIClient:
        """Get or create a client instance"""
        if name not in cls._clients:
            raw_cfg = config.get("openai", {}) or {}
            # Map default_model -> model if model not explicitly provided
            if "model" not in raw_cfg and "default_model" in raw_cfg:
                raw_cfg = {**raw_cfg, "model": raw_cfg.get("default_model")}
            # Only pass supported keys to OpenAIClient
            allowed_keys = {
                "api_key",
                "base_url",
                "model",
                "temperature",
                "max_tokens",
                "timeout",
                "max_retries",
                "rate_limit",
            }
            filtered_cfg = {k: v for k, v in raw_cfg.items() if k in allowed_keys}
            # kwargs override filtered config
            filtered_cfg.update(kwargs)
            cls._clients[name] = OpenAIClient(**filtered_cfg)
        
        return cls._clients[name]
    
    @classmethod
    def create_client_for_agent(cls, agent_name: str) -> OpenAIClient:
        """Create a client configured for a specific agent"""
        agent_config = config.get_agent_config(agent_name)
        return cls.get_client(
            name=agent_name,
            model=agent_config.model,
            temperature=agent_config.temperature,
            max_tokens=agent_config.max_tokens
        )
    
    @classmethod
    def clear_cache(cls):
        """Clear all cached clients"""
        cls._clients.clear()


# Default client instance
# Intentionally not creating a default client at import time to avoid requiring
# environment configuration during module import. Use OpenAIClientFactory.get_client()
# explicitly from application code when needed.
