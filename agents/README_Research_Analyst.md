# 🔍 Agent de Recherche et d'Analyse

Un agent IA spécialisé dans la **recherche web**, l'**analyse concurrentielle**, la **veille technologique** et l'**analyse de marché**.

## 📋 Vue d'ensemble

L'Agent de Recherche et d'Analyse est conçu pour transformer les données web en intelligence actionnable. Il utilise plusieurs moteurs de recherche et outils de scraping pour produire des analyses approfondies et des rapports structurés.

### 🎯 Capacités principales

- **Recherche Multi-Sources** : Google, Bing, DuckDuckGo, Firecrawl
- **Analyse Concurrentielle** : Comparaison détaillée d'entreprises et produits
- **Veille Technologique** : Surveillance des innovations et tendances
- **Étude de Marché** : Analyse sectorielle et identification d'opportunités
- **Scraping Avancé** : Extraction de données structurées depuis des sites web

## 🚀 Installation et Configuration

### 1. Installation des dépendances

```bash
pip install firecrawl-py requests beautifulsoup4 pydantic
```

### 2. Configuration de l'agent

```bash
# Configuration automatique
python agents/setup_research_analyst.py

# Avec clé API Firecrawl (recommandé)
python agents/setup_research_analyst.py --firecrawl-key "fc-your-api-key-here"
```

### 3. Variables d'environnement

```bash
# Optionnel : Clé API Firecrawl pour fonctionnalités avancées
export FIRECRAWL_API_KEY="fc-your-api-key-here"

# Clés API OpenRouter/OpenAI (requis)
export OPENROUTER_API_KEY="sk-or-v1-your-key-here"
```

## 💡 Utilisation

### Création de l'agent

```python
from core.agent import AIAgent

# Créer l'agent depuis la configuration
agent = AIAgent.from_config("research_analyst")
```

### Exemples d'utilisation

#### 1. Analyse Concurrentielle

```python
response = agent.execute("""
Analyse les 3 principaux concurrents de Tesla dans le secteur des véhicules électriques.
Pour chaque concurrent, je veux :
- Présentation de l'entreprise
- Modèles phares et prix
- Parts de marché
- Avantages concurrentiels
- Stratégie marketing
""")

print(response.content)
```

#### 2. Veille Technologique

```python
response = agent.execute("""
Quelles sont les dernières innovations en intelligence artificielle générative 
depuis les 6 derniers mois ? Focus sur :
- Nouveaux modèles et capacités
- Applications industrielles
- Startups émergentes
- Investissements et acquisitions
""")

print(response.content)
```

#### 3. Étude de Marché

```python
response = agent.execute("""
Analyse complète du marché français des solutions de cybersécurité pour PME :
- Taille du marché et croissance
- Principaux acteurs et positionnement
- Tendances et opportunités
- Défis et barrières à l'entrée
- Recommandations stratégiques
""")

print(response.content)
```

#### 4. Recherche de Tendances

```python
response = agent.execute("""
Identifie les tendances émergentes dans l'écosystème EdTech européen :
- Technologies disruptives
- Nouveaux modèles d'apprentissage
- Investissements récents
- Réglementations impactantes
""")

print(response.content)
```

### Utilisation via CLI

```bash
# Recherche simple
python -m cli.cli --agent research_analyst --message "Analyse du marché des crypto-monnaies en 2024"

# Avec sauvegarde du rapport
python -m cli.cli --agent research_analyst --message "Veille concurrentielle sur les assistants IA" --save-output rapport_ia_assistants.md
```

## 🔧 Configuration Avancée

### Personnalisation des outils

Modifiez [`agents/research_analyst_config.py`](research_analyst_config.py) pour ajuster :

```python
# Limites de taux pour chaque outil
"rate_limits": {
    "google_search": 100,        # Requêtes/heure
    "bing_search": 100,
    "duckduckgo_search": 150,
    "firecrawl_search": 50,
    "firecrawl_scrape": 30,
    "firecrawl_crawl": 10
}

# Paramètres par défaut
"default_params": {
    "num_results": 15,           # Plus de résultats
    "scrape_results": True       # Scraping automatique
}
```

### Ajout d'outils personnalisés

```python
# Dans votre script
agent.add_tool("mon_outil_custom")

# Vérifier les outils disponibles
print(agent.get_available_tools())
```

## 📊 Types de Livrables

### 1. Rapports d'Analyse Concurrentielle

- **Présentation des acteurs** avec données clés
- **Matrices de comparaison** features/prix
- **Analyse SWOT** pour chaque concurrent  
- **Positionnement marché** et recommandations

### 2. Études de Marché Sectorielles

- **Taille de marché** et projections
- **Segmentation** et opportunités
- **Écosystème d'acteurs** et chaîne de valeur
- **Analyse des tendances** et facteurs d'évolution

### 3. Veilles Technologiques

- **Innovations récentes** et breakthroughs
- **Acteurs émergents** et mouvements stratégiques
- **Timeline des développements** importants
- **Impact potentiel** et recommandations

### 4. Rapports de Recherche Thématiques

- **Synthèse multi-sources** avec validation croisée
- **Analyses quantitatives** avec métriques
- **Perspectives d'experts** et citations
- **Recommandations actionnables**

## 🎯 Bonnes Pratiques

### Formulation des Requêtes

✅ **Bonnes pratiques** :
```python
# Spécifique et structuré
"Analyse des 5 leaders du marché SaaS CRM en Europe : 
- Revenus et croissance 2023-2024
- Stratégies de pricing
- Innovations produit récentes"

# Avec contexte géographique/temporel
"Veille sur les startups FinTech françaises levant +10M€ depuis janvier 2024"
```

