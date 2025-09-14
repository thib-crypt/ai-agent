from __future__ import annotations

import urllib.parse
import requests
from bs4 import BeautifulSoup
import time
import json
import random
from typing import List, Dict, Type, Optional, Union
from pydantic import BaseModel, Field, validator
from datetime import datetime, timedelta

from ..base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry


class SearchParams(BaseModel):
    """Parameters for Google search"""
    query: str = Field(description="The search query string")
    num_results: int = Field(
        default=10, 
        ge=1, 
        le=50, 
        description="Number of results to retrieve (1-50)"
    )
    language: str = Field(
        default="en", 
        description="Search language (e.g., 'en', 'fr', 'es')"
    )
    country: str = Field(
        default="us", 
        description="Country code for localized results (e.g., 'us', 'fr', 'uk')"
    )
    time_range: Optional[str] = Field(
        default=None,
        description="Time filter: 'day', 'week', 'month', 'year' or None for any time"
    )
    site_filter: Optional[str] = Field(
        default=None,
        description="Restrict search to specific site (e.g., 'reddit.com', 'stackoverflow.com')"
    )
    exclude_sites: Optional[List[str]] = Field(
        default=None,
        description="List of sites to exclude from results"
    )
    safe_search: bool = Field(
        default=True,
        description="Enable safe search filtering"
    )
    include_images: bool = Field(
        default=False,
        description="Include image results if available"
    )
    user_agent_rotation: bool = Field(
        default=True,
        description="Rotate user agents to avoid detection"
    )

    @validator('time_range')
    def validate_time_range(cls, v):
        if v and v not in ['day', 'week', 'month', 'year']:
            raise ValueError("time_range must be one of: 'day', 'week', 'month', 'year' or None")
        return v


