import hashlib
import html
import json
import pickle
import re
import shutil
import sys
import zlib
from io import StringIO
from pathlib import Path

import pytest
from sphinx.application import Sphinx
from sphinx.util.docutils import docutils_namespace

from sphinxcontrib.mermaid import mermaid
from sphinxcontrib.mermaid.config import ASSETS


@pytest.fixture
def build_all(app):
    app.builder.build_all()


@pytest.fixture
def index(app, build_all):
    return (app.outdir / "index.html").read_text()


def _config(app):
    return json.loads((app.outdir / "_static/sphinxcontrib-mermaid/config.json").read_text())


def _options(page):
    return [json.loads(html.unescape(v)) for v in re.findall(r'data-mermaid-options="([^"]+)"', page)]


@pytest.mark.sphinx("html", testroot="basic")
def test_markup_and_assets(app, index):
    assert '<div class="mermaid-diagram" id="participants"' in index
    assert '<pre class="mermaid">sequenceDiagram' in index
    assert "Alice-&gt;John" in index
    tag = re.search(r"<script[^>]*sphinxcontrib-mermaid\.js[^>]*>", index).group(0)
    assert 'type="module"' in tag
    assert re.search(r'src="_static/sphinxcontrib-mermaid/sphinxcontrib-mermaid\.js(\?v=[^"]+)?"', tag)
    assert "_static/sphinxcontrib-mermaid/sphinxcontrib-mermaid.css" in index
    assert _options(index)[0] == {"fit": "auto", "zoom": "auto", "fullscreen": True, "width": None, "height": None, "fontSize": None}
    assert (app.outdir / "_static/sphinxcontrib-mermaid/mermaid/mermaid.esm.min.mjs").is_file()


@pytest.mark.sphinx("html", testroot="basic")
def test_no_inline_scripts(app, build_all):
    for page in ["index.html", "zoom.html", "sub/nested.html"]:
        text = (app.outdir / page).read_text()
        inline = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", text, re.DOTALL)
        assert not [body for body in inline if "mermaid" in body.lower()], page


@pytest.mark.sphinx("html", testroot="basic")
def test_per_diagram_zoom_option(app, build_all):
    assert [o["zoom"] for o in _options((app.outdir / "zoom.html").read_text())] == ["auto", True]


@pytest.mark.sphinx("html", testroot="basic")
def test_nested_page_assets(app, build_all):
    assert "../_static/sphinxcontrib-mermaid/sphinxcontrib-mermaid.js" in (app.outdir / "sub/nested.html").read_text()


@pytest.mark.sphinx("html", testroot="basic")
def test_page_without_diagram_has_no_assets(app, build_all):
    assert "sphinxcontrib-mermaid.js" not in (app.outdir / "nodiagram.html").read_text()


@pytest.mark.sphinx("html", testroot="basic")
def test_site_config_bundled(app, build_all):
    cfg = _config(app)
    assert cfg == {
        "mermaid": "mermaid/mermaid.esm.min.mjs",
        "layouts": ["mermaid-layout-tidy-tree/mermaid-layout-tidy-tree.esm.min.mjs"],
        "diagrams": ["mermaid-zenuml/mermaid-zenuml.esm.min.mjs"],
        "extensions": [],
        "iconPacks": {},
        "config": {},
        "lightTheme": "default",
        "darkTheme": "dark",
        "toolbar": "always",
        "maxHeight": "70vh",
        "minFontScale": 0.7,
    }


@pytest.mark.sphinx("html", testroot="basic", confoverrides={"mermaid_base_url": "https://cdn.jsdelivr.net/npm", "mermaid_version": "12.1.0"})
def test_site_config_remote(app, build_all):
    cfg = _config(app)
    assert cfg["mermaid"] == "https://cdn.jsdelivr.net/npm/mermaid@12.1.0/dist/mermaid.esm.min.mjs"
    assert cfg["diagrams"] == ["https://cdn.jsdelivr.net/npm/@mermaid-js/mermaid-zenuml@1.0.1/dist/mermaid-zenuml.esm.min.mjs"]
    assert cfg["layouts"] == ["https://cdn.jsdelivr.net/npm/@mermaid-js/layout-tidy-tree@1.0.1/dist/mermaid-layout-tidy-tree.esm.min.mjs"]


