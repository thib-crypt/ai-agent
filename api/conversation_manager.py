from __future__ import annotations

import uuid
import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timezone
from dataclasses import dataclass, field

from .models import ConversationInfo, ConversationMessage, MessageRole, ToolExecution, ThinkingState
from core.agent import AIAgent, AgentResponse, agent_manager


@dataclass
class ActiveConversation:
    """Active conversation with agent and message history"""
    info: ConversationInfo
    agent: AIAgent
    messages: List[ConversationMessage] = field(default_factory=list)
    current_thinking_state: ThinkingState = ThinkingState.IDLE
    current_message_id: Optional[str] = None


class ConversationManager:
    """Manages active conversations and their state"""
    
    def __init__(self):
        self.active_conversations: Dict[str, ActiveConversation] = {}
        self.max_conversations = 100  # Limit active conversations
    
    def create_conversation(self, agent_name: str = "default") -> str:
        """Create a new conversation and return its ID"""
        conversation_id = str(uuid.uuid4())
        
        # Get or create agent
        agent = agent_manager.get_agent(agent_name)
        if not agent:
            agent = AIAgent.from_config(agent_name)
            agent_manager.agents[agent_name] = agent
        
        # Create conversation info
        now = datetime.now(timezone.utc)
        info = ConversationInfo(
            id=conversation_id,
            agent_name=agent_name,
            created_at=now,
            last_message_at=now,
            message_count=0,
            title=None
        )
        
        # Store active conversation
        self.active_conversations[conversation_id] = ActiveConversation(
            info=info,
            agent=agent
        )
        
        # Cleanup old conversations if needed
        self._cleanup_old_conversations()
        
        return conversation_id
    
    def get_conversation(self, conversation_id: str) -> Optional[ActiveConversation]:
        """Get an active conversation by ID"""
        return self.active_conversations.get(conversation_id)
    
    def add_user_message(self, conversation_id: str, content: str) -> Optional[ConversationMessage]:
        """Add a user message to the conversation"""
        conv = self.get_conversation(conversation_id)
        if not conv:
            return None
        
        message_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        
        message = ConversationMessage(
            id=message_id,
            role=MessageRole.USER,
            content=content,
            timestamp=now
        )
        
        conv.messages.append(message)
        conv.info.last_message_at = now
        conv.info.message_count += 1
        
        # Auto-generate title from first user message
        if not conv.info.title and content:
            conv.info.title = content[:50] + ("..." if len(content) > 50 else "")
        
        return message
    
    def add_assistant_message(
        self, 
        conversation_id: str, 
        content: str, 
        tool_executions: Optional[List[ToolExecution]] = None
    ) -> Optional[ConversationMessage]:
        """Add an assistant response to the conversation"""
        conv = self.get_conversation(conversation_id)
        if not conv:
            return None
        
        message_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        
        message = ConversationMessage(
            id=message_id,
            role=MessageRole.ASSISTANT,
            content=content,
            timestamp=now,
            tool_executions=tool_executions or []
        )
        
        conv.messages.append(message)
        conv.info.last_message_at = now
        conv.info.message_count += 1
        conv.current_thinking_state = ThinkingState.DONE
        
        return message
    
    def update_thinking_state(self, conversation_id: str, state: ThinkingState, current_tool: Optional[str] = None):
        """Update the thinking state of a conversation"""
        conv = self.get_conversation(conversation_id)
        if conv:
            conv.current_thinking_state = state
    
    def set_current_message_id(self, conversation_id: str, message_id: str):
        """Set the current message ID being processed"""
        conv = self.get_conversation(conversation_id)
        if conv:
            conv.current_message_id = message_id
    
    def list_conversations(self, limit: int = 50, offset: int = 0) -> List[ConversationInfo]:
        """List conversations sorted by last activity"""
        conversations = list(self.active_conversations.values())
        conversations.sort(key=lambda c: c.info.last_message_at, reverse=True)
        return [c.info for c in conversations[offset:offset + limit]]
    
    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation"""
        if conversation_id in self.active_conversations:
            del self.active_conversations[conversation_id]
            return True
        return False
    
    def _cleanup_old_conversations(self):
        """Remove oldest conversations if limit exceeded"""
        if len(self.active_conversations) <= self.max_conversations:
            return
        
        # Sort by last activity and remove oldest
        conversations = list(self.active_conversations.items())
        conversations.sort(key=lambda item: item[1].info.last_message_at)
        
        to_remove = len(conversations) - self.max_conversations
        for i in range(to_remove):
            conversation_id = conversations[i][0]
            del self.active_conversations[conversation_id]


# Global conversation manager
conversation_manager = ConversationManager()
