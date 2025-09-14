"""
Interface CLI principale pour l'assistant de codage
"""
import os
import sys
from pathlib import Path
from typing import Optional, List

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich.tree import Tree
from rich.live import Live
from rich.prompt import Confirm, Prompt
from rich.status import Status
from rich import print as rprint

# Import du système de base de la librairie d'Agent IA
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from core.agent import AIAgent, AgentResponse
from core.base_tool import tool_registry

# Import de nos modules
from ..core.project_context import ProjectContext
from ..core.backup_manager import BackupManager, BackupType
from ..core.session_manager import SessionManager
from ..tools.file_operations import FileOperationsTool
from ..tools.code_analysis import CodeAnalysisTool
from ..tools.project_context import ProjectContextTool

# Configuration de l'application CLI
app = typer.Typer(
    name="codeai",
    help="🚀 Assistant de codage IA avec backup et versioning automatique",
    add_completion=False,
    rich_markup_mode="rich"
)

console = Console()

# Enregistrer nos tools personnalisés
tool_registry.register(FileOperationsTool, override=True)
tool_registry.register(CodeAnalysisTool, override=True)  
tool_registry.register(ProjectContextTool, override=True)

# État global
_current_context: Optional[ProjectContext] = None
_current_agent: Optional[AIAgent] = None


def get_project_context(project_path: Optional[str] = None) -> ProjectContext:
    """Obtient ou crée le contexte de projet"""
    global _current_context
    
    if not _current_context or (project_path and str(_current_context.project_root) != project_path):
        path = Path(project_path) if project_path else Path.cwd()
        _current_context = ProjectContext(path)
    
    return _current_context


def get_coding_agent() -> AIAgent:
    """Obtient ou crée l'agent de codage"""
    global _current_agent
    
    if not _current_agent:
        _current_agent = AIAgent(
            name="coding_assistant",
            description="Assistant de codage intelligent avec outils spécialisés",
            model="openai/gpt-4.1-mini",
            temperature=0.1,
            tools=[
                "file_operations",
                "code_analysis", 
                "project_context",
                "echo",
                "calculator"
            ],
            custom_instructions="""
            Tu es un assistant de codage expert. Tu peux :
            - Analyser et modifier des fichiers de code
            - Comprendre la structure des projets
            - Créer des backups automatiques avant modifications
            - Suggérer des améliorations de code
            - Aider au débogage et refactoring
            
            Utilise toujours les outils appropriés et crée des backups avant les modifications importantes.
            Réponds de manière claire et technique.
            """
        )
    
    return _current_agent


# ==================== COMMANDES PRINCIPALES ====================

@app.command()
def init(
    project_name: Optional[str] = typer.Option(None, "--name", "-n", help="Nom du projet"),
    template: Optional[str] = typer.Option(None, "--template", "-t", help="Template de projet"),
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet")
):
    """🎯 Initialiser un projet avec l'assistant de codage"""
    
    path = Path(project_path) if project_path else Path.cwd()
    
    with console.status("[bold green]Initialisation du projet..."):
        context = ProjectContext(path)
        
        if project_name:
            context.project_info.name = project_name
            context._save_project_info()
    
    info = context.project_info
    
    # Afficher les informations du projet
    panel_content = f"""[bold cyan]Projet initialisé avec succès ![/bold cyan]

📁 **Nom :** {info.name}
📂 **Chemin :** {path}
🔧 **Type :** {info.project_type.value}
💻 **Language principal :** {info.main_language}
🗂️ **Languages détectés :** {', '.join(info.languages) if info.languages else 'Aucun'}

📋 **Points d'entrée :** {', '.join(info.entry_points) if info.entry_points else 'Aucun détecté'}
⚙️ **Fichiers de config :** {', '.join(info.config_files) if info.config_files else 'Aucun détecté'}
    """
    
    console.print(Panel(
        panel_content,
        title="[bold green]✅ Projet Initialisé",
        border_style="green"
    ))
    
    # Créer le premier backup
    backup_id = context.create_backup("Initial project backup")
    console.print(f"[dim]💾 Backup initial créé : {backup_id}[/dim]")


