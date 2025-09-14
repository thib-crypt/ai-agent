# AI Agent API Documentation

Complete REST API and WebSocket server for integrating the ai-agent library with frontend applications (React, Vue, Angular, etc.).

## Quick Start

### 1. Install and Start Server

```bash
# Install dependencies
pip install -r requirements.txt

# Start the API server
python -m cli serve --host 0.0.0.0 --port 8000

# Or with auto-reload for development
python -m cli serve --reload
```

Server will be available at:
- **API Base**: `http://localhost:8000`
- **Interactive Docs**: `http://localhost:8000/docs`
- **WebSocket**: `ws://localhost:8000/ws/{conversation_id}`

### 2. Basic Usage (JavaScript/React)

```javascript
// Simple non-streaming chat
async function sendMessage(message) {
  const response = await fetch('http://localhost:8000/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message: message,
      use_tools: true,
      stream: false
    })
  });
  
  const data = await response.json();
  console.log('Response:', data.content);
  console.log('Tools used:', data.tools_executed);
  return data;
}
```

## API Endpoints Overview

### Core Endpoints
- `GET /health` - Health check and server stats
- `GET /agents` - List available AI agents
- `GET /tools` - List available tools with parameters
- `POST /conversations` - Create new conversation
- `GET /conversations` - List conversations
- `GET /conversations/{id}` - Get conversation details
- `POST /chat` - Send message (non-streaming)
- `WS /ws/{conversation_id}` - Real-time streaming chat

## Frontend Integration Examples

### React Hook for Simple Chat

```tsx
import { useState, useCallback } from 'react';

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  toolsExecuted?: Array<{
    tool_name: string;
    status: string;
    execution_time: number;
  }>;
}

export function useAIChat(apiBase = 'http://localhost:8000') {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);

  const sendMessage = useCallback(async (content: string, useTools = true) => {
    setIsLoading(true);
    
    // Add user message immediately
    const userMessage: ChatMessage = { role: 'user', content };
    setMessages(prev => [...prev, userMessage]);

    try {
      const response = await fetch(`${apiBase}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: content,
          conversation_id: conversationId,
          use_tools: useTools,
          stream: false
        })
      });

      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      
      const data = await response.json();
      
      // Update conversation ID if new
      if (!conversationId) {
        setConversationId(data.conversation_id);
      }

      // Add assistant response
      const assistantMessage: ChatMessage = {
        role: 'assistant',
        content: data.content,
        toolsExecuted: data.tools_executed
      };
      
      setMessages(prev => [...prev, assistantMessage]);
      
      return data;
    } catch (error) {
      console.error('Chat error:', error);
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, [apiBase, conversationId]);

  return { messages, isLoading, sendMessage, conversationId };
}
```

### React Component with Tool Display

```tsx
import React from 'react';
import { useAIChat } from './useAIChat';

