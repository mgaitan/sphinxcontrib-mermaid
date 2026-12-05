"""The ``mermaid`` and ``autoclasstree`` directives."""

from __future__ import annotations

import re
import textwrap
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from docutils import nodes
from docutils.parsers.rst import Directive, directives
from docutils.statemachine import StringList
from sphinx import addnodes
from sphinx.errors import NoUri
from sphinx.ext.autodoc.mock import mock
from sphinx.util import logging
from sphinx.util.i18n import search_image_for_language
from sphinx.util.nodes import set_source_info

from .autoclassdiag import class_graph, format_class_diagram
from .options import SPHINX_KEYS, build_source, deep_merge, parse_config, split_frontmatter, validate_sphinx_options

if TYPE_CHECKING:
    from sphinx.application import Sphinx

logger = logging.getLogger(__name__)

_FENCE = re.compile(r"[ \t>]*(`{3,}|~{3,}|:{3,})")


def _fence_frontmatter(lines, i, content):
    """Return the dedented ``---`` block of the fence opening at ``lines[i]``, if its body matches ``content``."""
    if not 0 <= i < len(lines):
        return None
    match = _FENCE.match(lines[i])
    if not match:
        return None
    # Blockquote markers and list indentation before the fence prefix every line of it.
    prefix = lines[i][: match.start(1)]

    def unprefix(line):
        return line[len(prefix) :] if line.startswith(prefix) else line.lstrip(" \t>")

    body = [unprefix(line) for line in lines[i + 1 :]]
    if not body or body[0].strip() != "---":
        return None
    end = next((j for j in range(1, len(body)) if body[j].strip() == "---"), None)
    if end is None:
        return None
    first = next((line for line in content if line.strip()), None)
    after = next((line for line in body[end + 1 :] if line.strip()), None)
    if first is not None and (after is None or after.strip() != first.strip()):
        return None
    return textwrap.dedent("\n".join(body[1:end]))


class mermaid(nodes.General, nodes.Inline, nodes.Element):
    """A Mermaid diagram with the standard Docutils Element interface."""


def figure_wrapper(directive: Directive, node: mermaid, caption: str) -> nodes.figure:
    figure_node = nodes.figure("", node)
    if "align" in node:
        figure_node["align"] = node.attributes.pop("align")

    parsed = nodes.Element()
    directive.state.nested_parse(StringList([caption], source=""), directive.content_offset, parsed)
    caption_content = parsed[0]
    assert isinstance(caption_content, nodes.Element)
    caption_node = nodes.caption(caption_content.rawsource, "", *caption_content.children)
    set_source_info(directive, caption_node)
    figure_node += caption_node
    return figure_node


def align_spec(argument: str) -> str:
    return directives.choice(argument, ("left", "center", "right"))