@app.command()
def chat(
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet"),
    session_name: Optional[str] = typer.Option(None, "--session", "-s", help="Nom de la session")
):
    """💬 Mode chat interactif avec l'assistant de codage"""
    
    context = get_project_context(project_path)
    agent = get_coding_agent()
    
    # Créer ou reprendre une session
    session_id = None
    if session_name:
        existing_sessions = context.list_sessions()
        matching_sessions = [s for s in existing_sessions if s.name == session_name]
        
        if matching_sessions:
            session_id = matching_sessions[0].id
            session_context = context.load_session(session_id)
            console.print(f"[green]📋 Session '{session_name}' reprise[/green]")
        else:
            session_id = context.create_session(session_name, "Session de chat interactive")
            console.print(f"[blue]🆕 Nouvelle session '{session_name}' créée[/blue]")
    
    # En-tête du chat
    header = f"""[bold cyan]🤖 Assistant de Codage IA[/bold cyan]
Projet : [bold]{context.project_info.name}[/bold] ({context.project_info.project_type.value})
Tapez [bold]/help[/bold] pour voir les commandes disponibles, [bold]/quit[/bold] pour quitter
"""
    
    console.print(Panel(header, border_style="cyan"))
    
    # Boucle de chat principal
    while True:
        try:
            user_input = Prompt.ask("\n[bold blue]Vous[/bold blue]")
            
            if user_input.lower() in ["/quit", "/exit", "/q"]:
                break
            elif user_input.lower() == "/help":
                show_chat_help()
                continue
            elif user_input.lower() == "/status":
                show_project_status(context)
                continue
            elif user_input.lower().startswith("/backup"):
                parts = user_input.split(" ", 2)
                description = parts[1] if len(parts) > 1 else "Manual backup from chat"
                backup_id = context.create_backup(description)
                console.print(f"[green]✅ Backup créé : {backup_id}[/green]")
                continue
            elif user_input.lower() == "/clear":
                os.system('cls' if os.name == 'nt' else 'clear')
                console.print(Panel(header, border_style="cyan"))
                continue
            
            # Traitement par l'IA
            with console.status("[bold yellow]🤔 L'assistant réfléchit..."):
                response = agent.execute(user_input, stream=False, use_tools=True)
            
            # S'assurer qu'on a un AgentResponse
            if isinstance(response, AgentResponse):
                if response.content:
                    console.print(Panel(
                        Markdown(response.content),
                        title="[bold green]🤖 Assistant",
                        border_style="green"
                    ))
                
                # Afficher les outils utilisés
                if response.metadata and response.metadata.get("executed_tools"):
                    show_executed_tools(response.metadata["executed_tools"])
        
        except KeyboardInterrupt:
            console.print("\n[yellow]Chat interrompu[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]❌ Erreur : {e}[/red]")
    
    # Sauvegarder la session si elle existe
    if session_id:
        context.session_manager.save_session(session_id)
        console.print(f"[dim]💾 Session sauvegardée[/dim]")
    
    console.print("[cyan]👋 Au revoir ![/cyan]")


