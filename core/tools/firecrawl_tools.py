"""
Firecrawl Tools Collection for AI Agent
Advanced web scraping, crawling, search and analysis tools
"""
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from pydantic import BaseModel, Field
from firecrawl import Firecrawl, AsyncFirecrawl

from .base_tool import BaseTool, ToolResult, ToolStatus, ToolError, tool_registry

logger = logging.getLogger(__name__)


# Pydantic schemas for parameters
class ScrapeParameters(BaseModel):
    url: str = Field(description="URL to scrape")
    formats: List[str] = Field(default=["markdown"], description="Output formats: markdown, html, screenshot, json")
    only_main_content: bool = Field(default=True, description="Extract only main content")
    wait_for: int = Field(default=0, description="Wait time in milliseconds")
    mobile: bool = Field(default=False, description="Use mobile viewport")
    remove_tags: Optional[List[str]] = Field(default=None, description="HTML tags to remove")
    include_tags: Optional[List[str]] = Field(default=None, description="HTML tags to include")
    extract_schema: Optional[Dict[str, Any]] = Field(default=None, description="JSON schema for structured extraction")
    extract_prompt: Optional[str] = Field(default=None, description="Natural language prompt for extraction")


class WebSearchParameters(BaseModel):
    query: str = Field(description="Search query")
    limit: int = Field(default=10, description="Number of results to return")
    sources: Optional[List[str]] = Field(default=None, description="Sources to search: web, news, images, github, research")
    scrape_results: bool = Field(default=False, description="Whether to scrape the search results")
    location: Optional[str] = Field(default=None, description="Geographic location for search")
    time_filter: Optional[str] = Field(default=None, description="Time filter: qdr:d (day), qdr:w (week), qdr:m (month)")


class SiteCrawlParameters(BaseModel):
    url: str = Field(description="Base URL to crawl")
    limit: int = Field(default=50, description="Maximum number of pages to crawl")
    include_paths: Optional[List[str]] = Field(default=None, description="Paths to include (glob patterns)")
    exclude_paths: Optional[List[str]] = Field(default=None, description="Paths to exclude (glob patterns)")
    max_depth: int = Field(default=3, description="Maximum crawling depth")
    formats: List[str] = Field(default=["markdown"], description="Output formats")
    async_crawl: bool = Field(default=False, description="Use async crawling")
    wait_for_completion: bool = Field(default=True, description="Wait for crawl completion")


class CompetitorAnalysisParameters(BaseModel):
    company_urls: List[str] = Field(description="List of competitor website URLs")
    analysis_focus: List[str] = Field(default=["pricing", "features", "about"], description="Areas to focus analysis on")
    include_products: bool = Field(default=True, description="Include product information")
    include_pricing: bool = Field(default=True, description="Include pricing information")
    include_contact: bool = Field(default=True, description="Include contact information")


class NewsAnalysisParameters(BaseModel):
    topic: str = Field(description="Topic or keyword to search for news")
    days_back: int = Field(default=7, description="Number of days back to search")
    sources_limit: int = Field(default=20, description="Maximum number of news sources to analyze")
    sentiment_analysis: bool = Field(default=True, description="Perform sentiment analysis")
    summary_length: str = Field(default="medium", description="Summary length: short, medium, long")


class MarketResearchParameters(BaseModel):
    industry: str = Field(description="Industry to research")
    company_list: Optional[List[str]] = Field(default=None, description="Specific companies to research")
    research_areas: List[str] = Field(default=["market_size", "trends", "key_players"], description="Areas to research")
    include_financial_data: bool = Field(default=False, description="Include financial data if available")
    geographic_focus: Optional[str] = Field(default=None, description="Geographic focus for research")