class Mermaid(Directive):
    """
    Directive to insert arbitrary Mermaid markup.
    """

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = False
    option_spec: ClassVar[dict[str, Callable[[str], Any]] | None] = {
        # Sphinx directives
        "name": directives.unchanged,
        "class": directives.class_option,
        "alt": directives.unchanged,
        "align": align_spec,
        "caption": directives.unchanged,
        # Sizing and interaction
        "width": directives.unchanged,
        "height": directives.unchanged,
        "fit": directives.unchanged,
        "zoom": directives.unchanged,
        "fullscreen": directives.unchanged,
        # Mermaid frontmatter
        "config": directives.unchanged,
        "title": directives.unchanged,
        "displayMode": directives.unchanged,
    }

    def get_mm_code(self) -> str | list[nodes.Node]:
        if self.arguments:
            # try to load mermaid code from an external file
            document = self.state.document
            if self.content:
                return [
                    document.reporter.warning(
                        "Mermaid directive cannot have both content and a filename argument",
                        line=self.lineno,
                    )
                ]
            env = self.state.document.settings.env
            argument = search_image_for_language(self.arguments[0], env)
            rel_filename, filename = env.relfn2path(argument)
            env.note_dependency(rel_filename)
            try:
                mmcode = Path(filename).read_text(encoding="utf-8")
            except OSError:
                return [
                    document.reporter.warning(
                        f"External Mermaid file {filename!r} not found or reading it failed",
                        line=self.lineno,
                    )
                ]
        else:
            # inline mermaid code
            mmcode = "\n".join(self.content)
        return mmcode

    def _warn(self, message):
        logger.warning(f"mermaid: {message}", location=(self.state.document.settings.env.docname, self.lineno))

    def _myst_raw_frontmatter(self):
        """Re-read a MyST fence's ``---`` block, which MyST flattens into options."""
        if type(self.state_machine).__name__ != "MockStateMachine":
            return None
        try:
            lines = Path(self.state.document["source"]).read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        # MyST's line number can be one off (e.g. inside {include}); confirm by matching the body.
        for i in (self.lineno - 1, self.lineno - 2, self.lineno):
            block = _fence_frontmatter(lines, i, self.content)
            if block is not None:
                try:
                    return split_frontmatter("---\n" + block + "\n---\n")[0]
                except ValueError:
                    return None
        if "config" in self.options:
            try:
                parse_config(self.options["config"])
            except ValueError:
                self._warn("nested YAML in MyST directive options is flattened; use single-line JSON for config")
        return None

    def _sphinx_options(self, raw):
        try:
            return validate_sphinx_options(raw)
        except ValueError as exc:
            self._warn(str(exc))
        # Validate key by key so one bad value does not drop the others.
        result = {}
        for key in SPHINX_KEYS:
            if key in raw:
                try:
                    result.update(validate_sphinx_options({key: raw[key]}))
                except ValueError:
                    pass
        return result

    def run(self, **kwargs: Any) -> list[nodes.Node]:
        mmcode = self.get_mm_code()
        # mmcode is a list, so it's a system message, not content to be included in the
        # document.
        if not isinstance(mmcode, str):
            return mmcode

        # if mmcode is empty, ignore the directive.
        if not mmcode.strip():
            return [
                self.state_machine.reporter.warning(
                    'Ignoring "mermaid" directive without content.',
                    line=self.lineno,
                )
            ]

        try:
            frontmatter, body = split_frontmatter(mmcode)
        except ValueError as exc:
            self._warn(str(exc))
            frontmatter, body = {}, mmcode

        options = dict(self.options)
        recovered = self._myst_raw_frontmatter()
        if recovered is not None:
            # MyST consumed the fence's frontmatter as directive options
            options = {key: value for key, value in options.items() if key not in recovered}
            frontmatter = deep_merge(recovered, frontmatter)

        node: mermaid | nodes.figure = mermaid()
        node["options"] = self._sphinx_options(
            {**{k: v for k, v in frontmatter.items() if k in SPHINX_KEYS}, **{k: v for k, v in options.items() if k in SPHINX_KEYS}}
        )
        meta = {k: v for k, v in frontmatter.items() if k not in SPHINX_KEYS and k not in ("align", "alt", "caption", "name", "class")}
        if "config" in options:
            try:
                meta["config"] = deep_merge(parse_config(meta.get("config") or {}), parse_config(options["config"]))
            except ValueError as exc:
                self._warn(str(exc))
        for key in ("title", "displayMode"):
            if key in options:
                meta[key] = options[key]
        node["code"] = build_source(meta, body)

        # Sphinx directives
        for key in ("alt", "align", "caption", "name"):
            if key not in options and key in frontmatter:
                options[key] = str(frontmatter[key])
        if "alt" in options:
            node["alt"] = options["alt"]
        if "align" in options:
            try:
                node["align"] = align_spec(options["align"])
            except ValueError as exc:
                self._warn(f"invalid align: {exc}")
        classes = options.get("class")
        if classes is None and "class" in frontmatter:
            fm_class = frontmatter["class"]
            classes = directives.class_option(" ".join(fm_class) if isinstance(fm_class, list) else str(fm_class))
        node["classes"] += classes or []

        caption = options.get("caption")
        if caption is not None:
            node = figure_wrapper(self, node, caption)

        if "name" in options:
            self.options["name"] = options["name"]
        self.add_name(node)
        return [node]


class MermaidClassDiagram(Mermaid):
    has_content = False
    required_arguments = 1
    optional_arguments = 100
    option_spec = (Mermaid.option_spec or {}).copy()
    option_spec.update(
        {
            "full": directives.flag,
            "links": directives.flag,
            "namespace": directives.unchanged,
            "strict": directives.flag,
        }
    )

    def get_mm_code(self) -> str:
        config = self.state.document.settings.env.config
        with mock(getattr(config, "autodoc_mock_imports", [])):
            classes, inheritances = class_graph(
                *self.arguments,
                full="full" in self.options,
                strict="strict" in self.options,
                namespace=self.options.get("namespace"),
            )
        self.class_links = [(name, f"{cls.__module__}.{cls.__qualname__}") for name, cls in sorted(classes.items())]
        return format_class_diagram(classes, inheritances)

    def run(self, **kwargs: Any) -> list[nodes.Node]:
        result = super().run(**kwargs)
        if "links" in self.options:
            for node in result:
                for diagram in node.findall(mermaid):
                    diagram["class_links"] = self.class_links
        return result


def resolve_class_links(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    """Link ``autoclasstree :links:`` classes to their Python domain or intersphinx entries."""
    if app.builder.format != "html":
        return
    domain = app.env.get_domain("py")
    for diagram in doctree.findall(mermaid):
        lines = []
        for name, target in diagram.get("class_links", ()):
            xref = addnodes.pending_xref("", refdomain="py", reftype="class", reftarget=target, refexplicit=False)
            content = nodes.literal(target, target)
            ref = domain.resolve_xref(app.env, docname, app.builder, "class", target, xref, content)
            if ref is None:
                try:
                    ref = app.emit_firstresult("missing-reference", app.env, xref, content, allowed_exceptions=(NoUri,))
                except NoUri:
                    ref = None
            if ref is None:
                continue
            uri = ref.get("refuri") or f"#{ref['refid']}"
            lines.append(f'  link {name} "{uri}" _self')
        if lines:
            diagram["code"] += "\n" + "\n".join(lines)