@pytest.mark.sphinx("html", testroot="basic", confoverrides={"mermaid_base_url": "https://unpkg.com/"})
def test_site_config_other_cdn(app, build_all):
    cfg = _config(app)
    assert cfg["mermaid"] == "https://unpkg.com/mermaid@12.2.0/dist/mermaid.esm.min.mjs"
    assert cfg["diagrams"] == ["https://unpkg.com/@mermaid-js/mermaid-zenuml@1.0.1/dist/mermaid-zenuml.esm.min.mjs"]
    assert cfg["layouts"] == ["https://unpkg.com/@mermaid-js/layout-tidy-tree@1.0.1/dist/mermaid-layout-tidy-tree.esm.min.mjs"]


@pytest.mark.sphinx("html", testroot="basic", confoverrides={"mermaid_base_url": "https://cdn.jsdelivr.net/npm", "mermaid_version": "latest"})
def test_site_config_remote_latest(app, build_all):
    assert _config(app)["mermaid"] == "https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.esm.min.mjs"


@pytest.mark.sphinx("html", testroot="basic", confoverrides={"mermaid_base_url": "vendor/node_modules"})
def test_site_config_local(app, build_all):
    cfg = _config(app)
    assert cfg["mermaid"] == "../vendor/node_modules/mermaid/dist/mermaid.esm.min.mjs"
    assert cfg["diagrams"] == ["../vendor/node_modules/@mermaid-js/mermaid-zenuml/dist/mermaid-zenuml.esm.min.mjs"]
    assert cfg["layouts"] == ["../vendor/node_modules/@mermaid-js/layout-tidy-tree/dist/mermaid-layout-tidy-tree.esm.min.mjs"]


@pytest.mark.sphinx(
    "html",
    testroot="basic",
    confoverrides={
        "mermaid_extensions": ["ext/x.mjs", "https://e.example/y.mjs"],
        "mermaid_icon_packs": {"local": "icons.json", "logos": "https://x/icons.json"},
    },
)
def test_url_resolution(app, build_all):
    cfg = _config(app)
    assert cfg["extensions"] == ["../ext/x.mjs", "https://e.example/y.mjs"]
    assert cfg["iconPacks"] == {"local": "../icons.json", "logos": "https://x/icons.json"}


@pytest.mark.sphinx(
    "html",
    testroot="basic",
    confoverrides={"mermaid_config": {"note": "</script><x>"}, "mermaid_zoom": True, "mermaid_fit": "contain", "mermaid_height": "300px"},
)
def test_values_escaped_and_defaults(app, index):
    assert "</script><x>" not in index
    assert _config(app)["config"] == {"note": "</script><x>"}
    assert _options(index)[0] == {"fit": "contain", "zoom": True, "fullscreen": True, "width": None, "height": "300px", "fontSize": None}


@pytest.mark.sphinx("html", testroot="markdown")
def test_html_from_markdown(index):
    assert '<div class="mermaid-diagram align-center" id="participants"' in index


@pytest.mark.sphinx(
    "html",
    testroot="invalid",
    confoverrides={
        # Call a fake mmdc script that always fails, to test error handling.
        # mmdc_fake is written in Python to make the test work on Windows.
        "mermaid_cmd": [
            sys.executable,
            str(Path(__file__).parent / "roots/test-invalid/mmdc_fake"),
        ],
        "mermaid_output_format": "svg",
    },
)
def test_render_error_message(app):
    """The stderr string from a failed mmdc run appears verbatim in the Sphinx warning."""
    app.builder.build_all()
    warnings = app._warning.getvalue()
    assert "Mermaid exited with error:\n[stderr]\nError: bad syntax\nsomething else" in warnings