# Firecrawl Web Scraper Tool
class FirecrawlScrapeTool(BaseTool):
    name = "firecrawl_scrape"
    description = "Advanced web scraping tool using Firecrawl with support for structured data extraction"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["web", "scraping", "extraction"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return MarketResearchParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            industry = kwargs["industry"]
            research_areas = kwargs.get("research_areas", ["market_size", "trends", "key_players"])
            company_list = kwargs.get("company_list")
            geographic_focus = kwargs.get("geographic_focus")
            
            research_data = {
                "industry": industry,
                "research_date": time.time(),
                "geographic_focus": geographic_focus,
                "research_areas": research_areas
            }

            # Market size and trends research
            if "market_size" in research_areas or "trends" in research_areas:
                market_query = f"{industry} market size trends analysis"
                if geographic_focus:
                    market_query += f" {geographic_focus}"
                
                market_results = self.firecrawl.search(
                    query=market_query,
                    sources=["web", "research"],
                    limit=15,
                    scrape_options={"formats": ["markdown"]}
                )
                
                market_info = []
                if hasattr(market_results, 'web') and market_results.web:
                    for result in market_results.web:
                        market_info.append({
                            "title": getattr(result, 'title', ''),
                            "url": getattr(result, 'url', ''),
                            "content": getattr(result, 'markdown', ''),
                            "description": getattr(result, 'description', '')
                        })
                
                research_data["market_analysis"] = {
                    "sources_found": len(market_info),
                    "sources": market_info,
                    "key_insights": self._extract_market_insights(market_info, industry)
                }

            # Key players research
            if "key_players" in research_areas:
                if company_list:
                    # Research specific companies
                    companies_data = []
                    for company in company_list[:10]:  # Limit to 10 companies
                        try:
                            company_info = self._research_company(company, industry)
                            companies_data.append(company_info)
                        except Exception as e:
                            logger.warning(f"Could not research company {company}: {e}")
                            companies_data.append({
                                "company": company,
                                "error": str(e)
                            })
                    
                    research_data["companies"] = companies_data
                else:
                    # Search for key players in the industry
                    players_query = f"top companies {industry} key players market leaders"
                    if geographic_focus:
                        players_query += f" {geographic_focus}"
                    
                    players_results = self.firecrawl.search(
                        query=players_query,
                        limit=10,
                        scrape_options={"formats": ["markdown"]}
                    )
                    
                    key_players = []
                    if hasattr(players_results, 'web') and players_results.web:
                        for result in players_results.web:
                            key_players.append({
                                "title": getattr(result, 'title', ''),
                                "url": getattr(result, 'url', ''),
                                "content": getattr(result, 'markdown', ''),
                                "description": getattr(result, 'description', '')
                            })
                    
                    research_data["key_players"] = {
                        "sources_found": len(key_players),
                        "sources": key_players,
                        "identified_companies": self._extract_company_names(key_players)
                    }

            # Industry news and recent developments
            news_query = f"{industry} news recent developments"
            if geographic_focus:
                news_query += f" {geographic_focus}"
            
            news_results = self.firecrawl.search(
                query=news_query,
                sources=["news"],
                tbs="qdr:m",  # Last month
                limit=10,
                scrape_options={"formats": ["markdown"]}
            )
            
            recent_news = []
            if hasattr(news_results, 'web') and news_results.web:
                for article in news_results.web:
                    recent_news.append({
                        "title": getattr(article, 'title', ''),
                        "url": getattr(article, 'url', ''),
                        "content": getattr(article, 'markdown', ''),
                        "description": getattr(article, 'description', '')
                    })
            
            research_data["recent_developments"] = {
                "articles_found": len(recent_news),
                "articles": recent_news,
                "trending_topics": self._extract_trending_topics(recent_news)
            }

            # Generate comprehensive summary
            research_summary = self._generate_market_research_summary(research_data)
            research_data["executive_summary"] = research_summary

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=research_data,
                metadata={
                    "industry": industry,
                    "research_areas": len(research_areas),
                    "geographic_focus": geographic_focus
                }
            )

        except Exception as e:
            logger.error(f"Market research failed: {e}")
            raise ToolError(f"Failed to perform market research: {e}")

    def _research_company(self, company_name: str, industry: str) -> Dict[str, Any]:
        """Research individual company"""
        try:
            # Search for company information
            company_query = f"{company_name} company profile {industry}"
            
            search_results = self.firecrawl.search(
                query=company_query,
                limit=5,
                scrape_options={
                    "formats": [{
                        "type": "json",
                        "prompt": f"Extract company information for {company_name} including business model, key products, market position, and recent news"
                    }]
                }
            )
            
            company_data = {
                "company_name": company_name,
                "industry": industry,
                "research_date": time.time(),
                "sources": []
            }
            
            if hasattr(search_results, 'web') and search_results.web:
                for result in search_results.web:
                    source_data = {
                        "url": getattr(result, 'url', ''),
                        "title": getattr(result, 'title', ''),
                        "extracted_data": getattr(result, 'json', {}),
                        "description": getattr(result, 'description', '')
                    }
                    company_data["sources"].append(source_data)
            
            # Try to find the company's official website
            try:
                official_site_results = self.firecrawl.search(
                    query=f"{company_name} official website site:{company_name.lower().replace(' ', '')}.com",
                    limit=1
                )
                
                if hasattr(official_site_results, 'web') and official_site_results.web:
                    official_url = official_site_results.web[0].url
                    
                    # Scrape official website
                    official_data = self.firecrawl.scrape(
                        official_url,
                        formats=[{
                            "type": "json",
                            "prompt": "Extract company overview, mission, key products/services, leadership team, and contact information"
                        }]
                    )
                    
                    company_data["official_website"] = {
                        "url": official_url,
                        "data": official_data.json if hasattr(official_data, 'json') else {}
                    }
            except Exception as e:
                logger.debug(f"Could not find official website for {company_name}: {e}")
            
            return company_data
            
        except Exception as e:
            raise ToolError(f"Failed to research company {company_name}: {e}")

    def _extract_market_insights(self, market_sources: List[Dict], industry: str) -> List[str]:
        """Extract key market insights from sources"""
        insights = []
        
        # Simple keyword extraction for market insights
        market_keywords = [
            "market size", "growth rate", "cagr", "revenue", "forecast",
            "trend", "opportunity", "challenge", "driver", "restraint"
        ]
        
        for source in market_sources:
            content = source.get("content", "") + " " + source.get("description", "")
            content_lower = content.lower()
            
            for keyword in market_keywords:
                if keyword in content_lower:
                    # Extract sentence containing the keyword
                    sentences = content.split('.')
                    for sentence in sentences:
                        if keyword in sentence.lower() and len(sentence.strip()) > 20:
                            insights.append(sentence.strip())
                            break
        
        # Remove duplicates and return top insights
        unique_insights = list(dict.fromkeys(insights))
        return unique_insights[:10]

    def _extract_company_names(self, sources: List[Dict]) -> List[str]:
        """Extract company names from sources"""
        companies = set()
        
        # Common indicators of company names
        company_indicators = ["Inc", "Corp", "Ltd", "LLC", "Company", "Group", "Holdings"]
        
        for source in sources:
            content = source.get("content", "") + " " + source.get("title", "")
            words = content.split()
            
            for i, word in enumerate(words):
                # Look for capitalized words followed by company indicators
                if any(indicator in word for indicator in company_indicators):
                    # Try to capture the company name (previous 1-2 words + current word)
                    if i > 0:
                        potential_company = " ".join(words[max(0, i-2):i+1])
                        if len(potential_company) < 50:  # Reasonable company name length
                            companies.add(potential_company.strip())
        
        return list(companies)[:15]  # Return top 15

    def _extract_trending_topics(self, articles: List[Dict]) -> List[Dict[str, Any]]:
        """Extract trending topics from recent news"""
        if not articles:
            return []
        
        # Combine all article content
        all_content = " ".join([
            article.get("title", "") + " " + article.get("description", "")
            for article in articles
        ]).lower()
        
        # Simple keyword extraction
        stop_words = {
            "the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by",
            "is", "are", "was", "were", "a", "an", "this", "that", "these", "those",
            "will", "would", "could", "should", "may", "might", "can", "said", "says"
        }
        
        words = [
            word.strip(".,!?:;\"'()[]{}") 
            for word in all_content.split() 
            if len(word) > 3 and word not in stop_words
        ]
        
        word_freq = {}
        for word in words:
            word_freq[word] = word_freq.get(word, 0) + 1
        
        # Get top trending topics
        trending = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return [
            {"topic": topic, "mentions": count, "relevance": round(count/len(articles), 2)}
            for topic, count in trending
        ]

    def _generate_market_research_summary(self, research_data: Dict) -> str:
        """Generate executive summary of market research"""
        industry = research_data.get("industry", "Unknown")
        geographic_focus = research_data.get("geographic_focus", "Global")
        
        summary_parts = [
            f"Market Research Summary: {industry} Industry ({geographic_focus})",
            f"Research conducted on {time.strftime('%Y-%m-%d', time.localtime(research_data.get('research_date', time.time())))}"
        ]
        
        # Market analysis summary
        if "market_analysis" in research_data:
            market_data = research_data["market_analysis"]
            sources_count = market_data.get("sources_found", 0)
            insights_count = len(market_data.get("key_insights", []))
            summary_parts.append(f"Market Analysis: {sources_count} sources analyzed, {insights_count} key insights identified")
        
        # Key players summary
        if "key_players" in research_data:
            players_data = research_data["key_players"]
            companies_found = len(players_data.get("identified_companies", []))
            summary_parts.append(f"Key Players: {companies_found} companies identified in the market")
        elif "companies" in research_data:
            companies_data = research_data["companies"]
            companies_researched = len([c for c in companies_data if "error" not in c])
            summary_parts.append(f"Company Analysis: {companies_researched} companies researched in detail")
        
        # Recent developments summary
        if "recent_developments" in research_data:
            news_data = research_data["recent_developments"]
            articles_count = news_data.get("articles_found", 0)
            trending_count = len(news_data.get("trending_topics", []))
            summary_parts.append(f"Recent Developments: {articles_count} news articles analyzed, {trending_count} trending topics identified")
        
        return "\n".join(summary_parts)