❌ **À éviter** :
```python
# Trop vague
"Recherche sur l'IA"

# Sans contexte
"Concurrents de Apple"
```

### Optimisation des Performances

1. **Requêtes itératives** : Commencez large puis affinez
2. **Validation croisée** : L'agent utilise automatiquement plusieurs sources
3. **Sauvegarde des résultats** : Utilisez `--save-output` pour les analyses longues
4. **Monitoring des quotas** : Surveillez l'usage des API tierces

### Traitement des Résultats

```python
# Accès aux métadonnées
print(f"Outils utilisés: {response.metadata.get('executed_tools', [])}")
print(f"Temps d'exécution: {response.execution_time}s")

# Sauvegarde formatée
with open("rapport_analyse.md", "w") as f:
    f.write(f"# Rapport d'Analyse\n\n{response.content}")
```

## 🔍 Outils Disponibles

| Outil | Description | Usage Principal |
|-------|-------------|-----------------|
| `google_search` | Recherche Google standard | Requêtes générales, validation |
| `bing_search` | Recherche Bing | Sources alternatives, news |
| `duckduckgo_search` | Recherche privée | Contournement blocages |
| `firecrawl_search` | Recherche + scraping | Analyses approfondies |
| `firecrawl_scrape` | Extraction de contenu | Pages spécifiques |
| `firecrawl_crawl` | Exploration de sites | Mapping complet |

## ⚙️ Dépannage

### Problèmes Courants

#### Erreur "Firecrawl API key required"
```bash
# Solution 1 : Variable d'environnement
export FIRECRAWL_API_KEY="fc-your-key"

# Solution 2 : Configuration directe
python agents/setup_research_analyst.py --firecrawl-key "fc-your-key"
```

#### Blocages de recherche Google/Bing
- L'agent basculera automatiquement sur DuckDuckGo
- Utilisez des VPN si nécessaire
- Espacez les requêtes intensives

#### Timeouts sur les requêtes longues
```python
# Augmenter le timeout
agent.openai_client.timeout = 60

# Ou diviser en sous-requêtes
response1 = agent.execute("Partie 1 de l'analyse...")
response2 = agent.execute("Partie 2 de l'analyse...")
```

### Validation de l'installation

```bash
# Test complet de la configuration
python agents/setup_research_analyst.py --validate-only

# Test des outils individuels
python core/tools/google_search.py
python core/tools/duckduckgo_search.py
```

## 📈 Cas d'Usage Avancés

### 1. Pipeline d'Analyse Automatisée

```python
def analyse_secteur(secteur, geo="France"):
    """Pipeline complet d'analyse sectorielle"""
    agent = AIAgent.from_config("research_analyst")
    
    # Phase 1 : Vue d'ensemble
    overview = agent.execute(f"Vue d'ensemble du secteur {secteur} en {geo}")
    
    # Phase 2 : Acteurs clés  
    players = agent.execute(f"Top 10 des acteurs du secteur {secteur} en {geo}")
    
    # Phase 3 : Tendances
    trends = agent.execute(f"Tendances 2024 du secteur {secteur}")
    
    return {
        "overview": overview.content,
        "players": players.content, 
        "trends": trends.content
    }

# Usage
resultat = analyse_secteur("EdTech")
```

### 2. Veille Concurrentielle Automatisée

```python
import schedule
import time

def veille_quotidienne(entreprise):
    agent = AIAgent.from_config("research_analyst")
    
    query = f"""
    Veille concurrentielle quotidienne pour {entreprise} :
    - Nouvelles mentions dans la presse (24h)
    - Nouveaux produits ou services annoncés
    - Mouvements de personnel clés
    - Communications financières
    """
    
    result = agent.execute(query)
    
    # Sauvegarde avec timestamp
    filename = f"veille_{entreprise}_{time.strftime('%Y%m%d')}.md"
    with open(filename, "w") as f:
        f.write(result.content)

# Planification quotidienne
schedule.every().day.at("09:00").do(veille_quotidienne, "Tesla")
```

### 3. Recherche Multi-Lingue

```python
def recherche_globale(sujet, langues=["fr", "en", "es"]):
    agent = AIAgent.from_config("research_analyst")
    
    resultats = {}
    for lang in langues:
        query = f"Recherche sur {sujet} - sources en {lang}"
        if lang == "en":
            query = f"Research on {sujet} - English sources"
        elif lang == "es": 
            query = f"Investigación sobre {sujet} - fuentes en español"
            
        resultats[lang] = agent.execute(query).content
    
    return resultats
```

## 📚 Ressources Complémentaires

- **[Configuration avancée](research_analyst_config.py)** : Paramètres détaillés
- **[Script d'installation](setup_research_analyst.py)** : Configuration automatique
- **[Documentation API](../core/README.md)** : Interface programmatique
- **[Exemples de code](../examples/)** : Cas d'usage pratiques

## 🤝 Contribution

Pour améliorer l'agent ou ajouter de nouveaux outils :

1. Forkez le repository
2. Créez votre outil dans `core/tools/`
3. Ajoutez-le à la configuration dans `research_analyst_config.py`
4. Testez avec `setup_research_analyst.py --validate-only`
5. Soumettez une Pull Request

---

**💡 Tip** : Commencez par des requêtes simples pour vous familiariser avec les capacités de l'agent, puis progressez vers des analyses plus complexes.

Pour toute question : consultez les logs dans `~/.ai-agent.log` ou utilisez `--validate-only` pour diagnostiquer les problèmes.