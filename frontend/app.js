/**
 * Application principale pour l'interface AI Agent
 * Gère l'interface utilisateur, les WebSockets et le rendu markdown
 */

class AIAgentApp {
    constructor() {
        this.api = new APIClient();
        this.currentConversationId = null;
        this.currentWebSocket = null;
        this.agents = [];
        this.conversations = [];
        this.isConnected = false;
        this.currentMessage = null;
        
        // Configuration markdown
        this.marked = window.marked;
        if (this.marked) {
            this.marked.setOptions({
                highlight: (code, lang) => {
                    if (window.Prism && window.Prism.languages[lang]) {
                        return window.Prism.highlight(code, window.Prism.languages[lang], lang);
                    }
                    return code;
                },
                breaks: true,
                gfm: true
            });
        }
        
        this.init();
    }

    async init() {
        this.setupEventListeners();
        await this.loadInitialData();
        this.updateUI();
    }

    // === Configuration des événements ===

    setupEventListeners() {
        // Boutons principaux
        document.getElementById('new-conversation-btn').addEventListener('click', () => {
            this.createNewConversation();
        });

        document.getElementById('refresh-conversations').addEventListener('click', () => {
            this.loadConversations();
        });

        document.getElementById('send-btn').addEventListener('click', () => {
            this.sendMessage();
        });

        // Zone de saisie
        const messageInput = document.getElementById('message-input');
        messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        messageInput.addEventListener('input', () => {
            this.adjustTextareaHeight();
        });

        // Sélecteur d'agent
        document.getElementById('agent-select').addEventListener('change', (e) => {
            this.selectedAgent = e.target.value;
        });

        // Modal
        document.getElementById('modal-close').addEventListener('click', () => {
            this.closeModal();
        });

        document.getElementById('tool-modal').addEventListener('click', (e) => {
            if (e.target.id === 'tool-modal') {
                this.closeModal();
            }
        });

        // Gestion du redimensionnement
        window.addEventListener('resize', () => {
            this.adjustLayout();
        });
    }

    // === Chargement des données initiales ===

    async loadInitialData() {
        try {
            // Charger la santé de l'API
            const health = await this.api.getHealth();
            this.updateConnectionStatus(true);
            
            // Charger les agents disponibles
            this.agents = await this.api.getAgents();
            this.populateAgentSelector();
            
            // Charger les conversations existantes
            await this.loadConversations();
            
        } catch (error) {
            console.error('Failed to load initial data:', error);
            this.updateConnectionStatus(false);
            this.showNotification('Erreur de connexion à l\'API', 'error');
        }
    }

    async loadConversations() {
        try {
            const response = await this.api.listConversations();
            this.conversations = response.conversations.map(conv => this.api.formatConversation(conv));
            this.renderConversationsList();
        } catch (error) {
            console.error('Failed to load conversations:', error);
        }
    }

    // === Gestion des conversations ===

    async createNewConversation() {
        try {
            const agentName = document.getElementById('agent-select').value;
            const conversation = await this.api.createConversation(agentName);
            
            const formattedConv = this.api.formatConversation(conversation);
            this.conversations.unshift(formattedConv);
            
            await this.selectConversation(formattedConv.id);
            this.renderConversationsList();
            
        } catch (error) {
            console.error('Failed to create conversation:', error);
            this.showNotification('Erreur lors de la création de la conversation', 'error');
        }
    }

    async selectConversation(conversationId) {
        // Déconnecter l'ancien WebSocket
        if (this.currentWebSocket) {
            this.api.disconnectWebSocket(this.currentConversationId);
        }

        this.currentConversationId = conversationId;
        
        try {
            // Charger les détails de la conversation
            const details = await this.api.getConversation(conversationId);
            const conversation = this.api.formatConversation(details.info);
            const messages = details.messages.map(msg => this.api.formatMessage(msg));
            
            // Mettre à jour l'interface
            this.updateConversationHeader(conversation);
            this.renderMessages(messages);
            
            // Connecter le WebSocket
            await this.connectWebSocket(conversationId);
            
            // Activer la zone de saisie
            this.enableInput();
            
            // Marquer comme active dans la liste
            this.updateActiveConversation(conversationId);
            
        } catch (error) {
            console.error('Failed to select conversation:', error);
            this.showNotification('Erreur lors du chargement de la conversation', 'error');
        }
    }

    async connectWebSocket(conversationId) {
        try {
            this.currentWebSocket = await this.api.connectWebSocket(conversationId, {
                onThinking: (chunk) => this.handleThinking(chunk),
                onContent: (chunk) => this.handleContent(chunk),
                onToolStart: (chunk) => this.handleToolStart(chunk),
                onToolEnd: (chunk) => this.handleToolEnd(chunk),
                onError: (chunk) => this.handleError(chunk),
                onDone: (chunk) => this.handleDone(chunk),
                onDisconnect: () => this.handleDisconnect()
            });
            
            this.updateConnectionStatus(true);
            
        } catch (error) {
            console.error('Failed to connect WebSocket:', error);
            this.updateConnectionStatus(false);
        }
    }

