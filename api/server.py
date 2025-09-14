from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Dict, List, Optional, AsyncGenerator
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from .models import (
    ChatRequest, ChatResponse, StreamChunk, ConversationListResponse, 
    ConversationDetailResponse, ConversationInfo, AgentInfo, ToolInfo,
    ErrorResponse, HealthResponse, ThinkingState, ToolExecution, MessageRole
)
from .conversation_manager import conversation_manager, ActiveConversation
from core.agent import AIAgent, agent_manager
from core.base_tool import tool_registry, ToolStatus


class WebSocketManager:
    """Manages WebSocket connections for real-time streaming"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
    
    async def connect(self, websocket: WebSocket, conversation_id: str):
        await websocket.accept()
        self.active_connections[conversation_id] = websocket
    
    def disconnect(self, conversation_id: str):
        if conversation_id in self.active_connections:
            del self.active_connections[conversation_id]
    
    async def send_chunk(self, conversation_id: str, chunk: StreamChunk):
        websocket = self.active_connections.get(conversation_id)
        if websocket:
            try:
                await websocket.send_text(chunk.model_dump_json())
            except Exception:
                self.disconnect(conversation_id)


# Global instances
app = FastAPI(
    title="AI Agent API",
    description="REST API and WebSocket server for ai-agent library",
    version="1.0.0"
)

websocket_manager = WebSocketManager()
start_time = time.time()

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error",
            details=str(exc)
        ).model_dump()
    )


# Health and Info Endpoints

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        uptime_seconds=time.time() - start_time,
        agents_available=len(agent_manager.agents),
        tools_registered=len(tool_registry.list_tools())
    )


@app.get("/agents", response_model=List[AgentInfo])
async def list_agents():
    """List available agents"""
    agents = []
    for name, agent in agent_manager.agents.items():
        agents.append(AgentInfo(
            name=agent.name,
            description=agent.description,
            model=agent.openai_client.model,
            temperature=agent.openai_client.temperature,
            max_tokens=agent.openai_client.max_tokens,
            available_tools=agent.available_tools,
            custom_instructions=agent.custom_instructions
        ))
    
    # Include default agent if not present
    if "default" not in agent_manager.agents:
        default_agent = AIAgent.from_config("default")
        agents.append(AgentInfo(
            name=default_agent.name,
            description=default_agent.description,
            model=default_agent.openai_client.model,
            temperature=default_agent.openai_client.temperature,
            max_tokens=default_agent.openai_client.max_tokens,
            available_tools=default_agent.available_tools,
            custom_instructions=default_agent.custom_instructions
        ))
    
    return agents


@app.get("/tools", response_model=List[ToolInfo])
async def list_tools():
    """List available tools"""
    tools = []
    for tool_info in tool_registry.get_all_tools_info():
        # Get parameter schema
        try:
            tool_instance = tool_registry.get_tool(tool_info["name"])
            schema = tool_instance.get_parameters_schema().model_json_schema()
            parameters = schema.get("properties", {})
        except Exception:
            parameters = {}
        
        tools.append(ToolInfo(
            name=tool_info["name"],
            description=tool_info["description"],
            version=tool_info.get("version", "1.0.0"),
            author=tool_info.get("author", "Unknown"),
            tags=tool_info.get("tags", []),
            parameters=parameters
        ))
    
    return tools


# Conversation Management Endpoints

@app.post("/conversations", response_model=ConversationInfo)
async def create_conversation(agent_name: str = "default"):
    """Create a new conversation"""
    conversation_id = conversation_manager.create_conversation(agent_name)
    conv = conversation_manager.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=500, detail="Failed to create conversation")
    return conv.info


@app.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """List conversations"""
    conversations = conversation_manager.list_conversations(limit, offset)
    total = len(conversation_manager.active_conversations)
    
    return ConversationListResponse(
        conversations=conversations,
        total=total,
        page=offset // limit + 1,
        per_page=limit
    )


@app.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(conversation_id: str = Path(...)):
    """Get conversation details with messages"""
    conv = conversation_manager.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    return ConversationDetailResponse(
        info=conv.info,
        messages=conv.messages
    )


@app.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str = Path(...)):
    """Delete a conversation"""
    if not conversation_manager.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"message": "Conversation deleted"}


# Chat Endpoints

@app.post("/chat", response_model=ChatResponse)
async def chat_non_streaming(request: ChatRequest):
    """Non-streaming chat endpoint with full tool support"""
    # Get or create conversation
    conversation_id = request.conversation_id
    if not conversation_id:
        conversation_id = conversation_manager.create_conversation(request.agent_name or "default")
    
    conv = conversation_manager.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Add user message
    user_message = conversation_manager.add_user_message(conversation_id, request.message)
    if not user_message:
        raise HTTPException(status_code=500, detail="Failed to add user message")
    
    try:
        # Update thinking state
        conversation_manager.update_thinking_state(conversation_id, ThinkingState.THINKING)
        
        # Execute with tools
        response = conv.agent.execute(
            request.message,
            stream=False,
            use_tools=request.use_tools,
            self_correct=True,
            final_validate=True
        )
        
        # Convert tool executions
        tool_executions = []
        for tool_exec in response.metadata.get("executed_tools", []):
            tool_executions.append(ToolExecution(
                tool_name=tool_exec.get("tool", "unknown"),
                status=tool_exec.get("status", "error"),
                execution_time=tool_exec.get("execution_time", 0.0),
                error=tool_exec.get("error"),
                result_preview=str(tool_exec.get("data", ""))[:100] if tool_exec.get("data") else None
            ))
        
        # Add assistant message
        assistant_message = conversation_manager.add_assistant_message(
            conversation_id, 
            response.content or "", 
            tool_executions
        )
        
        if not assistant_message:
            raise HTTPException(status_code=500, detail="Failed to add assistant message")
        
        return ChatResponse(
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            content=response.content,
            thinking_state=ThinkingState.DONE,
            tools_executed=tool_executions,
            is_final=True
        )
    
    except Exception as e:
        conversation_manager.update_thinking_state(conversation_id, ThinkingState.ERROR)
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


# WebSocket for Streaming

@app.websocket("/ws/{conversation_id}")
async def websocket_endpoint(websocket: WebSocket, conversation_id: str):
    """WebSocket endpoint for real-time streaming chat"""
    await websocket_manager.connect(websocket, conversation_id)
    
    try:
        while True:
            # Wait for message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Get conversation
            conv = conversation_manager.get_conversation(conversation_id)
            if not conv:
                await websocket.send_text(StreamChunk(
                    conversation_id=conversation_id,
                    message_id="",
                    type="error",
                    content="Conversation not found",
                    is_final=True
                ).model_dump_json())
                break
            
            # Process the message
            await process_streaming_message(websocket, conv, message_data)
    
    except WebSocketDisconnect:
        websocket_manager.disconnect(conversation_id)
    except Exception as e:
        await websocket.send_text(StreamChunk(
            conversation_id=conversation_id,
            message_id="",
            type="error",
            content=f"WebSocket error: {str(e)}",
            is_final=True
        ).model_dump_json())
        websocket_manager.disconnect(conversation_id)


async def process_streaming_message(websocket: WebSocket, conv: ActiveConversation, message_data: dict):
    """Process a streaming message through the agent"""
    message_content = message_data.get("message", "")
    use_tools = message_data.get("use_tools", True)
    allow_tool_creation = message_data.get("allow_tool_creation", False)
    
    # Add user message
    user_message = conversation_manager.add_user_message(conv.info.id, message_content)
    if not user_message:
        return
    
    message_id = str(uuid.uuid4())
    conversation_manager.set_current_message_id(conv.info.id, message_id)
    
    try:
        if use_tools:
            # Non-streaming with tools
            await websocket.send_text(StreamChunk(
                conversation_id=conv.info.id,
                message_id=message_id,
                type="thinking",
                thinking_state=ThinkingState.THINKING,
                content="Thinking..."
            ).model_dump_json())
            
            # Execute with tools
            response = conv.agent.execute(
                message_content,
                stream=False,
                use_tools=True,
                self_correct=True,
                final_validate=True
            )
            
            # Send tool executions
            tool_executions = []
            for tool_exec in response.metadata.get("executed_tools", []):
                tool_execution = ToolExecution(
                    tool_name=tool_exec.get("tool", "unknown"),
                    status=tool_exec.get("status", "error"),
                    execution_time=tool_exec.get("execution_time", 0.0),
                    error=tool_exec.get("error"),
                    result_preview=str(tool_exec.get("data", ""))[:100] if tool_exec.get("data") else None
                )
                tool_executions.append(tool_execution)
                
                await websocket.send_text(StreamChunk(
                    conversation_id=conv.info.id,
                    message_id=message_id,
                    type="tool_end",
                    tool_info={
                        "name": tool_execution.tool_name,
                        "status": tool_execution.status,
                        "execution_time": tool_execution.execution_time
                    }
                ).model_dump_json())
            
            # Send final content
            await websocket.send_text(StreamChunk(
                conversation_id=conv.info.id,
                message_id=message_id,
                type="content",
                content=response.content,
                is_final=True
            ).model_dump_json())
            
            # Add to conversation
            conversation_manager.add_assistant_message(
                conv.info.id, 
                response.content or "", 
                tool_executions
            )
        
        else:
            # Streaming without tools
            await websocket.send_text(StreamChunk(
                conversation_id=conv.info.id,
                message_id=message_id,
                type="thinking",
                thinking_state=ThinkingState.THINKING
            ).model_dump_json())
            
            accumulated_content = ""
            for chunk in conv.agent.stream(message_content):
                if chunk:
                    accumulated_content += chunk
                    await websocket.send_text(StreamChunk(
                        conversation_id=conv.info.id,
                        message_id=message_id,
                        type="content",
                        content=chunk
                    ).model_dump_json())
            
            # Send final chunk
            await websocket.send_text(StreamChunk(
                conversation_id=conv.info.id,
                message_id=message_id,
                type="done",
                is_final=True
            ).model_dump_json())
            
            # Add to conversation
            conversation_manager.add_assistant_message(conv.info.id, accumulated_content)
    
    except Exception as e:
        await websocket.send_text(StreamChunk(
            conversation_id=conv.info.id,
            message_id=message_id,
            type="error",
            content=f"Error: {str(e)}",
            is_final=True
        ).model_dump_json())


def run_server(host: str = "127.0.0.1", port: int = 8000, reload: bool = False):
    """Run the FastAPI server"""
    uvicorn.run(
        "api.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    run_server(reload=True)
