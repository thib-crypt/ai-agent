# Coding Assistant CLI Plugin

Plugin CLI moderne pour votre librairie d'Agent IA qui fournit un assistant de codage intelligent avec fonctionnalités de versioning, backup et gestion de projets.

## Fonctionnalités principales

- ✨ Interface CLI moderne avec Typer et Rich
- 🛠️ Tools de codage spécialisés (analyse, édition, création de fichiers)
- 💾 Système de versioning/backup automatique
- 📁 Gestion intelligente de projets
- 🔄 Sessions persistantes
- 🎨 Syntax highlighting et diff viewer intégré
- 🚀 Multiplateforme (Windows, macOS, Linux)

## Installation

```bash
pip install -e .
```

## Utilisation rapide

```bash
# Initialiser un projet
codeai init --project-name mon-projet

# Mode chat interactif  
codeai chat

# Éditer un fichier
codeai edit main.py --instruction "Ajouter une fonction de validation"

# Analyser le code
codeai analyze src/

# Voir l'état du projet
codeai status

# Historique des modifications
codeai history

# Retour en arrière
codeai rollback --to snapshot_123
```

## Architecture

Le plugin étend votre librairie d'Agent IA existante avec :
- Tools spécialisés pour le codage basés sur `BaseTool`
- Intégration avec `ToolManager` pour l'orchestration
- Système de configuration étendu
- Interface CLI moderne avec Typer et Rich

## Configuration

Le plugin utilise le système de configuration existant et ajoute ses propres sections dans `.ai-agent-config.yaml`:

```yaml
coding_assistant:
  project:
    name: "mon-projet"
    root: "."
    ignore_patterns:
      - "*.pyc"
      - "__pycache__/"
      - ".git/"
  
  backup:
    enabled: true
    max_snapshots: 50
    auto_backup: true
    cleanup_days: 30

  ui:
    theme: "dark"
    show_diffs: true
    confirm_changes: true
    syntax_highlight: true