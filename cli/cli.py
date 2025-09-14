import sys
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.live import Live
from rich.markdown import Markdown
from rich.spinner import Spinner
from rich.table import Table

from core.agent import AIAgent, agent_manager
from core.config import config

app = typer.Typer(add_completion=False, no_args_is_help=True, help="AI Agent CLI with modern TUI and streaming.")
console = Console()


def _get_agent(agent_name: Optional[str]) -> AIAgent:
    name = agent_name or "default"
    # Ensure an agent exists: try existing, else construct from config
    existing = agent_manager.get_agent(name)
    if existing:
        return existing
    try:
        return AIAgent.from_config(name)
    except Exception as e:
        console.print(
            f"[red]Cannot create agent '{name}': {e}\n"
            "Ensure OPENROUTER_API_KEY (or OPENAI_API_KEY) is set and config is valid."
        )
        raise typer.Exit(code=1)


@app.command()
def agents():
    """List configured agents and current defaults."""
    table = Table(title="Configured Agents")
    table.add_column("Name", style="bold cyan")
    table.add_column("Model")
    table.add_column("Tools")

    names = config.list_agents()
    if not names:
        console.print(
            "No agents configured yet. Use your config file to add one.\n"
            f"Config path: [bold]{config.get_config_path()}[/]"
        )
        raise typer.Exit(code=0)

    for n in names:
        ag_cfg = config.get_agent_config(n)
        table.add_row(n, ag_cfg.model, ", ".join(ag_cfg.tools) or "-")

    console.print(table)


@app.command()
def init(overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite existing config with defaults")):
    """Create the configuration file if missing and show its location."""
    path = config.get_config_path()
    if overwrite:
        # force write defaults
        config.save_config(config.default_config)
        console.print(f"[green]Config written (overwrite) to[/] {path}")
    else:
        if config.created_new:
            console.print(f"[green]Config created[/] at {path}")
        else:
            console.print(f"[yellow]Config already exists[/] at {path}")


@app.command(name="config-path")
def config_path():
    """Print the path to the configuration file."""
    console.print(config.get_config_path())


@app.command()
def tools(agent_name: Optional[str] = typer.Option(None, "--agent", "-a", help="Agent name")):
    """List available tools for an agent."""
    # Avoid constructing agent if only listing configured tools
    if agent_name:
        ag_cfg = config.get_agent_config(agent_name)
        tool_names = ag_cfg.tools
        agent_label = agent_name
    else:
        # default agent
        ag_cfg = config.get_agent_config("default")
        tool_names = ag_cfg.tools
        agent_label = "default"

    from core.base_tool import tool_registry
    infos = []
    for t in tool_names:
        try:
            infos.append(tool_registry.get_tool_info(t))
        except Exception:
            infos.append({"name": t, "description": "(not registered)", "tags": []})

    if not infos:
        console.print("No tools available.")
        return

    table = Table(title=f"Tools for '{agent_label}'")
    table.add_column("Name", style="bold green")
    table.add_column("Description")
    table.add_column("Tags")

    for info in infos:
        table.add_row(info.get("name", "?"), info.get("description", ""), ", ".join(info.get("tags", [])))
    console.print(table)


@app.command()
def ask(
    prompt: str = typer.Argument(..., help="Your question"),
    agent_name: Optional[str] = typer.Option(None, "--agent", "-a", help="Agent name"),
    no_tools: bool = typer.Option(False, "--no-tools", help="Disable tool calling for this turn (non-stream only)"),
    stream: bool = typer.Option(True, "--stream/--no-stream", help="Stream output live (disables tools)"),
):
    """Ask a one-off question. By default streams live output. Use --no-stream to enable tool-calling."""
    agent = _get_agent(agent_name)

    console.rule(f"[bold]Agent:[/] {agent.name}  •  Model: {agent.openai_client.model}")

    if stream:
        md = Markdown("")
        with Live(Panel(md, border_style="cyan", title="Assistant", title_align="left"), refresh_per_second=24, console=console) as live:
            chunks = []
            with console.status("[bold green]Thinking...", spinner="dots"):
                for chunk in agent.stream(prompt):
                    if chunk:
                        chunks.append(chunk)
                        md = Markdown("".join(chunks))
                        live.update(Panel(md, border_style="cyan", title="Assistant", title_align="left"))
        console.print()
    else:
        with console.status("[bold green]Thinking (tools enabled)...", spinner="dots"):
            resp = agent.execute(prompt, stream=False, use_tools=not no_tools)
        console.print(Panel(Markdown(resp.content or ""), border_style="cyan", title="Assistant", title_align="left"))
        # If tools were executed, show a small summary
        executed = (resp.metadata or {}).get("executed_tools")
        if executed:
            table = Table(title="Tools executed", show_header=True)
            table.add_column("Tool")
            table.add_column("Status")
            table.add_column("Time (s)")
            for item in executed:
                table.add_row(str(item.get("tool")), str(item.get("status")), f"{float(item.get('execution_time', 0.0)):.2f}")
            console.print(table)


@app.command()
def chat(
    agent_name: Optional[str] = typer.Option(None, "--agent", "-a", help="Agent name"),
):
    """Launch the modern Textual TUI chat with animations and streaming."""
    try:
        from .tui import run_tui
    except Exception as e:
        console.print(f"[red]Error importing TUI: {e}[/red]")
        raise typer.Exit(1)
    
    run_tui(agent_name or "default")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind to"),
    port: int = typer.Option(8000, "--port", help="Port to bind to"),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload for development"),
):
    """Start the FastAPI web server for frontend integration."""
    try:
        from api.server import run_server
        console.print(f"[green]Starting AI Agent API server on {host}:{port}[/green]")
        console.print(f"[blue]API documentation: http://{host}:{port}/docs[/blue]")
        console.print(f"[blue]WebSocket endpoint: ws://{host}:{port}/ws/{{conversation_id}}[/blue]")
        run_server(host=host, port=port, reload=reload)
    except ImportError as e:
        console.print(f"[red]Missing API dependencies: {e}[/red]")
        console.print("[yellow]Install with: pip install fastapi uvicorn[standard] websockets[/yellow]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error starting server: {e}[/red]")
        raise typer.Exit(1)


def main():
    app()


if __name__ == "__main__":
    main()