# Site Mapper Tool
class FirecrawlSiteMapTool(BaseTool):
    name = "firecrawl_sitemap"
    description = "Generate comprehensive site maps and analyze website structure"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["web", "sitemap", "structure", "analysis"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        class SiteMapParameters(BaseModel):
            url: str = Field(description="Website URL to map")
            max_pages: int = Field(default=100, description="Maximum number of pages to discover")
            include_subdomains: bool = Field(default=False, description="Include subdomains in mapping")
            search_filter: Optional[str] = Field(default=None, description="Filter pages by search terms")
            analyze_structure: bool = Field(default=True, description="Analyze site structure and categorize pages")
            
        return SiteMapParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            url = kwargs["url"]
            max_pages = kwargs.get("max_pages", 100)
            include_subdomains = kwargs.get("include_subdomains", False)
            search_filter = kwargs.get("search_filter")
            analyze_structure = kwargs.get("analyze_structure", True)

            # Get site map
            map_params = {
                "url": url,
                "limit": max_pages,
                "include_subdomains": include_subdomains
            }
            
            if search_filter:
                map_params["search"] = search_filter

            site_map = self.firecrawl.map(**map_params)
            
            pages = site_map.links if hasattr(site_map, 'links') else []
            
            sitemap_data = {
                "base_url": url,
                "total_pages": len(pages),
                "pages": pages,
                "mapped_at": time.time()
            }

            if analyze_structure and pages:
                # Analyze site structure
                structure_analysis = self._analyze_site_structure(pages, url)
                sitemap_data["structure_analysis"] = structure_analysis

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=sitemap_data,
                metadata={"url": url, "pages_found": len(pages)}
            )

        except Exception as e:
            logger.error(f"Site mapping failed: {e}")
            raise ToolError(f"Failed to map website: {e}")

    def _analyze_site_structure(self, pages: List[str], base_url: str) -> Dict[str, Any]:
        """Analyze website structure"""
        try:
            from urllib.parse import urlparse, urljoin
            
            structure = {
                "depth_analysis": {},
                "page_categories": {},
                "url_patterns": [],
                "estimated_sections": []
            }
            
            # Analyze URL depth and patterns
            for page in pages:
                parsed = urlparse(page)
                path = parsed.path.strip('/')
                
                if not path:
                    depth = 0
                    category = "homepage"
                else:
                    depth = len(path.split('/'))
                    # Categorize by first path segment
                    first_segment = path.split('/')[0]
                    category = first_segment if first_segment else "root"
                
                # Count by depth
                structure["depth_analysis"][depth] = structure["depth_analysis"].get(depth, 0) + 1
                
                # Count by category
                structure["page_categories"][category] = structure["page_categories"].get(category, 0) + 1
            
            # Identify common URL patterns
            path_segments = []
            for page in pages:
                parsed = urlparse(page)
                path = parsed.path.strip('/')
                if path:
                    segments = path.split('/')
                    path_segments.extend(segments)
            
            # Count segment frequency
            segment_freq = {}
            for segment in path_segments:
                if segment and len(segment) > 2:  # Filter very short segments
                    segment_freq[segment] = segment_freq.get(segment, 0) + 1
            
            # Get most common patterns
            common_patterns = sorted(segment_freq.items(), key=lambda x: x[1], reverse=True)[:10]
            structure["url_patterns"] = [
                {"pattern": pattern, "frequency": freq}
                for pattern, freq in common_patterns
            ]
            
            # Estimate main sections
            main_categories = sorted(
                structure["page_categories"].items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:8]
            
            structure["estimated_sections"] = [
                {"section": section, "pages": count}
                for section, count in main_categories
            ]
            
            return structure
            
        except Exception as e:
            logger.warning(f"Structure analysis failed: {e}")
            return {"error": str(e)}


