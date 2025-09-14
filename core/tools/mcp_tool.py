"""
MCP (Model Context Protocol) integration tool
Allows agents to use any MCP server as a tool source
"""
import json
import asyncio
import subprocess
import logging
from typing import Dict, Any, Optional, List, Type, Union
from dataclasses import dataclass
from pydantic import BaseModel, Field, create_model
import uuid
from pathlib import Path
import sys
import os

from core.base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry

logger = logging.getLogger(__name__)


class MCPServerConfig(BaseModel):
    """Configuration for an MCP server"""
    command: str = Field(description="Command to start the MCP server")
    args: List[str] = Field(default_factory=list, description="Arguments for the server command")
    env: Dict[str, str] = Field(default_factory=dict, description="Environment variables")
    working_dir: Optional[str] = Field(None, description="Working directory for the server")
    timeout: int = Field(30, description="Timeout in seconds for server operations")


class MCPMessage:
    """MCP protocol message"""
    def __init__(self, method: str, params: Optional[Dict[str, Any]] = None, id: Optional[str] = None):
        self.jsonrpc = "2.0"
        self.method = method
        self.params = params or {}
        self.id = id or str(uuid.uuid4())
    
    def to_json(self) -> str:
        msg = {"jsonrpc": self.jsonrpc, "method": self.method}
        if self.params:
            msg["params"] = self.params
        if self.id:
            msg["id"] = self.id
        return json.dumps(msg)