@pytest.mark.sphinx(
    "html",
    testroot="basic",
    confoverrides={"mermaid_output_format": "svg"},
)
def test_static_output_skips_javascript(app, monkeypatch):
    monkeypatch.setattr(
        "sphinxcontrib.mermaid.render.render_mm",
        lambda *args, **kwargs: ("diagram.svg", app.outdir / "diagram.svg"),
    )

    app.builder.build_all()
    index = (app.outdir / "index.html").read_text()

    assert "sphinxcontrib-mermaid.js" not in index
    assert "sphinxcontrib-mermaid.css" not in index


@pytest.mark.sphinx(
    "html",
    testroot="basic",
    confoverrides={"mermaid_output_format": "png"},
)
def test_static_png_has_mermaid_class(app, monkeypatch):
    monkeypatch.setattr(
        "sphinxcontrib.mermaid.render.render_mm",
        lambda *args, **kwargs: ("diagram.png", app.outdir / "diagram.png"),
    )

    app.builder.build_all()
    index = (app.outdir / "index.html").read_text()

    assert re.search(r'<img src="diagram\.png"[^>]* class="mermaid"', index)


@pytest.mark.sphinx("html", testroot="thirdparty")
def test_node_without_options_renders(app, index):
    assert _options(index) == [{"fit": "auto", "zoom": "auto", "fullscreen": True, "width": None, "height": None, "fontSize": None}]


@pytest.mark.sphinx("epub", testroot="basic", freshenv=True)
def test_epub_gets_no_runtime_assets(app):
    app.build(force_all=True)
    assert "unknown mimetype" not in app._warning.getvalue()
    assert not (app.outdir / "_static/sphinxcontrib-mermaid").exists()


@pytest.mark.sphinx("html", testroot="basic")
def test_alt_uses_group_role_and_font_size_option(app, build_all):
    page = (app.outdir / "a11y.html").read_text()
    assert 'role="group" aria-label="A &quot;quoted&quot; &lt;label&gt;"' in page
    assert _options(page)[0]["fontSize"] == 32


@pytest.mark.sphinx("html", testroot="basic")
def test_runtime_tag_has_config_version(app, index):
    tag = re.search(r"<script[^>]*sphinxcontrib-mermaid\.js[^>]*>", index).group(0)
    match = re.search(r'data-mermaid-config="([0-9a-f]{12})"', tag)
    assert match
    assert hashlib.sha1((app.outdir / "_static/sphinxcontrib-mermaid/config.json").read_bytes()).hexdigest()[:12] == match.group(1)


@pytest.mark.sphinx("html", testroot="nodiagram")
def test_project_without_diagram_has_no_runtime_assets(app, build_all):
    assert not (app.outdir / "_static/sphinxcontrib-mermaid").exists()


@pytest.mark.sphinx("html", testroot="basic", srcdir="rebuild-without-diagrams")
def test_rebuild_without_diagrams_drops_runtime_assets(app, build_all, make_app):
    for source in Path(app.srcdir).rglob("*.rst"):
        source.write_text("Title\n-----\n\nNo diagram.\n")
    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    shutil.rmtree(assets)

    rebuilt = make_app("html", srcdir=app.srcdir)
    rebuilt.build()

    assert not assets.exists()


@pytest.mark.sphinx("html", testroot="basic", srcdir="reuse-app-without-diagrams")
def test_reused_app_registers_runtime_only_while_diagrams_exist(app):
    registrations = []

    def count_registrations(app, env):
        registrations.append(app.config.html_static_path.count(str(ASSETS.parent)))

    app.connect("env-updated", count_registrations, priority=900)
    app.build(force_all=True)
    app.build(force_all=True)

    for source in Path(app.srcdir).rglob("*.rst"):
        source.write_text("Title\n-----\n\nNo diagram.\n")
    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    shutil.rmtree(assets)
    app.build(force_all=True)

    assert registrations == [1, 1, 0]
    assert not assets.exists()
    assert "sphinxcontrib-mermaid.js" not in (app.outdir / "index.html").read_text()


