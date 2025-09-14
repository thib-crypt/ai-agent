from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List
import asyncio

from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Footer, Header, Input, Static
from textual import events

from core.agent import AIAgent, agent_manager


@dataclass
class ChatMessage:
    role: str  # "user" or "assistant"
    content: str


class MessageBubble(Static):
    def __init__(self, message: ChatMessage) -> None:
        super().__init__()
        self.message = message

    def render(self) -> Panel:
        color = "cyan" if self.message.role == "assistant" else "magenta"
        title = "Assistant" if self.message.role == "assistant" else "You"
        body = Markdown(self.message.content or "") if self.message.role == "assistant" else Text(self.message.content)
        return Panel(body, border_style=color, title=title, title_align="left")


class TypingIndicator(Static):
    visible_state = reactive(False)

    def show(self):
        self.visible_state = True

    def hide(self):
        self.visible_state = False

    def render(self):
        if not self.visible_state:
            return Text("")
        # Fun bouncing dots
        return Text.from_markup("[cyan]Assistant is typing[/] … [b]. . .[/]")


class ChatView(Vertical):
    def append(self, widget: Widget) -> None:
        self.mount(widget)
        self.scroll_end(animate=True)


class AgentChatApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }
    # Header and Footer use defaults
    .body {
        height: 1fr;
    }
    ChatView {
        padding: 1 2;
        overflow-y: auto;
    }
    # Input row
    # Bottom input bar
    .input-row {
        height: 3;
        dock: bottom;
        padding: 0 1;
    }
    # Text input fills
    Input {
        width: 1fr;
    }
    """

    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+l", "clear", "Clear"),
        ("ctrl+m", "toggle_mode", "Toggle Mode (Stream/Tools)"),
    ]

    def __init__(self, agent_name: str) -> None:
        super().__init__()
        self.agent_name = agent_name
        self.agent: AIAgent = agent_manager.get_agent(agent_name) or AIAgent.from_config(agent_name)
        self.messages: List[ChatMessage] = []

        # Widgets
        self.chat_view: Optional[ChatView] = None
        self.input: Optional[Input] = None
        self.typing: Optional[TypingIndicator] = None
        # Modes: 'stream' for streaming without tools, 'tools' for non-stream with tool-calls
        self.mode: str = "stream"

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Container(classes="body"):
            self.chat_view = ChatView()
            yield self.chat_view
        with Horizontal(classes="input-row"):
            self.input = Input(placeholder=f"Chat with {self.agent.name} — type and press Enter…")
            yield self.input
        self.typing = TypingIndicator()
        yield self.typing
        yield Footer()

    def on_mount(self) -> None:
        self.title = f"AI Agent Chat • {self.agent.name} ({self.agent.openai_client.model})"
        self.sub_title = self._subtitle()
        # Welcome
        self._append(ChatMessage("assistant", "Bonjour! Pose-moi une question ou dis-moi quoi faire."))

    def action_clear(self) -> None:
        if self.chat_view:
            self.chat_view.remove_children()
        self.messages.clear()

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        content = event.value.strip()
        if not content:
            return
        event.input.value = ""
        # Show user message
        self._append(ChatMessage("user", content))
        # Respond depending on mode
        await self._respond(content)

    def _append(self, msg: ChatMessage) -> None:
        assert self.chat_view is not None
        self.messages.append(msg)
        self.chat_view.append(MessageBubble(msg))

    async def _stream_response(self, prompt: str) -> None:
        assert self.typing is not None
        self.typing.show()
        self.refresh()

        chunks: List[str] = []
        try:
            # Run the generator in a worker to avoid blocking UI
            def run_stream():
                for ch in self.agent.stream(prompt):
                    yield ch

            # Use a simple loop as Textual 0.49 doesn't yet have built-in async generators from threads
            for chunk in run_stream():
                chunks.append(chunk)
                content = "".join(chunks)
                # Update last assistant bubble or create it
                if self.messages and self.messages[-1].role == "assistant":
                    self.messages[-1].content = content
                    self.chat_view.children[-1].update(MessageBubble(self.messages[-1]).render())
                else:
                    msg = ChatMessage("assistant", content)
                    self._append(msg)
                await asyncio.sleep(0)  # yield to UI loop
        finally:
            self.typing.hide()
            self.refresh()

    async def _respond(self, prompt: str) -> None:
        """Respond either via streaming or via tool-calling depending on mode."""
        if self.mode == "stream":
            await self._stream_response(prompt)
            return
        # tools mode: non-streaming with tool calls
        assert self.typing is not None
        self.typing.show()
        self.refresh()
        try:
            # Run blocking execute in a thread to avoid freezing UI
            from core.agent import AgentResponse  # type: ignore
            resp: AgentResponse = await asyncio.to_thread(
                self.agent.execute,
                prompt,
                stream=False,
                use_tools=True,
            )
            content = resp.content or ""
            self._append(ChatMessage("assistant", content))
            # If tools executed, append a short summary bubble
            executed = (resp.metadata or {}).get("executed_tools")
            if executed:
                lines = ["[b]Outils exécutés[/b]:"]
                for item in executed:
                    tool = str(item.get("tool"))
                    status = str(item.get("status"))
                    t = float(item.get("execution_time", 0.0))
                    lines.append(f"- {tool} • {status} • {t:.2f}s")
                self._append(ChatMessage("assistant", "\n".join(lines)))
        finally:
            self.typing.hide()
            self.refresh()

    def action_toggle_mode(self) -> None:
        self.mode = "tools" if self.mode == "stream" else "stream"
        self.sub_title = self._subtitle()
        self.refresh()

    def _subtitle(self) -> str:
        return "Mode: Streaming (tools off) — Ctrl+M pour basculer" if self.mode == "stream" else "Mode: Tools (non-stream) — Ctrl+M pour basculer"


def run_tui(agent_name: str) -> None:
    app = AgentChatApp(agent_name)
    app.run()
