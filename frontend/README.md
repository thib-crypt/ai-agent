# 🤖 AI Agent Frontend

Interface web moderne pour interagir avec l'API AI Agent. Supporte le streaming en temps réel, le rendu markdown, et la visualisation des états de l'agent.

## 🚀 Fonctionnalités

- **💬 Interface de chat moderne** avec sidebar pour les conversations
- **🔄 Streaming en temps réel** via WebSockets
- **📝 Rendu Markdown** avec coloration syntaxique (Prism.js)
- **🛠️ Suivi des outils** et visualisation des exécutions
- **💭 États de l'agent** (réflexion, utilisation d'outils, etc.)
- **📱 Design responsive** compatible mobile et desktop
- **🎨 Interface moderne** avec thème cohérent

## 📁 Structure des fichiers

```
frontend/
├── index.html          # Structure HTML principale
├── styles.css          # Styles CSS avec variables et thème
├── api.js             # Module pour interagir avec l'API
├── app.js             # Application principale
├── server.py          # Serveur simple pour les fichiers statiques
└── README.md          # Cette documentation
```

## 🛠️ Installation et utilisation

### Prérequis

- Python 3.6+ (pour le serveur simple)
- API AI Agent lancée sur `http://localhost:8000`

### Lancement

1. **Lancer l'API AI Agent** (depuis le dossier racine) :
   ```bash
   python -m api.server
   ```

2. **Lancer le serveur frontend** :
   ```bash
   cd frontend
   python server.py
   ```
   
   Ou avec un port personnalisé :
   ```bash
   python server.py 3000
   ```

3. **Ouvrir dans le navigateur** :
   ```
   http://localhost:8080
   ```

### Alternative sans serveur Python

Vous pouvez aussi servir les fichiers avec n'importe quel serveur HTTP :

```bash
# Avec Node.js
npx http-server . -p 8080 --cors

# Avec PHP
php -S localhost:8080

# Ou simplement ouvrir index.html dans un navigateur moderne
```

## 🎯 Utilisation

### Interface principale

1. **Créer une conversation** : Cliquez sur "➕ Nouvelle conversation"
2. **Sélectionner un agent** : Utilisez le sélecteur d'agent dans l'en-tête
3. **Envoyer un message** : Tapez dans la zone de saisie et appuyez sur Entrée
4. **Voir les conversations** : La sidebar liste toutes les conversations

### Options disponibles

- **✅ Utiliser les outils** : Active/désactive l'exécution d'outils
- **🔄 Mode streaming** : Active/désactive le streaming temps réel
- **🛠️ Détails des outils** : Cliquez sur un outil exécuté pour voir les détails

### États de l'agent

L'interface affiche les différents états de l'agent :

- 💤 **En attente** : Agent prêt à recevoir des messages
- 🤔 **Réflexion** : Agent analyse la demande
- 🛠️ **Utilisation d'outil** : Agent exécute un outil
- ⚡ **Création d'outil** : Agent crée un nouvel outil
- ✅ **Validation** : Agent valide la réponse
- ❌ **Erreur** : Une erreur s'est produite
- ✅ **Terminé** : Traitement terminé

## 🔧 Configuration

### URL de l'API

Par défaut, l'interface se connecte à `http://localhost:8000`. Pour changer :

```javascript
// Dans api.js, ligne 8
const api = new APIClient('http://votre-api-url:port');
```

### Thème et styles

Le thème utilise des variables CSS définies dans `:root` (styles.css) :

```css
:root {
  --primary-color: #2563eb;  /* Couleur principale */
  --bg-primary: #ffffff;     /* Arrière-plan principal */
  --text-primary: #1e293b;   /* Texte principal */
  /* ... autres variables */
}
```

## 📋 API Endpoints utilisés

### REST API
- `GET /health` - Vérification de l'état de l'API
- `GET /agents` - Liste des agents disponibles
- `GET /conversations` - Liste des conversations
- `POST /conversations` - Créer une nouvelle conversation
- `GET /conversations/{id}` - Détails d'une conversation
- `POST /chat` - Envoyer un message (mode non-streaming)

### WebSocket
- `ws://localhost:8000/ws/{conversation_id}` - Streaming temps réel

## 🎨 Composants de l'interface

### Messages
- **Messages utilisateur** : Arrière-plan bleu, alignés à droite
- **Messages assistant** : Arrière-plan blanc, rendu markdown
- **Messages d'erreur** : Indicateur visuel rouge
- **Messages streaming** : Bordure bleue pendant le streaming

### Outils
- **Liste des outils** : Affichée sous les messages de l'assistant
- **Statuts visuels** : Indicateurs colorés (vert=succès, rouge=erreur)
- **Détails** : Modal avec informations complètes sur l'outil

### Conversations
- **Liste sidebar** : Toutes les conversations avec métadonnées
- **Conversation active** : Mise en surbrillance
- **Titre automatique** : Généré à partir du premier message

## 🚀 Fonctionnalités avancées

### Rendu Markdown
- **Marked.js** pour le parsing markdown
- **Prism.js** pour la coloration syntaxique
- **Support complet** : titres, listes, code, tableaux, etc.

### Streaming temps réel
- **WebSocket** pour la communication bidirectionnelle
- **Chunks progressifs** : Affichage du texte au fur et à mesure
- **Gestion des déconnections** : Reconnexion automatique

### Responsive Design
- **Mobile-first** : Interface adaptée aux petits écrans
- **Sidebar collapsible** : Se cache sur mobile
- **Touch-friendly** : Boutons et zones de saisie optimisés

## 🐛 Dépannage

### L'interface ne se charge pas
- Vérifiez que l'API est lancée sur le bon port
- Vérifiez la console du navigateur pour les erreurs CORS
- Assurez-vous que le serveur frontend est lancé

### Messages ne s'affichent pas
- Vérifiez la connexion WebSocket dans l'onglet Network
- Regardez les messages d'erreur dans la console
- Vérifiez que l'agent sélectionné existe

### Erreurs CORS
- Utilisez le serveur Python fourni (`server.py`)
- Ou configurez votre serveur pour permettre les requêtes cross-origin
- L'API FastAPI inclut déjà les headers CORS nécessaires

## 📝 Développement

### Structure du code

```javascript
// api.js - Client API
class APIClient {
  async request()          // Requêtes HTTP génériques
  async connectWebSocket() // Connexion WebSocket
  // ... autres méthodes
}

// app.js - Application principale
class AIAgentApp {
  constructor()           // Initialisation
  setupEventListeners()  // Gestion des événements
  handleContent()        // Gestion du streaming
  renderMessages()       // Rendu des messages
  // ... autres méthodes
}
```

### Extension

Pour ajouter de nouvelles fonctionnalités :

1. **Nouveaux endpoints** : Étendre `APIClient` dans `api.js`
2. **Nouveaux composants UI** : Ajouter dans `AIAgentApp` dans `app.js`
3. **Nouveaux styles** : Utiliser les variables CSS dans `styles.css`

## 📄 Licence

Ce frontend fait partie du projet AI Agent et suit la même licence.