@pytest.mark.parametrize("parallel", [1, 4])
def test_diagram_added_during_resolution_gets_runtime(rootdir, tmp_path, make_app, parallel):
    srcdir = tmp_path / "src"
    shutil.copytree(rootdir / "test-parallel", srcdir)
    (srcdir / "doc6.rst").write_text("Doc 6\n-----\n\nA generated diagram follows.\n")
    app = make_app("html", srcdir=srcdir, parallel=parallel)

    def add_diagram(app, doctree, docname):
        if docname in {"doc2", "doc6"}:
            doctree += mermaid("", code="flowchart LR\n   a --> b")

    app.connect("doctree-resolved", add_diagram, priority=1001)
    app.build(force_all=True)

    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    for page in ("doc2.html", "doc6.html"):
        html = (app.outdir / page).read_text()
        for extension in ("js", "css"):
            filename = f"sphinxcontrib-mermaid.{extension}"
            checksum = zlib.crc32((assets / filename).read_bytes().replace(b"\r", b""))
            assert f"_static/sphinxcontrib-mermaid/{filename}?v={checksum:08x}" in html
    assert _config(app)["mermaid"] == "mermaid/mermaid.esm.min.mjs"


@pytest.mark.parametrize("reuse_app", [False, True])
def test_incremental_build_restores_generated_diagram_assets(rootdir, tmp_path, make_app, reuse_app):
    srcdir = tmp_path / "src"
    shutil.copytree(rootdir / "test-nodiagram", srcdir)
    app = make_app("html", srcdir=srcdir)

    def add_diagram(app, doctree, docname):
        doctree += mermaid("", code="flowchart LR\n   a --> b")

    app.connect("doctree-resolved", add_diagram)
    app.build()
    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    shutil.rmtree(assets)

    if not reuse_app:
        app = make_app("html", srcdir=srcdir)
        app.connect("doctree-resolved", add_diagram)
    app.build()

    assert (assets / "sphinxcontrib-mermaid.js").is_file()
    assert (assets / "config.json").is_file()


@pytest.mark.parametrize("visible_only", [False, True])
def test_relocated_output_restores_generated_diagram_assets(rootdir, tmp_path, visible_only):
    srcdir = tmp_path / "src"
    shutil.copytree(rootdir / "test-nodiagram", srcdir)
    doctrees = tmp_path / "doctrees"
    original = tmp_path / "original"
    relocated = tmp_path / "relocated"
    resolved = []

    def add_diagram(app, doctree, docname):
        resolved.append(docname)
        doctree += mermaid("", code="flowchart LR\n   a --> b")

    with docutils_namespace():
        app = Sphinx(srcdir, srcdir, original, doctrees, "html", status=StringIO(), warning=StringIO())
        app.connect("doctree-resolved", add_diagram)
        app.build()
        assert resolved == ["index"]

        shutil.copytree(original, relocated, ignore=shutil.ignore_patterns(".*") if visible_only else None)
        assets = relocated / "_static/sphinxcontrib-mermaid"
        shutil.rmtree(assets)
        resolved.clear()

        rebuilt = Sphinx(srcdir, srcdir, relocated, doctrees, "html", status=StringIO(), warning=StringIO())
        rebuilt.connect("doctree-resolved", add_diagram)
        rebuilt.build()

    assert not resolved
    assert (assets / "sphinxcontrib-mermaid.js").is_file()
    assert (assets / "config.json").is_file()


