"""Client-side HTML output: diagram markup, runtime assets and site config."""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path
from shutil import copytree
from typing import TYPE_CHECKING, NoReturn
from uuid import uuid4

from docutils import nodes
from sphinx.environment.collectors import EnvironmentCollector
from sphinx.util.matching import Matcher
from sphinx.util.parallel import parallel_available

from .config import ASSETS, bundled_versions, is_remote
from .directives import mermaid
from .options import split_frontmatter

if TYPE_CHECKING:
    from sphinx.writers.html5 import HTML5Translator

_PACKAGES = {
    "mermaid": ("mermaid", "mermaid", "mermaid"),
    "diagrams": ("@mermaid-js/mermaid-zenuml", "zenuml", "mermaid-zenuml"),
    "layouts": ("@mermaid-js/layout-tidy-tree", "tidyTree", "mermaid-layout-tidy-tree"),
}


def _client_side(app) -> bool:
    # EPUB readers can't load ES modules, and its builder rejects the .mjs files.
    return app.builder.format == "html" and not app.builder.name.startswith("epub") and app.config.mermaid_output_format == "raw"


def resolve_url(value: str) -> str:
    """Resolve a URL or ``html_static_path`` path relative to the runtime's directory."""
    if is_remote(value) or value.startswith("/"):
        return value
    return "../" + value


def _package_url(base: str, package: str, version: str | None, entry: str) -> str:
    """A package's ES module: bundled, under an npm CDN (``package@version``), or a local node_modules layout."""
    if not base:
        return f"{entry}/{entry}.esm.min.mjs"
    if not is_remote(base) or version == "latest":
        version = None
    return f"{resolve_url(base.rstrip('/'))}/{package}{'@' + version if version else ''}/dist/{entry}.esm.min.mjs"


def site_config(app) -> dict:
    config = app.config
    versions = bundled_versions()
    versions["mermaid"] = config.mermaid_version or versions["mermaid"]
    urls = {key: _package_url(config.mermaid_base_url, package, versions[version], entry) for key, (package, version, entry) in _PACKAGES.items()}
    return {
        "mermaid": urls["mermaid"],
        "layouts": [urls["layouts"]],
        "diagrams": [urls["diagrams"]],
        "extensions": [resolve_url(url) for url in config.mermaid_extensions],
        "iconPacks": {name: resolve_url(url) for name, url in config.mermaid_icon_packs.items()},
        "config": config.mermaid_config,
        "lightTheme": config.mermaid_light_theme,
        "darkTheme": config.mermaid_dark_theme,
        "toolbar": config.mermaid_toolbar,
        "maxHeight": config.mermaid_max_height,
        "minFontScale": config.mermaid_min_font_scale,
    }


def _font_size(code: str):
    """The diagram's own Mermaid ``fontSize``, which sets the readable-text floor."""
    try:
        config = split_frontmatter(code)[0].get("config") or {}
    except ValueError:
        return None
    if not isinstance(config, dict):
        return None
    theme = config.get("themeVariables")
    value = config.get("fontSize", theme.get("fontSize") if isinstance(theme, dict) else None)
    try:
        return float(str(value).removesuffix("px")) if value is not None else None
    except ValueError:
        return None


def diagram_options(node, config) -> dict:
    options = node.get("options", {})
    font_size = _font_size(node.get("code", ""))
    return {
        "fit": options.get("fit", config.mermaid_fit),
        "zoom": options.get("zoom", True if config.mermaid_zoom else "auto"),
        "fullscreen": options.get("fullscreen", config.mermaid_fullscreen),
        "width": options.get("width", config.mermaid_width),
        "height": options.get("height", config.mermaid_height),
        "fontSize": int(font_size) if font_size is not None and font_size.is_integer() else font_size,
    }


