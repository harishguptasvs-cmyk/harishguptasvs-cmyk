import os
import json
import pytest
from index_code import CodeIndexer

def test_is_ignored():
    indexer = CodeIndexer(".")
    assert indexer.is_ignored(".git") is True
    assert indexer.is_ignored("node_modules/some_package") is True
    assert indexer.is_ignored("my_project/src/index.py") is False

def test_count_lines():
    indexer = CodeIndexer(".")
    python_code = (
        "def hello():\n"
        "    # This is a comment\n"
        "    print('Hello World')\n"
        "\"\"\"Multiline comment\"\"\"\n"
        "\n"
    )
    metrics = indexer.count_lines(python_code, ".py")
    assert metrics["total_lines"] == 5
    assert metrics["blank_lines"] == 1
    # # This is a comment and Multiline comment
    assert metrics["comment_lines"] == 2
    assert metrics["code_lines"] == 2

def test_parse_python():
    indexer = CodeIndexer(".")
    python_code = (
        "class Foo:\n"
        "    def bar(self):\n"
        "        pass\n"
        "def top_level():\n"
        "    pass\n"
    )
    structure = indexer.parse_python(python_code)
    assert "Foo" in structure["classes"]
    assert "bar" in structure["functions"]
    assert "top_level" in structure["functions"]

def test_parse_regex_js():
    indexer = CodeIndexer(".")
    js_code = (
        "class User {\n"
        "  constructor(name) {\n"
        "    this.name = name;\n"
        "  }\n"
        "}\n"
        "function greet() {\n"
        "  console.log('hi');\n"
        "}\n"
        "const calculate = (a, b) => a + b;\n"
    )
    structure = indexer.parse_regex(js_code, ".js")
    assert "User" in structure["classes"]
    assert "greet" in structure["functions"]
    assert "calculate" in structure["functions"]

def test_parse_regex_java():
    indexer = CodeIndexer(".")
    java_code = (
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        "        System.out.println(\"Hello\");\n"
        "    }\n"
        "    private int getValue() {\n"
        "        return 42;\n"
        "    }\n"
        "}\n"
    )
    structure = indexer.parse_regex(java_code, ".java")
    assert "Main" in structure["classes"]
    assert "main" in structure["functions"]
    assert "getValue" in structure["functions"]

def test_indexer_run(tmp_path):
    # Create mock directory structure
    src_dir = tmp_path / "src"
    src_dir.mkdir()

    py_file = src_dir / "app.py"
    py_file.write_text(
        "class App:\n"
        "    def run(self):\n"
        "        # start app\n"
        "        print('Running')\n"
    )

    js_file = src_dir / "index.js"
    js_file.write_text(
        "function start() {\n"
        "  // init\n"
        "  alert('Start');\n"
        "}\n"
    )

    ignored_dir = src_dir / "node_modules"
    ignored_dir.mkdir()
    ignored_file = ignored_dir / "dep.js"
    ignored_file.write_text("console.log('ignored');")

    indexer = CodeIndexer(str(tmp_path))
    res = indexer.run()

    assert res["metadata"]["total_files_indexed"] == 2
    assert "Python" in res["metadata"]["languages_found"]
    assert "JavaScript" in res["metadata"]["languages_found"]

    files = {f["file_name"]: f for f in res["files"]}
    assert "app.py" in files
    assert "index.js" in files
    assert "dep.js" not in files

    assert "App" in files["app.py"]["structure"]["classes"]
    assert "run" in files["app.py"]["structure"]["functions"]
    assert "start" in files["index.js"]["structure"]["functions"]
