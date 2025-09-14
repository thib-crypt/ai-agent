"""
Core Agent implementation with OpenAI integration and tool orchestration
"""
import json
import time
import uuid
import logging
from typing import Dict, List, Any, Optional, Union, AsyncIterator, Iterator
from dataclasses import dataclass, field
from enum import Enum

from .config import config, AgentConfig
from .openai_client import OpenAIClient, OpenAIClientFactory, Message, CompletionResult
from .tool_manager import ToolManager, tool_manager as default_tool_manager, ToolResult, ToolStatus
from .base_tool import BaseTool, tool_registry

logger = logging.getLogger(__name__)


class ConversationRole(Enum):
    """Conversation roles"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    FUNCTION = "function"
    TOOL = "tool"


@dataclass
class ConversationMessage:
    """Represents a message in the conversation"""
    role: ConversationRole
    content: str
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None


@dataclass
class AgentResponse:
    """Response from an agent"""
    content: str
    tool_calls: Optional[List[Dict]] = None
    usage: Optional[Dict[str, int]] = None
    model: Optional[str] = None
    finish_reason: Optional[str] = None
    execution_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ConversationManager:
    """Manages conversation history and context"""
    
    def __init__(self, max_messages: int = 1000, max_context_tokens: int = 8000):
        self.max_messages = max_messages
        self.max_context_tokens = max_context_tokens
        self.messages: List[ConversationMessage] = []
        self.total_tokens = 0
    
    def add_message(
        self,
        role: ConversationRole,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        tool_calls: Optional[List[Dict]] = None,
        tool_call_id: Optional[str] = None
    ):
        """Add a message to the conversation"""
        message = ConversationMessage(
            role=role,
            content=content,
            metadata=metadata or {},
            tool_calls=tool_calls,
            tool_call_id=tool_call_id
        )
        
        self.messages.append(message)
        
        # Trim messages if necessary
        if len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages:]
        
        # Estimate tokens (simple approximation)
        self.total_tokens = sum(len(msg.content) // 4 for msg in self.messages)
    
    def get_messages_for_api(self, include_system: bool = True) -> List[Dict[str, Any]]:
        """Get messages formatted for OpenAI API"""
        api_messages = []
        
        for msg in self.messages:
            if not include_system and msg.role == ConversationRole.SYSTEM:
                continue
            
            api_msg = {
                "role": msg.role.value,
                "content": msg.content
            }
            
            if msg.tool_calls:
                api_msg["tool_calls"] = msg.tool_calls
            
            if msg.tool_call_id:
                api_msg["tool_call_id"] = msg.tool_call_id
            
            api_messages.append(api_msg)
        
        return api_messages
    
    def clear(self):
        """Clear conversation history"""
        self.messages.clear()
        self.total_tokens = 0
    
    def get_recent_messages(self, count: int) -> List[ConversationMessage]:
        """Get recent messages"""
        return self.messages[-count:] if count > 0 else []
    
    def export_conversation(self) -> Dict[str, Any]:
        """Export conversation to dict"""
        return {
            "messages": [
                {
                    "role": msg.role.value,
                    "content": msg.content,
                    "timestamp": msg.timestamp,
                    "metadata": msg.metadata,
                    "tool_calls": msg.tool_calls,
                    "tool_call_id": msg.tool_call_id
                }
                for msg in self.messages
            ],
            "total_tokens": self.total_tokens
        }
    
    def import_conversation(self, data: Dict[str, Any]):
        """Import conversation from dict"""
        self.clear()
        
        for msg_data in data.get("messages", []):
            self.add_message(
                role=ConversationRole(msg_data["role"]),
                content=msg_data["content"],
                metadata=msg_data.get("metadata", {}),
                tool_calls=msg_data.get("tool_calls"),
                tool_call_id=msg_data.get("tool_call_id")
            )


class AIAgent:
    """Main AI Agent class with tool integration"""
    
    def __init__(
        self,
        name: str,
        description: str = "",
        model: str = "gpt-4.1-mini",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        tools: Optional[List[str]] = None,
        custom_instructions: str = "",
        tool_manager_instance: Optional[ToolManager] = None,
        config_override: Optional[Dict[str, Any]] = None
    ):
        self.id = str(uuid.uuid4())
        self.name = name
        self.description = description
        self.custom_instructions = custom_instructions
        self.created_at = time.time()
        
        # Configuration
        self.config_override = config_override or {}
        
        # OpenAI client
        self.openai_client = OpenAIClientFactory.create_client_for_agent(name)
        self.openai_client.model = model
        self.openai_client.temperature = temperature
        self.openai_client.max_tokens = max_tokens
        
        # Tool management
        self.tool_manager = tool_manager_instance or default_tool_manager
        self.available_tools = tools or []
        
        # Conversation management
        self.conversation = ConversationManager()
        
        # System message
        if custom_instructions:
            self.conversation.add_message(
                ConversationRole.SYSTEM,
                custom_instructions
            )
        
        # Metrics
        self.total_interactions = 0
        self.successful_interactions = 0
        self.failed_interactions = 0
        self.total_tokens_used = 0
        
        logger.info(f"Created agent {name} with {len(self.available_tools)} tools")
    
    @classmethod
    def from_config(cls, agent_name: str) -> "AIAgent":
        """Create agent from configuration"""
        agent_config = config.get_agent_config(agent_name)
        default_flow_instructions = (
            "You are an AI assistant with access to tools. Your primary goal is to directly answer the user's current message using tool results when available.\n\n"
            "CRITICAL RULES:\n"
            "1. ALWAYS focus on the user's CURRENT/LATEST message - ignore previous conversation context unless explicitly referenced\n"
            "2. When you call a tool and get results, you MUST use those results in your response to the user\n"
            "3. If user asks for time/date and you use datetime_now tool, respond with the actual time from the tool result\n"
            "4. If user asks to create/read files and you use file tools, respond based on the actual tool execution results\n"
            "5. Never give generic responses like 'How can I help?' when you have specific tool results to share\n\n"
            "WORKFLOW:\n"
            "1. Read the user's CURRENT message carefully\n"
            "2. Identify what tools you need to answer this specific request\n"
            "3. Call appropriate tools with correct parameters\n"
            "4. Use the tool results to craft a direct, relevant response\n"
            "5. If tools fail, explain what went wrong and suggest alternatives\n\n"
            "Remember: Your response should directly address what the user just asked, incorporating any tool results you obtained."
        )
        
        return cls(
            name=agent_config.name,
            description=agent_config.description,
            model=agent_config.model,
            temperature=agent_config.temperature,
            max_tokens=agent_config.max_tokens,
            tools=(agent_config.tools or [
                "echo", "calculator", "datetime_now", "file_read", "file_write", "pdf_create", "tool_create",
                # Firecrawl tools (simple, robust wrappers)
                "firecrawl_search", "firecrawl_scrape", "firecrawl_crawl", "google_search", "bing_search", "duckduckgo_search",
            ]),
            custom_instructions=(agent_config.custom_instructions or default_flow_instructions)
        )
    
    def add_tool(self, tool_name: str):
        """Add a tool to the agent"""
        if tool_name not in self.available_tools:
            if tool_name in tool_registry.list_tools():
                self.available_tools.append(tool_name)
                logger.info(f"Added tool {tool_name} to agent {self.name}")
            else:
                raise ValueError(f"Tool {tool_name} is not registered")
    
    def remove_tool(self, tool_name: str):
        """Remove a tool from the agent"""
        if tool_name in self.available_tools:
            self.available_tools.remove(tool_name)
            logger.info(f"Removed tool {tool_name} from agent {self.name}")
    
    def get_available_tools(self) -> List[str]:
        """Get list of available tools"""
        return self.available_tools.copy()
    
    def get_tools_info(self) -> List[Dict[str, Any]]:
        """Get information about available tools"""
        return [
            tool_registry.get_tool_info(tool_name)
            for tool_name in self.available_tools
            if tool_name in tool_registry.list_tools()
        ]
    
    def execute(
        self,
        user_input: str,
        *,
        stream: bool = False,
        use_tools: bool = True,
        self_correct: bool = True,
        final_validate: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
        max_tool_iterations: int = 5
    ) -> Union[AgentResponse, Iterator[str]]:
        """Execute a single interaction with the agent.
        
        If stream=True, yields text chunks as they arrive (tool-calls are disabled while streaming).
        Otherwise, returns an AgentResponse and supports function/tool calling.
        """
        start_time = time.time()
        self.total_interactions += 1
        
        # Record user message
        self.conversation.add_message(
            ConversationRole.USER, user_input, metadata=metadata or {}
        )
        
        # Prepare OpenAI messages
        messages = self.conversation.get_messages_for_api()
        
        # Streaming path (no tools during streaming due to API/parse limitations)
        if stream:
            def _stream_generator() -> Iterator[str]:
                accumulated = ""
                try:
                    for chunk in self.openai_client.complete(
                        messages=messages,
                        tools=None,
                        tool_choice=None,
                        stream=True,
                    ):
                        if chunk:
                            accumulated += chunk
                            yield chunk
                finally:
                    # Update conversation with the final assistant message
                    self.conversation.add_message(ConversationRole.ASSISTANT, accumulated)
                    # Update metrics conservatively (token usage unknown in stream)
                    self.total_tokens_used += self.openai_client.count_tokens(accumulated)
            return _stream_generator()
        
        # Non-streaming path with tool-calling support
        executed_tools: List[Dict[str, Any]] = []
        last_result: Optional[CompletionResult] = None
        iterations = 0
        had_any_error = False
        
        while iterations < max_tool_iterations:
            iterations += 1
            # Determine tools exposure (refresh each iteration to include newly created tools)
            tools_defs: Optional[List[Dict[str, Any]]] = None
            if use_tools and self.available_tools:
                try:
                    tools_defs = self.tool_manager.get_openai_functions(self.available_tools)
                except Exception:
                    tools_defs = None
            result = self.openai_client.complete(
                messages=messages,
                tools=tools_defs,
                tool_choice="auto" if tools_defs else None,
                stream=False,
            )
            last_result = result  # type: ignore[assignment]
            assistant_content = result.content
            tool_calls = getattr(result, "tool_calls", None)
            
            # Add assistant message (including tool_calls metadata for traceability)
            self.conversation.add_message(
                ConversationRole.ASSISTANT,
                assistant_content or "",
                metadata={"finish_reason": result.finish_reason or ""},
                tool_calls=tool_calls,
            )
            messages = self.conversation.get_messages_for_api()
            
            # If there are tool calls and tools are enabled, execute them then continue the loop
            if tools_defs and tool_calls:
                for call in tool_calls:
                    try:
                        call_id = call.get("id")
                        fn = call.get("function", {}) if isinstance(call, dict) else {}
                        tool_name = fn.get("name")
                        raw_args = fn.get("arguments")
                        params: Dict[str, Any]
                        if isinstance(raw_args, str):
                            try:
                                params = json.loads(raw_args) if raw_args else {}
                            except Exception:
                                params = {"_raw_arguments": raw_args}
                        elif isinstance(raw_args, dict):
                            params = raw_args
                        else:
                            params = {}
                        
                        if not tool_name:
                            continue
                        
                        tool_result = self.tool_manager.execute_tool(tool_name, params)
                        executed_tools.append({
                            "tool": tool_name,
                            "status": tool_result.status.value,
                            "execution_time": tool_result.execution_time,
                        })
                        if tool_result.status != ToolStatus.SUCCESS:
                            had_any_error = True
                        # If tool_create succeeded, register the new tool name for next iterations
                        if tool_name == "tool_create" and tool_result.status.value == "success":
                            created = tool_result.data or {}
                            new_tool = created.get("name") or created.get("tool_name")
                            if new_tool:
                                try:
                                    # Only add if it exists in registry and not already enabled
                                    if new_tool not in self.available_tools and new_tool in tool_registry.list_tools():
                                        self.available_tools.append(new_tool)
                                except Exception:
                                    pass
                        
                        # Provide tool result back to the model
                        tool_payload = {
                            "status": tool_result.status.value,
                            "data": tool_result.data,
                            "error": tool_result.error,
                        }
                        self.conversation.add_message(
                            ConversationRole.TOOL,
                            json.dumps(tool_payload, ensure_ascii=False),
                            tool_call_id=call_id,
                        )
                    except Exception as e:
                        executed_tools.append({
                            "tool": tool_name if 'tool_name' in locals() else "unknown",
                            "status": "error",
                            "error": str(e),
                        })
                        self.conversation.add_message(
                            ConversationRole.TOOL,
                            json.dumps({"status": "error", "error": str(e)}),
                            tool_call_id=call.get("id") if isinstance(call, dict) else None,
                        )
                # Finalize with one last assistant turn consuming tool outputs
                messages = self.conversation.get_messages_for_api()
                finalize = self.openai_client.complete(
                    messages=messages,
                    tools=None,
                    tool_choice=None,
                    stream=False,
                )
                last_result = finalize
                self.conversation.add_message(
                    ConversationRole.ASSISTANT,
                    finalize.content or "",
                    metadata={"finish_reason": finalize.finish_reason or ""},
                )

        # Optional final validation/self-correction pass after the main loop
        if self_correct:
            needs_refine = had_any_error or (last_result is not None and (not last_result.content or len(last_result.content.strip()) < 5))
            if needs_refine:
                self.conversation.add_message(
                    ConversationRole.SYSTEM,
                    (
                        "FINAL VALIDATION: Check if your response directly answers the user's CURRENT request:\n"
                        "- If user asked for time/date, did you provide the actual time from datetime_now tool?\n"
                        "- If user asked to create/read files, did you confirm the action with file tool results?\n"
                        "- If user asked a specific question, did you answer it directly (not generically)?\n\n"
                        "If your response was generic or didn't use tool results properly:\n"
                        "1. Call appropriate tools if needed\n"
                        "2. Provide a direct, specific answer using tool results\n"
                        "3. Focus on the user's actual request, not previous conversation"
                    )
                )
                messages = self.conversation.get_messages_for_api()
                tools_defs: Optional[List[Dict[str, Any]]] = None
                if use_tools and self.available_tools:
                    try:
                        tools_defs = self.tool_manager.get_openai_functions(self.available_tools)
                    except Exception:
                        tools_defs = None
                refine = self.openai_client.complete(
                    messages=messages,
                    tools=tools_defs,
                    tool_choice="auto" if tools_defs else None,
                    stream=False,
                )
                last_result = refine
                self.conversation.add_message(
                    ConversationRole.ASSISTANT,
                    refine.content or "",
                    metadata={"finish_reason": refine.finish_reason or ""},
                    tool_calls=getattr(refine, "tool_calls", None),
                )
                # If refine triggered tool calls, execute once and finalize
                refine_calls = getattr(refine, "tool_calls", None)
                if tools_defs and refine_calls:
                    for call in refine_calls:
                        try:
                            call_id = call.get("id")
                            fn = call.get("function", {}) if isinstance(call, dict) else {}
                            tool_name = fn.get("name")
                            raw_args = fn.get("arguments")
                            params: Dict[str, Any]
                            if isinstance(raw_args, str):
                                try:
                                    params = json.loads(raw_args) if raw_args else {}
                                except Exception:
                                    params = {"_raw_arguments": raw_args}
                            elif isinstance(raw_args, dict):
                                params = raw_args
                            else:
                                params = {}
                            if not tool_name:
                                continue
                            tool_result = self.tool_manager.execute_tool(tool_name, params)
                            executed_tools.append({
                                "tool": tool_name,
                                "status": tool_result.status.value,
                                "execution_time": tool_result.execution_time,
                            })
                            tool_payload = {
                                "status": tool_result.status.value,
                                "data": tool_result.data,
                                "error": tool_result.error,
                            }
                            self.conversation.add_message(
                                ConversationRole.TOOL,
                                json.dumps(tool_payload, ensure_ascii=False),
                                tool_call_id=call_id,
                            )
                        except Exception as e:
                            executed_tools.append({
                                "tool": tool_name if 'tool_name' in locals() else "unknown",
                                "status": "error",
                                "error": str(e),
                            })
                            self.conversation.add_message(
                                ConversationRole.TOOL,
                                json.dumps({"status": "error", "error": str(e)}),
                                tool_call_id=call.get("id") if isinstance(call, dict) else None,
                            )
                    # One last assistant message to consume tool outputs
                    messages = self.conversation.get_messages_for_api()
                    finalize = self.openai_client.complete(
                        messages=messages,
                        tools=None,
                        tool_choice=None,
                        stream=False,
                    )
                    last_result = finalize
                    self.conversation.add_message(
                        ConversationRole.ASSISTANT,
                        finalize.content or "",
                        metadata={"finish_reason": finalize.finish_reason or ""},
                    )

        # Build final response
        duration = time.time() - start_time
        if last_result is None:
            resp = AgentResponse(
                content="",
                tool_calls=None,
                usage={},
                model=self.openai_client.model,
                finish_reason="unknown",
                execution_time=duration,
                metadata={"executed_tools": executed_tools},
            )
        else:
            if last_result.usage and "total_tokens" in last_result.usage:
                self.total_tokens_used += int(last_result.usage.get("total_tokens", 0))
            resp = AgentResponse(
                content=last_result.content,
                tool_calls=getattr(last_result, "tool_calls", None),
                usage=last_result.usage,
                model=last_result.model,
                finish_reason=last_result.finish_reason,
                execution_time=duration,
                metadata={"executed_tools": executed_tools},
            )

        # Track success
        self.successful_interactions += 1
        return resp

    def stream(self, user_input: str) -> Iterator[str]:
        """Stream a response to the given input (no tool calls)."""
        return self.execute(user_input, stream=True)  # type: ignore[return-value]

    def reset(self):
        """Reset conversation history for this agent."""
        self.conversation.clear()

    def clear_conversation(self):
        """Clear conversation history but keep system message(s)."""
        system_messages = [
            msg for msg in self.conversation.messages
            if msg.role == ConversationRole.SYSTEM
        ]
        self.conversation.clear()
        for msg in system_messages:
            self.conversation.add_message(msg.role, msg.content, msg.metadata)
    
    def update_system_instructions(self, instructions: str):
        """Update system instructions"""
        self.custom_instructions = instructions
        
        # Remove old system messages
        self.conversation.messages = [
            msg for msg in self.conversation.messages
            if msg.role != ConversationRole.SYSTEM
        ]
        
        # Add new system message at the beginning
        if instructions:
            system_msg = ConversationMessage(
                role=ConversationRole.SYSTEM,
                content=instructions
            )
            self.conversation.messages.insert(0, system_msg)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get agent statistics"""
        success_rate = 0.0
        if self.total_interactions > 0:
            success_rate = self.successful_interactions / self.total_interactions * 100
        
        return {
            "agent_id": self.id,
            "agent_name": self.name,
            "created_at": self.created_at,
            "total_interactions": self.total_interactions,
            "successful_interactions": self.successful_interactions,
            "failed_interactions": self.failed_interactions,
            "success_rate": success_rate,
            "total_tokens_used": self.total_tokens_used,
            "available_tools": len(self.available_tools),
            "conversation_length": len(self.conversation.messages),
            "model": self.openai_client.model,
            "temperature": self.openai_client.temperature
        }
    
    def export_config(self) -> Dict[str, Any]:
        """Export agent configuration"""
        return {
            "name": self.name,
            "description": self.description,
            "model": self.openai_client.model,
            "temperature": self.openai_client.temperature,
            "max_tokens": self.openai_client.max_tokens,
            "tools": self.available_tools,
            "custom_instructions": self.custom_instructions
        }
    
    def __repr__(self) -> str:
        return f"AIAgent(name='{self.name}', model='{self.openai_client.model}', tools={len(self.available_tools)})"