    // === Envoi de messages ===

    async sendMessage() {
        const messageInput = document.getElementById('message-input');
        const message = messageInput.value.trim();
        
        // Nothing to send
        if (!message) return;

        // If no active conversation, create one automatically
        if (!this.currentConversationId) {
            try {
                await this.createNewConversation();
            } catch (e) {
                this.showNotification("Impossible de créer une conversation. Réessayez ou cliquez sur 'Nouvelle conversation'.", 'warning');
                return;
            }
        }
        
        // Safety check in case creation failed
        if (!this.currentConversationId) {
            this.showNotification("Aucune conversation active. Cliquez sur 'Nouvelle conversation' et réessayez.", 'warning');
            return;
        }

        const useTools = document.getElementById('use-tools').checked;
        const streamMode = document.getElementById('stream-mode').checked;

        // Vider la zone de saisie et désactiver
        messageInput.value = '';
        this.disableInput();
        this.adjustTextareaHeight();

        // Ajouter le message utilisateur à l'interface
        this.addUserMessage(message);

        try {
            if (streamMode && this.api.isWebSocketConnected(this.currentConversationId)) {
                // Mode streaming via WebSocket
                this.initializeAssistantMessage();
                this.api.sendWebSocketMessage(this.currentConversationId, message, { useTools });
            } else {
                // Mode non-streaming via REST
                this.updateThinkingState('thinking', 'Traitement...');
                const response = await this.api.sendMessage(message, {
                    conversationId: this.currentConversationId,
                    useTools
                });
                
                this.addAssistantMessage(response.content, response.tools_executed);
                this.updateThinkingState('done');
                this.enableInput();
            }
            
        } catch (error) {
            console.error('Failed to send message:', error);
            this.handleError({ content: `Erreur: ${error.message}` });
            this.enableInput();
        }
    }

    // === Gestion des messages WebSocket ===

    handleThinking(chunk) {
        this.updateThinkingState(chunk.thinking_state, chunk.content || 'Réflexion en cours...');
    }

    handleContent(chunk) {
        if (!this.currentMessage) {
            this.initializeAssistantMessage();
        }
        
        this.appendToCurrentMessage(chunk.content);
        
        if (chunk.is_final) {
            this.finalizeCurrentMessage();
        }
    }

    handleToolStart(chunk) {
        this.updateThinkingState('using_tool', `Utilisation de l'outil: ${chunk.tool_info?.name || 'inconnu'}`);
    }

    handleToolEnd(chunk) {
        if (chunk.tool_info) {
            this.addToolExecution(chunk.tool_info);
        }
    }

    handleError(chunk) {
        this.addErrorMessage(chunk.content);
        this.updateThinkingState('error', 'Erreur');
        this.enableInput();
    }

    handleDone(chunk) {
        this.finalizeCurrentMessage();
        this.updateThinkingState('done');
        this.enableInput();
    }

    handleDisconnect() {
        this.updateConnectionStatus(false);
        this.updateThinkingState('error', 'Connexion perdue');
    }

    // === Rendu des messages ===

    addUserMessage(content) {
        const messagesContainer = document.getElementById('messages-container');
        const messageElement = this.createMessageElement('user', content, new Date());
        messagesContainer.appendChild(messageElement);
        this.scrollToBottom();
    }

    initializeAssistantMessage() {
        const messagesContainer = document.getElementById('messages-container');
        this.currentMessage = this.createMessageElement('assistant', '', new Date(), true);
        messagesContainer.appendChild(this.currentMessage);
        this.scrollToBottom();
    }

    appendToCurrentMessage(content) {
        if (!this.currentMessage) return;
        
        const contentDiv = this.currentMessage.querySelector('.message-content');
        const currentContent = contentDiv.textContent || '';
        const newContent = currentContent + content;
        
        // Rendu markdown en temps réel
        if (this.marked) {
            contentDiv.innerHTML = this.marked.parse(newContent);
        } else {
            contentDiv.textContent = newContent;
        }
        
        // Coloration syntaxique
        if (window.Prism) {
            window.Prism.highlightAllUnder(contentDiv);
        }
        
        this.scrollToBottom();
    }

    finalizeCurrentMessage() {
        if (this.currentMessage) {
            this.currentMessage.classList.remove('streaming');
            this.currentMessage = null;
        }
    }

