"""Core package for the ai-agent library.

This module ensures built-in tools are registered at import time.
"""
from .base_tool import tool_registry  # noqa: F401

# Import built-in/common tools to auto-register via the @tool decorator
try:  # pragma: no cover - best-effort import
    from .tools import common_tools  # noqa: F401
except Exception:
    # If tools fail to import, the system still runs; tools can be discovered later.
    pass

# Also attempt auto-discovery of any additional modules under core.tools
try:
    tool_registry.auto_discover_tools('core.tools')
except Exception:
    pass