@app.command()
def edit(
    file_path: str = typer.Argument(..., help="Chemin vers le fichier à éditer"),
    instruction: str = typer.Option(..., "--instruction", "-i", help="Instruction pour la modification"),
    backup: bool = typer.Option(True, "--backup/--no-backup", help="Créer un backup automatique"),
    preview: bool = typer.Option(True, "--preview/--no-preview", help="Prévisualiser les changements"),
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet")
):
    """✏️ Éditer un fichier avec l'assistant IA"""
    
    context = get_project_context(project_path)
    agent = get_coding_agent()
    
    file_path_obj = Path(file_path)
    
    if not file_path_obj.exists():
        console.print(f"[red]❌ Fichier introuvable : {file_path}[/red]")
        raise typer.Exit(1)
    
    # Backup automatique si demandé
    backup_id = None
    if backup:
        backup_id = context.create_backup(f"Before editing {file_path}")
        console.print(f"[dim]💾 Backup créé : {backup_id}[/dim]")
    
    # Préparer la requête pour l'agent
    prompt = f"""
    Édite le fichier '{file_path}' selon cette instruction : {instruction}
    
    Utilise l'outil file_operations pour lire le fichier, analyser le code si nécessaire, 
    puis appliquer les modifications demandées.
    """
    
    try:
        with console.status("[bold yellow]🔧 Édition en cours..."):
            response = agent.execute(prompt, stream=False, use_tools=True)
        
        # Afficher le résultat
        if isinstance(response, AgentResponse):
            if response.content:
                console.print(Panel(
                    Markdown(response.content),
                    title="[bold green]✅ Édition terminée",
                    border_style="green"
                ))
            
            # Afficher les outils utilisés
            if response.metadata and response.metadata.get("executed_tools"):
                show_executed_tools(response.metadata["executed_tools"])
    
    except Exception as e:
        console.print(f"[red]❌ Erreur lors de l'édition : {e}[/red]")
        
        # Restaurer le backup en cas d'erreur
        if backup_id and Confirm.ask("Restaurer le backup automatique ?"):
            context.restore_backup(backup_id)
            console.print("[green]✅ Backup restauré[/green]")
        
        raise typer.Exit(1)


