from __future__ import annotations

import urllib.parse
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Type
from pydantic import BaseModel, Field

from ..base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry


class SearchParams(BaseModel):
    query: str = Field(description="The search query string")
    num_results: int = Field(default=10, ge=1, le=20, description="Number of results to retrieve (max 20)")


class BingSearchTool(BaseTool):
    name = "bing_search"
    description = """Perform a simple Bing web search and extract top results including titles, links, and snippets.
    Note: Bing may block automated requests. This tool includes basic headers to mimic a browser but may fail due to rate limiting.
    Returns up to the requested number of results in a structured format."""
    tags = ["web", "search", "bing"]
    author = "AI Agent Library"
    version = "1.0.0"

    def get_parameters_schema(self) -> Type[BaseModel]:
        return SearchParams

    def execute(self, **kwargs) -> ToolResult:
        query = kwargs["query"]
        num_results = kwargs.get("num_results", 10)
        """
        Execute Bing search.
        
        Example:
        >>> tool = BingSearchTool()
        >>> result = tool.execute(query="python programming tutorial")
        >>> print(result.data['results'][0]['title'])
        """
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }

        url = f"https://www.bing.com/search?q={urllib.parse.quote(query)}&count={num_results}"

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
        except requests.RequestException as e:
            raise ToolError(f"HTTP request to Bing failed: {str(e)}. Possible network issue or blocking.")

        soup = BeautifulSoup(response.text, 'html.parser')

        results: List[Dict[str, str]] = []
        search_results = soup.find_all('li', class_='b_algo')

        for result in search_results[:num_results]:
            title_elem = result.find('h2')  # type: ignore
            if title_elem:
                a_elem = title_elem.find('a')  # type: ignore
                title = a_elem.get_text() if a_elem else ''  # type: ignore
                link = str(a_elem.get('href', '')) if a_elem else ''  # type: ignore
            else:
                title = ''
                link = ''

            snippet_elem = result.find('p')  # type: ignore
            snippet = str(snippet_elem.get_text().strip()) if snippet_elem else ''  # type: ignore

            if title and link:
                results.append({
                    "title": title,
                    "link": link,
                    "snippet": snippet
                })

        if not results:
            raise ToolError("No results could be extracted. Bing may be blocking the request or the page structure changed.")

        return ToolResult(
            status=ToolStatus.SUCCESS,
            data={
                "query": query,
                "requested_results": num_results,
                "actual_results": len(results),
                "results": results
            }
        )


# Auto-register the tool
tool_registry.register(BingSearchTool)


if __name__ == "__main__":
    # Simple test
    tool = BingSearchTool()
    try:
        result = tool.safe_execute(query="test search query")
        if result.status == ToolStatus.SUCCESS:
            print("Success! Found {} results for '{}'".format(len(result.data['results']), result.data['query']))
            for r in result.data['results'][:3]:
                print(f"- {r['title']}: {r['link']}")
        else:
            print(f"Error: {result.error}")
    except Exception as e:
        print(f"Test failed: {e}")