import sys
import types

import pytest
from sphinx.ext.autodoc.mock import mock

from sphinxcontrib.mermaid import autoclassdiag, mermaid
from sphinxcontrib.mermaid.autoclassdiag import class_diagram


@pytest.fixture(autouse=True)
def shapes(rootdir, monkeypatch):
    monkeypatch.syspath_prepend(str(rootdir / "test-autoclasstree"))


def test_multiple_inheritance_declares_each_edge_once():
    assert class_diagram("shapes.Squircle", full=True) == (
        "classDiagram\n  Round <|-- Squircle\n  Shape <|-- Round\n  Shape <|-- Square\n  Square <|-- Squircle"
    )


def test_named_class_without_bases_is_drawn():
    assert class_diagram("shapes.Lonely") == "classDiagram\n  class Lonely"


def test_strict_module_draws_classes_without_bases():
    assert class_diagram("shapes", strict=True, namespace="shapes") == (
        "classDiagram\n  class Lonely\n  class ShapeError\n  Round <|-- Squircle\n  Shape <|-- Round\n  Shape <|-- Square\n  Square <|-- Squircle"
    )


def test_module_without_strict_draws_only_inheritance():
    assert "class " not in class_diagram("shapes")


def _codes(app):
    app.build(force_all=True)
    doctree = app.env.get_and_resolve_doctree("index", app.builder)
    return {n["ids"][0]: n["code"] for n in doctree.findall(mermaid)}


@pytest.mark.sphinx("html", testroot="autoclasstree", freshenv=True)
def test_links_resolve_documented_classes(app):
    linked = _codes(app)["linked"]
    assert '  link Shape "api.html#shapes.Shape" _self' in linked
    assert '  link Round "api.html#shapes.Round" _self' in linked
    assert '  link Lonely "#shapes.Lonely" _self' in linked
    assert '  link Exception "https://docs.python.org/3/library/exceptions.html#Exception" _self' in linked
    assert "link Square " not in linked
    assert "link ShapeError " not in linked
    assert "api.html#shapes.Shape" in (app.outdir / "index.html").read_text(encoding="utf-8")


@pytest.mark.sphinx("html", testroot="autoclasstree", freshenv=True)
def test_links_are_opt_in(app):
    assert "link " not in _codes(app)["unlinked"]


@pytest.mark.sphinx(
    "html",
    testroot="autoclasstree",
    srcdir="mocked-imports",
    freshenv=True,
    confoverrides={"autodoc_mock_imports": ["missing_shapes_dependency"]},
)
def test_autoclasstree_honors_autodoc_mock_imports(app):
    (app.srcdir / "optional_shapes.py").write_text(
        "from missing_shapes_dependency import Shape\n\nclass Polygon(Shape): pass\n\nclass Triangle(Polygon): pass\n"
    )
    (app.srcdir / "index.rst").write_text(
        "Shapes\n======\n\n.. autoclasstree:: optional_shapes\n   :strict:\n   :name: mocked\n"
        "\n.. autoclasstree:: optional_shapes.Triangle\n   :full:\n   :name: full\n"
    )
    codes = _codes(app)
    expected = "classDiagram\n  Polygon <|-- Triangle\n  Shape <|-- Polygon"
    assert codes["mocked"] == expected
    assert codes["full"] == expected


@pytest.mark.sphinx(
    "html",
    testroot="autoclasstree",
    srcdir="mocked-generic-bases",
    freshenv=True,
    confoverrides={"autodoc_mock_imports": ["missing_tensor_dependency"]},
)
def test_autoclasstree_draws_subscripted_mocked_base_as_its_generic(app):
    (app.srcdir / "optional_datasets.py").write_text(
        "from missing_tensor_dependency import Dataset, Tensor, decorate, nn\n\n"
        "class Images(Dataset[Tensor]): pass\n\nclass Labels(Dataset[Images]): pass\n\n"
        'class Captions(Dataset["Images"]): pass\n\nclass Encoder(nn.Module): pass\n\n'
        "TensorDataset = Dataset[Tensor]\n\nclass Frames(TensorDataset): pass\n\nclass Clips(TensorDataset[int]): pass\n\n"
        "@decorate\nclass Audio(Dataset): pass\n"
    )
    (app.srcdir / "index.rst").write_text("Data\n====\n\n.. autoclasstree:: optional_datasets\n   :strict:\n   :full:\n   :name: datasets\n")
    assert _codes(app)["datasets"] == (
        "classDiagram\n  Dataset <|-- Audio\n  Dataset <|-- Captions\n  Dataset <|-- Clips\n  Dataset <|-- Frames\n"
        "  Dataset <|-- Images\n  Dataset <|-- Labels\n  Module <|-- Encoder"
    )


def test_subscripted_mocked_base_without_source(monkeypatch):
    module = types.ModuleType("generated_datasets")
    with mock(["missing_generated_dependency"]):
        from missing_generated_dependency import Dataset

        module.Images = types.new_class("Images", (Dataset[int],), exec_body=lambda ns: ns.update(__module__=module.__name__))
    monkeypatch.setitem(sys.modules, module.__name__, module)
    assert class_diagram("generated_datasets.Images") == "classDiagram\n  Dataset <|-- Images"


def test_subscript_count_from_other_source_stops_at_mock_root(monkeypatch):
    # Before Python 3.13, getsource returns the first class with the same name.
    module = types.ModuleType("redefined_datasets")
    with mock(["missing_redefined_dependency"]):
        from missing_redefined_dependency import Dataset

        module.Images = types.new_class("Images", (Dataset,), exec_body=lambda ns: ns.update(__module__=module.__name__))
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(autoclassdiag, "_subscript_counts", lambda cls: [3])
    assert class_diagram("redefined_datasets.Images") == "classDiagram\n  Dataset <|-- Images"


def test_strict_skips_classes_from_a_module_with_the_same_prefix(monkeypatch):
    module = types.ModuleType("strict_prefix")
    for attr, module_name in (("Own", "strict_prefix"), ("Child", "strict_prefix.sub"), ("Foreign", "strict_prefix_utils")):
        setattr(module, attr, type(attr, (), {"__module__": module_name}))
    monkeypatch.setitem(sys.modules, "strict_prefix", module)

    assert class_diagram("strict_prefix", strict=True) == "classDiagram\n  class Child\n  class Own"