@app.command()
def analyze(
    path: str = typer.Argument(".", help="Chemin à analyser"),
    analysis_type: str = typer.Option("structure", "--type", "-t", help="Type d'analyse"),
    language: Optional[str] = typer.Option(None, "--language", "-l", help="Filtrer par langage"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Fichier de sortie")
):
    """🔍 Analyser le code du projet"""
    
    path_obj = Path(path)
    
    if not path_obj.exists():
        console.print(f"[red]❌ Chemin introuvable : {path}[/red]")
        raise typer.Exit(1)
    
    with console.status(f"[bold yellow]🔍 Analyse {analysis_type} en cours..."):
        agent = get_coding_agent()
        
        prompt = f"""
        Analyse le code dans '{path}' avec le type d'analyse '{analysis_type}'.
        
        Utilise l'outil code_analysis pour effectuer l'analyse et présente les résultats 
        de manière structurée et compréhensible.
        """
        
        if language:
            prompt += f"\nConcentre-toi sur les fichiers {language}."
        
        response = agent.execute(prompt, stream=False, use_tools=True)
    
    # Afficher les résultats
    if isinstance(response, AgentResponse):
        if response.content:
            console.print(Panel(
                Markdown(response.content),
                title=f"[bold blue]📊 Analyse {analysis_type.title()}",
                border_style="blue"
            ))
            
            # Sauvegarder dans un fichier si demandé
            if output:
                Path(output).write_text(response.content)
                console.print(f"[green]💾 Résultats sauvegardés dans {output}[/green]")


@app.command()
def status(
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet")
):
    """📊 Afficher l'état du projet"""
    
    context = get_project_context(project_path)
    show_project_status(context)


@app.command()
def history(
    limit: int = typer.Option(10, "--limit", "-l", help="Nombre de backups à afficher"),
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet")
):
    """📚 Afficher l'historique des backups"""
    
    context = get_project_context(project_path)
    snapshots = context.list_backups(limit)
    
    if not snapshots:
        console.print("[yellow]📭 Aucun backup trouvé[/yellow]")
        return
    
    # Créer le tableau des backups
    table = Table(
        title="📚 Historique des Backups",
        show_header=True,
        header_style="bold magenta"
    )
    
    table.add_column("ID", style="cyan")
    table.add_column("Date", style="green")
    table.add_column("Type", style="yellow")
    table.add_column("Description", style="white")
    table.add_column("Fichiers", justify="right", style="blue")
    table.add_column("Taille", justify="right", style="red")
    
    for snapshot in snapshots:
        size_mb = round(snapshot.total_size / (1024 * 1024), 2)
        table.add_row(
            snapshot.id[:12] + "...",
            snapshot.datetime.strftime("%Y-%m-%d %H:%M"),
            snapshot.backup_type.value,
            snapshot.description[:50] + ("..." if len(snapshot.description) > 50 else ""),
            str(snapshot.file_count),
            f"{size_mb} MB"
        )
    
    console.print(table)


@app.command()
def rollback(
    snapshot_id: Optional[str] = typer.Option(None, "--to", help="ID du snapshot à restaurer"),
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet"),
    confirm: bool = typer.Option(False, "--yes", "-y", help="Confirmer sans demander")
):
    """🔄 Restaurer un backup"""
    
    context = get_project_context(project_path)
    
    # Si pas de snapshot spécifié, afficher la liste
    if not snapshot_id:
        snapshots = context.list_backups(20)
        if not snapshots:
            console.print("[yellow]📭 Aucun backup disponible[/yellow]")
            return
        
        console.print("[bold]Backups disponibles :[/bold]")
        for i, snapshot in enumerate(snapshots[:10], 1):
            console.print(f"  {i}. [{snapshot.id[:12]}...] {snapshot.description} ({snapshot.datetime.strftime('%Y-%m-%d %H:%M')})")
        
        choice = Prompt.ask("Choisissez un backup (1-10) ou entrez l'ID complet")
        
        try:
            choice_num = int(choice)
            if 1 <= choice_num <= len(snapshots):
                snapshot_id = snapshots[choice_num - 1].id
            else:
                console.print("[red]❌ Choix invalide[/red]")
                return
        except ValueError:
            snapshot_id = choice
    
    # Vérifier que le snapshot existe
    snapshot = context.backup_manager.get_snapshot(snapshot_id)
    if not snapshot:
        console.print(f"[red]❌ Backup introuvable : {snapshot_id}[/red]")
        return
    
    # Demander confirmation
    if not confirm:
        console.print(f"\n[bold yellow]⚠️  Restauration du backup :[/bold yellow]")
        console.print(f"  ID: {snapshot.id}")
        console.print(f"  Description: {snapshot.description}")
        console.print(f"  Date: {snapshot.datetime.strftime('%Y-%m-%d %H:%M:%S')}")
        console.print(f"  Fichiers: {snapshot.file_count}")
        
        if not Confirm.ask("\n[bold red]Cette action va écraser les fichiers actuels. Continuer ?[/bold red]"):
            console.print("[yellow]Restauration annulée[/yellow]")
            return
    
    # Effectuer la restauration
    try:
        with console.status("[bold yellow]🔄 Restauration en cours..."):
            success = context.restore_backup(snapshot_id)
        
        if success:
            console.print(Panel(
                f"[bold green]✅ Backup restauré avec succès ![/bold green]\n\nID: {snapshot.id}\nDescription: {snapshot.description}",
                title="[bold green]Restauration Réussie",
                border_style="green"
            ))
        else:
            console.print("[red]❌ Échec de la restauration[/red]")
    
    except Exception as e:
        console.print(f"[red]❌ Erreur lors de la restauration : {e}[/red]")


@app.command("ask")
def ask_command(
    question: str = typer.Argument(..., help="Votre question"),
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet"),
    use_context: bool = typer.Option(True, "--context/--no-context", help="Utiliser le contexte du projet")
):
    """❓ Poser une question ponctuelle à l'assistant"""
    
    agent = get_coding_agent()
    
    # Ajouter le contexte du projet si demandé
    if use_context:
        try:
            context = get_project_context(project_path)
            question = f"Dans le contexte du projet '{context.project_info.name}' ({context.project_info.project_type.value}): {question}"
        except:
            pass
    
    try:
        with console.status("[bold yellow]🤔 Réflexion en cours..."):
            response = agent.execute(question, stream=False, use_tools=True)
        
        if isinstance(response, AgentResponse):
            if response.content:
                console.print(Panel(
                    Markdown(response.content),
                    title="[bold blue]🤖 Réponse de l'Assistant",
                    border_style="blue"
                ))
            
            # Afficher les outils utilisés
            if response.metadata and response.metadata.get("executed_tools"):
                show_executed_tools(response.metadata["executed_tools"])
    
    except Exception as e:
        console.print(f"[red]❌ Erreur : {e}[/red]")


@app.command()
def sessions(
    project_path: Optional[str] = typer.Option(None, "--path", "-p", help="Chemin du projet"),
    status_filter: Optional[str] = typer.Option(None, "--status", "-s", help="Filtrer par status")
):
    """👥 Gérer les sessions de codage"""
    
    context = get_project_context(project_path)
    sessions_list = context.list_sessions()
    
    if not sessions_list:
        console.print("[yellow]📭 Aucune session trouvée[/yellow]")
        return
    
    # Créer le tableau des sessions
    table = Table(
        title="👥 Sessions de Codage",
        show_header=True,
        header_style="bold magenta"
    )
    
    table.add_column("ID", style="cyan")
    table.add_column("Nom", style="green") 
    table.add_column("Status", style="yellow")
    table.add_column("Créée", style="white")
    table.add_column("Fichiers", justify="right", style="blue")
    table.add_column("Messages", justify="right", style="red")
    
    for session in sessions_list:
        if status_filter and session.status.value != status_filter:
            continue
            
        table.add_row(
            session.id[:12] + "...",
            session.name,
            session.status.value,
            session.created_at.strftime("%Y-%m-%d %H:%M"),
            str(session.files_modified),
            str(session.conversation_messages)
        )
    
    console.print(table)


# ==================== FONCTIONS UTILITAIRES ====================

def show_chat_help():
    """Affiche l'aide du chat"""
    help_content = """[bold cyan]🆘 Commandes du Chat[/bold cyan]

[bold yellow]Commandes spéciales :[/bold yellow]
• [bold]/help[/bold] - Afficher cette aide
• [bold]/quit[/bold] ou [bold]/exit[/bold] - Quitter le chat
• [bold]/status[/bold] - Afficher l'état du projet
• [bold]/backup [description][/bold] - Créer un backup manuel
• [bold]/clear[/bold] - Effacer l'écran

[bold yellow]Exemples de questions :[/bold yellow]
• "Analyse le fichier main.py et suggère des améliorations"
• "Crée une nouvelle fonction pour valider les emails"
• "Trouve les erreurs potentielles dans le code"
• "Refactorise cette classe pour améliorer la lisibilité"
• "Explique ce que fait ce bout de code"
"""
    
    console.print(Panel(help_content, border_style="cyan"))


def show_project_status(context: ProjectContext):
    """Affiche l'état détaillé du projet"""
    summary = context.get_project_summary()
    
    # Panel principal avec infos du projet
    project_info = f"""[bold cyan]📁 Projet[/bold cyan]
• Nom : {summary['project']['name']}
• Type : {summary['project']['type']}
• Langage : {summary['project']['main_language']}
• Chemins : {summary['project']['path']}

[bold green]📊 Statistiques[/bold green]
• Fichiers totaux : {summary['files']['total_files']}
• Fichiers de code : {summary['files']['code_files']}
• Lignes de code : {summary['files']['total_lines']}
• Répertoires : {summary['files']['total_directories']}

[bold blue]💾 Backups[/bold blue]
• Snapshots : {summary['backups']['total_snapshots']}
• Taille : {summary['backups']['backup_size_mb']} MB

[bold purple]👥 Sessions[/bold purple]
• Total : {summary['sessions']['total_sessions']}
• Actives : {summary['sessions']['active_sessions']}
"""
    
    console.print(Panel(
        project_info,
        title="[bold green]📊 État du Projet",
        border_style="green"
    ))


def show_executed_tools(executed_tools: List[dict]):
    """Affiche les outils exécutés"""
    if not executed_tools:
        return
    
    table = Table(
        title="🛠️ Outils Exécutés",
        show_header=True,
        header_style="bold cyan"
    )
    
    table.add_column("Outil", style="green")
    table.add_column("Status", style="yellow")
    table.add_column("Temps", justify="right", style="blue")
    
    for tool_info in executed_tools:
        status_color = "green" if tool_info.get("status") == "success" else "red"
        execution_time = f"{tool_info.get('execution_time', 0):.2f}s"
        
        table.add_row(
            tool_info.get("tool", "unknown"),
            f"[{status_color}]{tool_info.get('status', 'unknown')}[/{status_color}]",
            execution_time
        )
    
    console.print(table)


def main():
    """Point d'entrée principal"""
    app()


if __name__ == "__main__":
    main()