class AgentManager:
    """Manages multiple AI agents"""
    
    def __init__(self):
        self.agents: Dict[str, AIAgent] = {}
        logger.info("Initialized AgentManager")
    
    def create_agent(
        self,
        name: str,
        description: str = "",
        model: str = "gpt-4.1-mini",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        tools: Optional[List[str]] = None,
        custom_instructions: str = ""
    ) -> AIAgent:
        """Create a new agent"""
        if name in self.agents:
            raise ValueError(f"Agent with name '{name}' already exists")
        
        agent = AIAgent(
            name=name,
            description=description,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            tools=tools,
            custom_instructions=custom_instructions
        )
        
        self.agents[name] = agent
        logger.info(f"Created agent '{name}'")
        return agent
    
    def get_agent(self, name: str) -> Optional[AIAgent]:
        """Get agent by name"""
        return self.agents.get(name)
    
    def list_agents(self) -> List[str]:
        """List all agent names"""
        return list(self.agents.keys())
    
    def delete_agent(self, name: str) -> bool:
        """Delete an agent"""
        if name in self.agents:
            del self.agents[name]
            logger.info(f"Deleted agent '{name}'")
            return True
        return False
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all agents"""
        return {
            name: agent.get_stats()
            for name, agent in self.agents.items()
        }


# Global agent manager instance
agent_manager = AgentManager()