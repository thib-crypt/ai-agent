"""
Base tool interface and implementation
"""
import json
import time
import inspect
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Type, Union, Callable
from dataclasses import dataclass, field
from pydantic import BaseModel, Field, create_model
from enum import Enum

from .config import config

logger = logging.getLogger(__name__)


class ToolStatus(Enum):
    """Tool execution status"""
    SUCCESS = "success"
    ERROR = "error"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"


@dataclass
class ToolResult:
    """Result from tool execution"""
    status: ToolStatus
    data: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    tokens_used: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ToolError(Exception):
    """Base exception for tool errors"""
    pass


class ToolTimeoutError(ToolError):
    """Tool execution timeout error"""
    pass


class ToolRateLimitError(ToolError):
    """Tool rate limit exceeded error"""
    pass


class BaseTool(ABC):
    """Base class for all tools"""
    
    # Tool metadata - override in subclasses
    name: str = ""
    description: str = ""
    version: str = "1.0.0"
    author: str = ""
    tags: List[str] = []
    
    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        """Initialize tool with optional configuration override"""
        self.config_override = config_override or {}
        self.tool_config = config.get_tool_config(self.name)
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.last_execution = None
        
        # Merge configurations
        self.effective_config = {**self.tool_config.default_params, **self.config_override}
        
        # Validate tool is properly configured
        self._validate_configuration()
    
    @abstractmethod
    def execute(self, **kwargs) -> ToolResult:
        """Execute the tool with given parameters"""
        pass
    
    @abstractmethod
    def get_parameters_schema(self) -> Type[BaseModel]:
        """Get the parameters schema for this tool"""
        pass
    
    def get_openai_function_definition(self) -> Dict[str, Any]:
        """Get OpenAI function definition for this tool"""
        schema_class = self.get_parameters_schema()
        schema = schema_class.model_json_schema()
        
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": schema.get("properties", {}),
                    "required": schema.get("required", [])
                }
            }
        }
    
    def validate_parameters(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and parse parameters using the schema"""
        schema_class = self.get_parameters_schema()
        try:
            validated = schema_class(**parameters)
            return validated.model_dump()
        except Exception as e:
            raise ToolError(f"Parameter validation failed: {e}")
    
    def safe_execute(self, **kwargs) -> ToolResult:
        """Execute tool with error handling and metrics"""
        start_time = time.time()
        
        try:
            # Validate parameters
            validated_params = self.validate_parameters(kwargs)
            
            # Check if tool is enabled
            if not self.tool_config.enabled:
                return ToolResult(
                    status=ToolStatus.ERROR,
                    error=f"Tool {self.name} is disabled"
                )
            
            # Execute tool
            result = self.execute(**validated_params)
            
            # Update metrics
            execution_time = time.time() - start_time
            self.execution_count += 1
            self.total_execution_time += execution_time
            self.last_execution = time.time()
            
            # Ensure result has execution time
            if result.execution_time == 0.0:
                result.execution_time = execution_time
            
            logger.info(f"Tool {self.name} executed successfully in {execution_time:.2f}s")
            return result
            
        except ToolError as e:
            execution_time = time.time() - start_time
            logger.error(f"Tool {self.name} failed: {e}")
            return ToolResult(
                status=ToolStatus.ERROR,
                error=str(e),
                execution_time=execution_time
            )
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Unexpected error in tool {self.name}: {e}")
            return ToolResult(
                status=ToolStatus.ERROR,
                error=f"Unexpected error: {e}",
                execution_time=execution_time
            )
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get execution metrics for this tool"""
        avg_execution_time = (
            self.total_execution_time / max(1, self.execution_count)
        )
        
        return {
            "name": self.name,
            "execution_count": self.execution_count,
            "total_execution_time": self.total_execution_time,
            "average_execution_time": avg_execution_time,
            "last_execution": self.last_execution,
            "enabled": self.tool_config.enabled
        }
    
    def reset_metrics(self):
        """Reset execution metrics"""
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.last_execution = None
    
    def _validate_configuration(self):
        """Validate tool configuration"""
        if not self.name:
            raise ToolError("Tool name is required")
        if not self.description:
            raise ToolError("Tool description is required")
    
    def get_help(self) -> str:
        """Get help text for this tool"""
        schema_class = self.get_parameters_schema()
        schema = schema_class.model_json_schema()
        
        help_text = f"""
Tool: {self.name}
Description: {self.description}
Version: {self.version}
Author: {self.author}
Tags: {', '.join(self.tags)}

Parameters:
"""
        
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        
        for param_name, param_info in properties.items():
            param_type = param_info.get("type", "any")
            param_desc = param_info.get("description", "No description")
            is_required = param_name in required
            
            help_text += f"  - {param_name} ({param_type})"
            if is_required:
                help_text += " [REQUIRED]"
            help_text += f": {param_desc}\n"
        
        return help_text.strip()


class SimpleToolMixin:
    """Mixin for creating simple tools from functions"""
    
    @classmethod
    def from_function(
        cls,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters_schema: Optional[Type[BaseModel]] = None
    ):
        """Create a tool from a function"""
        
        tool_name = name or func.__name__
        tool_description = description or func.__doc__ or f"Tool created from function {func.__name__}"
        
        # Create parameters schema from function signature if not provided
        if parameters_schema is None:
            sig = inspect.signature(func)
            fields = {}
            
            for param_name, param in sig.parameters.items():
                if param.annotation != inspect.Parameter.empty:
                    param_type = param.annotation
                else:
                    param_type = Any
                
                if param.default != inspect.Parameter.empty:
                    fields[param_name] = (param_type, param.default)
                else:
                    fields[param_name] = (param_type, ...)
            
            parameters_schema = create_model(f"{tool_name}Parameters", **fields)
        
        class FunctionTool(cls, BaseTool):
            name = tool_name
            description = tool_description
            
            def execute(self, **kwargs) -> ToolResult:
                try:
                    result = func(**kwargs)
                    return ToolResult(
                        status=ToolStatus.SUCCESS,
                        data=result
                    )
                except Exception as e:
                    raise ToolError(f"Function execution failed: {e}")
            
            def get_parameters_schema(self) -> Type[BaseModel]:
                return parameters_schema
        
        return FunctionTool


class ToolRegistry:
    """Registry for managing available tools"""
    
    def __init__(self):
        self._tools: Dict[str, Type[BaseTool]] = {}
        self._instances: Dict[str, BaseTool] = {}
    
    def register(self, tool_class: Type[BaseTool], override: bool = False):
        """Register a tool class"""
        if not issubclass(tool_class, BaseTool):
            raise ValueError("Tool must inherit from BaseTool")
        
        tool_name = tool_class.name
        if not tool_name:
            raise ValueError("Tool must have a name")
        
        # Make registration idempotent under autoreload: if the tool is already
        # present and override is False, simply skip instead of raising.
        if tool_name in self._tools and not override:
            logger.debug(f"Tool {tool_name} already registered; skipping")
            return
        
        self._tools[tool_name] = tool_class
        if override:
            logger.info(f"Overridden tool: {tool_name}")
        else:
            logger.info(f"Registered tool: {tool_name}")
    
    def unregister(self, tool_name: str):
        """Unregister a tool"""
        if tool_name in self._tools:
            del self._tools[tool_name]
        if tool_name in self._instances:
            del self._instances[tool_name]
        logger.info(f"Unregistered tool: {tool_name}")
    
    def get_tool(self, tool_name: str, config_override: Optional[Dict[str, Any]] = None) -> BaseTool:
        """Get tool instance"""
        if tool_name not in self._tools:
            raise ValueError(f"Tool {tool_name} is not registered")
        
        # Create cache key including config override
        cache_key = tool_name
        if config_override:
            cache_key += "_" + str(hash(json.dumps(config_override, sort_keys=True)))
        
        if cache_key not in self._instances:
            tool_class = self._tools[tool_name]
            self._instances[cache_key] = tool_class(config_override)
        
        return self._instances[cache_key]
    
    def list_tools(self) -> List[str]:
        """List all registered tools"""
        return list(self._tools.keys())
    
    def get_tool_info(self, tool_name: str) -> Dict[str, Any]:
        """Get information about a tool"""
        if tool_name not in self._tools:
            raise ValueError(f"Tool {tool_name} is not registered")
        
        tool_class = self._tools[tool_name]
        return {
            "name": tool_class.name,
            "description": tool_class.description,
            "version": getattr(tool_class, "version", "1.0.0"),
            "author": getattr(tool_class, "author", "Unknown"),
            "tags": getattr(tool_class, "tags", [])
        }
    
    def get_all_tools_info(self) -> List[Dict[str, Any]]:
        """Get information about all registered tools"""
        return [self.get_tool_info(name) for name in self.list_tools()]
    
    def get_openai_functions(self, tool_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Get OpenAI function definitions for tools"""
        if tool_names is None:
            tool_names = self.list_tools()
        
        functions = []
        for tool_name in tool_names:
            try:
                tool = self.get_tool(tool_name)
                functions.append(tool.get_openai_function_definition())
            except Exception as e:
                logger.error(f"Error getting function definition for {tool_name}: {e}")
        
        return functions
    
    def clear_cache(self):
        """Clear tool instance cache"""
        self._instances.clear()
    
    def auto_discover_tools(self, package_name: str):
        """Auto-discover tools from a package"""
        try:
            import importlib
            import pkgutil
            
            package = importlib.import_module(package_name)
            
            for importer, modname, ispkg in pkgutil.iter_modules(package.__path__, package.__name__ + "."):
                try:
                    module = importlib.import_module(modname)
                    
                    # Look for BaseTool subclasses
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if (inspect.isclass(attr) and 
                            issubclass(attr, BaseTool) and 
                            attr != BaseTool and
                            hasattr(attr, 'name') and
                            attr.name):
                            
                            self.register(attr)
                            
                except Exception as e:
                    logger.warning(f"Could not load module {modname}: {e}")
                    
        except Exception as e:
            logger.error(f"Error auto-discovering tools from {package_name}: {e}")


# Global tool registry
tool_registry = ToolRegistry()


class ToolDecorator:
    """Decorator for creating tools from functions"""
    
    @staticmethod
    def tool(
        name: Optional[str] = None,
        description: Optional[str] = None,
        parameters_schema: Optional[Type[BaseModel]] = None,
        tags: Optional[List[str]] = None,
        version: str = "1.0.0",
        author: str = "",
        auto_register: bool = True
    ):
        """Decorator to convert a function into a tool"""
        def decorator(func: Callable):
            # Create tool class
            tool_class = SimpleToolMixin.from_function(
                func, name, description, parameters_schema
            )
            
            # Set additional attributes
            if tags:
                tool_class.tags = tags
            tool_class.version = version
            tool_class.author = author
            
            # Auto-register if requested
            if auto_register:
                tool_registry.register(tool_class)
            
            return tool_class
        
        return decorator


# Convenience alias
tool = ToolDecorator.tool


# Example usage and built-in tools
@tool(
    name="echo",
    description="Echo the input text",
    tags=["utility", "debug"]
)
def echo_tool(text: str) -> str:
    """Simple echo tool for testing"""
    return text


class ParameterSchema(BaseModel):
    """Base schema for calculator parameters"""
    expression: str = Field(description="Mathematical expression to evaluate")


@tool(
    name="calculator",
    description="Evaluate mathematical expressions safely",
    parameters_schema=ParameterSchema,
    tags=["math", "utility"]
)
def calculator_tool(expression: str) -> float:
    """Safe calculator tool"""
    import ast
    import operator as op
    
    # Supported operators
    operators = {
        ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul,
        ast.Div: op.truediv, ast.Pow: op.pow, ast.BitXor: op.xor,
        ast.USub: op.neg
    }
    
    def eval_expr(expr):
        return eval_(ast.parse(expr, mode='eval').body)
    
    def eval_(node):
        if isinstance(node, ast.Num):  # number
            return node.n
        elif isinstance(node, ast.BinOp):  # binary operation
            return operators[type(node.op)](eval_(node.left), eval_(node.right))
        elif isinstance(node, ast.UnaryOp):  # unary operation
            return operators[type(node.op)](eval_(node.operand))
        else:
            raise TypeError(node)
    
    try:
        result = eval_expr(expression)
        return float(result)
    except Exception as e:
        raise ToolError(f"Cannot evaluate expression: {e}")