
from __future__ import annotations
from typing import Optional, Any

from core.base_tool import tool, ToolError

from pydantic import BaseModel, Field

class InternetSearchParams(BaseModel):
    query: str = Field(description="La requête de recherche à effectuer")
    limit: int = Field(description="Le nombre maximal de résultats à retourner")
    sources: str = Field(description="Les sources à utiliser pour la recherche (ex: web, news)")
    time_filter: str = Field(description="Filtre temporel pour la recherche (ex: qdr:d, qdr:w)")

@tool(
    name='internet_search',
    description="Permet aux agents IA d'effectuer des recherches gratuites sur internet via Firecrawl Search.",
    parameters_schema=InternetSearchParams,
    tags=['search', 'internet', 'free', 'agent', 'IA']
)
def internet_search(**kwargs) -> Any:
    from functions import firecrawl_search
    
    def internet_search(query: str, limit: int = 10, sources: list = None, time_filter: str = None):
        results = firecrawl_search(query=query, limit=limit, sources=sources, time_filter=time_filter)
        return results
    
    # Exemple d'utilisation:
    # internet_search(query="intelligence artificielle", limit=5, sources=["web"], time_filter="qdr:m")
