#!/usr/bin/env python3
"""
Exemples d'utilisation de l'Agent de Recherche et d'Analyse
==========================================================

Ce script démontre les différentes capacités de l'agent de recherche
avec des exemples concrets et des cas d'usage variés.
"""

import sys
import time
from pathlib import Path

# Ajouter le répertoire parent pour les imports
sys.path.append(str(Path(__file__).parent.parent))

from core.agent import AIAgent, AgentResponse
from typing import Union, Iterator

def test_agent_available():
    """Vérifier que l'agent est disponible"""
    try:
        agent = AIAgent.from_config("research_analyst")
        print("✅ Agent de recherche disponible")
        print(f"   Modèle: {agent.openai_client.model}")
        print(f"   Outils: {len(agent.get_available_tools())}")
        return True
    except Exception as e:
        print(f"❌ Agent non disponible: {e}")
        print("   Exécutez d'abord: python agents/setup_research_analyst.py")
        return False

def exemple_recherche_simple():
    """Exemple de recherche simple"""
    print("\n🔍 Exemple 1: Recherche Simple")
    print("-" * 40)
    
    agent = AIAgent.from_config("research_analyst")
    
    query = """
    Trouve les 5 dernières nouvelles importantes concernant l'intelligence artificielle 
    cette semaine, avec un focus sur les applications industrielles.
    """
    
    print(f"Requête: {query.strip()}")
    print("\n⏳ Recherche en cours...")
    
    start_time = time.time()
    response = agent.execute(query, stream=False)
    duration = time.time() - start_time
    
    print(f"\n📊 Résultats ({duration:.1f}s):")
    print("-" * 20)
    
    if isinstance(response, AgentResponse):
        content = response.content or "Aucun contenu retourné"
        print(content[:500] + "..." if len(content) > 500 else content)
        
        # Afficher les métadonnées
        executed_tools = response.metadata.get('executed_tools', [])
        print(f"\n🔧 Outils utilisés: {[tool['tool'] for tool in executed_tools]}")
    else:
        print("Erreur: Type de réponse inattendu")

def exemple_analyse_concurrentielle():
    """Exemple d'analyse concurrentielle"""
    print("\n🏢 Exemple 2: Analyse Concurrentielle")
    print("-" * 45)
    
    agent = AIAgent.from_config("research_analyst")
    
    query = """
    Compare les 3 principales plateformes de visioconférence (Zoom, Teams, Google Meet) :
    - Parts de marché actuelles
    - Fonctionnalités principales
    - Modèles tarifaires
    - Avantages/inconvénients de chacune
    
    Présente le résultat sous forme de tableau comparatif.
    """
    
    print(f"Requête: Analyse concurrentielle des plateformes de visioconférence")
    print("\n⏳ Analyse en cours...")
    
    start_time = time.time()
    response = agent.execute(query, stream=False)
    duration = time.time() - start_time
    
    print(f"\n📊 Résultats ({duration:.1f}s):")
    print("-" * 20)
    
    if isinstance(response, AgentResponse):
        content = response.content or "Aucun contenu retourné"
        print(content[:800] + "..." if len(content) > 800 else content)
    else:
        print("Erreur: Type de réponse inattendu")

def exemple_veille_technologique():
    """Exemple de veille technologique"""
    print("\n🚀 Exemple 3: Veille Technologique")
    print("-" * 42)
    
    agent = AIAgent.from_config("research_analyst")
    
    query = """
    Veille technologique sur les innovations en batteries pour véhicules électriques :
    - Nouvelles technologies de batteries annoncées en 2024
    - Startups prometteuses dans ce domaine
    - Investissements récents (>50M€)
    - Impact prévu sur l'autonomie des VE
    
    Focus sur l'Europe et les États-Unis.
    """
    
    print(f"Requête: Veille sur les innovations en batteries VE")
    print("\n⏳ Veille en cours...")
    
    start_time = time.time()
    response = agent.execute(query, stream=False)
    duration = time.time() - start_time
    
    print(f"\n📊 Résultats ({duration:.1f}s):")
    print("-" * 20)
    
    if isinstance(response, AgentResponse):
        content = response.content or "Aucun contenu retourné"
        print(content[:800] + "..." if len(content) > 800 else content)
    else:
        print("Erreur: Type de réponse inattendu")

def exemple_etude_marche():
    """Exemple d'étude de marché"""
    print("\n📈 Exemple 4: Étude de Marché")
    print("-" * 35)
    
    agent = AIAgent.from_config("research_analyst")
    
    query = """
    Étude de marché rapide sur l'EdTech en France :
    - Taille du marché et croissance
    - Principaux segments (K-12, enseignement supérieur, formation professionnelle)
    - Top 5 des acteurs français
    - Tendances émergentes (IA, VR/AR, mobile learning)
    - Défis et opportunités post-COVID
    
    Synthèse en 300 mots maximum.
    """
    
    print(f"Requête: Étude de marché EdTech France")
    print("\n⏳ Étude en cours...")
    
    start_time = time.time()
    response = agent.execute(query, stream=False)
    duration = time.time() - start_time
    
    print(f"\n📊 Résultats ({duration:.1f}s):")
    print("-" * 20)
    
    if isinstance(response, AgentResponse):
        content = response.content or "Aucun contenu retourné"
        print(content[:600] + "..." if len(content) > 600 else content)
    else:
        print("Erreur: Type de réponse inattendu")