def test_generated_diagram_preserves_extra_asset_override(rootdir, tmp_path, make_app):
    srcdir = tmp_path / "src"
    shutil.copytree(rootdir / "test-nodiagram", srcdir)
    extra_assets = srcdir / "_extra/_static/sphinxcontrib-mermaid"
    extra_assets.mkdir(parents=True)
    (extra_assets / "sphinxcontrib-mermaid.js").write_text("// custom Mermaid runtime\n")
    (srcdir / "_extra/index.html").write_text("<html>Placeholder</html>")
    extra_metadata = Path("_sphinxcontrib-mermaid/html")
    (srcdir / "_extra" / extra_metadata).mkdir(parents=True)
    preserved_files = {"user-data.page": b"user data", "0" * 64 + ".page": b"\xff", "1" * 64 + ".page": b"unrelated"}
    for name, content in preserved_files.items():
        (srcdir / "_extra" / extra_metadata / name).write_bytes(content)
    app = make_app("html", srcdir=srcdir, confoverrides={"html_extra_path": ["_extra"], "exclude_patterns": ["_build", "_extra"]})

    def add_diagram(app, doctree, docname):
        doctree += mermaid("", code="flowchart LR\n   a --> b")

    app.connect("doctree-resolved", add_diagram)
    app.build()

    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    assert (assets / "sphinxcontrib-mermaid.js").read_text() == "// custom Mermaid runtime\n"
    assert (assets / "sphinxcontrib-mermaid.css").is_file()
    assert (assets / "config.json").is_file()
    assert 'class="mermaid-diagram"' in (app.outdir / "index.html").read_text()
    for name, content in preserved_files.items():
        assert (app.outdir / extra_metadata / name).read_bytes() == content


@pytest.mark.sphinx("singlehtml", testroot="nodiagram", srcdir="singlehtml-generated-diagram")
def test_reused_singlehtml_app_drops_generated_diagram_assets(app):
    def add_diagram(app, doctree, docname):
        doctree += mermaid("", code="flowchart LR\n   a --> b")

    listener = app.connect("doctree-resolved", add_diagram)
    app.build(force_all=True)
    page = app.outdir / "index.html"
    assets = app.outdir / "_static/sphinxcontrib-mermaid"
    assert "sphinxcontrib-mermaid.js" in page.read_text()
    assert (assets / "config.json").is_file()

    app.disconnect(listener)
    shutil.rmtree(assets)
    app.build(force_all=True)

    text = page.read_text()
    assert "sphinxcontrib-mermaid.js" not in text
    assert "sphinxcontrib-mermaid.css" not in text
    assert not assets.exists()


@pytest.mark.sphinx("singlehtml", testroot="basic", srcdir="singlehtml-with-diagrams")
def test_singlehtml_copies_runtime_config(app):
    app.build(force_all=True)

    assert "sphinxcontrib-mermaid.js" in (app.outdir / "index.html").read_text()
    assert _config(app)["mermaid"] == "mermaid/mermaid.esm.min.mjs"


@pytest.mark.sphinx("html", testroot="parallel", parallel=2)
def test_parallel_build_copies_assets_for_diagram_read_in_worker(app, build_all):
    assert (app.outdir / "_static/sphinxcontrib-mermaid/sphinxcontrib-mermaid.js").is_file()


# Tests that change their project get their own copy: Sphinx < 8.2 copies a test root only once per session.
@pytest.mark.sphinx("html", testroot="basic", srcdir="older-environment")
def test_environment_from_older_version_is_reread(app, build_all, make_app):
    # An environment pickled before the extension recorded its diagram documents.
    pickled = Path(app.doctreedir) / "environment.pickle"
    env = pickle.loads(pickled.read_bytes())
    del env.mermaid_diagram_docs
    env.version = {name: version for name, version in env.version.items() if name != "sphinxcontrib.mermaid"}
    pickled.write_bytes(pickle.dumps(env, pickle.HIGHEST_PROTOCOL))
    shutil.rmtree(app.outdir / "_static/sphinxcontrib-mermaid")

    rebuilt = make_app("html", srcdir=app.srcdir)
    rebuilt.build()

    assert (rebuilt.outdir / "_static/sphinxcontrib-mermaid/sphinxcontrib-mermaid.js").is_file()
