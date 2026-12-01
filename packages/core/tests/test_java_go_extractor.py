"""
Java and Go import extraction.

Before this, ``.java`` and ``.go`` files were inventoried but never read: only
``pom.xml``, ``build.gradle`` and ``go.mod`` could produce evidence. The extractor
is regexes (see ``java_go.py``), and keeps an import only when it names an SDK or
framework token already in ``ai_signals.json``.
"""

from __future__ import annotations

import pytest
from opencomplai_core.models import EvidenceScope
from opencomplai_core.scanner.extractors.java_go import (
    parse_go_source,
    parse_java_source,
)


def java(source: str) -> list[tuple[str, str]]:
    return [
        (i.module, i.location)
        for i in parse_java_source(source, "App.java", EvidenceScope.PROD)
    ]


def go(source: str) -> list[tuple[str, str]]:
    return [
        (i.module, i.location)
        for i in parse_go_source(source, "main.go", EvidenceScope.PROD)
    ]


def test_java_import_forms_and_line_numbers():
    source = (
        "package app;\n"
        "\n"
        "import java.util.List;\n"
        "import com.openai.client.OpenAIClient;\n"
        "import static com.openai.models.ChatModel.GPT_4O;\n"
        "import org.apache.commons.lang3.StringUtils;\n"
        "import ai.onnxruntime.*;\n"
    )

    assert java(source) == [
        ("com.openai.client.OpenAIClient", "App.java:4"),
        ("com.openai.models.ChatModel.GPT_4O", "App.java:5"),
        ("ai.onnxruntime", "App.java:7"),
    ]


def test_java_comments_do_not_become_imports_and_keep_line_numbers():
    source = (
        "/* import com.openai.client.OpenAIClient;\n"
        "   still a comment */\n"
        "// import com.anthropic.client.AnthropicClient;\n"
        "import com.anthropic.client.AnthropicClient;\n"
    )

    assert java(source) == [("com.anthropic.client.AnthropicClient", "App.java:4")]


def test_java_first_party_and_near_miss_imports_are_ignored():
    source = (
        "import com.acme.credit.CreditService;\n"
        "import com.acme.scoring.Ranker;\n"
        "import org.opencv.core.Mat;\n"
        "import org.replicatedhq.Cache;\n"
        "import com.example.openaiish.Thing;\n"
    )

    assert java(source) == []


def test_go_single_aliased_blank_and_dot_imports():
    source = (
        "package main\n"
        "\n"
        'import "fmt"\n'
        'import openai "github.com/sashabaranov/go-openai"\n'
        'import _ "github.com/anthropics/anthropic-sdk-go"\n'
    )

    assert go(source) == [
        ("github.com/sashabaranov/go-openai", "main.go:4"),
        ("github.com/anthropics/anthropic-sdk-go", "main.go:5"),
    ]


def test_go_import_block_with_comments_and_aliases():
    source = (
        "package main\n"
        "\n"
        "import (\n"
        '\t"context"\n'
        "\n"
        "\t// the SDK\n"
        '\topenai "github.com/sashabaranov/go-openai"\n'
        '\t"github.com/gin-gonic/gin"\n'
        '\t_ "github.com/cohere-ai/cohere-go/v2"\n'
        ")\n"
        "\n"
        "func main() {}\n"
    )

    assert go(source) == [
        ("github.com/sashabaranov/go-openai", "main.go:7"),
        ("github.com/cohere-ai/cohere-go/v2", "main.go:9"),
    ]


def test_go_first_spec_after_the_paren_on_the_same_line():
    assert go('import ("github.com/sashabaranov/go-openai")\n') == [
        ("github.com/sashabaranov/go-openai", "main.go:1")
    ]


def test_go_commented_import_and_non_import_strings_are_ignored():
    source = (
        "package main\n"
        '// import "github.com/sashabaranov/go-openai"\n'
        "/* import (\n"
        '\t"github.com/sashabaranov/go-openai"\n'
        ") */\n"
        "func main() {\n"
        '\tx := "github.com/sashabaranov/go-openai"\n'
        "\t_ = x\n"
        "}\n"
    )

    assert go(source) == []


@pytest.mark.parametrize(
    "source",
    [
        'import "github.com/gin-gonic/gin"\n',
        'import "github.com/replicatedhq/troubleshoot"\n',
        'import "example.com/app/credit"\n',
        'import "gocv.io/x/gocv"\n',
    ],
)
def test_go_non_ai_and_near_miss_imports_are_ignored(source: str):
    assert go(source) == []
