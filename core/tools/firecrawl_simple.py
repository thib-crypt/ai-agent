from __future__ import annotations

import os
import time
import logging
from typing import Dict, List, Any, Optional

from pydantic import BaseModel, Field

from ..base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry

logger = logging.getLogger(__name__)


class ScrapeParams(BaseModel):
    url: str = Field(description="URL to scrape")
    formats: List[str] = Field(default_factory=lambda: ["markdown"], description="Formats: markdown, html, json, screenshot")
    only_main_content: bool = Field(default=True)
    mobile: bool = Field(default=False)
    wait_for: Optional[int] = Field(default=None, description="Wait time (ms)")
    extract_schema: Optional[Dict[str, Any]] = Field(default=None)
    extract_prompt: Optional[str] = Field(default=None)


class SearchParams(BaseModel):
    query: str = Field(description="Search query")
    limit: int = Field(default=10)
    sources: Optional[List[str]] = Field(default=None, description="web, news, images, github, research")
    scrape_results: bool = Field(default=False)
    location: Optional[str] = Field(default=None)
    time_filter: Optional[str] = Field(default=None, description="qdr:d, qdr:w, qdr:m")


class CrawlParams(BaseModel):
    url: str = Field(description="Base URL to crawl")
    limit: int = Field(default=50)
    max_depth: int = Field(default=3)
    include_paths: Optional[List[str]] = Field(default=None)
    exclude_paths: Optional[List[str]] = Field(default=None)
    formats: List[str] = Field(default_factory=lambda: ["markdown"]) 


def _get_firecrawl(api_key: Optional[str] = None):
    try:
        from firecrawl import Firecrawl
    except Exception as e:
        raise ToolError(f"firecrawl package is required: {e}")
    key = api_key or os.getenv("FIRECRAWL_API_KEY") or os.getenv("FIRECRAWL_API_TOKEN")
    if not key:
        raise ToolError("Firecrawl API key missing. Set FIRECRAWL_API_KEY environment variable or configure tool params.")
    return Firecrawl(api_key=key)


class FirecrawlScrapeTool(BaseTool):
    name = "firecrawl_scrape"
    description = "Scrape a web page with optional structured extraction (Firecrawl)"
    tags = ["web", "scrape", "firecrawl"]

    def get_parameters_schema(self):
        return ScrapeParams

    def execute(self, **kwargs) -> ToolResult:
        api_key = self.effective_config.get("firecrawl_api_key")
        fc = _get_firecrawl(api_key)

        # Build scrape options
        formats = kwargs.get("formats") or ["markdown"]
        extract_schema = kwargs.get("extract_schema")
        extract_prompt = kwargs.get("extract_prompt")

        if extract_schema or extract_prompt:
            fmt = {"type": "json"}
            if extract_schema:
                fmt["schema"] = extract_schema
            if extract_prompt:
                fmt["prompt"] = extract_prompt
            formats = [fmt]

        scrape_options: Dict[str, Any] = {
            "formats": formats,
            "only_main_content": kwargs.get("only_main_content", True),
            "mobile": kwargs.get("mobile", False),
        }
        if kwargs.get("wait_for") is not None:
            scrape_options["wait_for"] = kwargs["wait_for"]

        try:
            result = fc.scrape(kwargs["url"], **scrape_options)
            data: Dict[str, Any] = {"url": kwargs["url"], "formats": {}, "links": getattr(result, "links", None)}
            for attr in ("markdown", "html", "json", "screenshot"):
                val = getattr(result, attr, None)
                if val:
                    data["formats"][attr] = val
            return ToolResult(status=ToolStatus.SUCCESS, data=data)
        except Exception as e:
            raise ToolError(f"Scrape failed: {e}")


class FirecrawlSearchTool(BaseTool):
    name = "firecrawl_search"
    description = "Web search via Firecrawl with optional scraping of results"
    tags = ["web", "search", "firecrawl"]

    def get_parameters_schema(self):
        return SearchParams

    def execute(self, **kwargs) -> ToolResult:
        api_key = self.effective_config.get("firecrawl_api_key")
        fc = _get_firecrawl(api_key)
        params: Dict[str, Any] = {"query": kwargs["query"], "limit": kwargs.get("limit", 10)}
        if kwargs.get("sources"):
            params["sources"] = kwargs["sources"]
        if kwargs.get("location"):
            params["location"] = kwargs["location"]
        if kwargs.get("time_filter"):
            params["tbs"] = kwargs["time_filter"]
        if kwargs.get("scrape_results"):
            params["scrape_options"] = {"formats": ["markdown", "links"]}
        try:
            results = fc.search(**params)
            items: List[Dict[str, Any]] = []
            for item in getattr(results, "web", []) or []:
                entry = {
                    "title": getattr(item, "title", ""),
                    "url": getattr(item, "url", ""),
                    "description": getattr(item, "description", ""),
                }
                if hasattr(item, "markdown"):
                    entry["content"] = item.markdown
                if hasattr(item, "links"):
                    entry["links"] = item.links
                items.append(entry)
            return ToolResult(status=ToolStatus.SUCCESS, data={"query": kwargs["query"], "results": items})
        except Exception as e:
            raise ToolError(f"Search failed: {e}")


class FirecrawlCrawlTool(BaseTool):
    name = "firecrawl_crawl"
    description = "Crawl a site and return pages with optional scraped content"
    tags = ["web", "crawl", "firecrawl"]

    def get_parameters_schema(self):
        return CrawlParams

    def execute(self, **kwargs) -> ToolResult:
        api_key = self.effective_config.get("firecrawl_api_key")
        fc = _get_firecrawl(api_key)
        try:
            crawl_kwargs: Dict[str, Any] = {
                "url": kwargs["url"],
                "limit": kwargs.get("limit", 50),
                "max_discovery_depth": kwargs.get("max_depth", 3),
                "scrape_options": {"formats": kwargs.get("formats") or ["markdown"]},
            }
            if kwargs.get("include_paths"):
                crawl_kwargs["include_paths"] = kwargs["include_paths"]
            if kwargs.get("exclude_paths"):
                crawl_kwargs["exclude_paths"] = kwargs["exclude_paths"]
            result = fc.crawl(**crawl_kwargs)
            pages: List[Dict[str, Any]] = []
            for page in getattr(result, "data", []) or []:
                item = {
                    "url": getattr(page, "url", ""),
                    "title": getattr(page, "title", ""),
                    "description": getattr(page, "description", ""),
                }
                if hasattr(page, "markdown"):
                    item["content"] = page.markdown
                if hasattr(page, "links"):
                    item["links"] = page.links
                pages.append(item)
            return ToolResult(status=ToolStatus.SUCCESS, data={"base_url": kwargs["url"], "pages": pages})
        except Exception as e:
            raise ToolError(f"Crawl failed: {e}")


# Register tools
tool_registry.register(FirecrawlScrapeTool)
tool_registry.register(FirecrawlSearchTool)
tool_registry.register(FirecrawlCrawlTool)