# Register all tools
tool_registry.register(FirecrawlScrapeTool)
tool_registry.register(FirecrawlSearchTool)
tool_registry.register(FirecrawlCrawlTool)
tool_registry.register(FirecrawlCompetitorAnalysisTool)
tool_registry.register(FirecrawlNewsAnalysisTool)
tool_registry.register(FirecrawlMarketResearchTool)
tool_registry.register(FirecrawlSiteMapTool)


# Configuration helper
def configure_firecrawl_tools(api_key: str):
    """Configure all Firecrawl tools with API key"""
    config_override = {"firecrawl_api_key": api_key}
    
    # This would update the global config - adjust based on your config system
    from .config import config
    config.update_tool_config("firecrawl_scrape", config_override)
    config.update_tool_config("firecrawl_search", config_override)
    config.update_tool_config("firecrawl_crawl", config_override)
    config.update_tool_config("firecrawl_competitor_analysis", config_override)
    config.update_tool_config("firecrawl_news_analysis", config_override)
    config.update_tool_config("firecrawl_market_research", config_override)
    config.update_tool_config("firecrawl_sitemap", config_override)
    
    logger.info("Firecrawl tools configured with API key")


# Example usage
if __name__ == "__main__":
    # Example of how to use these tools
    from .tool_manager import tool_manager
    
    # Configure with your API key
    configure_firecrawl_tools("fc-your-api-key-here")
    
    # Example: Scrape a webpage
    scrape_result = tool_manager.execute_tool(
        "firecrawl_scrape",
        {
            "url": "https://example.com",
            "formats": ["markdown", "json"],
            "extract_prompt": "Extract the main heading and description"
        }
    )
    print("Scrape result:", scrape_result.data)
    
    # Example: Search the web
    search_result = tool_manager.execute_tool(
        "firecrawl_search",
        {
            "query": "artificial intelligence trends 2024",
            "limit": 5,
            "scrape_results": True
        }
    )
    print("Search result:", search_result.data)
    
    # Example: Competitor analysis
    competitor_result = tool_manager.execute_tool(
        "firecrawl_competitor_analysis",
        {
            "company_urls": ["https://competitor1.com", "https://competitor2.com"],
            "analysis_focus": ["pricing", "features"],
            "include_pricing": True
        }
    )
    print("Competitor analysis:", competitor_result.data)
    
    # Example: Market research
    market_result = tool_manager.execute_tool(
        "firecrawl_market_research",
        {
            "industry": "artificial intelligence",
            "research_areas": ["market_size", "key_players", "trends"],
            "geographic_focus": "North America"
        }
    )
    print("Market research:", market_result.data)
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return ScrapeParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            # Prepare scrape options
            scrape_options = {
                "formats": kwargs.get("formats", ["markdown"]),
                "only_main_content": kwargs.get("only_main_content", True),
                "mobile": kwargs.get("mobile", False)
            }

            if kwargs.get("wait_for"):
                scrape_options["wait_for"] = kwargs["wait_for"]

            if kwargs.get("remove_tags"):
                scrape_options["remove_tags"] = kwargs["remove_tags"]

            if kwargs.get("include_tags"):
                scrape_options["include_tags"] = kwargs["include_tags"]

            # Handle structured extraction
            if kwargs.get("extract_schema") or kwargs.get("extract_prompt"):
                extract_format = {"type": "json"}
                
                if kwargs.get("extract_schema"):
                    extract_format["schema"] = kwargs["extract_schema"]
                
                if kwargs.get("extract_prompt"):
                    extract_format["prompt"] = kwargs["extract_prompt"]
                
                scrape_options["formats"] = [extract_format]

            # Perform scrape
            result = self.firecrawl.scrape(kwargs["url"], **scrape_options)

            # Prepare response data
            response_data = {
                "url": kwargs["url"],
                "success": True,
                "formats": {}
            }

            if hasattr(result, 'markdown') and result.markdown:
                response_data["formats"]["markdown"] = result.markdown

            if hasattr(result, 'html') and result.html:
                response_data["formats"]["html"] = result.html

            if hasattr(result, 'screenshot') and result.screenshot:
                response_data["formats"]["screenshot"] = result.screenshot

            if hasattr(result, 'json') and result.json:
                response_data["formats"]["json"] = result.json

            if hasattr(result, 'links') and result.links:
                response_data["links"] = result.links

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=response_data,
                metadata={"url": kwargs["url"], "formats": kwargs.get("formats", ["markdown"])}
            )

        except Exception as e:
            logger.error(f"Scrape failed: {e}")
            raise ToolError(f"Failed to scrape URL: {e}")