def render_raw(self: HTML5Translator, node: mermaid, code: str) -> NoReturn:
    """Emit the ``mermaid-diagram`` placeholder the runtime renders into."""
    classes = ["mermaid-diagram", *([f"align-{node['align']}"] if "align" in node else []), *node.get("classes", [])]
    attrs = {"class": " ".join(classes)}
    if node.get("ids"):
        attrs["id"] = node["ids"][0]
    attrs["data-mermaid-options"] = json.dumps(diagram_options(node, self.builder.config))
    if "alt" in node:
        # "group", not "img": the toolbar buttons and diagram links stay reachable.
        attrs["role"] = "group"
        attrs["aria-label"] = node["alt"]
    attributes = " ".join(f'{key}="{html.escape(value, quote=True)}"' for key, value in attrs.items())
    self.body.append(f'<div {attributes}><pre class="mermaid">{self.encode(code)}</pre></div>\n')
    raise nodes.SkipNode


def _diagram_docs(env) -> set[str]:
    if not hasattr(env, "mermaid_diagram_docs"):
        env.mermaid_diagram_docs = set()
    return env.mermaid_diagram_docs


class DiagramCollector(EnvironmentCollector):
    """Record the documents with a diagram, so the runtime assets are only copied when there is one."""

    def process_doc(self, app, doctree) -> None:
        if doctree.next_node(mermaid):
            _diagram_docs(app.env).add(app.env.docname)

    def clear_doc(self, app, env, docname) -> None:
        _diagram_docs(env).discard(docname)

    def merge_other(self, app, env, docnames, other) -> None:
        _diagram_docs(env).update(_diagram_docs(other))


