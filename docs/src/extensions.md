# Use icons, layouts, and external diagrams

## Built in

The bundled Mermaid includes every diagram type in its release and the ELK
layouts (`layout: elk`). The extension also bundles the official
[ZenUML](https://mermaid.js.org/syntax/zenuml.html) diagram and the
`tidy-tree` layout. Their code loads only when a page uses them.

## Icon packs

Register [Iconify](https://iconify.design/) JSON icon packs by name. Values are
URLs or paths under `html_static_path`; packs are fetched only when a diagram
uses one of their icons.

```python
mermaid_icon_packs = {
    "logos": "https://cdn.jsdelivr.net/npm/@iconify-json/logos@1/icons.json",
    "local": "icons/local.json",
}
```

Then reference icons as `logos:aws-lambda` in an architecture diagram.

## Font Awesome in HTML flowcharts

For [Font Awesome labels](https://mermaid.js.org/syntax/flowchart.html#basic-support-for-fontawesome)
such as `fa:fa-camera`, Mermaid can use the page's Font Awesome stylesheet when
the corresponding icon pack is not registered. For diagrams rendered in the
page with the default `raw` HTML output, add the stylesheet to `conf.py`:

```python
mermaid_output_format = "raw"
html_static_path = ["_static"]
html_css_files = ["fontawesome/css/all.min.css"]
```

This example puts the Font Awesome files in `_static/fontawesome/`. Keep the
`css/` and `webfonts/` directories in their original relative locations, and
append the entries to any existing Sphinx settings instead of replacing them.
`mermaid_icon_packs` registers Iconify JSON data; it does not load a stylesheet.

With `mermaid_output_format = "svg"`, `mmdc` renders a separate SVG file and
the extension embeds it as an HTML `<object>`. The page's CSS does not reach
that SVG, so `html_css_files` alone cannot supply its icons. The same page-CSS
limitation applies to `raw` diagrams if Mermaid renders them in a sandboxed
iframe.

## Other external diagrams and layouts

`mermaid_extensions` lists ES modules to load before rendering. Each module's
default export can be one value or a list. Objects with a `detector` are
registered with `registerExternalDiagrams`, and objects with a `loader` and a
`name` are registered with `registerLayoutLoaders`.

```python
mermaid_extensions = [
    "vendor/my-diagram.esm.min.mjs",
    "https://cdn.jsdelivr.net/npm/some-layout@1/dist/layout.esm.min.mjs",
]
```

Relative paths resolve from `html_static_path`.