class GoogleSearchTool(BaseTool):
    """
    Advanced Google Search Tool with anti-detection features and comprehensive result extraction.
    
    Features:
    - Multiple user agent rotation
    - Request delays and randomization
    - Advanced result parsing
    - Error handling and retry logic
    - Support for various search filters
    - Image result extraction
    - Localization support
    """
    
    name = "google_search"
    description = """Advanced Google web search with anti-detection features. 
    Extracts comprehensive results including titles, links, snippets, and metadata.
    Supports time filtering, site restrictions, localization, and safe search.
    Includes retry logic and rate limiting to avoid blocking."""
    tags = ["web", "search", "google", "research"]
    author = "AI Agent Library"
    version = "2.0.0"

    def __init__(self, config_override: Optional[Dict] = None):
        super().__init__(config_override)
        
        # User agents pool for rotation
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/121.0.0.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
        ]
        
        # Session for connection reuse
        self.session = requests.Session()
        
        # Rate limiting
        self.last_request_time = 0
        self.min_delay = 1.0  # Minimum delay between requests
        self.max_delay = 3.0  # Maximum delay between requests

    def get_parameters_schema(self) -> Type[BaseModel]:
        return SearchParams

    def _get_random_headers(self, user_agent_rotation: bool = True) -> Dict[str, str]:
        """Generate randomized headers to avoid detection"""
        user_agent = random.choice(self.user_agents) if user_agent_rotation else self.user_agents[0]
        
        return {
            'User-Agent': user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9,fr;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0'
        }

    def _build_search_url(self, params: SearchParams) -> str:
        """Build Google search URL with all parameters"""
        base_url = "https://www.google.com/search"
        
        # Base query parameters
        url_params = {
            'q': params.query,
            'num': min(params.num_results, 50),  # Google's max
            'hl': params.language,
            'gl': params.country
        }
        
        # Add site filter
        if params.site_filter:
            url_params['q'] += f' site:{params.site_filter}'
        
        # Add site exclusions
        if params.exclude_sites:
            for site in params.exclude_sites:
                url_params['q'] += f' -site:{site}'
        
        # Time range filter
        if params.time_range:
            time_filters = {
                'day': 'qdr:d',
                'week': 'qdr:w', 
                'month': 'qdr:m',
                'year': 'qdr:y'
            }
            url_params['tbs'] = time_filters[params.time_range]
        
        # Safe search
        if params.safe_search:
            url_params['safe'] = 'active'
        
        return f"{base_url}?{urllib.parse.urlencode(url_params)}"

    def _rate_limit(self):
        """Implement rate limiting to avoid being blocked"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.min_delay:
            delay = random.uniform(self.min_delay, self.max_delay)
            time.sleep(delay)
        
        self.last_request_time = time.time()

    def _extract_search_results(self, soup: BeautifulSoup, include_images: bool = False) -> List[Dict[str, Union[str, List[str]]]]:
        """Extract search results from Google's HTML"""
        results = []
        
        # Main search results
        search_containers = soup.find_all(['div'], class_=['g', 'Gx5Zad fP1Qef xpd EtOod pkphOe'])
        
        for container in search_containers:
            try:
                result = self._extract_single_result(container)
                if result and result.get('title') and result.get('link'):
                    results.append(result)
            except Exception as e:
                # Skip problematic results but continue processing
                continue
        
        # Image results if requested
        if include_images:
            try:
                image_results = self._extract_image_results(soup)
                if image_results:
                    results.extend(image_results)
            except Exception:
                pass  # Images are optional
        
        return results

    def _extract_single_result(self, container) -> Optional[Dict[str, Union[str, List[str]]]]:
        """Extract a single search result"""
        result = {}
        
        # Title extraction - multiple selectors for robustness
        title_selectors = ['h3', '.LC20lb', '.DKV0Md', '[role="heading"]']
        title_elem = None
        for selector in title_selectors:
            title_elem = container.select_one(selector)
            if title_elem:
                break
        
        if not title_elem:
            return None
            
        result['title'] = title_elem.get_text().strip()
        
        # Link extraction
        link_elem = container.find('a')
        if not link_elem or not link_elem.get('href'):
            return None
            
        link = link_elem.get('href')
        # Clean up Google redirect URLs
        if link.startswith('/url?q='):
            link = urllib.parse.unquote(link.split('&')[0][7:])
        result['link'] = link
        
        # Snippet extraction - multiple approaches
        snippet = self._extract_snippet(container)
        result['snippet'] = snippet
        
        # Additional metadata
        result.update(self._extract_metadata(container))
        
        return result

    def _extract_snippet(self, container) -> str:
        """Extract snippet/description with fallback methods"""
        snippet_selectors = [
            '.VwiC3b',           # Common snippet class
            '.s3v9rd',           # Alternative snippet class  
            '.aCOpRe',           # Another snippet class
            '.yXK7lf',           # Featured snippet
            '.hgKElc',           # Rich snippet
            '.st'                # Classic snippet class
        ]
        
        for selector in snippet_selectors:
            snippet_elem = container.select_one(selector)
            if snippet_elem:
                snippet = snippet_elem.get_text().strip()
                if len(snippet) > 10:  # Ensure it's substantial
                    return snippet
        
        # Fallback: get any text content
        all_text = container.get_text()
        if len(all_text) > 50:
            # Try to extract a reasonable snippet
            sentences = all_text.split('.')
            for sentence in sentences:
                if 20 < len(sentence.strip()) < 300:
                    return sentence.strip() + '.'
        
        return ''

    def _extract_metadata(self, container) -> Dict[str, Union[str, List[str]]]:
        """Extract additional metadata from search result"""
        metadata = {}
        
        # Extract publication date if available
        date_elem = container.select_one('.f, .LEwnzc')
        if date_elem:
            metadata['date'] = date_elem.get_text().strip()
        
        # Extract rich snippets data
        rich_snippets = container.select('.Z0LcW, .fl, .f')
        if rich_snippets:
            metadata['rich_info'] = [elem.get_text().strip() for elem in rich_snippets[:3]]
        
        # Extract breadcrumbs
        breadcrumb_elem = container.select_one('.YS7sSf, .dURPMd')
        if breadcrumb_elem:
            metadata['breadcrumb'] = breadcrumb_elem.get_text().strip()
        
        return metadata

    def _extract_image_results(self, soup: BeautifulSoup) -> List[Dict[str, str]]:
        """Extract image results if present"""
        image_results = []
        
        # Look for image containers
        image_containers = soup.select('.isv-r, .rg_i')
        
        for img_container in image_containers[:5]:  # Limit to 5 images
            try:
                img_elem = img_container.find('img')
                if img_elem and img_elem.get('src'):
                    image_results.append({
                        'type': 'image',
                        'title': img_elem.get('alt', ''),
                        'link': img_elem.get('src'),
                        'snippet': 'Image result'
                    })
            except Exception:
                continue
                
        return image_results

    def _make_request_with_retry(self, url: str, headers: Dict[str, str], max_retries: int = 3) -> requests.Response:
        """Make HTTP request with retry logic"""
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                self._rate_limit()
                
                response = self.session.get(
                    url, 
                    headers=headers, 
                    timeout=15,
                    allow_redirects=True
                )
                
                # Check for CAPTCHA or blocking
                if 'captcha' in response.text.lower() or response.status_code == 429:
                    if attempt < max_retries - 1:
                        # Exponential backoff
                        delay = (2 ** attempt) + random.uniform(1, 3)
                        time.sleep(delay)
                        continue
                    else:
                        raise ToolError("Google is showing CAPTCHA or rate limiting. Please try again later.")
                
                response.raise_for_status()
                return response
                
            except requests.RequestException as e:
                last_exception = e
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(2, 5))
                    continue
        
        raise ToolError(f"HTTP request failed after {max_retries} attempts: {last_exception}")

    def execute(self, **kwargs) -> ToolResult:
        """
        Execute Google search with advanced features.
        
        Args:
            query: Search query string
            num_results: Number of results (1-50)
            language: Language code (e.g., 'en', 'fr')
            country: Country code (e.g., 'us', 'fr')
            time_range: Time filter ('day', 'week', 'month', 'year')
            site_filter: Restrict to specific site
            exclude_sites: Sites to exclude
            safe_search: Enable safe search
            include_images: Include image results
            user_agent_rotation: Rotate user agents
            
        Returns:
            ToolResult with structured search results and metadata
        """
        params = SearchParams(**kwargs)
        
        try:
            # Build search URL
            search_url = self._build_search_url(params)
            
            # Get headers
            headers = self._get_random_headers(params.user_agent_rotation)
            
            # Make request
            response = self._make_request_with_retry(search_url, headers)
            
            # Parse results
            soup = BeautifulSoup(response.text, 'html.parser')
            results = self._extract_search_results(soup, params.include_images)
            
            if not results:
                # Try alternative parsing if no results found
                return ToolResult(
                    status=ToolStatus.ERROR,
                    error="No search results could be extracted. Google may have changed its structure or is blocking requests.",
                    metadata={'search_url': search_url}
                )
            
            # Limit results to requested number
            results = results[:params.num_results]
            
            # Prepare response data
            response_data = {
                'query': params.query,
                'search_url': search_url,
                'requested_results': params.num_results,
                'actual_results': len(results),
                'results': results,
                'search_metadata': {
                    'language': params.language,
                    'country': params.country,
                    'time_range': params.time_range,
                    'safe_search': params.safe_search,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=response_data,
                metadata={
                    'user_agent_used': headers['User-Agent'],
                    'response_size': len(response.text)
                }
            )
            
        except ToolError:
            raise  # Re-raise tool errors
        except Exception as e:
            raise ToolError(f"Unexpected error during Google search: {str(e)}")

    def __del__(self):
        """Cleanup session on destruction"""
        if hasattr(self, 'session'):
            self.session.close()


# Auto-register the tool
tool_registry.register(GoogleSearchTool)


if __name__ == "__main__":
    # Comprehensive test
    tool = GoogleSearchTool()
    
    test_cases = [
        {
            "query": "python machine learning tutorial",
            "num_results": 5,
            "description": "Basic search"
        },
        {
            "query": "climate change",
            "num_results": 3,
            "time_range": "week",
            "safe_search": True,
            "description": "Recent results with safe search"
        },
        {
            "query": "javascript frameworks",
            "site_filter": "stackoverflow.com",
            "num_results": 3,
            "description": "Site-specific search"
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n=== Test {i}: {test_case.pop('description')} ===")
        
        try:
            result = tool.safe_execute(**test_case)
            
            if result.status == ToolStatus.SUCCESS:
                data = result.data
                print(f"✓ Success! Found {data['actual_results']} results for '{data['query']}'")
                
                for j, res in enumerate(data['results'][:2], 1):
                    print(f"  {j}. {res['title']}")
                    print(f"     {res['link']}")
                    if res['snippet']:
                        print(f"     {res['snippet'][:100]}...")
                    print()
                    
            else:
                print(f"✗ Error: {result.error}")
                
        except Exception as e:
            print(f"✗ Test failed: {e}")
            
    print("\n=== Tool Help ===")
    print(tool.get_help())