class MCPClient:
    """Client for communicating with MCP servers"""
    
    def __init__(self, config: MCPServerConfig):
        self.config = config
        self.process: Optional[subprocess.Popen] = None
        self.reader_task = None
        self.responses = {}
        self.notifications = []
        self.tools = {}
        self.resources = {}
        self.prompts = {}
        
    async def start(self):
        """Start the MCP server process"""
        try:
            env = {**os.environ.copy(), **self.config.env}
            
            self.process = await asyncio.create_subprocess_exec(
                self.config.command,
                *self.config.args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                cwd=self.config.working_dir
            )
            
            # Start reading responses
            self.reader_task = asyncio.create_task(self._read_responses())
            
            # Initialize connection
            await self._initialize()
            
            logger.info(f"MCP server started: {self.config.command}")
            
        except Exception as e:
            logger.error(f"Failed to start MCP server: {e}")
            raise ToolError(f"Failed to start MCP server: {e}")
    
    async def stop(self):
        """Stop the MCP server process"""
        if self.reader_task:
            self.reader_task.cancel()
            try:
                await self.reader_task
            except asyncio.CancelledError:
                pass
        
        if self.process:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
            
            logger.info("MCP server stopped")
    
    async def _read_responses(self):
        """Read responses from the server"""
        while self.process and self.process.stdout:
            try:
                line = await self.process.stdout.readline()
                if not line:
                    break
                
                try:
                    response = json.loads(line.decode())
                    
                    if "id" in response:
                        # Response to a request
                        self.responses[response["id"]] = response
                    else:
                        # Notification
                        self.notifications.append(response)
                        
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON from MCP server: {line}")
                    
            except Exception as e:
                logger.error(f"Error reading from MCP server: {e}")
                break
    
    async def _send_request(self, message: MCPMessage) -> Dict[str, Any]:
        """Send a request and wait for response"""
        if not self.process or not self.process.stdin:
            raise ToolError("MCP server is not running")
        
        # Send request
        request_json = message.to_json() + "\n"
        self.process.stdin.write(request_json.encode())
        await self.process.stdin.drain()
        
        # Wait for response
        timeout = self.config.timeout
        start_time = asyncio.get_event_loop().time()
        
        while message.id not in self.responses:
            if asyncio.get_event_loop().time() - start_time > timeout:
                raise ToolError(f"Timeout waiting for response from MCP server")
            await asyncio.sleep(0.1)
        
        response = self.responses.pop(message.id)
        
        if "error" in response:
            raise ToolError(f"MCP server error: {response['error']}")
        
        return response.get("result", {})
    
    async def _initialize(self):
        """Initialize connection with the server"""
        # Send initialize request
        msg = MCPMessage("initialize", {
            "protocolVersion": "0.1.0",
            "capabilities": {
                "tools": {"listChanged": True},
                "resources": {"listChanged": True},
                "prompts": {"listChanged": True}
            },
            "clientInfo": {
                "name": "mcp-tool-client",
                "version": "1.0.0"
            }
        })
        
        result = await self._send_request(msg)
        
        # List available tools
        await self._list_tools()
        
        # List available resources
        await self._list_resources()
        
        # List available prompts
        await self._list_prompts()
    
    async def _list_tools(self):
        """List available tools from the server"""
        msg = MCPMessage("tools/list")
        result = await self._send_request(msg)
        
        self.tools = {}
        for tool in result.get("tools", []):
            self.tools[tool["name"]] = tool
            logger.info(f"Discovered MCP tool: {tool['name']}")
    
    async def _list_resources(self):
        """List available resources from the server"""
        msg = MCPMessage("resources/list")
        result = await self._send_request(msg)
        
        self.resources = {}
        for resource in result.get("resources", []):
            self.resources[resource["uri"]] = resource
            logger.info(f"Discovered MCP resource: {resource['uri']}")
    
    async def _list_prompts(self):
        """List available prompts from the server"""
        msg = MCPMessage("prompts/list")
        result = await self._send_request(msg)
        
        self.prompts = {}
        for prompt in result.get("prompts", []):
            self.prompts[prompt["name"]] = prompt
            logger.info(f"Discovered MCP prompt: {prompt['name']}")
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Call a tool on the MCP server"""
        if tool_name not in self.tools:
            raise ToolError(f"Tool '{tool_name}' not found on MCP server")
        
        msg = MCPMessage("tools/call", {
            "name": tool_name,
            "arguments": arguments
        })
        
        result = await self._send_request(msg)
        return result.get("content", [])
    
    async def read_resource(self, uri: str) -> Any:
        """Read a resource from the MCP server"""
        msg = MCPMessage("resources/read", {"uri": uri})
        result = await self._send_request(msg)
        return result.get("contents", [])
    
    async def get_prompt(self, prompt_name: str, arguments: Optional[Dict[str, Any]] = None) -> str:
        """Get a prompt from the MCP server"""
        if prompt_name not in self.prompts:
            raise ToolError(f"Prompt '{prompt_name}' not found on MCP server")
        
        msg = MCPMessage("prompts/get", {
            "name": prompt_name,
            "arguments": arguments or {}
        })
        
        result = await self._send_request(msg)
        messages = result.get("messages", [])
        
        # Combine messages into a single prompt
        prompt_text = ""
        for message in messages:
            role = message.get("role", "")
            content = message.get("content", {})
            
            if isinstance(content, str):
                prompt_text += f"{role}: {content}\n"
            elif isinstance(content, dict) and "text" in content:
                prompt_text += f"{role}: {content['text']}\n"
        
        return prompt_text.strip()


class MCPTool(BaseTool):
    """Tool for integrating MCP servers"""
    
    name = "mcp"
    description = "Integrate and use Model Context Protocol servers"
    version = "1.0.0"
    author = "MCP Integration"
    tags = ["mcp", "integration", "tools", "resources", "prompts"]
    
    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        self.clients: Dict[str, MCPClient] = {}
        self._loop = None
    
    def get_parameters_schema(self) -> Type[BaseModel]:
        """Dynamic schema based on operation"""
        return create_model(
            "MCPParameters",
            operation=Field(..., description="Operation to perform: connect, disconnect, list_servers, call_tool, read_resource, get_prompt"),
            server_name=Field(None, description="Name for the MCP server connection"),
            server_config=Field(None, description="Configuration for connecting to an MCP server (for connect operation)"),
            tool_name=Field(None, description="Name of the tool to call (for call_tool operation)"),
            tool_arguments=Field(default_factory=dict, description="Arguments for the tool call"),
            resource_uri=Field(None, description="URI of the resource to read (for read_resource operation)"),
            prompt_name=Field(None, description="Name of the prompt to get (for get_prompt operation)"),
            prompt_arguments=Field(default_factory=dict, description="Arguments for the prompt")
        )
    
    def _get_event_loop(self):
        """Get or create event loop"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop
    
    def _run_async(self, coro):
        """Run async coroutine"""
        loop = self._get_event_loop()
        
        if loop.is_running():
            # If loop is already running, schedule the coroutine
            future = asyncio.run_coroutine_threadsafe(coro, loop)
            return future.result()
        else:
            # If loop is not running, run it
            return loop.run_until_complete(coro)
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute MCP operations"""
        operation = kwargs.get("operation")
        
        try:
            if operation == "connect":
                return self._connect_server(kwargs)
            elif operation == "disconnect":
                return self._disconnect_server(kwargs)
            elif operation == "list_servers":
                return self._list_servers()
            elif operation == "call_tool":
                return self._call_tool(kwargs)
            elif operation == "read_resource":
                return self._read_resource(kwargs)
            elif operation == "get_prompt":
                return self._get_prompt(kwargs)
            else:
                raise ToolError(f"Unknown operation: {operation}")
                
        except Exception as e:
            logger.error(f"MCP operation failed: {e}")
            return ToolResult(
                status=ToolStatus.ERROR,
                error=str(e)
            )
    
    def _connect_server(self, params: Dict[str, Any]) -> ToolResult:
        """Connect to an MCP server"""
        server_name = params.get("server_name")
        server_config = params.get("server_config")
        
        if not server_name:
            raise ToolError("server_name is required for connect operation")
        if not server_config:
            raise ToolError("server_config is required for connect operation")
        
        if server_name in self.clients:
            raise ToolError(f"Server '{server_name}' is already connected")
        
        # Parse server config
        if isinstance(server_config, dict):
            config = MCPServerConfig(**server_config)
        else:
            raise ToolError("server_config must be a dictionary")
        
        # Create and start client
        client = MCPClient(config)
        self._run_async(client.start())
        
        self.clients[server_name] = client
        
        # Return information about available tools, resources, and prompts
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data={
                "server": server_name,
                "status": "connected",
                "tools": list(client.tools.keys()),
                "resources": list(client.resources.keys()),
                "prompts": list(client.prompts.keys())
            }
        )
    
    def _disconnect_server(self, params: Dict[str, Any]) -> ToolResult:
        """Disconnect from an MCP server"""
        server_name = params.get("server_name")
        
        if not server_name:
            raise ToolError("server_name is required for disconnect operation")
        
        if server_name not in self.clients:
            raise ToolError(f"Server '{server_name}' is not connected")
        
        client = self.clients[server_name]
        self._run_async(client.stop())
        
        del self.clients[server_name]
        
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data={
                "server": server_name,
                "status": "disconnected"
            }
        )
    
    def _list_servers(self) -> ToolResult:
        """List connected MCP servers"""
        servers = {}
        
        for name, client in self.clients.items():
            servers[name] = {
                "tools": list(client.tools.keys()),
                "resources": list(client.resources.keys()),
                "prompts": list(client.prompts.keys())
            }
        
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data=servers
        )
    
    def _call_tool(self, params: Dict[str, Any]) -> ToolResult:
        """Call a tool on an MCP server"""
        server_name = params.get("server_name")
        tool_name = params.get("tool_name")
        tool_arguments = params.get("tool_arguments", {})
        
        if not server_name:
            raise ToolError("server_name is required for call_tool operation")
        if not tool_name:
            raise ToolError("tool_name is required for call_tool operation")
        
        if server_name not in self.clients:
            raise ToolError(f"Server '{server_name}' is not connected")
        
        client = self.clients[server_name]
        result = self._run_async(client.call_tool(tool_name, tool_arguments))
        
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data=result
        )
    
    def _read_resource(self, params: Dict[str, Any]) -> ToolResult:
        """Read a resource from an MCP server"""
        server_name = params.get("server_name")
        resource_uri = params.get("resource_uri")
        
        if not server_name:
            raise ToolError("server_name is required for read_resource operation")
        if not resource_uri:
            raise ToolError("resource_uri is required for read_resource operation")
        
        if server_name not in self.clients:
            raise ToolError(f"Server '{server_name}' is not connected")
        
        client = self.clients[server_name]
        result = self._run_async(client.read_resource(resource_uri))
        
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data=result
        )
    
    def _get_prompt(self, params: Dict[str, Any]) -> ToolResult:
        """Get a prompt from an MCP server"""
        server_name = params.get("server_name")
        prompt_name = params.get("prompt_name")
        prompt_arguments = params.get("prompt_arguments", {})
        
        if not server_name:
            raise ToolError("server_name is required for get_prompt operation")
        if not prompt_name:
            raise ToolError("prompt_name is required for get_prompt operation")
        
        if server_name not in self.clients:
            raise ToolError(f"Server '{server_name}' is not connected")
        
        client = self.clients[server_name]
        result = self._run_async(client.get_prompt(prompt_name, prompt_arguments))
        
        return ToolResult(
            status=ToolStatus.SUCCESS,
            data=result
        )
    
    def __del__(self):
        """Clean up clients on deletion"""
        for client in self.clients.values():
            try:
                loop = self._get_event_loop()
                if not loop.is_closed():
                    loop.run_until_complete(client.stop())
            except Exception:
                pass


class MCPToolWrapper(BaseTool):
    """Wrapper to expose individual MCP tools as standalone tools"""
    
    def __init__(self, mcp_client: MCPClient, server_name: str, tool_info: Dict[str, Any]):
        self.client = mcp_client
        self.server_name = server_name
        self.tool_info = tool_info
        
        # Set tool metadata
        self.name = f"mcp_{server_name}_{tool_info['name']}"
        self.description = tool_info.get("description", f"MCP tool: {tool_info['name']}")
        self.version = "1.0.0"
        self.author = f"MCP Server: {server_name}"
        self.tags = ["mcp", "dynamic", server_name]
        
        super().__init__()
    
    def get_parameters_schema(self) -> Type[BaseModel]:
        """Generate schema from MCP tool definition"""
        input_schema = self.tool_info.get("inputSchema", {})
        properties = input_schema.get("properties", {})
        required = input_schema.get("required", [])
        
        # Convert MCP schema to Pydantic fields
        fields = {}
        for prop_name, prop_def in properties.items():
            prop_type = prop_def.get("type", "string")
            prop_desc = prop_def.get("description", "")
            
            # Map JSON Schema types to Python types
            type_mapping = {
                "string": str,
                "number": float,
                "integer": int,
                "boolean": bool,
                "array": list,
                "object": dict
            }
            
            python_type = type_mapping.get(prop_type, Any)
            
            if prop_name in required:
                fields[prop_name] = (python_type, Field(..., description=prop_desc))
            else:
                default_value = prop_def.get("default", None)
                fields[prop_name] = (python_type, Field(default_value, description=prop_desc))
        
        return create_model(f"{self.name}Parameters", **fields)
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute the MCP tool"""
        try:
            # Run async operation
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(
                self.client.call_tool(self.tool_info["name"], kwargs)
            )
            
            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=result
            )
        except Exception as e:
            return ToolResult(
                status=ToolStatus.ERROR,
                error=str(e)
            )
        finally:
            loop.close()


