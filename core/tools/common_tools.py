from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from ..base_tool import tool, ToolError


# ---- Date & Time ----

class DateTimeNowParams(BaseModel):
    format: Optional[str] = Field(
        default="iso",
        description="Format of output: 'iso', 'timestamp', 'human' or a Python strftime pattern",
    )


@tool(
    name="datetime_now",
    description="Get the current date and time in the requested format.",
    tags=["datetime", "utility"],
)
def datetime_now_tool(format: Optional[str] = "iso") -> dict:
    now = datetime.now()
    if format == "iso":
        return {"iso": now.isoformat()}
    if format == "timestamp":
        return {"timestamp": time.time()}
    if format == "human":
        return {"human": now.strftime("%A %d %B %Y %H:%M:%S")}
    try:
        return {"formatted": now.strftime(format or "%Y-%m-%d %H:%M:%S")}
    except Exception:
        return {"iso": now.isoformat()}


# ---- File Read/Write ----

class FileWriteParams(BaseModel):
    path: str = Field(description="Absolute or relative file path to write")
    content: str = Field(description="Text content to write")
    overwrite: bool = Field(default=True, description="Whether to overwrite if file exists")
    mkdirs: bool = Field(default=True, description="Create parent directories if missing")
    encoding: str = Field(default="utf-8", description="Text encoding to use")


@tool(
    name="file_write",
    description="Write text content to a file.",
    tags=["file", "io"],
)
def file_write_tool(path: str, content: str, overwrite: bool = True, mkdirs: bool = True, encoding: str = "utf-8") -> dict:
    target = Path(path).expanduser().resolve()
    if target.exists() and not overwrite:
        raise ToolError(f"File already exists and overwrite=False: {target}")
    if mkdirs:
        target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding=encoding, errors="replace") as f:
        written = f.write(content)
    return {"path": str(target), "bytes_written": written}


class FileReadParams(BaseModel):
    path: str = Field(description="Absolute or relative file path to read")
    encoding: str = Field(default="utf-8", description="Text encoding to use")
    max_chars: Optional[int] = Field(default=None, description="Optional cap on returned characters")


@tool(
    name="file_read",
    description="Read a text file and return its content (optionally truncated).",
    tags=["file", "io"],
)
def file_read_tool(path: str, encoding: str = "utf-8", max_chars: Optional[int] = None) -> dict:
    target = Path(path).expanduser().resolve()
    if not target.exists():
        raise ToolError(f"File not found: {target}")
    content = target.read_text(encoding=encoding, errors="replace")
    if max_chars is not None and max_chars >= 0:
        content = content[:max_chars]
    return {"path": str(target), "content": content, "length": len(content)}


# ---- PDF Create ----

class PdfCreateParams(BaseModel):
    path: str = Field(description="Output PDF path")
    content: str = Field(description="Text content to include in the PDF")
    title: Optional[str] = Field(default=None, description="Optional document title")
    font: str = Field(default="Arial", description="Font name (must be supported by FPDF)")
    size: int = Field(default=12, description="Font size")
    orientation: str = Field(default="P", description="Page orientation 'P' or 'L'")


@tool(
    name="pdf_create",
    description="Create a simple PDF file from text content.",
    tags=["pdf", "file", "io"],
)
def pdf_create_tool(path: str, content: str, title: Optional[str] = None, font: str = "Arial", size: int = 12, orientation: str = "P") -> dict:
    try:
        from fpdf import FPDF
    except Exception as e:
        raise ToolError(f"fpdf2 is required for pdf_create: {e}")

    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    pdf = FPDF(orientation=orientation, unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font(font, size=size)

    if title:
        pdf.set_title(title)
        pdf.set_font(font, style="B", size=size + 2)
        pdf.multi_cell(0, 10, title)
        pdf.ln(2)
        pdf.set_font(font, size=size)

    # Basic wrapping
    for line in content.splitlines() or [content]:
        pdf.multi_cell(0, 8, line)

    pdf.output(str(target))
    return {"path": str(target), "size_bytes": os.path.getsize(target)}
