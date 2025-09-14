from __future__ import annotations

from typing import Dict, List, Any, Optional, Literal, Union
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class ThinkingState(str, Enum):
    """States that indicate what the agent is doing"""
    IDLE = "idle"
    THINKING = "thinking"
    USING_TOOL = "using_tool"
    CREATING_TOOL = "creating_tool"
    VALIDATING = "validating"
    ERROR = "error"
    DONE = "done"


class MessageRole(str, Enum):
    """Message roles in conversation"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ToolExecution(BaseModel):
    """Information about a tool execution"""
    tool_name: str
    status: Literal["success", "error", "timeout", "rate_limited"]
    execution_time: float
    error: Optional[str] = None
    result_preview: Optional[str] = None  # Short preview for frontend


class ConversationMessage(BaseModel):
    """A message in the conversation"""
    id: str
    role: MessageRole
    content: str
    timestamp: datetime
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_executions: Optional[List[ToolExecution]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentStatus(BaseModel):
    """Current agent status"""
    thinking_state: ThinkingState
    current_tool: Optional[str] = None
    progress_message: Optional[str] = None
    tools_executed: List[ToolExecution] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Request to start a chat with an agent"""
    message: str
    agent_name: Optional[str] = "default"
    conversation_id: Optional[str] = None
    use_tools: bool = True
    stream: bool = True
    allow_tool_creation: bool = False  # Security flag for dynamic tools


class ChatResponse(BaseModel):
    """Response from chat endpoint"""
    conversation_id: str
    message_id: str
    content: Optional[str] = None
    thinking_state: ThinkingState
    tools_executed: List[ToolExecution] = Field(default_factory=list)
    is_final: bool = False
    error: Optional[str] = None


class StreamChunk(BaseModel):
    """A chunk of streaming response"""
    conversation_id: str
    message_id: str
    type: Literal["content", "thinking", "tool_start", "tool_end", "error", "done"]
    content: Optional[str] = None
    thinking_state: Optional[ThinkingState] = None
    tool_info: Optional[Dict[str, Any]] = None
    is_final: bool = False


class ConversationInfo(BaseModel):
    """Information about a conversation"""
    id: str
    agent_name: str
    created_at: datetime
    last_message_at: datetime
    message_count: int
    title: Optional[str] = None  # Auto-generated from first message


class AgentInfo(BaseModel):
    """Information about an agent"""
    name: str
    description: str
    model: str
    temperature: float
    max_tokens: int
    available_tools: List[str]
    custom_instructions: Optional[str] = None


class ToolInfo(BaseModel):
    """Information about a tool"""
    name: str
    description: str
    version: str = "1.0.0"
    author: str = "Unknown"
    tags: List[str] = Field(default_factory=list)
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ConversationListResponse(BaseModel):
    """Response for listing conversations"""
    conversations: List[ConversationInfo]
    total: int
    page: int
    per_page: int


class ConversationDetailResponse(BaseModel):
    """Detailed conversation with messages"""
    info: ConversationInfo
    messages: List[ConversationMessage]


class ErrorResponse(BaseModel):
    """Error response"""
    error: str
    details: Optional[str] = None
    code: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: Literal["healthy", "degraded", "unhealthy"]
    version: str
    uptime_seconds: float
    agents_available: int
    tools_registered: int