# Web Search Tool
class FirecrawlSearchTool(BaseTool):
    name = "firecrawl_search"
    description = "Advanced web search with optional content scraping using Firecrawl"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["web", "search", "research"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return WebSearchParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            search_params = {
                "query": kwargs["query"],
                "limit": kwargs.get("limit", 10)
            }

            if kwargs.get("sources"):
                search_params["sources"] = kwargs["sources"]

            if kwargs.get("location"):
                search_params["location"] = kwargs["location"]

            if kwargs.get("time_filter"):
                search_params["tbs"] = kwargs["time_filter"]

            # Add scraping if requested
            if kwargs.get("scrape_results", False):
                search_params["scrape_options"] = {
                    "formats": ["markdown", "links"]
                }

            # Perform search
            results = self.firecrawl.search(**search_params)

            # Format results
            search_results = []
            if hasattr(results, 'web') and results.web:
                for item in results.web:
                    result_item = {
                        "title": getattr(item, 'title', ''),
                        "url": getattr(item, 'url', ''),
                        "description": getattr(item, 'description', ''),
                    }
                    
                    # Add scraped content if available
                    if hasattr(item, 'markdown'):
                        result_item["content"] = item.markdown
                    
                    if hasattr(item, 'links'):
                        result_item["links"] = item.links

                    search_results.append(result_item)

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data={
                    "query": kwargs["query"],
                    "results_count": len(search_results),
                    "results": search_results,
                    "scraped_content": kwargs.get("scrape_results", False)
                },
                metadata={"query": kwargs["query"], "limit": kwargs.get("limit", 10)}
            )

        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise ToolError(f"Failed to perform search: {e}")


