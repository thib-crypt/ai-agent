/**
 * Module API pour interagir avec l'agent AI
 * Gère les appels REST et les connexions WebSocket
 */

class APIClient {
    constructor(baseUrl = 'http://localhost:8000') {
        this.baseUrl = baseUrl;
        this.websockets = new Map();
        this.eventHandlers = new Map();
    }

    // === Méthodes utilitaires ===
    
    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        };

        try {
            const response = await fetch(url, config);
            
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.error || `HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error('API Request failed:', error);
            throw error;
        }
    }

    // === Endpoints de santé et informations ===

    async getHealth() {
        return this.request('/health');
    }

    async getAgents() {
        return this.request('/agents');
    }

    async getTools() {
        return this.request('/tools');
    }

    // === Gestion des conversations ===

    async createConversation(agentName = 'default') {
        return this.request('/conversations', {
            method: 'POST',
            body: JSON.stringify({ agent_name: agentName })
        });
    }

    async listConversations(limit = 50, offset = 0) {
        return this.request(`/conversations?limit=${limit}&offset=${offset}`);
    }

    async getConversation(conversationId) {
        return this.request(`/conversations/${conversationId}`);
    }

    async deleteConversation(conversationId) {
        return this.request(`/conversations/${conversationId}`, {
            method: 'DELETE'
        });
    }

    // === Chat non-streaming ===

    async sendMessage(message, options = {}) {
        const requestData = {
            message,
            agent_name: options.agentName || 'default',
            conversation_id: options.conversationId,
            use_tools: options.useTools !== false,
            stream: false,
            allow_tool_creation: options.allowToolCreation || false
        };

        return this.request('/chat', {
            method: 'POST',
            body: JSON.stringify(requestData)
        });
    }

    // === WebSocket pour streaming ===

    async connectWebSocket(conversationId, handlers = {}) {
        return new Promise((resolve, reject) => {
            const wsUrl = `ws://localhost:8000/ws/${conversationId}`;
            const ws = new WebSocket(wsUrl);

            ws.onopen = () => {
                console.log(`WebSocket connected for conversation ${conversationId}`);
                this.websockets.set(conversationId, ws);
                this.eventHandlers.set(conversationId, handlers);
                resolve(ws);
            };

            ws.onmessage = (event) => {
                try {
                    const chunk = JSON.parse(event.data);
                    this._handleWebSocketMessage(conversationId, chunk);
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };

            ws.onclose = (event) => {
                console.log(`WebSocket closed for conversation ${conversationId}`);
                this.websockets.delete(conversationId);
                this.eventHandlers.delete(conversationId);
                
                if (handlers.onDisconnect) {
                    handlers.onDisconnect(event);
                }
            };

            ws.onerror = (error) => {
                console.error(`WebSocket error for conversation ${conversationId}:`, error);
                reject(error);
            };
        });
    }

    _handleWebSocketMessage(conversationId, chunk) {
        const handlers = this.eventHandlers.get(conversationId);
        if (!handlers) return;

        // Gestion des différents types de chunks
        switch (chunk.type) {
            case 'thinking':
                if (handlers.onThinking) {
                    handlers.onThinking(chunk);
                }
                break;

            case 'content':
                if (handlers.onContent) {
                    handlers.onContent(chunk);
                }
                break;

            case 'tool_start':
                if (handlers.onToolStart) {
                    handlers.onToolStart(chunk);
                }
                break;

            case 'tool_end':
                if (handlers.onToolEnd) {
                    handlers.onToolEnd(chunk);
                }
                break;

            case 'error':
                if (handlers.onError) {
                    handlers.onError(chunk);
                }
                break;

            case 'done':
                if (handlers.onDone) {
                    handlers.onDone(chunk);
                }
                break;

            default:
                console.warn('Unknown chunk type:', chunk.type);
        }

        // Handler générique pour tous les messages
        if (handlers.onMessage) {
            handlers.onMessage(chunk);
        }
    }

    sendWebSocketMessage(conversationId, message, options = {}) {
        const ws = this.websockets.get(conversationId);
        if (!ws || ws.readyState !== WebSocket.OPEN) {
            throw new Error('WebSocket not connected');
        }

        const messageData = {
            message,
            use_tools: options.useTools !== false,
            allow_tool_creation: options.allowToolCreation || false
        };

        ws.send(JSON.stringify(messageData));
    }

    disconnectWebSocket(conversationId) {
        const ws = this.websockets.get(conversationId);
        if (ws) {
            ws.close();
        }
    }

    // === Utilitaires ===

    isWebSocketConnected(conversationId) {
        const ws = this.websockets.get(conversationId);
        return ws && ws.readyState === WebSocket.OPEN;
    }

    getWebSocketState(conversationId) {
        const ws = this.websockets.get(conversationId);
        if (!ws) return 'CLOSED';
        
        switch (ws.readyState) {
            case WebSocket.CONNECTING: return 'CONNECTING';
            case WebSocket.OPEN: return 'OPEN';
            case WebSocket.CLOSING: return 'CLOSING';
            case WebSocket.CLOSED: return 'CLOSED';
            default: return 'UNKNOWN';
        }
    }

    // === Formatage des données ===

    formatToolExecution(toolExecution) {
        return {
            name: toolExecution.tool_name,
            status: toolExecution.status,
            executionTime: toolExecution.execution_time,
            error: toolExecution.error,
            resultPreview: toolExecution.result_preview
        };
    }

    formatMessage(message) {
        return {
            id: message.id,
            role: message.role,
            content: message.content,
            timestamp: new Date(message.timestamp),
            toolExecutions: message.tool_executions?.map(te => this.formatToolExecution(te)) || []
        };
    }

    formatConversation(conversation) {
        return {
            id: conversation.id,
            agentName: conversation.agent_name,
            createdAt: new Date(conversation.created_at),
            lastMessageAt: new Date(conversation.last_message_at),
            messageCount: conversation.message_count,
            title: conversation.title
        };
    }

    // === Gestion des erreurs et retry ===

    async requestWithRetry(endpoint, options = {}, maxRetries = 3) {
        let lastError;
        
        for (let i = 0; i <= maxRetries; i++) {
            try {
                return await this.request(endpoint, options);
            } catch (error) {
                lastError = error;
                
                if (i < maxRetries) {
                    const delay = Math.pow(2, i) * 1000; // Exponential backoff
                    console.log(`Request failed, retrying in ${delay}ms...`);
                    await this.sleep(delay);
                }
            }
        }
        
        throw lastError;
    }

    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // === Validation ===

    validateConversationId(conversationId) {
        if (!conversationId || typeof conversationId !== 'string') {
            throw new Error('Invalid conversation ID');
        }
    }

    validateMessage(message) {
        if (!message || typeof message !== 'string' || message.trim().length === 0) {
            throw new Error('Message cannot be empty');
        }
    }
}

// Export pour utilisation dans d'autres modules
window.APIClient = APIClient;
