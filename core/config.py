"""
Configuration management for AI Agent Library
"""
import os
import yaml
from typing import Dict, Any, Optional, List
from pathlib import Path
from dataclasses import dataclass, field
from pydantic import BaseModel, Field


@dataclass
class AgentConfig:
    """Configuration for an individual agent"""
    name: str
    description: str = ""
    model: str = "gpt-4.1-mini"
    temperature: float = 0.7
    max_tokens: int = 2000
    tools: List[str] = field(default_factory=list)
    custom_instructions: str = ""
    api_keys: Dict[str, str] = field(default_factory=dict)
    rate_limits: Dict[str, int] = field(default_factory=dict)


@dataclass
class ToolConfig:
    """Configuration for tools"""
    name: str
    enabled: bool = True
    api_keys: Dict[str, str] = field(default_factory=dict)
    default_params: Dict[str, Any] = field(default_factory=dict)
    rate_limit: int = 100  # requests per hour


class GlobalConfig:
    """Global configuration manager"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path or "~/.ai-agent-config.yaml").expanduser()
        self.config_dir = self.config_path.parent
        self.config_dir.mkdir(exist_ok=True)
        self.created_new: bool = False
        
        # Default configuration
        self.default_config = {
            "global": {
                "log_level": "INFO",
                "log_file": str(self.config_dir / "ai-agent.log"),
                "data_dir": str(self.config_dir / "data"),
                "cache_dir": str(self.config_dir / "cache"),
                "max_conversation_history": 1000,
                "auto_save": True
            },
            "openai": {
                # Support both OpenAI and OpenRouter env var conventions
                "api_key": os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY", ""),
                # Default to OpenRouter; can be overridden via OPENAI_BASE_URL
                "base_url": os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
                "organization": os.getenv("OPENAI_ORGANIZATION", ""),
                # Default model for OpenRouter (can be changed in config)
                "default_model": os.getenv("OPENROUTER_DEFAULT_MODEL", "openai/gpt-4o"),
                "timeout": 30,
                "max_retries": 3,
                # Optional extra headers recommended by OpenRouter
                "extra_headers": {
                    "HTTP-Referer": os.getenv("OPENROUTER_HTTP_REFERER", ""),
                    "X-Title": os.getenv("OPENROUTER_X_TITLE", "")
                }
            },
            "agents": {},
            "tools": {},
            "web_server": {
                "host": "localhost",
                "port": 8000,
                "cors_origins": ["http://localhost:3000", "http://localhost:8080"],
                "api_key_required": False,
                "rate_limit": 1000
            },
            "cli": {
                "theme": "dark",
                "auto_complete": True,
                "syntax_highlighting": True,
                "show_typing": True,
                "save_history": True,
                "history_file": str(self.config_dir / "cli_history.txt")
            }
        }
        
        self._config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    loaded_config = yaml.safe_load(f) or {}
                    # Merge with defaults
                    return self._deep_merge(self.default_config, loaded_config)
            except Exception as e:
                print(f"Warning: Could not load config file: {e}")
                return self.default_config.copy()
        else:
            # Create default config file
            self.save_config(self.default_config)
            self.created_new = True
            return self.default_config.copy()
    
    def save_config(self, config: Optional[Dict[str, Any]] = None):
        """Save configuration to file"""
        config_to_save = config or self._config
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(config_to_save, f, default_flow_style=False, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value using dot notation"""
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value
    
    def set(self, key: str, value: Any, save: bool = True):
        """Set configuration value using dot notation"""
        keys = key.split('.')
        config_section = self._config
        
        for k in keys[:-1]:
            if k not in config_section:
                config_section[k] = {}
            config_section = config_section[k]
        
        config_section[keys[-1]] = value
        
        if save:
            self.save_config()
    
    def get_agent_config(self, agent_name: str) -> AgentConfig:
        """Get configuration for a specific agent"""
        agent_config = self.get(f"agents.{agent_name}", {})
        return AgentConfig(
            name=agent_name,
            description=agent_config.get("description", ""),
            model=agent_config.get("model", self.get("openai.default_model")),
            temperature=agent_config.get("temperature", 0.7),
            max_tokens=agent_config.get("max_tokens", 2000),
            tools=agent_config.get("tools", []),
            custom_instructions=agent_config.get("custom_instructions", ""),
            api_keys=agent_config.get("api_keys", {}),
            rate_limits=agent_config.get("rate_limits", {})
        )
    
    def set_agent_config(self, agent_config: AgentConfig):
        """Set configuration for a specific agent"""
        self.set(f"agents.{agent_config.name}", {
            "description": agent_config.description,
            "model": agent_config.model,
            "temperature": agent_config.temperature,
            "max_tokens": agent_config.max_tokens,
            "tools": agent_config.tools,
            "custom_instructions": agent_config.custom_instructions,
            "api_keys": agent_config.api_keys,
            "rate_limits": agent_config.rate_limits
        })
    
    def get_tool_config(self, tool_name: str) -> ToolConfig:
        """Get configuration for a specific tool"""
        tool_config = self.get(f"tools.{tool_name}", {})
        return ToolConfig(
            name=tool_name,
            enabled=tool_config.get("enabled", True),
            api_keys=tool_config.get("api_keys", {}),
            default_params=tool_config.get("default_params", {}),
            rate_limit=tool_config.get("rate_limit", 100)
        )
    
    def set_tool_config(self, tool_config: ToolConfig):
        """Set configuration for a specific tool"""
        self.set(f"tools.{tool_config.name}", {
            "enabled": tool_config.enabled,
            "api_keys": tool_config.api_keys,
            "default_params": tool_config.default_params,
            "rate_limit": tool_config.rate_limit
        })
    
    def list_agents(self) -> List[str]:
        """List all configured agents"""
        return list(self.get("agents", {}).keys())
    
    def list_tools(self) -> List[str]:
        """List all configured tools"""
        return list(self.get("tools", {}).keys())
    
    def _deep_merge(self, base: Dict, update: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        for key, value in update.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    def ensure_directories(self):
        """Ensure all required directories exist"""
        directories = [
            self.get("global.data_dir"),
            self.get("global.cache_dir"),
            os.path.dirname(self.get("global.log_file"))
        ]
        
        for directory in directories:
            if directory:
                Path(directory).mkdir(parents=True, exist_ok=True)
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return list of issues"""
        issues = []
        
        # Check API key
        if not self.get("openai.api_key"):
            issues.append("API key not configured (set OPENROUTER_API_KEY or OPENAI_API_KEY)")
        
        # Check required directories
        try:
            self.ensure_directories()
        except Exception as e:
            issues.append(f"Could not create required directories: {e}")
        
        return issues

    # Utility
    def get_config_path(self) -> str:
        return str(self.config_path)


# Global configuration instance
config = GlobalConfig()