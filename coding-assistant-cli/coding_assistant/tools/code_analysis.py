"""
Tool pour l'analyse et la compréhension du code source
"""
import ast
import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Set, Tuple
from pydantic import BaseModel, Field
from enum import Enum
import hashlib

# Import du système de base
import sys
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from core.base_tool import BaseTool, ToolResult, ToolStatus, ToolError


class AnalysisType(str, Enum):
    """Types d'analyse disponibles"""
    SYNTAX = "syntax"
    COMPLEXITY = "complexity"
    DEPENDENCIES = "dependencies"
    STRUCTURE = "structure"
    METRICS = "metrics"
    SECURITY = "security"
    STYLE = "style"


class CodeAnalysisSchema(BaseModel):
    """Schema des paramètres pour CodeAnalysisTool"""
    file_path: str = Field(description="Chemin vers le fichier à analyser")
    analysis_type: AnalysisType = Field(description="Type d'analyse à effectuer")
    language: Optional[str] = Field(default=None, description="Langage de programmation (auto-détecté si non spécifié)")
    include_suggestions: bool = Field(default=True, description="Inclure des suggestions d'amélioration")
    max_depth: int = Field(default=10, description="Profondeur maximale pour l'analyse des dépendances")


class CodeAnalysisTool(BaseTool):
    """Tool pour analyser et comprendre le code source"""
    
    name = "code_analysis"
    description = "Analyser le code source : syntaxe, complexité, dépendances, structure, métriques"
    version = "1.0.0"
    author = "Coding Assistant"
    tags = ["code", "analysis", "quality", "metrics"]
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute une analyse de code"""
        try:
            file_path_str = kwargs.get("file_path")
            if not file_path_str:
                raise ToolError("file_path est requis")
            
            file_path = Path(file_path_str)
            analysis_type = kwargs.get("analysis_type", AnalysisType.STRUCTURE)
            language = kwargs.get("language")
            include_suggestions = kwargs.get("include_suggestions", True)
            max_depth = kwargs.get("max_depth", 10)
            
            if not file_path.exists():
                raise ToolError(f"Le fichier n'existe pas : {file_path}")
            
            if file_path.is_dir():
                result_data = self._analyze_directory(file_path, analysis_type, include_suggestions)
                return ToolResult(
                    status=ToolStatus.SUCCESS,
                    data=result_data
                )
            
            # Détecter le langage si non spécifié
            if not language:
                language = self._detect_language(file_path)
            
            # Lire le contenu du fichier
            try:
                content = file_path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                try:
                    content = file_path.read_text(encoding='latin-1')
                except UnicodeDecodeError:
                    raise ToolError(f"Impossible de décoder le fichier : {file_path}")
            
            # Effectuer l'analyse selon le type demandé
            if analysis_type == AnalysisType.SYNTAX:
                result_data = self._analyze_syntax(content, language, file_path)
            elif analysis_type == AnalysisType.COMPLEXITY:
                result_data = self._analyze_complexity(content, language, file_path)
            elif analysis_type == AnalysisType.DEPENDENCIES:
                result_data = self._analyze_dependencies(content, language, file_path, max_depth)
            elif analysis_type == AnalysisType.STRUCTURE:
                result_data = self._analyze_structure(content, language, file_path)
            elif analysis_type == AnalysisType.METRICS:
                result_data = self._analyze_metrics(content, language, file_path)
            elif analysis_type == AnalysisType.SECURITY:
                result_data = self._analyze_security(content, language, file_path)
            elif analysis_type == AnalysisType.STYLE:
                result_data = self._analyze_style(content, language, file_path)
            else:
                raise ToolError(f"Type d'analyse non supporté : {analysis_type}")
            
            # Ajouter des suggestions si demandé
            if include_suggestions and analysis_type != AnalysisType.STRUCTURE:
                result_data["suggestions"] = self._generate_suggestions(result_data, analysis_type, language)
            
            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=result_data
            )
            
        except Exception as e:
            return ToolResult(
                status=ToolStatus.ERROR,
                error=str(e)
            )
    
    def get_parameters_schema(self):
        """Retourne le schema des paramètres"""
        return CodeAnalysisSchema
    
    def _detect_language(self, file_path: Path) -> str:
        """Détecte le langage de programmation basé sur l'extension"""
        extension_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.jsx': 'jsx',
            '.tsx': 'tsx',
            '.java': 'java',
            '.c': 'c',
            '.cpp': 'cpp',
            '.cc': 'cpp',
            '.cxx': 'cpp',
            '.h': 'c',
            '.hpp': 'cpp',
            '.cs': 'csharp',
            '.php': 'php',
            '.rb': 'ruby',
            '.go': 'go',
            '.rs': 'rust',
            '.swift': 'swift',
            '.kt': 'kotlin',
            '.scala': 'scala',
            '.sh': 'bash',
            '.bat': 'batch',
            '.ps1': 'powershell',
            '.sql': 'sql',
            '.html': 'html',
            '.css': 'css',
            '.scss': 'scss',
            '.sass': 'sass',
            '.less': 'less',
            '.xml': 'xml',
            '.json': 'json',
            '.yaml': 'yaml',
            '.yml': 'yaml',
            '.toml': 'toml',
            '.ini': 'ini',
            '.cfg': 'ini',
            '.conf': 'ini'
        }
        
        return extension_map.get(file_path.suffix.lower(), 'text')
    
    def _analyze_syntax(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Analyse la syntaxe du code"""
        result = {
            "analysis_type": "syntax",
            "file": str(file_path),
            "language": language,
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        if language == 'python':
            try:
                ast.parse(content)
                result["ast_valid"] = True
            except SyntaxError as e:
                result["valid"] = False
                result["ast_valid"] = False
                result["errors"].append({
                    "type": "SyntaxError",
                    "message": str(e),
                    "line": e.lineno,
                    "column": e.offset
                })
            except Exception as e:
                result["warnings"].append({
                    "type": "ParseWarning",
                    "message": str(e)
                })
        
        # Vérifications génériques pour tous les langages
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            # Vérifier les caractères de fin de ligne mixtes
            if '\r' in line:
                result["warnings"].append({
                    "type": "LineEndingWarning",
                    "message": "Caractères de fin de ligne mixtes détectés",
                    "line": i
                })
            
            # Vérifier les espaces en fin de ligne
            if line.endswith(' ') or line.endswith('\t'):
                result["warnings"].append({
                    "type": "TrailingWhitespace",
                    "message": "Espaces en fin de ligne",
                    "line": i
                })
        
        return result
    
    def _analyze_complexity(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Analyse la complexité du code"""
        lines = content.split('\n')
        result = {
            "analysis_type": "complexity",
            "file": str(file_path),
            "language": language,
            "lines_of_code": len([line for line in lines if line.strip() and not line.strip().startswith('#')]),
            "total_lines": len(lines),
            "blank_lines": len([line for line in lines if not line.strip()]),
            "comment_lines": len([line for line in lines if line.strip().startswith('#')]),
            "cyclomatic_complexity": 1,
            "functions": [],
            "classes": []
        }
        
        if language == 'python':
            try:
                tree = ast.parse(content)
                result.update(self._calculate_python_complexity(tree))
            except Exception as e:
                result["error"] = f"Erreur d'analyse AST : {e}"
        
        # Heuristiques génériques pour la complexité
        complexity_keywords = [
            'if', 'elif', 'else', 'for', 'while', 'switch', 'case',
            'try', 'catch', 'except', 'finally', '&&', '||', 'and', 'or'
        ]
        
        for line in lines:
            for keyword in complexity_keywords:
                result["cyclomatic_complexity"] += line.count(keyword)
        
        return result
    
    def _calculate_python_complexity(self, tree: ast.AST) -> Dict[str, Any]:
        """Calcule la complexité spécifique à Python"""
        functions = []
        classes = []
        complexity = 1
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                func_complexity = self._calculate_function_complexity(node)
                functions.append({
                    "name": node.name,
                    "line": node.lineno,
                    "complexity": func_complexity,
                    "args": len(node.args.args),
                    "decorators": len(node.decorator_list)
                })
                complexity += func_complexity
            
            elif isinstance(node, ast.ClassDef):
                methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
                classes.append({
                    "name": node.name,
                    "line": node.lineno,
                    "methods": len(methods),
                    "decorators": len(node.decorator_list),
                    "bases": len(node.bases)
                })
        
        return {
            "cyclomatic_complexity": complexity,
            "functions": functions,
            "classes": classes
        }
    
    def _calculate_function_complexity(self, func_node: ast.FunctionDef) -> int:
        """Calcule la complexité cyclomatique d'une fonction"""
        complexity = 1
        
        for node in ast.walk(func_node):
            if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(node, ast.ExceptHandler):
                complexity += 1
            elif isinstance(node, ast.BoolOp):
                complexity += len(node.values) - 1
        
        return complexity
    
    def _analyze_dependencies(self, content: str, language: str, file_path: Path, max_depth: int) -> Dict[str, Any]:
        """Analyse les dépendances du code"""
        result = {
            "analysis_type": "dependencies",
            "file": str(file_path),
            "language": language,
            "imports": [],
            "internal_dependencies": [],
            "external_dependencies": []
        }
        
        if language == 'python':
            try:
                tree = ast.parse(content)
                result.update(self._extract_python_dependencies(tree, file_path))
            except Exception as e:
                result["error"] = f"Erreur d'analyse des dépendances : {e}"
        
        elif language in ['javascript', 'typescript']:
            result.update(self._extract_js_dependencies(content))
        
        return result
    
    def _extract_python_dependencies(self, tree: ast.AST, file_path: Path) -> Dict[str, Any]:
        """Extrait les dépendances Python"""
        imports = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append({
                        "type": "import",
                        "module": alias.name,
                        "alias": alias.asname,
                        "line": node.lineno
                    })
            
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    imports.append({
                        "type": "from_import",
                        "module": module,
                        "name": alias.name,
                        "alias": alias.asname,
                        "line": node.lineno,
                        "level": node.level
                    })
        
        # Séparer les dépendances internes et externes
        internal_deps = []
        external_deps = []
        
        for imp in imports:
            module = imp.get("module", "")
            if module.startswith('.') or module.startswith(file_path.parent.name):
                internal_deps.append(imp)
            else:
                external_deps.append(imp)
        
        return {
            "imports": imports,
            "internal_dependencies": internal_deps,
            "external_dependencies": external_deps
        }
    
    def _extract_js_dependencies(self, content: str) -> Dict[str, Any]:
        """Extrait les dépendances JavaScript/TypeScript"""
        imports = []
        
        # Expressions régulières pour les imports/requires
        import_patterns = [
            r'import\s+.*?\s+from\s+[\'"]([^\'"]+)[\'"]',
            r'import\s+[\'"]([^\'"]+)[\'"]',
            r'require\([\'"]([^\'"]+)[\'"]\)',
            r'import\([\'"]([^\'"]+)[\'"]\)'
        ]
        
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            for pattern in import_patterns:
                matches = re.finditer(pattern, line)
                for match in matches:
                    imports.append({
                        "type": "import",
                        "module": match.group(1),
                        "line": i,
                        "statement": line.strip()
                    })
        
        # Séparer relatifs et absolus
        internal_deps = [imp for imp in imports if imp["module"].startswith('.')]
        external_deps = [imp for imp in imports if not imp["module"].startswith('.')]
        
        return {
            "imports": imports,
            "internal_dependencies": internal_deps,
            "external_dependencies": external_deps
        }
    
    def _analyze_structure(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Analyse la structure du code"""
        result = {
            "analysis_type": "structure",
            "file": str(file_path),
            "language": language,
            "elements": []
        }
        
        if language == 'python':
            try:
                tree = ast.parse(content)
                result["elements"] = self._extract_python_structure(tree)
            except Exception as e:
                result["error"] = f"Erreur d'analyse de structure : {e}"
        
        return result
    
    def _extract_python_structure(self, tree: ast.AST) -> List[Dict[str, Any]]:
        """Extrait la structure d'un fichier Python"""
        elements = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = []
                for child in node.body:
                    if isinstance(child, ast.FunctionDef):
                        methods.append({
                            "name": child.name,
                            "line": child.lineno,
                            "type": "method",
                            "is_private": child.name.startswith('_'),
                            "is_dunder": child.name.startswith('__') and child.name.endswith('__')
                        })
                
                elements.append({
                    "type": "class",
                    "name": node.name,
                    "line": node.lineno,
                    "methods": methods,
                    "decorators": [getattr(d, 'id', ast.unparse(d)) if hasattr(ast, 'unparse') else str(d) for d in node.decorator_list],
                    "bases": [getattr(b, 'id', ast.unparse(b)) if hasattr(ast, 'unparse') else str(b) for b in node.bases]
                })
            
            elif isinstance(node, ast.FunctionDef) and not any(isinstance(parent, ast.ClassDef) for parent in ast.walk(tree) if hasattr(parent, 'body') and node in getattr(parent, 'body', [])):
                elements.append({
                    "type": "function",
                    "name": node.name,
                    "line": node.lineno,
                    "is_private": node.name.startswith('_'),
                    "decorators": [getattr(d, 'id', ast.unparse(d)) if hasattr(ast, 'unparse') else str(d) for d in node.decorator_list],
                    "args": [arg.arg for arg in node.args.args]
                })
        
        return elements
    
    def _analyze_metrics(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Calcule diverses métriques du code"""
        lines = content.split('\n')
        
        result = {
            "analysis_type": "metrics",
            "file": str(file_path),
            "language": language,
            "file_size": len(content),
            "total_lines": len(lines),
            "code_lines": 0,
            "comment_lines": 0,
            "blank_lines": 0,
            "average_line_length": 0,
            "max_line_length": 0,
            "indentation_stats": {}
        }
        
        # Analyse des lignes
        code_lines = 0
        comment_lines = 0
        blank_lines = 0
        line_lengths = []
        indentations = []
        
        comment_prefixes = {
            'python': '#',
            'javascript': '//',
            'typescript': '//',
            'java': '//',
            'c': '//',
            'cpp': '//',
            'csharp': '//',
            'php': '//',
            'ruby': '#',
            'go': '//',
            'rust': '//',
            'swift': '//',
        }
        
        comment_prefix = comment_prefixes.get(language, '#')
        
        for line in lines:
            stripped = line.strip()
            
            if not stripped:
                blank_lines += 1
            elif stripped.startswith(comment_prefix):
                comment_lines += 1
            else:
                code_lines += 1
            
            line_lengths.append(len(line))
            
            # Analyser l'indentation
            indent_level = len(line) - len(line.lstrip())
            indentations.append(indent_level)
        
        result.update({
            "code_lines": code_lines,
            "comment_lines": comment_lines,
            "blank_lines": blank_lines,
            "average_line_length": sum(line_lengths) / len(line_lengths) if line_lengths else 0,
            "max_line_length": max(line_lengths) if line_lengths else 0,
            "indentation_stats": {
                "average": sum(indentations) / len(indentations) if indentations else 0,
                "max": max(indentations) if indentations else 0
            }
        })
        
        return result
    
    def _analyze_security(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Analyse les problèmes de sécurité potentiels"""
        result = {
            "analysis_type": "security",
            "file": str(file_path),
            "language": language,
            "issues": [],
            "severity_counts": {"high": 0, "medium": 0, "low": 0}
        }
        
        # Patterns de sécurité communs
        security_patterns = {
            r'eval\(': {"severity": "high", "message": "Utilisation d'eval() - risque d'injection de code"},
            r'exec\(': {"severity": "high", "message": "Utilisation d'exec() - risque d'injection de code"},
            r'password\s*=\s*[\'"][^\'"]+[\'"]': {"severity": "medium", "message": "Mot de passe en dur détecté"},
            r'api_key\s*=\s*[\'"][^\'"]+[\'"]': {"severity": "medium", "message": "Clé API en dur détectée"},
            r'subprocess\.call\(': {"severity": "medium", "message": "Utilisation de subprocess - vérifier les entrées"},
            r'os\.system\(': {"severity": "high", "message": "Utilisation d'os.system() - risque d'injection de commande"},
            r'input\(': {"severity": "low", "message": "Utilisation d'input() - valider les entrées utilisateur"},
            r'pickle\.loads?\(': {"severity": "high", "message": "Désérialisation pickle non sécurisée"},
            r'yaml\.load\(': {"severity": "medium", "message": "yaml.load() non sécurisé - utiliser safe_load()"},
        }
        
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            for pattern, info in security_patterns.items():
                if re.search(pattern, line, re.IGNORECASE):
                    issue = {
                        "line": i,
                        "severity": info["severity"],
                        "message": info["message"],
                        "code": line.strip()
                    }
                    result["issues"].append(issue)
                    result["severity_counts"][info["severity"]] += 1
        
        return result
    
    def _analyze_style(self, content: str, language: str, file_path: Path) -> Dict[str, Any]:
        """Analyse le style du code"""
        result = {
            "analysis_type": "style",
            "file": str(file_path),
            "language": language,
            "issues": [],
            "stats": {}
        }
        
        lines = content.split('\n')
        
        # Vérifications de style communes
        for i, line in enumerate(lines, 1):
            # Ligne trop longue
            if len(line) > 100:
                result["issues"].append({
                    "line": i,
                    "type": "line_length",
                    "message": f"Ligne trop longue ({len(line)} caractères)",
                    "severity": "low"
                })
            
            # Espaces en fin de ligne
            if line.endswith(' ') or line.endswith('\t'):
                result["issues"].append({
                    "line": i,
                    "type": "trailing_whitespace",
                    "message": "Espaces en fin de ligne",
                    "severity": "low"
                })
            
            # Mélange d'espaces et de tabulations
            if '\t' in line and '    ' in line:
                result["issues"].append({
                    "line": i,
                    "type": "mixed_indentation",
                    "message": "Mélange d'espaces et de tabulations",
                    "severity": "medium"
                })
        
        return result
    
    def _analyze_directory(self, dir_path: Path, analysis_type: AnalysisType, include_suggestions: bool) -> Dict[str, Any]:
        """Analyse un répertoire entier"""
        result = {
            "analysis_type": f"directory_{analysis_type}",
            "directory": str(dir_path),
            "files": [],
            "summary": {}
        }
        
        # Analyser tous les fichiers de code
        code_extensions = {'.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.c', '.cpp', '.cs', '.php', '.rb', '.go', '.rs'}
        
        for file_path in dir_path.rglob('*'):
            if file_path.is_file() and file_path.suffix in code_extensions:
                try:
                    file_result = self.execute(
                        file_path=str(file_path),
                        analysis_type=analysis_type,
                        include_suggestions=False
                    )
                    if file_result.status == ToolStatus.SUCCESS:
                        result["files"].append(file_result.data)
                except Exception as e:
                    result["files"].append({
                        "file": str(file_path),
                        "error": str(e)
                    })
        
        # Générer un résumé
        if result["files"]:
            result["summary"] = self._generate_directory_summary(result["files"], analysis_type)
        
        return result
    
    def _generate_directory_summary(self, files_data: List[Dict], analysis_type: AnalysisType) -> Dict[str, Any]:
        """Génère un résumé de l'analyse de répertoire"""
        summary = {
            "total_files": len(files_data),
            "languages": {},
            "total_lines": 0,
            "total_functions": 0,
            "total_classes": 0
        }
        
        for file_data in files_data:
            if "error" in file_data:
                continue
            
            language = file_data.get("language", "unknown")
            summary["languages"][language] = summary["languages"].get(language, 0) + 1
            
            if analysis_type in [AnalysisType.METRICS, AnalysisType.COMPLEXITY]:
                summary["total_lines"] += file_data.get("total_lines", 0)
                summary["total_functions"] += len(file_data.get("functions", []))
                summary["total_classes"] += len(file_data.get("classes", []))
        
        return summary
    
    def _generate_suggestions(self, analysis_data: Dict[str, Any], analysis_type: AnalysisType, language: str) -> List[str]:
        """Génère des suggestions d'amélioration"""
        suggestions = []
        
        if analysis_type == AnalysisType.COMPLEXITY:
            complexity = analysis_data.get("cyclomatic_complexity", 0)
            if complexity > 20:
                suggestions.append("La complexité cyclomatique est élevée. Considérez refactoriser en fonctions plus petites.")
            
            functions = analysis_data.get("functions", [])
            for func in functions:
                if func.get("complexity", 0) > 10:
                    suggestions.append(f"La fonction '{func['name']}' est complexe. Considérez la simplifier.")
        
        elif analysis_type == AnalysisType.SECURITY:
            high_issues = analysis_data.get("severity_counts", {}).get("high", 0)
            if high_issues > 0:
                suggestions.append(f"Corrigez les {high_issues} problèmes de sécurité critiques.")
        
        elif analysis_type == AnalysisType.STYLE:
            issues = analysis_data.get("issues", [])
            if issues:
                suggestions.append("Corrigez les problèmes de style pour améliorer la lisibilité.")
        
        elif analysis_type == AnalysisType.METRICS:
            max_line_length = analysis_data.get("max_line_length", 0)
            if max_line_length > 120:
                suggestions.append("Certaines lignes sont très longues. Considérez les raccourcir.")
        
        return suggestions