from __future__ import annotations

import re
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
import importlib

from pydantic import BaseModel, Field

from ..base_tool import tool, ToolError, tool_registry

GENERATED_DIR = Path(__file__).parent / "generated"
GENERATED_DIR.mkdir(parents=True, exist_ok=True)
# Important: do not update mtime on every import (which would trigger StatReload).
# Only create the __init__.py if it doesn't exist.
_init_file = GENERATED_DIR / "__init__.py"
if not _init_file.exists():
    _init_file.write_text("", encoding="utf-8")


class ToolField(BaseModel):
    name: str = Field(description="Parameter name")
    type: str = Field(description="Type: string|number|integer|boolean")
    description: Optional[str] = Field(default=None, description="Parameter description")
    required: bool = Field(default=True, description="Whether the field is required")
    default: Optional[Any] = Field(default=None, description="Default value if not required")


class ToolCreateParams(BaseModel):
    name: str = Field(description="Tool name in snake_case")
    description: str = Field(description="What the tool does")
    fields: List[ToolField] = Field(default_factory=list, description="List of parameters for the tool")
    code: str = Field(description="Python code for the tool body that must return a JSON-serializable result")
    tags: List[str] = Field(default_factory=list, description="Optional tags for the tool")
    overwrite: bool = Field(default=False, description="Overwrite existing tool if it exists")
    allow_code: bool = Field(default=False, description="Safety switch; must be true to allow dynamic code execution")


SAFE_TYPE_MAP = {
    "string": "str",
    "number": "float",
    "integer": "int",
    "boolean": "bool",
}


def _safe_name(name: str) -> str:
    name = name.strip().lower().replace(" ", "_")
    name = re.sub(r"[^a-z0-9_]+", "", name)
    name = re.sub(r"__+", "_", name)
    return name


@tool(
    name="tool_create",
    description="Create and register a new tool dynamically by providing a name, fields, and Python code.",
    tags=["meta", "developer", "dynamic"],
)
def tool_create(
    name: str,
    description: str,
    fields: List[Dict[str, Any]],
    code: str,
    tags: Optional[List[str]] = None,
    overwrite: bool = False,
    allow_code: bool = False,
) -> Dict[str, Any]:
    """Dynamically create a tool file under core/tools/generated and import it.

    SECURITY WARNING: This executes user-provided code in-process. Only enable with allow_code=True
    if you understand the risks. Prefer audited code in production.
    """
    if not allow_code:
        raise ToolError("Dynamic code generation disabled. Set allow_code=True to proceed.")

    safe = _safe_name(name)
    if not safe:
        raise ToolError("Invalid tool name")

    module_path = GENERATED_DIR / f"{safe}.py"
    if module_path.exists() and not overwrite:
        raise ToolError(f"Tool module already exists: {module_path}")

    # Build schema class source
    fields = fields or []
    schema_lines = ["from pydantic import BaseModel, Field", "", f"class {safe.title().replace('_','')}Params(BaseModel):"]
    if not fields:
        schema_lines.append("    pass")
    else:
        for f in fields:
            t = SAFE_TYPE_MAP.get(str(f.get("type", "string")).lower(), "str")
            desc = (f.get("description") or "").replace("\n", " ")
            required = bool(f.get("required", True))
            default = f.get("default")
            if required or default is None:
                schema_lines.append(f"    {f['name']}: {t} = Field(description=\"{desc}\")")
            else:
                # default provided
                if isinstance(default, str):
                    default_repr = repr(default)
                else:
                    default_repr = str(default)
                schema_lines.append(f"    {f['name']}: {t} = Field(default={default_repr}, description=\"{desc}\")")

    params_class_name = f"{safe.title().replace('_','')}Params"

    # Tool function source
    tags_list = ", ".join(repr(tag) for tag in (tags or []))
    body_indented = "\n".join(["    " + line for line in code.splitlines()])
    func_src = f"""
from __future__ import annotations
from typing import Optional, Any

from core.base_tool import tool, ToolError

{os.linesep.join(schema_lines)}

@tool(
    name={safe!r},
    description={description!r},
    parameters_schema={params_class_name},
    tags=[{tags_list}]
)
def {safe}(**kwargs) -> Any:
{body_indented}
"""

    module_path.write_text(func_src, encoding="utf-8")

    # Import the module so the decorator registers the tool
    mod_name = f"core.tools.generated.{safe}"
    try:
        if mod_name in list(importlib.sys.modules.keys()):
            importlib.reload(importlib.import_module(mod_name))
        else:
            importlib.import_module(mod_name)
    except Exception as e:
        raise ToolError(f"Failed to import generated tool: {e}")

    # Verify registration
    if safe not in tool_registry.list_tools():
        # Try discovery as fallback
        try:
            tool_registry.auto_discover_tools('core.tools.generated')
        except Exception:
            pass

    if safe not in tool_registry.list_tools():
        raise ToolError("Tool was created but not registered")

    return {"name": safe, "module": mod_name, "path": str(module_path)}
