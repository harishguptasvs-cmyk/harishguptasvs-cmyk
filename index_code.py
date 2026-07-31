import os
import json
import re
import ast
from typing import Dict, List, Any

# Supported file extensions and their corresponding languages
SUPPORTED_EXTENSIONS = {
    '.py': 'Python',
    '.js': 'JavaScript',
    '.jsx': 'React JS',
    '.ts': 'TypeScript',
    '.tsx': 'React TS',
    '.java': 'Java',
    '.html': 'HTML',
    '.css': 'CSS',
    '.cpp': 'C++',
    '.c': 'C',
    '.go': 'Go',
    '.rs': 'Rust',
}

class CodeIndexer:
    def __init__(self, root_dir: str):
        self.root_dir = os.path.abspath(root_dir)
        self.index = {
            "metadata": {
                "root_directory": self.root_dir,
                "total_files_indexed": 0,
                "languages_found": {}
            },
            "files": []
        }

    def is_ignored(self, path: str) -> bool:
        # Ignore common directories
        ignored_dirs = {'.git', 'node_modules', '__pycache__', 'dist', 'build', 'env', 'venv', '.pytest_cache'}
        parts = os.path.split(path)
        for part in parts:
            if part in ignored_dirs:
                return True
        return False

    def count_lines(self, content: str, ext: str) -> Dict[str, int]:
        lines = content.splitlines()
        total = len(lines)
        blank = sum(1 for line in lines if not line.strip())
        comment = 0

        # Simple comment counting heuristics
        if ext == '.py':
            for line in lines:
                stripped = line.strip()
                if stripped.startswith('#') or (stripped.startswith('"""') or stripped.startswith("'''")):
                    comment += 1
        elif ext in ['.js', '.jsx', '.ts', '.tsx', '.java', '.cpp', '.c', '.go', '.rs']:
            in_block = False
            for line in lines:
                stripped = line.strip()
                if in_block:
                    comment += 1
                    if '*/' in stripped:
                        in_block = False
                elif stripped.startswith('/*'):
                    comment += 1
                    if '*/' not in stripped:
                        in_block = True
                elif stripped.startswith('//'):
                    comment += 1
        elif ext in ['.html', '.xml']:
            in_block = False
            for line in lines:
                stripped = line.strip()
                if in_block:
                    comment += 1
                    if '-->' in stripped:
                        in_block = False
                elif stripped.startswith('<!--'):
                    comment += 1
                    if '-->' not in stripped:
                        in_block = True
        elif ext == '.css':
            in_block = False
            for line in lines:
                stripped = line.strip()
                if in_block:
                    comment += 1
                    if '*/' in stripped:
                        in_block = False
                elif stripped.startswith('/*'):
                    comment += 1
                    if '*/' not in stripped:
                        in_block = True

        return {
            "total_lines": total,
            "blank_lines": blank,
            "comment_lines": comment,
            "code_lines": total - blank - comment
        }

    def parse_python(self, content: str) -> Dict[str, List[str]]:
        classes = []
        functions = []
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    classes.append(node.name)
                elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                    functions.append(node.name)
        except SyntaxError:
            # Fall back to regex if syntax error (e.g. incomplete file)
            classes = re.findall(r'^\s*class\s+(\w+)', content, re.MULTILINE)
            functions = re.findall(r'^\s*def\s+(\w+)', content, re.MULTILINE)
        return {"classes": sorted(list(set(classes))), "functions": sorted(list(set(functions)))}

    def parse_regex(self, content: str, ext: str) -> Dict[str, List[str]]:
        classes = []
        functions = []

        # General pattern matching for languages like JS/Java/C++
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            # Match classes: class MyClass ...
            classes = re.findall(r'class\s+(\w+)', content)
            # Match functions: function funcName( or const funcName = ( or method() {
            functions = re.findall(r'function\s+(\w+)', content)
            arrow_funcs = re.findall(r'(?:const|let|var)\s+(\w+)\s*=\s*(?:\([^)]*\)|_|\w+)\s*=>', content)
            methods = re.findall(r'^\s*(?!function|class|const|let|var|if|for|while|switch|catch)(\w+)\s*\([^)]*\)\s*\{', content, re.MULTILINE)
            functions.extend(arrow_funcs)
            functions.extend(methods)
        elif ext == '.java':
            # Match classes/interfaces
            classes = re.findall(r'(?:public|private|protected|static|final|\s)*\s+(?:class|interface|enum)\s+(\w+)', content)
            # Match methods: public void method( or static String getThing(
            functions = re.findall(r'(?:public|protected|private|static|\s) +[\w\<\>\[\]]+\s+(\w+)\s*\(', content)
            # Filter common keywords
            keywords = {'if', 'for', 'while', 'switch', 'catch', 'synchronized', 'new', 'return'}
            functions = [f for f in functions if f not in keywords]
        elif ext in ['.cpp', '.c']:
            # Classes
            classes = re.findall(r'class\s+(\w+)', content)
            # Functions: type name(...) {
            functions = re.findall(r'^\s*[\w:<>\*&]+\s+(\w+)\s*\([^)]*\)\s*\{', content, re.MULTILINE)
        elif ext == '.go':
            # Functions: func Name(...)
            functions = re.findall(r'func\s+(?:\([^)]*\)\s+)?(\w+)\s*\(', content)
        elif ext == '.rs':
            # Structs/Traits
            classes = re.findall(r'(?:pub\s+)?(?:struct|trait|enum)\s+(\w+)', content)
            # Functions: fn name(...)
            functions = re.findall(r'(?:pub\s+)?fn\s+(\w+)', content)

        # Remove duplicates
        return {
            "classes": sorted(list(set(classes))),
            "functions": sorted(list(set(functions)))
        }

    def index_file(self, filepath: str) -> Dict[str, Any]:
        _, ext = os.path.splitext(filepath)
        ext = ext.lower()
        language = SUPPORTED_EXTENSIONS.get(ext, 'Unknown')

        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            return {"error": str(e)}

        line_info = self.count_lines(content, ext)

        if ext == '.py':
            ast_info = self.parse_python(content)
        else:
            ast_info = self.parse_regex(content, ext)

        relative_path = os.path.relpath(filepath, self.root_dir)

        return {
            "file_name": os.path.basename(filepath),
            "relative_path": relative_path,
            "language": language,
            "extension": ext,
            "metrics": line_info,
            "structure": ast_info
        }

    def run(self) -> Dict[str, Any]:
        for root, dirs, files in os.walk(self.root_dir):
            # Prune ignored directories in-place to avoid walking into them
            dirs[:] = [d for d in dirs if not self.is_ignored(os.path.join(root, d))]

            for file in files:
                filepath = os.path.join(root, file)
                if self.is_ignored(filepath):
                    continue

                _, ext = os.path.splitext(file)
                if ext.lower() in SUPPORTED_EXTENSIONS:
                    file_info = self.index_file(filepath)
                    if "error" not in file_info:
                        self.index["files"].append(file_info)
                        lang = file_info["language"]
                        self.index["metadata"]["languages_found"][lang] = \
                            self.index["metadata"]["languages_found"].get(lang, 0) + 1

        self.index["metadata"]["total_files_indexed"] = len(self.index["files"])
        return self.index

    def save_index(self, output_path: str):
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.index, f, indent=2)

if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    output = sys.argv[2] if len(sys.argv) > 2 else "code_index.json"

    indexer = CodeIndexer(target)
    result = indexer.run()
    indexer.save_index(output)
    print(f"Indexing complete. Indexed {result['metadata']['total_files_indexed']} files.")
    print(f"Results saved to {output}")