    addAssistantMessage(content, toolExecutions = []) {
        const messagesContainer = document.getElementById('messages-container');
        const messageElement = this.createMessageElement('assistant', content, new Date());
        
        if (toolExecutions.length > 0) {
            const toolsDiv = this.createToolExecutionsElement(toolExecutions);
            messageElement.querySelector('.message-content').appendChild(toolsDiv);
        }
        
        messagesContainer.appendChild(messageElement);
        this.scrollToBottom();
    }

    addErrorMessage(content) {
        const messagesContainer = document.getElementById('messages-container');
        const messageElement = this.createMessageElement('assistant', `❌ ${content}`, new Date());
        messageElement.classList.add('error');
        messagesContainer.appendChild(messageElement);
        this.scrollToBottom();
    }

    createMessageElement(role, content, timestamp, isStreaming = false) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}${isStreaming ? ' streaming' : ''}`;
        
        const authorIcon = role === 'user' ? '👤' : '🤖';
        const authorName = role === 'user' ? 'Vous' : 'Assistant';
        
        messageDiv.innerHTML = `
            <div class="message-header">
                <span class="message-author ${role}">${authorIcon} ${authorName}</span>
                <span class="message-timestamp">${this.formatTime(timestamp)}</span>
            </div>
            <div class="message-content"></div>
        `;
        
        const contentDiv = messageDiv.querySelector('.message-content');
        
        if (this.marked && content) {
            contentDiv.innerHTML = this.marked.parse(content);
        } else {
            contentDiv.textContent = content;
        }
        
        // Coloration syntaxique
        if (window.Prism) {
            window.Prism.highlightAllUnder(contentDiv);
        }
        
        return messageDiv;
    }

    createToolExecutionsElement(toolExecutions) {
        const toolsDiv = document.createElement('div');
        toolsDiv.className = 'tool-executions';
        toolsDiv.innerHTML = '<h4>🛠️ Outils utilisés:</h4>';
        
        toolExecutions.forEach(tool => {
            const toolDiv = document.createElement('div');
            toolDiv.className = 'tool-execution';
            toolDiv.innerHTML = `
                <span class="tool-status ${tool.status}"></span>
                <span class="tool-name">${tool.tool_name}</span>
                <span class="tool-time">${tool.execution_time.toFixed(2)}s</span>
            `;
            
            if (tool.error) {
                toolDiv.title = `Erreur: ${tool.error}`;
            } else if (tool.result_preview) {
                toolDiv.title = `Résultat: ${tool.result_preview}`;
            }
            
            toolDiv.addEventListener('click', () => {
                this.showToolDetails(tool);
            });
            
            toolsDiv.appendChild(toolDiv);
        });
        
        return toolsDiv;
    }

    addToolExecution(toolInfo) {
        // Ajouter l'outil à la liste des outils en cours
        // (pour le moment, juste logger)
        console.log('Tool executed:', toolInfo);
    }

    renderMessages(messages) {
        const messagesContainer = document.getElementById('messages-container');
        messagesContainer.innerHTML = '';
        
        messages.forEach(message => {
            const messageElement = this.createMessageElement(
                message.role, 
                message.content, 
                message.timestamp
            );
            
            if (message.toolExecutions.length > 0) {
                const toolsDiv = this.createToolExecutionsElement(message.toolExecutions);
                messageElement.querySelector('.message-content').appendChild(toolsDiv);
            }
            
            messagesContainer.appendChild(messageElement);
        });
        
        this.scrollToBottom();
    }

    // === Interface utilisateur ===

    updateConnectionStatus(connected) {
        this.isConnected = connected;
        const statusElement = document.getElementById('connection-status');
        const indicator = statusElement.querySelector('.status-indicator');
        
        if (connected) {
            statusElement.textContent = '🟢 Connecté';
            indicator.className = 'status-indicator connected';
        } else {
            statusElement.textContent = '🔴 Déconnecté';
            indicator.className = 'status-indicator disconnected';
        }
    }

    updateThinkingState(state, message = '') {
        const statusElement = document.getElementById('agent-status');
        const stateSpan = statusElement.querySelector('.thinking-state');
        
        const stateIcons = {
            idle: '💤',
            thinking: '🤔',
            using_tool: '🛠️',
            creating_tool: '⚡',
            validating: '✅',
            error: '❌',
            done: '✅'
        };
        
        const stateLabels = {
            idle: 'En attente',
            thinking: 'Réflexion',
            using_tool: 'Utilisation d\'outil',
            creating_tool: 'Création d\'outil',
            validating: 'Validation',
            error: 'Erreur',
            done: 'Terminé'
        };
        
        const icon = stateIcons[state] || '❓';
        const label = message || stateLabels[state] || state;
        
        stateSpan.className = `thinking-state ${state}`;
        stateSpan.textContent = `${icon} ${label}`;
    }

    updateConversationHeader(conversation) {
        document.getElementById('conversation-title').textContent = 
            conversation.title || 'Nouvelle conversation';
        document.getElementById('conversation-id').textContent = 
            `ID: ${conversation.id.substring(0, 8)}...`;
    }

    populateAgentSelector() {
        const select = document.getElementById('agent-select');
        select.innerHTML = '';
        
        this.agents.forEach(agent => {
            const option = document.createElement('option');
            option.value = agent.name;
            option.textContent = `${agent.name} (${agent.model})`;
            select.appendChild(option);
        });
    }

    renderConversationsList() {
        const listContainer = document.getElementById('conversations-list');
        listContainer.innerHTML = '';
        
        this.conversations.forEach(conversation => {
            const convDiv = document.createElement('div');
            convDiv.className = 'conversation-item';
            if (conversation.id === this.currentConversationId) {
                convDiv.classList.add('active');
            }
            
            convDiv.innerHTML = `
                <div class="conversation-title">${conversation.title || 'Nouvelle conversation'}</div>
                <div class="conversation-meta">
                    <span>${conversation.messageCount} messages</span>
                    <span>${this.formatTime(conversation.lastMessageAt)}</span>
                </div>
            `;
            
            convDiv.addEventListener('click', () => {
                this.selectConversation(conversation.id);
            });
            
            listContainer.appendChild(convDiv);
        });
    }

    updateActiveConversation(conversationId) {
        const items = document.querySelectorAll('.conversation-item');
        items.forEach((item, index) => {
            if (this.conversations[index]?.id === conversationId) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });
    }

    enableInput() {
        document.getElementById('message-input').disabled = false;
        document.getElementById('send-btn').disabled = false;
    }

    disableInput() {
        document.getElementById('message-input').disabled = true;
        document.getElementById('send-btn').disabled = true;
    }

    adjustTextareaHeight() {
        const textarea = document.getElementById('message-input');
        textarea.style.height = 'auto';
        textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
    }

    scrollToBottom() {
        const container = document.getElementById('messages-container');
        container.scrollTop = container.scrollHeight;
    }

    adjustLayout() {
        // Ajustements responsive si nécessaire
        this.scrollToBottom();
    }

    // === Modal et notifications ===

    showToolDetails(tool) {
        const modal = document.getElementById('tool-modal');
        const title = document.getElementById('modal-title');
        const body = document.getElementById('modal-body');
        
        title.textContent = `Outil: ${tool.tool_name}`;
        
        body.innerHTML = `
            <div class="tool-details">
                <p><strong>Statut:</strong> <span class="tool-status ${tool.status}">${tool.status}</span></p>
                <p><strong>Temps d'exécution:</strong> ${tool.execution_time.toFixed(3)}s</p>
                ${tool.error ? `<p><strong>Erreur:</strong> <code>${tool.error}</code></p>` : ''}
                ${tool.result_preview ? `<p><strong>Aperçu du résultat:</strong><br><pre>${tool.result_preview}</pre></p>` : ''}
            </div>
        `;
        
        modal.classList.add('show');
    }

    closeModal() {
        document.getElementById('tool-modal').classList.remove('show');
    }

    showNotification(message, type = 'info') {
        // Simple notification via console pour le moment
        // Peut être étendu avec une vraie notification UI
        console.log(`[${type.toUpperCase()}] ${message}`);
    }

    // === Utilitaires ===

    formatTime(date) {
        if (!(date instanceof Date)) {
            date = new Date(date);
        }
        
        const now = new Date();
        const diff = now - date;
        
        if (diff < 60000) { // < 1 minute
            return 'À l\'instant';
        } else if (diff < 3600000) { // < 1 heure
            return `${Math.floor(diff / 60000)}min`;
        } else if (diff < 86400000) { // < 1 jour
            return `${Math.floor(diff / 3600000)}h`;
        } else {
            return date.toLocaleDateString();
        }
    }

    updateUI() {
        // Mise à jour générale de l'interface
        if (this.conversations.length === 0) {
            document.getElementById('messages-container').innerHTML = `
                <div class="welcome-message">
                    <div class="welcome-content">
                        <h2>👋 Bienvenue dans AI Agent Interface</h2>
                        <p>Commencez une conversation avec l'agent IA. L'interface supporte :</p>
                        <ul>
                            <li>🔄 Streaming en temps réel via WebSockets</li>
                            <li>🛠️ Exécution d'outils et suivi des états</li>
                            <li>📝 Rendu Markdown avec syntaxe coloration</li>
                            <li>💭 Visualisation des états de réflexion</li>
                        </ul>
                    </div>
                </div>
            `;
        }
    }
}

// Initialisation de l'application
document.addEventListener('DOMContentLoaded', () => {
    window.app = new AIAgentApp();
});
