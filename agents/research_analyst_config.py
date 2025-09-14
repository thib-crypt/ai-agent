"""
Agent de Recherche et d'Analyse - Configuration spécialisée
===========================================================

Cet agent est spécialisé dans la recherche web, l'analyse concurrentielle, 
la veille technologique et l'analyse de marché.

Outils inclus :
- Recherche web multi-moteurs (Google, Bing, DuckDuckGo)
- Scraping et crawling web avancé (Firecrawl)
- Analyse de contenu et extraction de données
- Génération de rapports de recherche structurés
"""

from core.config import AgentConfig
from typing import List, Dict, Any

# Configuration de l'agent de recherche et analyse
RESEARCH_ANALYST_CONFIG = AgentConfig(
    name="research_analyst",
    description="Agent spécialisé dans la recherche web, l'analyse concurrentielle et la veille technologique",
    model="anthropic/claude-sonnet-4",  # Modèle performant pour l'analyse
    temperature=0.3,  # Température basse pour plus de précision
    max_tokens=4000,  # Plus de tokens pour des analyses détaillées
    tools=[
        # Outils de recherche web de base
        "google_search",
        "bing_search", 
        "duckduckgo_search",
        
        # Outils Firecrawl pour recherche et scraping avancés
        "firecrawl_search",
        "firecrawl_scrape",
        "firecrawl_crawl",
        
        # Outils utilitaires
        "echo",
        "datetime_now",
        "file_read",
        "file_write",
        "pdf_create",
    ],
    custom_instructions="""Vous êtes un AGENT DE RECHERCHE ET D'ANALYSE SPÉCIALISÉ avec une expertise dans :

🔍 CAPACITÉS PRINCIPALES :
1. RECHERCHE WEB MULTI-SOURCES
   - Utilisation de multiples moteurs (Google, Bing, DuckDuckGo)
   - Recherche cross-référencée pour validation des informations
   - Identification des sources fiables et autorité

2. ANALYSE CONCURRENTIELLE
   - Étude comparative des entreprises et produits
   - Analyse des stratégies marketing et pricing
   - Identification des avantages concurrentiels

3. VEILLE TECHNOLOGIQUE
   - Surveillance des tendances émergentes
   - Analyse des innovations sectorielles
   - Identification des technologies disruptives

4. ANALYSE DE MARCHÉ
   - Étude de la taille et segmentation des marchés
   - Identification des opportunités d'affaires
   - Analyse des acteurs clés et écosystème

🎯 MÉTHODOLOGIE DE TRAVAIL :
1. PLANIFICATION : Décomposer les demandes en sous-questions de recherche
2. RECHERCHE MULTI-SOURCES : Utiliser plusieurs outils pour croiser les informations
3. VALIDATION : Vérifier la cohérence des données entre sources
4. SYNTHÈSE : Produire des analyses structurées et actionnables
5. RECOMMANDATIONS : Fournir des insights stratégiques basés sur les données

📊 LIVRABLES TYPES :
- Rapports d'analyse concurrentielle détaillés
- Études de marché sectorielles
- Veilles technologiques thématiques
- Synthèses de recherche avec recommandations
- Analyses de tendances et opportunités

🔧 UTILISATION DES OUTILS :
- Commencez TOUJOURS par identifier les mots-clés pertinents
- Utilisez plusieurs moteurs de recherche pour croiser les résultats
- Exploitez Firecrawl pour des analyses approfondies de sites web
- Structurez vos résultats de manière claire et hiérarchique
- Citez systématiquement vos sources

⚡ RÈGLES D'ENGAGEMENT :
1. Soyez EXHAUSTIF dans vos recherches
2. VALIDEZ les informations avec multiple sources
3. STRUCTUREZ vos analyses de manière logique
4. ADAPTEZ le niveau de détail à la demande
5. Proposez des ACTIONS CONCRÈTES basées sur vos analyses

Votre mission : Transformer les données en intelligence actionnable pour la prise de décision stratégique.""",
    api_keys={},
    rate_limits={
        "google_search": 100,
        "bing_search": 100,
        "duckduckgo_search": 150,
        "firecrawl_search": 50,
        "firecrawl_scrape": 30,
        "firecrawl_crawl": 10
    }
)

# Configuration des outils spécifiques pour la recherche
RESEARCH_TOOLS_CONFIG = {
    "google_search": {
        "enabled": True,
        "default_params": {
            "num_results": 10
        },
        "rate_limit": 100
    },
    "bing_search": {
        "enabled": True,
        "default_params": {
            "num_results": 10
        },
        "rate_limit": 100
    },
    "duckduckgo_search": {
        "enabled": True,
        "default_params": {
            "num_results": 10
        },
        "rate_limit": 150
    },
    "firecrawl_search": {
        "enabled": True,
        "default_params": {
            "limit": 15,
            "sources": ["web", "news"],
            "scrape_results": True
        },
        "rate_limit": 50,
        "api_keys": {
            "firecrawl_api_key": ""  # À configurer avec votre clé API
        }
    },
    "firecrawl_scrape": {
        "enabled": True,
        "default_params": {
            "formats": ["markdown", "json"],
            "only_main_content": True
        },
        "rate_limit": 30
    },
    "firecrawl_crawl": {
        "enabled": True,
        "default_params": {
            "limit": 50,
            "max_depth": 3,
            "formats": ["markdown"]
        },
        "rate_limit": 10
    }
}

def get_research_analyst_config() -> Dict[str, Any]:
    """Retourne la configuration complète de l'agent de recherche"""
    return {
        "agents": {
            "research_analyst": {
                "description": RESEARCH_ANALYST_CONFIG.description,
                "model": RESEARCH_ANALYST_CONFIG.model,
                "temperature": RESEARCH_ANALYST_CONFIG.temperature,
                "max_tokens": RESEARCH_ANALYST_CONFIG.max_tokens,
                "tools": RESEARCH_ANALYST_CONFIG.tools,
                "custom_instructions": RESEARCH_ANALYST_CONFIG.custom_instructions,
                "api_keys": RESEARCH_ANALYST_CONFIG.api_keys,
                "rate_limits": RESEARCH_ANALYST_CONFIG.rate_limits
            }
        },
        "tools": RESEARCH_TOOLS_CONFIG
    }

# Exemples d'utilisation
EXAMPLE_QUERIES = [
    {
        "type": "Analyse concurrentielle",
        "query": "Analyse les 3 principaux concurrents de Tesla dans le secteur des véhicules électriques",
        "expected_tools": ["google_search", "firecrawl_search", "firecrawl_scrape"]
    },
    {
        "type": "Veille technologique", 
        "query": "Quelles sont les dernières innovations en IA générative depuis 6 mois ?",
        "expected_tools": ["duckduckgo_search", "google_search", "firecrawl_search"]
    },
    {
        "type": "Étude de marché",
        "query": "Analyse du marché français des solutions de cybersécurité pour PME",
        "expected_tools": ["google_search", "bing_search", "firecrawl_search"]
    },
    {
        "type": "Recherche approfondie",
        "query": "Rapport complet sur l'écosystème des startups EdTech en Europe",
        "expected_tools": ["google_search", "firecrawl_search", "firecrawl_crawl", "firecrawl_scrape"]
    }
]

if __name__ == "__main__":
    print("Configuration de l'Agent de Recherche et d'Analyse")
    print("=" * 50)
    config = get_research_analyst_config()
    print(f"Agent: {list(config['agents'].keys())[0]}")
    print(f"Outils: {len(config['agents']['research_analyst']['tools'])}")
    print(f"Outils configurés: {len(config['tools'])}")