# Site Crawler Tool
class FirecrawlCrawlTool(BaseTool):
    name = "firecrawl_crawl"
    description = "Comprehensive website crawling tool with advanced filtering and async support"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["web", "crawling", "sitemap"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return SiteCrawlParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            crawl_params = {
                "url": kwargs["url"],
                "limit": kwargs.get("limit", 50)
            }

            # Add path filtering
            if kwargs.get("include_paths"):
                crawl_params["include_paths"] = kwargs["include_paths"]

            if kwargs.get("exclude_paths"):
                crawl_params["exclude_paths"] = kwargs["exclude_paths"]

            # Add crawling options
            crawl_params["max_discovery_depth"] = kwargs.get("max_depth", 3)
            
            # Scrape options
            scrape_options = {
                "formats": kwargs.get("formats", ["markdown"])
            }
            crawl_params["scrape_options"] = scrape_options

            if kwargs.get("async_crawl", False):
                # Asynchronous crawl
                job = self.firecrawl.start_crawl(**crawl_params)
                
                if kwargs.get("wait_for_completion", True):
                    # Poll for completion
                    max_wait = 300  # 5 minutes max
                    poll_interval = 5
                    waited = 0
                    
                    while waited < max_wait:
                        status = self.firecrawl.get_crawl_status(job.id)
                        
                        if status.status == "completed":
                            break
                        elif status.status == "failed":
                            raise ToolError(f"Crawl failed: {getattr(status, 'error', 'Unknown error')}")
                        
                        time.sleep(poll_interval)
                        waited += poll_interval
                    
                    if waited >= max_wait:
                        raise ToolError("Crawl timeout - taking too long to complete")
                    
                    # Get final results
                    final_status = self.firecrawl.get_crawl_status(job.id)
                    crawl_data = final_status.data if hasattr(final_status, 'data') else []
                else:
                    return ToolResult(
                        status=ToolStatus.SUCCESS,
                        data={
                            "job_id": job.id,
                            "status": "started",
                            "message": "Crawl started asynchronously. Use job_id to check status."
                        }
                    )
            else:
                # Synchronous crawl
                result = self.firecrawl.crawl(**crawl_params)
                crawl_data = result.data if hasattr(result, 'data') else []

            # Process crawl data
            pages = []
            for page in crawl_data:
                page_info = {
                    "url": getattr(page, 'url', ''),
                    "title": getattr(page, 'title', ''),
                    "description": getattr(page, 'description', ''),
                }
                
                if hasattr(page, 'markdown'):
                    page_info["content"] = page.markdown
                
                if hasattr(page, 'links'):
                    page_info["links"] = page.links

                pages.append(page_info)

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data={
                    "base_url": kwargs["url"],
                    "pages_crawled": len(pages),
                    "pages": pages,
                    "crawl_params": crawl_params
                },
                metadata={"url": kwargs["url"], "limit": kwargs.get("limit", 50)}
            )

        except Exception as e:
            logger.error(f"Crawl failed: {e}")
            raise ToolError(f"Failed to crawl website: {e}")