# Register the main MCP tool
tool_registry.register(MCPTool)


# Convenience function to create and register MCP server tools
def register_mcp_server(
    server_name: str,
    command: str,
    args: Optional[List[str]] = None,
    env: Optional[Dict[str, str]] = None,
    working_dir: Optional[str] = None,
    auto_register_tools: bool = True
) -> MCPClient:
    """
    Register an MCP server and optionally expose its tools
    
    Args:
        server_name: Name for the server connection
        command: Command to start the MCP server
        args: Arguments for the server command
        env: Environment variables
        working_dir: Working directory for the server
        auto_register_tools: Whether to automatically register server tools
    
    Returns:
        MCPClient instance
    """
    config = MCPServerConfig(
        command=command,
        args=args or [],
        env=env or {},
        working_dir=working_dir
    )
    
    client = MCPClient(config)
    
    # Start the client
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(client.start())
    
    if auto_register_tools:
        # Register each tool from the server
        for tool_name, tool_info in client.tools.items():
            wrapper = MCPToolWrapper(client, server_name, tool_info)
            tool_registry.register(wrapper, override=True)
            logger.info(f"Registered MCP tool: {wrapper.name}")
    
    return client


# Example usage patterns
"""
# 1. Using the main MCP tool directly
mcp_tool = tool_registry.get_tool("mcp")

# Connect to a server
result = mcp_tool.execute(
    operation="connect",
    server_name="my_server",
    server_config={
        "command": "node",
        "args": ["./mcp-server.js"],
        "env": {"API_KEY": "xxx"}
    }
)

# Call a tool on the server
result = mcp_tool.execute(
    operation="call_tool",
    server_name="my_server",
    tool_name="search",
    tool_arguments={"query": "AI news"}
)

# 2. Auto-registering server tools
client = register_mcp_server(
    server_name="filesystem",
    command="npx",
    args=["@modelcontextprotocol/server-filesystem", "/path/to/files"]
)

# Now filesystem tools are available as regular tools
fs_read_tool = tool_registry.get_tool("mcp_filesystem_read_file")
result = fs_read_tool.execute(path="/path/to/file.txt")

# 3. Integration with agents
from your_agent_library import Agent

agent = Agent()
agent.add_tool("mcp")  # Add the MCP integration tool

# Agent can now connect to and use any MCP server
agent.run("Connect to the GitHub MCP server and search for issues")
"""