def exemple_recherche_approfondie():
    """Exemple de recherche approfondie avec scraping"""
    print("\n🔬 Exemple 5: Recherche Approfondie")
    print("-" * 42)
    
    agent = AIAgent.from_config("research_analyst")
    
    query = """
    Recherche approfondie sur l'état de l'art des LLM open-source :
    
    1. Identifie les 5 meilleurs modèles open-source actuels
    2. Pour chaque modèle, trouve :
       - Performances sur les benchmarks standard
       - Taille et requirements matériels
       - Cas d'usage recommandés
       - Communauté et support
    3. Compare avec GPT-4 et Claude
    4. Recommandations pour une startup IA
    
    Utilise des sources techniques fiables (papers, GitHub, benchmarks officiels).
    """
    
    print(f"Requête: État de l'art des LLM open-source")
    print("\n⏳ Recherche approfondie en cours...")
    print("   (Ceci peut prendre plusieurs minutes...)")
    
    start_time = time.time()
    response = agent.execute(query, stream=False)
    duration = time.time() - start_time
    
    print(f"\n📊 Résultats ({duration:.1f}s):")
    print("-" * 20)
    
    if isinstance(response, AgentResponse):
        content = response.content or "Aucun contenu retourné"
        print(content[:1000] + "..." if len(content) > 1000 else content)
        
        # Sauvegarder le rapport complet
        with open("rapport_llm_opensource.md", "w", encoding="utf-8") as f:
            f.write(f"# État de l'art des LLM Open-Source\n\n")
            f.write(f"*Rapport généré le {time.strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
            f.write(content)
        
        print(f"\n💾 Rapport complet sauvegardé: rapport_llm_opensource.md")
    else:
        print("Erreur: Type de réponse inattendu")

def demo_interactive():
    """Mode démonstration interactif"""
    print("\n🎯 Mode Démonstration Interactif")
    print("-" * 40)
    
    agent = AIAgent.from_config("research_analyst")
    
    print("Entrez vos propres requêtes de recherche.")
    print("Tapez 'exit' pour quitter, 'help' pour des exemples.")
    
    while True:
        try:
            query = input("\n🔍 Votre requête: ").strip()
            
            if query.lower() in ['exit', 'quit', 'q']:
                print("👋 À bientôt!")
                break
            elif query.lower() == 'help':
                print("\n💡 Exemples de requêtes:")
                print("- 'Tendances du e-commerce en 2024'")
                print("- 'Analyse des concurrents de Netflix'") 
                print("- 'Innovations en agriculture de precision'")
                print("- 'Startups françaises en FinTech levant >10M€'")
                continue
            elif not query:
                continue
            
            print("\n⏳ Recherche en cours...")
            start_time = time.time()
            response = agent.execute(query, stream=False)
            duration = time.time() - start_time
            
            print(f"\n📊 Résultats ({duration:.1f}s):")
            print("-" * 30)
            
            if isinstance(response, AgentResponse):
                content = response.content or "Aucun contenu retourné"
                print(content)
                
                # Proposer de sauvegarder
                save = input("\n💾 Sauvegarder ce rapport? (o/N): ").lower()
                if save in ['o', 'oui', 'y', 'yes']:
                    filename = f"rapport_{int(time.time())}.md"
                    with open(filename, "w", encoding="utf-8") as f:
                        f.write(f"# Rapport de Recherche\n\n")
                        f.write(f"**Requête:** {query}\n\n")
                        f.write(f"**Généré le:** {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                        f.write("---\n\n")
                        f.write(content)
                    print(f"✅ Sauvegardé: {filename}")
            else:
                print("Erreur: Type de réponse inattendu")
                
        except KeyboardInterrupt:
            print("\n\n👋 Interruption utilisateur. À bientôt!")
            break
        except Exception as e:
            print(f"\n❌ Erreur: {e}")

def main():
    """Point d'entrée principal"""
    print("🔍 Démonstration de l'Agent de Recherche et d'Analyse")
    print("=" * 60)
    
    # Vérification préalable
    if not test_agent_available():
        return
    
    # Menu des exemples
    print("\n📋 Exemples disponibles:")
    print("1. Recherche simple (actualités IA)")
    print("2. Analyse concurrentielle (plateformes visio)")  
    print("3. Veille technologique (batteries VE)")
    print("4. Étude de marché (EdTech France)")
    print("5. Recherche approfondie (LLM open-source)")
    print("6. Mode interactif")
    print("0. Tous les exemples")
    
    choix = input("\nVotre choix (0-6): ").strip()
    
    try:
        if choix == "1":
            exemple_recherche_simple()
        elif choix == "2":
            exemple_analyse_concurrentielle()
        elif choix == "3":
            exemple_veille_technologique()
        elif choix == "4":
            exemple_etude_marche()
        elif choix == "5":
            exemple_recherche_approfondie()
        elif choix == "6":
            demo_interactive()
        elif choix == "0":
            exemple_recherche_simple()
            exemple_analyse_concurrentielle()
            exemple_veille_technologique()
            exemple_etude_marche()
            
            continuer = input("\n▶️  Continuer avec l'exemple approfondi? (o/N): ")
            if continuer.lower() in ['o', 'oui', 'y', 'yes']:
                exemple_recherche_approfondie()
        else:
            print("❌ Choix invalide")
            
    except KeyboardInterrupt:
        print("\n\n👋 Démonstration interrompue. À bientôt!")
    except Exception as e:
        print(f"\n❌ Erreur pendant la démonstration: {e}")
    
    print("\n" + "=" * 60)
    print("✨ Démonstration terminée!")
    print("\n💡 Pour plus d'informations:")
    print("   - Lisez: agents/README_Research_Analyst.md")
    print("   - Configurez: python agents/setup_research_analyst.py")

if __name__ == "__main__":
    main()