class RuntimeAssets:
    def __init__(self) -> None:
        self._added_static_path: str | None = None
        self._page_assets: dict[str, object] = {}
        self._late_pages: Path | None = None
        self._late_runtime_copied = False
        self._parallel_copy_token: bytes | None = None
        self._finished = False

    def prepare(self, app, env) -> None:
        self._finished = False
        self._late_runtime_copied = False
        # Sphinx can leave the last page's assets in the builder lists between builds.
        for name, asset in self._page_assets.items():
            files = getattr(app.builder, name)
            files[:] = [file for file in files if file is not asset]
        self._page_assets.clear()

        client_side = _client_side(app)
        has_source_diagrams = bool(_diagram_docs(env))
        use_parallel_copy = client_side and not has_source_diagrams and parallel_available and app.parallel > 1 and app.builder.allow_parallel
        self._parallel_copy_token = uuid4().bytes if use_parallel_copy else None
        self._late_pages = Path(app.outdir) / "_sphinxcontrib-mermaid" / app.builder.name if client_side else None

        if client_side and has_source_diagrams:
            bundled_versions()
            static_path = str(ASSETS.parent)
            if static_path not in app.config.html_static_path:
                app.config.html_static_path = [*app.config.html_static_path, static_path]
                self._added_static_path = static_path
        elif self._added_static_path is not None:
            # Remove only the entry this extension added, preserving any user configuration.
            app.config.html_static_path = [path for path in app.config.html_static_path if path is not self._added_static_path]
            self._added_static_path = None

    def add_assets(self, app, pagename, templatename, context, doctree) -> None:
        if not _client_side(app) or doctree is None:
            return

        has_diagram = doctree.next_node(mermaid) is not None
        if self._late_pages is not None:
            # Per-page records work across writer processes and follow the rendered pages if the output moves.
            marker = self._late_pages / f"{hashlib.sha256(pagename.encode()).hexdigest()}.page"
            if has_diagram and pagename not in _diagram_docs(app.env):
                self._late_pages.mkdir(parents=True, exist_ok=True)
                marker.write_text(pagename, encoding="utf-8")
            else:
                marker.unlink(missing_ok=True)

        if has_diagram:
            # Sphinx fingerprints local assets as the first page that uses them is rendered.
            self._copy_late_runtime(app)
            builder = app.builder
            js_count, css_count = len(builder._js_files), len(builder._css_files)
            # Register on the builder so page assets do not enter the app's registry for later builds.
            builder.add_js_file(
                "sphinxcontrib-mermaid/sphinxcontrib-mermaid.js", priority=500, type="module", **{"data-mermaid-config": _config_version(app)}
            )
            builder.add_css_file("sphinxcontrib-mermaid/sphinxcontrib-mermaid.css", priority=500)
            if len(builder._js_files) > js_count:
                self._page_assets["_js_files"] = builder._js_files[-1]
            if len(builder._css_files) > css_count:
                self._page_assets["_css_files"] = builder._css_files[-1]

    def collect_pages(self, app):
        self._write_runtime(app)
        return []

    def finish(self, app, error) -> None:
        # singlehtml skips html-collect-pages, as do no-op builds on older Sphinx versions.
        if error is None and not self._finished:
            self._write_runtime(app)

    def _write_runtime(self, app) -> None:
        self._finished = True
        if not _client_side(app):
            return

        has_source_diagrams = bool(_diagram_docs(app.env))
        has_generated_diagrams = False
        if self._late_pages is not None and self._late_pages.is_dir():
            found_docs = app.env.found_docs
            for marker in self._late_pages.glob("*.page"):
                if not re.fullmatch(r"[0-9a-f]{64}", marker.stem) or not marker.is_file():
                    continue
                try:
                    docname = marker.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                if hashlib.sha256(docname.encode()).hexdigest() != marker.stem:
                    continue
                if docname in found_docs:
                    has_generated_diagrams = True
                else:
                    marker.unlink()

        if not (has_source_diagrams or has_generated_diagrams):
            return

        self._copy_late_runtime(app)
        _write_site_config(app, _config_text(app))

    def _copy_late_runtime(self, app) -> None:
        if self._late_runtime_copied or _diagram_docs(app.env):
            return

        token = self._parallel_copy_token
        if token is not None:
            # Sphinx only forks writers on POSIX. Keep one copy across all workers in this build.
            from fcntl import LOCK_EX, flock

            output = f"{app.builder.name}\0{Path(app.outdir).resolve()}"
            state_path = Path(app.doctreedir) / "mermaid-runtime" / f"{hashlib.sha256(output.encode()).hexdigest()}.copy"
            state_path.parent.mkdir(parents=True, exist_ok=True)
            with state_path.open("a+b") as state:
                flock(state, LOCK_EX)
                state.seek(0)
                if state.read() != token:
                    _copy_runtime_files(app)
                    state.seek(0)
                    state.truncate()
                    state.write(token)
        else:
            _copy_runtime_files(app)
        self._late_runtime_copied = True


def _copy_runtime_files(app) -> None:
    bundled_versions()
    paths = app.config.html_static_path
    app.config.html_static_path = [str(ASSETS.parent)]
    try:
        app.builder.copy_html_static_files({})
    finally:
        app.config.html_static_path = paths
    _copy_extra_runtime(app)


def _copy_extra_runtime(app) -> None:
    # Extra files take precedence over static assets. Leave generated pages outside this subtree alone.
    runtime = Path("_static") / ASSETS.name
    excluded = Matcher(app.config.exclude_patterns)
    if excluded(runtime.parent.as_posix()) or excluded(runtime.as_posix()):
        return

    for extra_path in app.config.html_extra_path:
        extra = Path(app.confdir) / extra_path
        source = extra / runtime
        if source.is_dir():

            def ignore(directory, names, extra=extra):
                relative = Path(directory).relative_to(extra)
                return [name for name in names if excluded((relative / name).as_posix())]

            copytree(source, Path(app.outdir) / runtime, dirs_exist_ok=True, ignore=ignore)


def _config_text(app) -> str:
    return json.dumps(site_config(app), indent=2)


def _config_version(app) -> str:
    return hashlib.sha1(_config_text(app).encode("utf-8")).hexdigest()[:12]


def _write_site_config(app, config: str) -> None:
    out = Path(app.outdir) / "_static" / "sphinxcontrib-mermaid"
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_bytes(config.encode("utf-8"))
