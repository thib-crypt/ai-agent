#!/usr/bin/env python3
"""
Script de configuration pour l'Agent de Recherche et d'Analyse
=============================================================

Ce script configure l'agent de recherche et d'analyse dans le système AI Agent.
Il met à jour le fichier de configuration global avec les paramètres optimisés
pour les tâches de recherche, veille et analyse.

Usage:
    python agents/setup_research_analyst.py [--firecrawl-key YOUR_API_KEY]
"""

import os
import sys
import yaml
import argparse
from pathlib import Path
from typing import Dict, Any, Optional

# Ajouter le répertoire parent au path pour les imports
sys.path.append(str(Path(__file__).parent.parent))

from core.config import GlobalConfig
from agents.research_analyst_config import get_research_analyst_config

def load_current_config(config_path: Path) -> Dict[str, Any]:
    """Charge la configuration actuelle"""
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    return {}

def merge_configs(base_config: Dict[str, Any], research_config: Dict[str, Any]) -> Dict[str, Any]:
    """Fusionne la configuration de base avec celle de recherche"""
    # Fusionner les agents
    if "agents" not in base_config:
        base_config["agents"] = {}
    base_config["agents"].update(research_config["agents"])
    
    # Fusionner les outils
    if "tools" not in base_config:
        base_config["tools"] = {}
    base_config["tools"].update(research_config["tools"])
    
    return base_config

def setup_research_analyst(firecrawl_api_key: Optional[str] = None):
    """Configure l'agent de recherche et d'analyse"""
    print("🔍 Configuration de l'Agent de Recherche et d'Analyse")
    print("=" * 55)
    
    # Obtenir la configuration
    config = GlobalConfig()
    config_path = Path(config.get_config_path())
    
    print(f"📁 Fichier de configuration: {config_path}")
    
    # Charger la configuration actuelle
    current_config = load_current_config(config_path)
    print(f"✅ Configuration actuelle chargée")
    
    # Obtenir la configuration de recherche
    research_config = get_research_analyst_config()
    
    # Configurer la clé API Firecrawl si fournie
    if firecrawl_api_key:
        print(f"🔑 Configuration de la clé API Firecrawl")
        for tool_name in ["firecrawl_search", "firecrawl_scrape", "firecrawl_crawl"]:
            if tool_name in research_config["tools"]:
                research_config["tools"][tool_name]["api_keys"]["firecrawl_api_key"] = firecrawl_api_key
    
    # Fusionner les configurations
    merged_config = merge_configs(current_config, research_config)
    
    # Sauvegarder la configuration
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.safe_dump(merged_config, f, default_flow_style=False, indent=2, allow_unicode=True)
        print(f"✅ Configuration sauvegardée avec succès")
    except Exception as e:
        print(f"❌ Erreur lors de la sauvegarde: {e}")
        return False
    
    # Afficher un résumé
    print("\n📊 Résumé de la configuration:")
    print(f"   • Agent créé: research_analyst")
    print(f"   • Modèle: {research_config['agents']['research_analyst']['model']}")
    print(f"   • Température: {research_config['agents']['research_analyst']['temperature']}")
    print(f"   • Max tokens: {research_config['agents']['research_analyst']['max_tokens']}")
    print(f"   • Nombre d'outils: {len(research_config['agents']['research_analyst']['tools'])}")
    
    print("\n🔧 Outils configurés:")
    for tool_name in research_config['agents']['research_analyst']['tools']:
        status = "✅" if research_config['tools'].get(tool_name, {}).get('enabled', True) else "❌"
        print(f"   {status} {tool_name}")
    
    if firecrawl_api_key:
        print(f"\n🔑 Clé API Firecrawl configurée")
    else:
        print(f"\n⚠️  Clé API Firecrawl non configurée - configurez FIRECRAWL_API_KEY dans l'environnement")
    
    print(f"\n🚀 L'agent de recherche et d'analyse est prêt à être utilisé!")
    return True

def show_usage_examples():
    """Affiche des exemples d'utilisation"""
    print("\n💡 Exemples d'utilisation de l'agent:")
    print("-" * 40)
    
    examples = [
        {
            "titre": "Analyse concurrentielle",
            "commande": 'agent = AIAgent.from_config("research_analyst")',
            "requête": '"Analyse les 3 principaux concurrents de Shopify dans l\'e-commerce"'
        },
        {
            "titre": "Veille technologique",
            "commande": 'agent = AIAgent.from_config("research_analyst")',
            "requête": '"Quelles sont les dernières tendances en intelligence artificielle pour 2024 ?"'
        },
        {
            "titre": "Étude de marché",
            "commande": 'agent = AIAgent.from_config("research_analyst")',
            "requête": '"Analyse du marché des solutions de cybersécurité pour PME en France"'
        }
    ]
    
    for i, example in enumerate(examples, 1):
        print(f"\n{i}. {example['titre']}:")
        print(f"   from core.agent import AIAgent")
        print(f"   {example['commande']}")
        print(f"   response = agent.execute({example['requête']})")
        print(f"   print(response.content)")

def validate_setup():
    """Valide que la configuration est correcte"""
    print("\n🔍 Validation de la configuration...")
    
    try:
        from core.agent import AIAgent
        
        # Essayer de créer l'agent
        agent = AIAgent.from_config("research_analyst")
        print("✅ Agent de recherche créé avec succès")
        
        # Vérifier les outils disponibles
        tools = agent.get_available_tools()
        expected_tools = ["google_search", "bing_search", "duckduckgo_search", "firecrawl_search"]
        
        missing_tools = [tool for tool in expected_tools if tool not in tools]
        if missing_tools:
            print(f"⚠️  Outils manquants: {missing_tools}")
        else:
            print(f"✅ Tous les outils de recherche sont disponibles")
        
        print(f"📊 {len(tools)} outils configurés au total")
        return True
        
    except Exception as e:
        print(f"❌ Erreur de validation: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Configure l'Agent de Recherche et d'Analyse",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  python agents/setup_research_analyst.py
  python agents/setup_research_analyst.py --firecrawl-key fc-your-api-key-here
  python agents/setup_research_analyst.py --validate-only
        """
    )
    
    parser.add_argument(
        "--firecrawl-key",
        help="Clé API Firecrawl pour les fonctionnalités avancées de scraping"
    )
    
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Valider uniquement la configuration existante sans la modifier"
    )
    
    parser.add_argument(
        "--show-examples",
        action="store_true", 
        help="Afficher des exemples d'utilisation"
    )
    
    args = parser.parse_args()
    
    if args.validate_only:
        success = validate_setup()
        sys.exit(0 if success else 1)
    
    if args.show_examples:
        show_usage_examples()
        return
    
    # Configuration principale
    success = setup_research_analyst(args.firecrawl_key)
    
    if success:
        # Validation post-configuration
        validate_setup()
        show_usage_examples()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()