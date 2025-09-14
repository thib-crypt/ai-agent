"""
Tests pour les tools de codage
"""
import json
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch

import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

from core.base_tool import ToolResult, ToolStatus
from coding_assistant.tools.file_operations import FileOperationsTool, FileAction
from coding_assistant.tools.code_analysis import CodeAnalysisTool, AnalysisType
from coding_assistant.tools.project_context import ProjectContextTool, ContextAction


class TestFileOperationsTool:
    """Tests pour FileOperationsTool"""
    
    def setup_method(self):
        """Configuration avant chaque test"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.tool = FileOperationsTool()
    
    def teardown_method(self):
        """Nettoyage après chaque test"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_create_file(self):
        """Test de création de fichier"""
        file_path = self.temp_dir / "test_file.py"
        content = "print('Hello, World!')"
        
        result = self.tool.execute(
            action=FileAction.CREATE,
            file_path=str(file_path),
            content=content
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert file_path.exists()
        assert file_path.read_text() == content
        assert result.data["created"] is True
    
    def test_create_file_already_exists(self):
        """Test de création d'un fichier qui existe déjà"""
        file_path = self.temp_dir / "existing_file.py"
        file_path.write_text("existing content")
        
        result = self.tool.execute(
            action=FileAction.CREATE,
            file_path=str(file_path),
            content="new content"
        )
        
        assert result.status == ToolStatus.ERROR
        assert result.error and "existe déjà" in result.error
    
    def test_read_file(self):
        """Test de lecture de fichier"""
        file_path = self.temp_dir / "test_read.py"
        content = "def hello():\n    return 'Hello!'"
        file_path.write_text(content)
        
        result = self.tool.execute(
            action=FileAction.READ,
            file_path=str(file_path)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["content"] == content
        assert result.data["lines"] == 2
        assert result.data["size"] > 0
    
    def test_read_nonexistent_file(self):
        """Test de lecture d'un fichier inexistant"""
        file_path = self.temp_dir / "nonexistent.py"
        
        result = self.tool.execute(
            action=FileAction.READ,
            file_path=str(file_path)
        )
        
        assert result.status == ToolStatus.ERROR
        assert result.error and "n'existe pas" in result.error
    
    def test_update_file(self):
        """Test de mise à jour de fichier"""
        file_path = self.temp_dir / "test_update.py"
        original_content = "print('original')"
        new_content = "print('updated')"
        file_path.write_text(original_content)
        
        result = self.tool.execute(
            action=FileAction.UPDATE,
            file_path=str(file_path),
            content=new_content
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert file_path.read_text() == new_content
        assert result.data["changed"] is True
        
        # Vérifier que le backup a été créé
        backup_path = Path(result.data["backup_path"])
        assert backup_path.exists()
        assert backup_path.read_text() == original_content
    
    def test_delete_file(self):
        """Test de suppression de fichier"""
        file_path = self.temp_dir / "to_delete.py"
        file_path.write_text("content to delete")
        
        result = self.tool.execute(
            action=FileAction.DELETE,
            file_path=str(file_path)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert not file_path.exists()
        assert result.data["deleted"] is True
    
    def test_list_directory(self):
        """Test de listage de répertoire"""
        # Créer quelques fichiers de test
        (self.temp_dir / "file1.py").write_text("content1")
        (self.temp_dir / "file2.js").write_text("content2")
        (self.temp_dir / "subdir").mkdir()
        
        result = self.tool.execute(
            action=FileAction.LIST_DIR,
            file_path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["total_items"] == 3
        assert result.data["files"] == 2
        assert result.data["directories"] == 1
        
        # Vérifier que les fichiers sont dans la liste
        file_names = [item["name"] for item in result.data["items"]]
        assert "file1.py" in file_names
        assert "file2.js" in file_names
        assert "subdir" in file_names
    
    def test_copy_file(self):
        """Test de copie de fichier"""
        source_path = self.temp_dir / "source.py"
        dest_path = self.temp_dir / "destination.py"
        content = "def test(): pass"
        source_path.write_text(content)
        
        result = self.tool.execute(
            action=FileAction.COPY,
            file_path=str(source_path),
            destination=str(dest_path)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert source_path.exists()  # Source toujours présent
        assert dest_path.exists()    # Destination créée
        assert dest_path.read_text() == content
    
    def test_move_file(self):
        """Test de déplacement de fichier"""
        source_path = self.temp_dir / "source.py"
        dest_path = self.temp_dir / "moved.py"
        content = "def test(): pass"
        source_path.write_text(content)
        
        result = self.tool.execute(
            action=FileAction.MOVE,
            file_path=str(source_path),
            destination=str(dest_path)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert not source_path.exists()  # Source supprimé
        assert dest_path.exists()        # Destination créée
        assert dest_path.read_text() == content
    
    def test_security_system_path(self):
        """Test de sécurité pour les chemins système"""
        result = self.tool.execute(
            action=FileAction.READ,
            file_path="/etc/passwd"  # Chemin système dangereux
        )
        
        assert result.status == ToolStatus.ERROR
        assert result.error and "Accès refusé" in result.error


class TestCodeAnalysisTool:
    """Tests pour CodeAnalysisTool"""
    
    def setup_method(self):
        """Configuration avant chaque test"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.tool = CodeAnalysisTool()
    
    def teardown_method(self):
        """Nettoyage après chaque test"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_syntax_analysis_valid_python(self):
        """Test d'analyse syntaxique sur du Python valide"""
        file_path = self.temp_dir / "valid.py"
        file_path.write_text("""
def hello_world():
    return "Hello, World!"

if __name__ == "__main__":
    print(hello_world())
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.SYNTAX
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["valid"] is True
        assert result.data["language"] == "python"
        assert result.data["ast_valid"] is True
    
    def test_syntax_analysis_invalid_python(self):
        """Test d'analyse syntaxique sur du Python invalide"""
        file_path = self.temp_dir / "invalid.py"
        file_path.write_text("""
def hello_world(
    return "Hello, World!"  # Parenthèse manquante
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.SYNTAX
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["valid"] is False
        assert result.data["ast_valid"] is False
        assert len(result.data["errors"]) > 0
    
    def test_complexity_analysis(self):
        """Test d'analyse de complexité"""
        file_path = self.temp_dir / "complex.py"
        file_path.write_text("""
def complex_function(x, y, z):
    if x > 0:
        if y > 0:
            for i in range(z):
                if i % 2 == 0:
                    print(i)
                else:
                    continue
        elif y < 0:
            while z > 0:
                z -= 1
                if z % 3 == 0:
                    break
    else:
        try:
            return x / y
        except ZeroDivisionError:
            return 0
    return x + y + z

class TestClass:
    def method1(self):
        pass
    
    def method2(self, param):
        return param * 2
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.COMPLEXITY
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["total_lines"] > 0
        assert result.data["cyclomatic_complexity"] > 1
        assert len(result.data["functions"]) >= 1
        assert len(result.data["classes"]) >= 1
    
    def test_dependencies_analysis(self):
        """Test d'analyse des dépendances"""
        file_path = self.temp_dir / "with_imports.py"
        file_path.write_text("""
import os
import sys
from pathlib import Path
from typing import Dict, List
from datetime import datetime, timedelta

def main():
    pass
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.DEPENDENCIES
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert len(result.data["imports"]) >= 5
        assert len(result.data["external_dependencies"]) >= 5
        
        # Vérifier quelques imports spécifiques
        import_modules = [imp["module"] for imp in result.data["imports"]]
        assert "os" in import_modules
        assert "pathlib" in import_modules
    
    def test_structure_analysis(self):
        """Test d'analyse de structure"""
        file_path = self.temp_dir / "structured.py"
        file_path.write_text("""
class Calculator:
    def __init__(self):
        self.history = []
    
    def add(self, a, b):
        result = a + b
        self.history.append(f"add({a}, {b}) = {result}")
        return result
    
    def _private_method(self):
        return "private"

def standalone_function():
    return "standalone"
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.STRUCTURE
        )
        
        assert result.status == ToolStatus.SUCCESS
        
        # Vérifier la structure détectée
        elements = result.data["elements"]
        classes = [e for e in elements if e["type"] == "class"]
        functions = [e for e in elements if e["type"] == "function"]
        
        assert len(classes) == 1
        assert classes[0]["name"] == "Calculator"
        assert len(classes[0]["methods"]) >= 3  # __init__, add, _private_method
        
        assert len(functions) == 1
        assert functions[0]["name"] == "standalone_function"
    
    def test_metrics_analysis(self):
        """Test d'analyse des métriques"""
        file_path = self.temp_dir / "metrics_test.py"
        file_path.write_text("""# This is a comment
def function_with_metrics():
    # Another comment
    x = 1
    y = 2
    
    # More comments
    return x + y

# Final comment
""")
        
        result = self.tool.execute(
            file_path=str(file_path),
            analysis_type=AnalysisType.METRICS
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["total_lines"] > 0
        assert result.data["code_lines"] > 0
        assert result.data["comment_lines"] > 0
        assert result.data["blank_lines"] >= 0
        assert result.data["average_line_length"] > 0
    
    def test_directory_analysis(self):
        """Test d'analyse de répertoire"""
        # Créer plusieurs fichiers Python
        (self.temp_dir / "file1.py").write_text("def func1(): pass")
        (self.temp_dir / "file2.py").write_text("def func2(): pass")
        (self.temp_dir / "subdir").mkdir()
        (self.temp_dir / "subdir" / "file3.py").write_text("def func3(): pass")
        
        result = self.tool.execute(
            file_path=str(self.temp_dir),
            analysis_type=AnalysisType.STRUCTURE
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["analysis_type"] == "directory_structure"
        assert len(result.data["files"]) >= 3
        assert "summary" in result.data


class TestProjectContextTool:
    """Tests pour ProjectContextTool"""
    
    def setup_method(self):
        """Configuration avant chaque test"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.tool = ProjectContextTool()
    
    def teardown_method(self):
        """Nettoyage après chaque test"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_scan_project(self):
        """Test de scan de projet"""
        # Créer une structure de projet simple
        (self.temp_dir / "main.py").write_text("print('Hello')")
        (self.temp_dir / "utils.py").write_text("def helper(): pass")
        (self.temp_dir / "README.md").write_text("# Project")
        (self.temp_dir / "src").mkdir()
        (self.temp_dir / "src" / "module.py").write_text("class Module: pass")
        
        result = self.tool.execute(
            action=ContextAction.SCAN,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "scan"
        assert result.data["statistics"]["total_files"] >= 4
        assert result.data["statistics"]["code_files"] >= 3
        assert len(result.data["files"]) >= 4
    
    def test_summarize_project(self):
        """Test de résumé de projet"""
        # Créer un projet Python simple
        (self.temp_dir / "main.py").write_text("def main(): pass")
        (self.temp_dir / "requirements.txt").write_text("requests==2.28.0")
        (self.temp_dir / "setup.py").write_text("from setuptools import setup")
        
        result = self.tool.execute(
            action=ContextAction.SUMMARIZE,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "summarize"
        assert result.data["project_name"] == self.temp_dir.name
        assert len(result.data["summary"]["main_languages"]) > 0
        assert result.data["summary"]["project_type"] != "unknown"
    
    def test_find_patterns(self):
        """Test de détection de patterns"""
        # Créer une structure avec patterns reconnaissables
        (self.temp_dir / "src").mkdir()
        (self.temp_dir / "test").mkdir()
        (self.temp_dir / "models.py").write_text("class Model: pass")
        (self.temp_dir / "views.py").write_text("def view(): pass")
        (self.temp_dir / "controllers.py").write_text("def controller(): pass")
        
        result = self.tool.execute(
            action=ContextAction.FIND_PATTERNS,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "find_patterns"
        assert "patterns" in result.data
        
        # Vérifier que les patterns MVC et src/test sont détectés
        architecture_patterns = result.data["patterns"]["architecture"]
        assert any("src/test" in pattern for pattern in architecture_patterns)
        assert any("MVC" in pattern for pattern in architecture_patterns)
    
    def test_get_project_info(self):
        """Test d'obtention d'informations de projet"""
        # Créer un projet avec des fichiers de configuration
        (self.temp_dir / "package.json").write_text('{"name": "test-project"}')
        (self.temp_dir / ".git").mkdir()
        (self.temp_dir / ".git" / "HEAD").write_text("ref: refs/heads/main")
        
        result = self.tool.execute(
            action=ContextAction.GET_PROJECT_INFO,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "get_project_info"
        assert result.data["exists"] is True
        assert result.data["is_directory"] is True
        assert "package.json" in result.data["config_files"]
        assert result.data["git_info"]["is_git_repo"] is True
    
    def test_analyze_structure(self):
        """Test d'analyse de structure hiérarchique"""
        # Créer une structure hiérarchique
        (self.temp_dir / "level1").mkdir()
        (self.temp_dir / "level1" / "level2").mkdir()
        (self.temp_dir / "level1" / "level2" / "deep_file.py").write_text("# Deep")
        (self.temp_dir / "root_file.py").write_text("# Root")
        
        result = self.tool.execute(
            action=ContextAction.ANALYZE_STRUCTURE,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "analyze_structure"
        assert "tree" in result.data
        assert "depth_analysis" in result.data
        assert result.data["organization_score"] > 0
    
    def test_find_files_with_filter(self):
        """Test de recherche de fichiers avec filtres"""
        # Créer différents types de fichiers
        (self.temp_dir / "script.py").write_text("# Python")
        (self.temp_dir / "app.js").write_text("// JavaScript")
        (self.temp_dir / "style.css").write_text("/* CSS */")
        (self.temp_dir / "README.md").write_text("# Markdown")
        
        result = self.tool.execute(
            action=ContextAction.FIND_FILES,
            path=str(self.temp_dir),
            include_patterns=["*.py", "*.js"],
            language_filter="python"
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "find_files"
        
        # Vérifier que seuls les fichiers Python sont retournés
        found_files = result.data["found_files"]
        python_files = [f for f in found_files if f.get("language") == "python"]
        assert len(python_files) >= 1
        assert all(".py" in f["name"] for f in python_files)
    
    def test_get_dependencies_python(self):
        """Test d'analyse des dépendances Python"""
        # Créer un requirements.txt
        (self.temp_dir / "requirements.txt").write_text("""
requests==2.28.0
flask>=2.0.0
pytest
""")
        
        result = self.tool.execute(
            action=ContextAction.GET_DEPENDENCIES,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        assert result.data["action"] == "get_dependencies"
        assert "requirements.txt" in result.data["dependencies"]
        
        deps = result.data["dependencies"]["requirements.txt"]["production"]
        assert "requests" in deps
        assert "flask" in deps
        assert "pytest" in deps
    
    def test_get_dependencies_nodejs(self):
        """Test d'analyse des dépendances Node.js"""
        # Créer un package.json
        package_json = {
            "name": "test-project",
            "dependencies": {
                "express": "^4.18.0",
                "lodash": "^4.17.21"
            },
            "devDependencies": {
                "jest": "^28.0.0",
                "eslint": "^8.15.0"
            }
        }
        (self.temp_dir / "package.json").write_text(
            json.dumps(package_json, indent=2)
        )
        
        result = self.tool.execute(
            action=ContextAction.GET_DEPENDENCIES,
            path=str(self.temp_dir)
        )
        
        assert result.status == ToolStatus.SUCCESS
        deps = result.data["dependencies"]["package.json"]
        assert "express" in deps["production"]
        assert "lodash" in deps["production"]
        assert "jest" in deps["development"]
        assert "eslint" in deps["development"]


if __name__ == "__main__":
    # Tests can be run with: python -m pytest tests/test_tools.py
    print("Run tests with: python -m pytest tests/test_tools.py")