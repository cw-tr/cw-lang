"""
CW Docs Generator — Phase 15
Generates Markdown documentation from CW source files.
Reads !: doc comments, fn/class/struct signatures.

Usage:
    python3 -m compiler.docs input.cws [-o output.md]

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Optional
from compiler.lexer  import Lexer
from compiler.parser import Parser
from compiler.ast_nodes import (
    Program, FnDecl, ClassDecl, StructDecl,
    TraitDecl, UseDecl
)


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class DocItem:
    kind:       str          # "fn" | "class" | "struct" | "trait" | "const" | "use"
    name:       str
    signature:  str          # CW source signature
    doc:        str = ""     # !: comment preceding this item
    layer:      str = ""     # metal / sys / app
    is_async:   bool = False
    params:     list = field(default_factory=list)
    return_type:str = "void"

@dataclass
class DocModule:
    source_file: str
    layer:       str
    items:       list[DocItem] = field(default_factory=list)
    module_doc:  str = ""   # first block-level !:{ ... } comment


# ---------------------------------------------------------------------------
# DocExtractor
# ---------------------------------------------------------------------------

class DocExtractor:
    """
    Extracts documentation from a CW source file.
    Two sources: AST nodes + raw source for !: comment extraction.
    """

    def __init__(self, source: str, filename: str = "<source>"):
        self.source   = source
        self.filename = filename
        self._lines   = source.splitlines()
        self._comments: dict[int, str] = {}  # line_no → doc comment text

    def extract(self) -> DocModule:
        self._extract_comments()
        tokens  = Lexer(self.source).tokenize()
        ast     = Parser(tokens).parse()
        module  = DocModule(
            source_file = self.filename,
            layer       = ast.layer or "",
            module_doc  = self._extract_module_doc(),
        )
        for node in ast.statements:
            item = self._node_to_item(node, ast.layer or "")
            if item:
                module.items.append(item)
        return module

    # ------------------------------------------------------------------
    # Comment extraction
    # ------------------------------------------------------------------

    def _extract_comments(self):
        """Collect !: comment lines and associate with next code line."""
        i = 0
        while i < len(self._lines):
            line = self._lines[i].strip()
            if line.startswith("!:{"):
                # Multi-line block comment
                block = []
                i += 1
                while i < len(self._lines) and not self._lines[i].strip().startswith("}"):
                    block.append(self._lines[i].strip())
                    i += 1
                # Associate with next non-empty line
                j = i + 1
                while j < len(self._lines) and not self._lines[j].strip():
                    j += 1
                self._comments[j] = "\n".join(block).strip()
            elif line.startswith("!:"):
                text = line[2:].strip()
                # Associate with next code line
                j = i + 1
                while j < len(self._lines) and not self._lines[j].strip():
                    j += 1
                self._comments[j] = text
            i += 1

    def _extract_module_doc(self) -> str:
        """Extract first !:{ } block as module-level doc."""
        src = self.source.strip()
        m = re.search(r'!:\{(.*?)\}', src, re.DOTALL)
        if m:
            return m.group(1).strip()
        return ""

    # ------------------------------------------------------------------
    # Node → DocItem
    # ------------------------------------------------------------------

    def _node_to_item(self, node, layer: str) -> Optional[DocItem]:
        if isinstance(node, FnDecl):
            return self._fn_item(node, layer)
        if isinstance(node, ClassDecl):
            return self._class_item(node, layer)
        if isinstance(node, StructDecl):
            return self._struct_item(node, layer)
        if isinstance(node, TraitDecl):
            return DocItem(kind="trait", name=node.name,
                           signature=f"trait {node.name}",
                           doc=self._comments.get(node.line, ""), layer=layer)
        return None

    def _fn_item(self, node: FnDecl, layer: str) -> DocItem:
        params_str = ", ".join(
            f"{p.name}: {p.type_hint}" if p.type_hint else p.name
            for p in node.params
        )
        ret  = f" -> {node.return_type}" if node.return_type else ""
        asyn = "async " if node.is_async else ""
        sig  = f"{asyn}fn {node.name}({params_str}){ret}"
        # Comment dict key = next code line after comment.
        # Try node.line and node.line-1 (off-by-one across parsers)
        doc = (self._comments.get(node.line, "") or
               self._comments.get(node.line - 1, ""))
        return DocItem(
            kind        = "fn",
            name        = node.name,
            signature   = sig,
            doc         = doc,
            layer       = layer,
            is_async    = node.is_async,
            params      = [(p.name, str(p.type_hint.name) if hasattr(p.type_hint,'name') else str(p.type_hint)) for p in node.params],
            return_type = (node.return_type.name if hasattr(node.return_type,'name') else str(node.return_type)) if node.return_type else "void",
        )

    def _class_item(self, node: ClassDecl, layer: str) -> DocItem:
        return DocItem(kind="class", name=node.name,
                       signature=f"class {node.name}",
                       doc=self._comments.get(node.line, ""), layer=layer)

    def _struct_item(self, node: StructDecl, layer: str) -> DocItem:
        return DocItem(kind="struct", name=node.name,
                       signature=f"struct {node.name}",
                       doc=self._comments.get(node.line, ""), layer=layer)


# ---------------------------------------------------------------------------
# MarkdownRenderer
# ---------------------------------------------------------------------------

class MarkdownRenderer:
    """Renders a DocModule to Markdown."""

    LAYER_BADGE = {
        "metal": "🔩 `@metal`",
        "sys":   "⚙️ `@sys`",
        "app":   "📱 `@app`",
        "":      "",
    }

    def render(self, module: DocModule) -> str:
        lines = []

        # Title
        fname = module.source_file.replace("\\", "/").split("/")[-1]
        badge = self.LAYER_BADGE.get(module.layer, "")
        lines.append(f"# {fname}  {badge}")
        lines.append("")

        if module.module_doc:
            lines.append(module.module_doc)
            lines.append("")

        # Group by kind
        fns      = [i for i in module.items if i.kind == "fn"]
        classes  = [i for i in module.items if i.kind == "class"]
        structs  = [i for i in module.items if i.kind == "struct"]
        traits   = [i for i in module.items if i.kind == "trait"]

        if fns:
            lines.append("## Functions\n")
            for item in fns:
                async_tag = " *(async)*" if item.is_async else ""
                lines.append(f"### `{item.name}`{async_tag}")
                lines.append(f"```cw\n{item.signature}\n```")
                if item.doc:
                    lines.append(item.doc)
                if item.params:
                    lines.append("\n**Parameters:**")
                    for name, typ in item.params:
                        t = f"`{typ}`" if typ else "*inferred*"
                        lines.append(f"- `{name}` — {t}")
                lines.append(f"\n**Returns:** `{item.return_type}`\n")
                lines.append("---\n")

        for section_name, items in [("Classes", classes), ("Structs", structs), ("Traits", traits)]:
            if items:
                lines.append(f"## {section_name}\n")
                for item in items:
                    lines.append(f"### `{item.name}`")
                    lines.append(f"```cw\n{item.signature}\n```")
                    if item.doc:
                        lines.append(item.doc)
                    lines.append("---\n")

        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_docs(source: str, filename: str = "<source>") -> str:
    """Generate Markdown docs from CW source. Single call API."""
    module = DocExtractor(source, filename).extract()
    return MarkdownRenderer().render(module)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys, argparse
    ap = argparse.ArgumentParser(prog="cw docs")
    ap.add_argument("file", help="CW source file (.cws)")
    ap.add_argument("-o", "--output", help="Output .md file")
    args = ap.parse_args()

    src = open(args.file, encoding="utf-8").read()
    md  = generate_docs(src, args.file)

    if args.output:
        open(args.output, "w", encoding="utf-8").write(md)
        print(f"✅  {args.output}")
    else:
        print(md)