export function ChatInterface() {
  const { messages, isLoading, sendMessage } = useAIChat();
  const [input, setInput] = React.useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    
    try {
      await sendMessage(input);
      setInput('');
    } catch (error) {
      alert('Error sending message');
    }
  };

  return (
    <div className="chat-container">
      <div className="messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`message ${msg.role}`}>
            <div className="content">{msg.content}</div>
            
            {/* Show executed tools */}
            {msg.toolsExecuted && msg.toolsExecuted.length > 0 && (
              <div className="tools-summary">
                <h4>Tools Used:</h4>
                {msg.toolsExecuted.map((tool, toolIdx) => (
                  <div key={toolIdx} className={`tool ${tool.status}`}>
                    <span className="tool-name">{tool.tool_name}</span>
                    <span className="tool-status">{tool.status}</span>
                    <span className="tool-time">{tool.execution_time.toFixed(2)}s</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="input-form">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your message..."
          disabled={isLoading}
        />
        <button type="submit" disabled={isLoading || !input.trim()}>
          {isLoading ? 'Sending...' : 'Send'}
        </button>
      </form>
    </div>
  );
}
```

### WebSocket Streaming (Advanced)

```typescript
interface StreamChunk {
  conversation_id: string;
  message_id: string;
  type: 'content' | 'thinking' | 'tool_start' | 'tool_end' | 'error' | 'done';
  content?: string;
  thinking_state?: string;
  tool_info?: any;
  is_final: boolean;
}

export function useStreamingChat(apiBase = 'ws://localhost:8000') {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [currentMessage, setCurrentMessage] = useState('');
  const [isThinking, setIsThinking] = useState(false);
  const [websocket, setWebsocket] = useState<WebSocket | null>(null);

  const connectToConversation = useCallback(async (conversationId: string) => {
    // Create conversation first
    const response = await fetch(`http://localhost:8000/conversations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    const conversation = await response.json();

    // Connect WebSocket
    const ws = new WebSocket(`${apiBase}/ws/${conversation.id}`);
    
    ws.onmessage = (event) => {
      const chunk: StreamChunk = JSON.parse(event.data);
      
      switch (chunk.type) {
        case 'thinking':
          setIsThinking(true);
          setCurrentMessage('');
          break;
          
        case 'content':
          setCurrentMessage(prev => prev + (chunk.content || ''));
          setIsThinking(false);
          break;
          
        case 'tool_start':
          console.log('Tool started:', chunk.tool_info);
          break;
          
        case 'tool_end':
          console.log('Tool completed:', chunk.tool_info);
          break;
          
        case 'done':
          setMessages(prev => [...prev, {
            role: 'assistant',
            content: currentMessage
          }]);
          setCurrentMessage('');
          setIsThinking(false);
          break;
          
        case 'error':
          console.error('Stream error:', chunk.content);
          setIsThinking(false);
          break;
      }
    };

    setWebsocket(ws);
    return conversation.id;
  }, [apiBase]);

  const sendStreamingMessage = useCallback((message: string, useTools = true) => {
    if (!websocket) return;
    
    // Add user message
    setMessages(prev => [...prev, { role: 'user', content: message }]);
    
    // Send to WebSocket
    websocket.send(JSON.stringify({
      message,
      use_tools: useTools,
      allow_tool_creation: false
    }));
  }, [websocket]);

  return {
    messages,
    currentMessage,
    isThinking,
    connectToConversation,
    sendStreamingMessage
  };
}
```

## Advanced Features

### Tool Creation Permission

For dynamic tool creation, pass `allow_tool_creation: true`:

```javascript
const response = await fetch('/chat', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    message: "Create a tool to download images from URLs and use it to download https://example.com/image.jpg",
    use_tools: true,
    allow_tool_creation: true  // Enable dynamic tool creation
  })
});
```

### Conversation Management

```javascript
// List all conversations
const conversations = await fetch('/conversations').then(r => r.json());

// Get conversation details with message history
const conversation = await fetch(`/conversations/${conversationId}`)
  .then(r => r.json());

// Delete conversation
await fetch(`/conversations/${conversationId}`, { method: 'DELETE' });
```

### Agent and Tool Discovery

```javascript
// Get available agents
const agents = await fetch('/agents').then(r => r.json());
console.log('Available agents:', agents.map(a => a.name));

// Get available tools with parameters
const tools = await fetch('/tools').then(r => r.json());
tools.forEach(tool => {
  console.log(`${tool.name}: ${tool.description}`);
  console.log('Parameters:', tool.parameters);
});
```

## Vue.js Example

```vue
<template>
  <div class="chat-app">
    <div class="messages" ref="messagesContainer">
      <div
        v-for="(message, index) in messages"
        :key="index"
        :class="['message', message.role]"
      >
        <div class="content">{{ message.content }}</div>
        <div v-if="message.toolsExecuted?.length" class="tools">
          <small>Tools: {{ message.toolsExecuted.map(t => t.tool_name).join(', ') }}</small>
        </div>
      </div>
      <div v-if="isLoading" class="thinking">Agent is thinking...</div>
    </div>

    <form @submit.prevent="sendMessage" class="input-form">
      <input
        v-model="inputMessage"
        placeholder="Type your message..."
        :disabled="isLoading"
      />
      <button type="submit" :disabled="isLoading || !inputMessage.trim()">
        Send
      </button>
    </form>
  </div>
</template>

<script>
export default {
  data() {
    return {
      messages: [],
      inputMessage: '',
      isLoading: false,
      conversationId: null,
      apiBase: 'http://localhost:8000'
    };
  },

  methods: {
    async sendMessage() {
      if (!this.inputMessage.trim()) return;

      const userMessage = {
        role: 'user',
        content: this.inputMessage
      };

      this.messages.push(userMessage);
      this.isLoading = true;

      try {
        const response = await fetch(`${this.apiBase}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: this.inputMessage,
            conversation_id: this.conversationId,
            use_tools: true
          })
        });

        const data = await response.json();

        if (!this.conversationId) {
          this.conversationId = data.conversation_id;
        }

        this.messages.push({
          role: 'assistant',
          content: data.content,
          toolsExecuted: data.tools_executed
        });

        this.inputMessage = '';
      } catch (error) {
        console.error('Error:', error);
        this.messages.push({
          role: 'assistant',
          content: 'Sorry, there was an error processing your message.'
        });
      } finally {
        this.isLoading = false;
        this.$nextTick(() => {
          this.$refs.messagesContainer.scrollTop = 
            this.$refs.messagesContainer.scrollHeight;
        });
      }
    }
  }
};
</script>
```

## API Reference

### POST /chat

Send a message and get a response.

**Request:**
```json
{
  "message": "Create a file test.txt with 'Hello World'",
  "agent_name": "default",
  "conversation_id": "optional-uuid",
  "use_tools": true,
  "stream": false,
  "allow_tool_creation": false
}
```

**Response:**
```json
{
  "conversation_id": "uuid",
  "message_id": "uuid",
  "content": "I've created the file test.txt with 'Hello World'.",
  "thinking_state": "done",
  "tools_executed": [
    {
      "tool_name": "file_write",
      "status": "success",
      "execution_time": 0.01,
      "error": null,
      "result_preview": "/path/to/test.txt"
    }
  ],
  "is_final": true
}
```

### WebSocket /ws/{conversation_id}

Real-time streaming communication.

**Send:**
```json
{
  "message": "What's the weather like?",
  "use_tools": true,
  "allow_tool_creation": false
}
```

**Receive chunks:**
```json
{"type": "thinking", "thinking_state": "thinking", "content": "Thinking..."}
{"type": "tool_start", "tool_info": {"name": "weather_api"}}
{"type": "tool_end", "tool_info": {"name": "weather_api", "status": "success"}}
{"type": "content", "content": "The weather is sunny..."}
{"type": "done", "is_final": true}
```

## Deployment

### Production Setup

```bash
# Install production dependencies
pip install gunicorn

# Run with Gunicorn (production WSGI server)
gunicorn api.server:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# Or use Docker
docker build -t ai-agent-api .
docker run -p 8000:8000 -e OPENAI_API_KEY=your_key ai-agent-api
```

### Environment Variables

```bash
OPENAI_API_KEY=sk-...        # Required
API_HOST=0.0.0.0            # Default: 127.0.0.1
API_PORT=8000               # Default: 8000
CORS_ORIGINS=*              # Configure for production
MAX_CONVERSATIONS=1000      # Memory limit
```

## Error Handling

All endpoints return consistent error responses:

```json
{
  "error": "Description of the error",
  "details": "Detailed error message",
  "code": "ERROR_CODE"
}
```

Common error codes:
- `CONVERSATION_NOT_FOUND` - Invalid conversation ID
- `AGENT_NOT_FOUND` - Invalid agent name  
- `TOOL_EXECUTION_FAILED` - Tool execution error
- `VALIDATION_ERROR` - Invalid request parameters

## Security Considerations

- **Tool Creation**: Dynamic tool creation is disabled by default. Only enable with `allow_tool_creation: true` when you trust the use case.
- **CORS**: Configure `allow_origins` appropriately for production.
- **Rate Limiting**: Consider adding rate limiting middleware.
- **Authentication**: Add authentication middleware if needed.
- **Input Validation**: All inputs are validated via Pydantic models.

## Troubleshooting

**Server won't start:**
```bash
# Check dependencies
pip install -r requirements.txt

# Verify OpenAI API key
echo $OPENAI_API_KEY
```

**WebSocket connection fails:**
- Ensure conversation exists before connecting
- Check CORS settings for cross-origin WebSocket connections
- Verify WebSocket URL format: `ws://host:port/ws/conversation_id`

**Tools not working:**
- Check `/tools` endpoint to verify available tools
- Tools are disabled during streaming mode
- Dynamic tool creation requires `allow_tool_creation: true`

**Frontend can't connect:**
- Verify CORS configuration
- Check network connectivity to API server
- Ensure server is running on expected host/port

This API provides everything needed for rich frontend integrations with thinking states, tool execution feedback, streaming responses, and conversation management.