# Competitor Analysis Tool
class FirecrawlCompetitorAnalysisTool(BaseTool):
    name = "firecrawl_competitor_analysis"
    description = "Comprehensive competitor analysis tool using web scraping and structured data extraction"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["business", "analysis", "competitive", "research"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return CompetitorAnalysisParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            company_urls = kwargs["company_urls"]
            analysis_focus = kwargs.get("analysis_focus", ["pricing", "features", "about"])
            
            competitors_data = []
            
            for url in company_urls:
                try:
                    # Define extraction schema based on focus areas
                    extraction_schema = {
                        "type": "object",
                        "properties": {
                            "company_name": {"type": "string"},
                            "description": {"type": "string"},
                            "founded": {"type": "string"},
                            "headquarters": {"type": "string"}
                        }
                    }
                    
                    if "pricing" in analysis_focus:
                        extraction_schema["properties"]["pricing_model"] = {"type": "string"}
                        extraction_schema["properties"]["pricing_tiers"] = {
                            "type": "array",
                            "items": {"type": "object"}
                        }
                    
                    if "features" in analysis_focus:
                        extraction_schema["properties"]["key_features"] = {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                        extraction_schema["properties"]["product_categories"] = {
                            "type": "array", 
                            "items": {"type": "string"}
                        }
                    
                    if kwargs.get("include_contact", True):
                        extraction_schema["properties"]["contact_info"] = {
                            "type": "object",
                            "properties": {
                                "email": {"type": "string"},
                                "phone": {"type": "string"},
                                "address": {"type": "string"}
                            }
                        }

                    # First, get basic company info
                    company_result = self.firecrawl.scrape(
                        url,
                        formats=[{
                            "type": "json",
                            "schema": extraction_schema,
                            "prompt": f"Extract company information focusing on: {', '.join(analysis_focus)}"
                        }]
                    )

                    company_data = {
                        "url": url,
                        "scraped_at": time.time(),
                        "basic_info": company_result.json if hasattr(company_result, 'json') else {},
                    }

                    # If pricing is requested, try to find pricing page
                    if "pricing" in analysis_focus and kwargs.get("include_pricing", True):
                        try:
                            # Search for pricing page
                            pricing_links = self.firecrawl.map(
                                url=url,
                                search="pricing price plans cost",
                                limit=5
                            )
                            
                            if pricing_links.links:
                                pricing_url = pricing_links.links[0]
                                pricing_result = self.firecrawl.scrape(
                                    pricing_url,
                                    formats=[{
                                        "type": "json",
                                        "prompt": "Extract detailed pricing information, plans, and features"
                                    }]
                                )
                                company_data["pricing_details"] = {
                                    "url": pricing_url,
                                    "data": pricing_result.json if hasattr(pricing_result, 'json') else {}
                                }
                        except Exception as e:
                            logger.warning(f"Could not extract pricing for {url}: {e}")

                    # If products are requested, try to find product pages
                    if kwargs.get("include_products", True):
                        try:
                            product_links = self.firecrawl.map(
                                url=url,
                                search="products services solutions",
                                limit=3
                            )
                            
                            products = []
                            for product_url in (product_links.links or [])[:3]:
                                product_result = self.firecrawl.scrape(
                                    product_url,
                                    formats=[{
                                        "type": "json",
                                        "prompt": "Extract product or service information including features and benefits"
                                    }]
                                )
                                products.append({
                                    "url": product_url,
                                    "data": product_result.json if hasattr(product_result, 'json') else {}
                                })
                            
                            company_data["products"] = products
                        except Exception as e:
                            logger.warning(f"Could not extract products for {url}: {e}")

                    competitors_data.append(company_data)

                except Exception as e:
                    logger.error(f"Failed to analyze competitor {url}: {e}")
                    competitors_data.append({
                        "url": url,
                        "error": str(e),
                        "scraped_at": time.time()
                    })

            # Generate analysis summary
            analysis_summary = self._generate_competitor_summary(competitors_data, analysis_focus)

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data={
                    "analysis_date": time.time(),
                    "companies_analyzed": len(company_urls),
                    "analysis_focus": analysis_focus,
                    "competitors": competitors_data,
                    "summary": analysis_summary
                },
                metadata={"companies": len(company_urls), "focus_areas": len(analysis_focus)}
            )

        except Exception as e:
            logger.error(f"Competitor analysis failed: {e}")
            raise ToolError(f"Failed to perform competitor analysis: {e}")

    def _generate_competitor_summary(self, competitors_data: List[Dict], focus_areas: List[str]) -> Dict:
        """Generate a summary of competitor analysis"""
        summary = {
            "total_competitors": len(competitors_data),
            "successful_analyses": len([c for c in competitors_data if "error" not in c]),
            "common_features": [],
            "pricing_models": [],
            "market_positioning": []
        }

        # Extract common patterns
        all_features = []
        all_pricing = []

        for competitor in competitors_data:
            if "error" in competitor:
                continue
            
            # Collect features
            basic_info = competitor.get("basic_info", {})
            if "key_features" in basic_info:
                all_features.extend(basic_info["key_features"] or [])
            
            # Collect pricing info
            if "pricing_model" in basic_info:
                all_pricing.append(basic_info["pricing_model"])

        # Find most common features
        if all_features:
            feature_counts = {}
            for feature in all_features:
                if feature and isinstance(feature, str):
                    feature_counts[feature.lower()] = feature_counts.get(feature.lower(), 0) + 1
            
            summary["common_features"] = [
                {"feature": f, "mentions": c} 
                for f, c in sorted(feature_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            ]

        # Pricing models
        summary["pricing_models"] = list(set(p for p in all_pricing if p))

        return summary


# News Analysis Tool
class FirecrawlNewsAnalysisTool(BaseTool):
    name = "firecrawl_news_analysis"
    description = "Advanced news analysis tool with sentiment analysis and trend detection"
    version = "1.0.0"
    author = "AI Agent Tools"
    tags = ["news", "analysis", "sentiment", "trends"]

    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
        super().__init__(config_override)
        api_key = self.effective_config.get("firecrawl_api_key")
        if not api_key:
            raise ToolError("Firecrawl API key is required")
        self.firecrawl = Firecrawl(api_key=api_key)

    def get_parameters_schema(self):
        return NewsAnalysisParameters

    def execute(self, **kwargs) -> ToolResult:
        try:
            topic = kwargs["topic"]
            days_back = kwargs.get("days_back", 7)
            sources_limit = kwargs.get("sources_limit", 20)
            
            # Define time filter
            if days_back <= 1:
                time_filter = "qdr:d"  # last day
            elif days_back <= 7:
                time_filter = "qdr:w"  # last week
            elif days_back <= 30:
                time_filter = "qdr:m"  # last month
            else:
                time_filter = None

            # Search for news
            search_params = {
                "query": topic,
                "sources": ["news"],
                "limit": sources_limit,
                "scrape_options": {
                    "formats": ["markdown"]
                }
            }
            
            if time_filter:
                search_params["tbs"] = time_filter

            news_results = self.firecrawl.search(**search_params)

            articles = []
            if hasattr(news_results, 'web') and news_results.web:
                for article in news_results.web:
                    article_data = {
                        "title": getattr(article, 'title', ''),
                        "url": getattr(article, 'url', ''),
                        "description": getattr(article, 'description', ''),
                        "content": getattr(article, 'markdown', ''),
                        "scraped_at": time.time()
                    }
                    
                    # Basic sentiment analysis
                    if kwargs.get("sentiment_analysis", True):
                        sentiment = self._analyze_sentiment(article_data["content"] or article_data["description"])
                        article_data["sentiment"] = sentiment

                    articles.append(article_data)

            # Generate summary based on requested length
            summary_length = kwargs.get("summary_length", "medium")
            analysis_summary = self._generate_news_summary(articles, summary_length, topic)

            # Trend analysis
            trends = self._analyze_trends(articles)

            return ToolResult(
                status=ToolStatus.SUCCESS,
                data={
                    "topic": topic,
                    "analysis_date": time.time(),
                    "time_period_days": days_back,
                    "articles_found": len(articles),
                    "articles": articles,
                    "summary": analysis_summary,
                    "trends": trends,
                    "sentiment_distribution": self._get_sentiment_distribution(articles)
                },
                metadata={"topic": topic, "articles_count": len(articles)}
            )

        except Exception as e:
            logger.error(f"News analysis failed: {e}")
            raise ToolError(f"Failed to perform news analysis: {e}")

    def _analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Basic sentiment analysis"""
        if not text:
            return {"score": 0, "label": "neutral"}
        
        # Simple keyword-based sentiment (you could integrate with proper NLP library)
        positive_words = ["good", "great", "excellent", "positive", "success", "growth", "improve", "win", "benefit"]
        negative_words = ["bad", "terrible", "negative", "fail", "decline", "loss", "problem", "crisis", "concern"]
        
        text_lower = text.lower()
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        if positive_count > negative_count:
            return {"score": min(positive_count / 10, 1.0), "label": "positive"}
        elif negative_count > positive_count:
            return {"score": -min(negative_count / 10, 1.0), "label": "negative"}
        else:
            return {"score": 0, "label": "neutral"}

    def _generate_news_summary(self, articles: List[Dict], length: str, topic: str) -> str:
        """Generate news summary"""
        if not articles:
            return f"No news articles found for topic: {topic}"
        
        # Extract key themes from titles
        all_titles = " ".join([article["title"] for article in articles if article["title"]])
        
        if length == "short":
            return f"Found {len(articles)} articles about {topic}. Key themes appear to include recent developments and ongoing discussions."
        elif length == "long":
            return f"""
            Comprehensive analysis of {len(articles)} articles about {topic}:
            
            Recent coverage shows significant interest in this topic across multiple news sources.
            Articles span various perspectives and developments related to {topic}.
            
            Key observations:
            - Total articles analyzed: {len(articles)}
            - Coverage appears to be {'increasing' if len(articles) > 10 else 'moderate'}
            - Sentiment appears mixed across sources
            
            This analysis provides insights into current media coverage and public discourse around {topic}.
            """
        else:  # medium
            return f"Analysis of {len(articles)} news articles about {topic} reveals ongoing coverage with varied perspectives and recent developments in this area."

    def _analyze_trends(self, articles: List[Dict]) -> Dict[str, Any]:
        """Analyze trends in the articles"""
        if not articles:
            return {"trending_topics": [], "keyword_frequency": {}}
        
        # Extract common keywords from titles
        all_text = " ".join([
            (article.get("title", "") + " " + article.get("description", ""))
            for article in articles
        ]).lower()
        
        # Simple keyword extraction (remove common words)
        stop_words = {"the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by", "is", "are", "was", "were", "a", "an"}
        words = [word.strip(".,!?:;") for word in all_text.split() if len(word) > 3 and word not in stop_words]
        
        word_freq = {}
        for word in words:
            word_freq[word] = word_freq.get(word, 0) + 1
        
        trending_topics = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return {
            "trending_topics": [{"keyword": word, "frequency": freq} for word, freq in trending_topics],
            "total_unique_words": len(word_freq)
        }

    def _get_sentiment_distribution(self, articles: List[Dict]) -> Dict[str, Any]:
        """Get sentiment distribution of articles"""
        if not articles:
            return {"positive": 0, "negative": 0, "neutral": 0}
        
        distribution = {"positive": 0, "negative": 0, "neutral": 0}
        
        for article in articles:
            sentiment = article.get("sentiment", {})
            label = sentiment.get("label", "neutral")
            distribution[label] = distribution.get(label, 0) + 1
        
        total = sum(distribution.values())
        percentages = {k: round((v/total)*100, 1) if total > 0 else 0 for k, v in distribution.items()}
        
        return {
            "counts": distribution,
            "percentages": percentages
        }


# Market Research Tool
#class FirecrawlMarketResearchTool(BaseTool):
#    name = "firecrawl_market_research"
#    description = "Comprehensive market research tool with industry analysis and trend detection"
#    version = "1.0.0"
#    author = "AI Agent Tools"
#    tags = ["market", "research", "industry", "analysis"]
#
#    def __init__(self, config_override: Optional[Dict[str, Any]] = None):
#        super().__init__(config_override)
#        api_key = self.effective_config.get("firecrawl_api_key")
#        if not api_key: