# Changelog

## Unreleased

- Fix `autoclasstree :strict:` drawing classes from another module whose name starts with the same text, such as `pkg_utils` for `pkg`

## 3.0.0a4 (December 14, 2026)

- Name each diagram's toolbar buttons and fullscreen viewer after its `:alt:` text or Mermaid `accTitle`, so screen readers can tell the buttons of several diagrams apart

## 3.0.0a3 (December 13, 2026)

- Honor `autodoc_mock_imports` when `autoclasstree` imports classes for a diagram (#70)
- Turn off Mermaid's own render on page load as soon as Mermaid is imported. Firefox could fire `load` while the plugins were still importing, so diagrams sometimes showed a `No diagram type detected` error and Mermaid's default theme (#282)

## 3.0.0a2 (November 29, 2026)

- Add an `autoclasstree` `:links:` option that links each class to its Python domain or intersphinx entry (#217)
- Copy the bundled runtime assets and `config.json` only when a document contains a diagram, so projects that load the extension without using it don't ship the 8.6 MB of assets. The first build after upgrading rereads every document
- Show `autoclasstree` classes that have no base classes when they are named directly or belong to a `:strict:` module (#118, #217)

## 3.0.0a1 (November 14, 2026)

- Add PEP 561 typing metadata and annotations for public extension APIs, including the Mermaid node, directives, visitors, and setup function (#266, #267)
- Color diagrams from the Furo, pydata-sphinx-theme, sphinx-fuma, and sphinxawesome-theme palettes when using the default Mermaid themes (#280)
- Skip LaTeX PDF cropping when Mermaid rendering produces no output (#267)
- Make pie, mindmap, timeline, treemap, radar, kanban, sankey, and ZenUML diagrams readable in dark mode (#280)

## 3.0.0a0 (November 14, 2026)

Breaking changes:

- Replace the templated inline JavaScript with a bundled TypeScript runtime loaded from `_static`; diagram options and site settings are written as escaped JSON instead of inline script (CSP-compatible, #222, #255)
- Bundle Mermaid 12.2.0, ZenUML, and the tidy-tree layout in the package; `mermaid_base_url` loads them from any npm CDN or a local `node_modules` copy instead (#29, #64, #110, #114)
- Mermaid 12 includes the ELK layouts and uses ELK as its default layout, so flowcharts may lay out differently than in 2.x (#207, #269)
- Remove `mermaid_init_config`, `mermaid_d3_zoom`, `d3_version`, `d3_use_local`, the `mermaid_include_elk`/`mermaid_elk_*` and `mermaid_include_zenuml`/`mermaid_zenuml_*` settings, `mermaid_fullscreen_button`, `mermaid_fullscreen_button_opacity`, `mermaid_js_priority`, `mermaid_include_mindmap`, and `mermaid_use_local`; each now raises an error naming its replacement
- Pass `mermaid_config` to `mermaid.initialize` instead of copying it into each diagram's frontmatter
- `mermaid_version` only applies with a remote `mermaid_base_url` and must be 12.0.0 or later
- Render diagrams into `<div class="mermaid-diagram">`; drop the fixed 500px height
- Replace `window.runMermaid` with `window.sphinxcontribMermaid.render()`; expose the Mermaid module as `window.mermaid` (#233)
- Require Sphinx 7.4; building from source requires Node.js 22+ and pnpm

New:

- Size diagrams to keep text readable, with a capped scrolling view for oversized diagrams, `fit: contain`, and per-diagram `width`/`height`; set site-wide defaults with `mermaid_fit`, `mermaid_max_height`, and `mermaid_min_font_scale` (#123, #104, #251)
- Accept sizing and interaction options as top-level frontmatter keys as well as directive options
- Built-in pan and zoom (drag, Ctrl/⌘+wheel, pinch, keyboard) without d3, enabled with `mermaid_zoom` (#178)
- Toolbar with zoom and fullscreen buttons, always visible or shown on hover (`mermaid_toolbar`, #224)
- Fullscreen overlay with pan and zoom
- Follow light and dark mode in Furo, pydata-sphinx-theme, sphinx-fuma, and sphinxawesome-theme; an explicit Mermaid `theme` is never overridden (#228, #163, #205)
- `mermaid_extensions` registers external diagrams and layouts from ES modules
- `:config:` accepts YAML, and nested frontmatter works in MyST fences (#186)
- Render diagrams in hidden tabs and slides when they become visible (#126, #238)
- Parse diagram source from text content, so search highlighting no longer breaks diagrams (#136)
- Resolve local asset paths correctly from pages at any depth (#246)
- Apply `width`/`height` and `mermaid_config` to mermaid-cli output

Fixed:

- Skip the LaTeX Mermaid node after warning when the configured `mermaid_pdfcrop` executable is missing (#272)

## 2.1.1 (July 19, 2026)

- Preserve source metadata on generated Mermaid caption nodes so Sphinx extracts them into gettext catalogs and applies normal caption translations
- Pass the existing mermaid image class through the HTML visitor so PNG output can be targeted consistently with CSS

## 2.1.0 (July 18, 2026)

- Add `mermaid_config` option for passing a global Mermaid configuration (#215)
- Load the ZenUML plugin lazily, only on pages that contain a ZenUML diagram, and confine its injected stylesheet to the diagram subtree so it no longer restyles the host theme (#252)
- Skip injecting the Mermaid JavaScript when the output format does not support it (#253)
- Fix d3 zoom on nested SVGs (#179)
- Fix fullscreen button positioning inconsistency (#225)
- Fix interactions between the fullscreen, zoom, and lazy-render features (#254)

## 2.0.3 (July 7, 2026)

- Capture mmdc error message as string for nicer error display
- Fix local JS module imports on root-level pages by ensuring a valid relative ES module specifier (#246)
- Defer rendering of Mermaid diagrams hidden by a parent (e.g. Reveal.js slides, unopened tabs) until they become visible, fixing broken SVGs

## 2.0.2 (April 30, 2026)

- Add `mermaid_dark_theme` and `mermaid_light_theme` config options for configurable theme switching
- Resolve local Mermaid/ELK/ZenUML/D3 JS paths under `html_static_path`

## 2.0.1 (March 5, 2026)

- Export `runMermaid` to window for hot reloading frontend
- Small fixes for docs publishing

## 2.0.0 (January 13, 2026)

- Drop support for Python 3.8 and 3.9
- Add support for dynamic theme changes

## 1.2.3 (November 25, 2025)

- Fix issue with ELK charts by upgrading to ELK plugin `0.2.0`

## 1.2.2 (November 23, 2025)

- Hotfix for CSS/JS assets included via old MANIFEST mechanism

## 1.2.1 (November 23, 2025)

- Adjust chart size defaults to closer resember previous
- Fix issue with fullscreen classes after rebase

## 1.2.0 (November 23, 2025)

- Normalize javascript across various configuration options
- Make graph full width and avoid unused margins in graph image
- Rename fullscreen container class from
  `mermaid-fullscreen-content` to
  `mermaid-container-fullscreen`

## 1.1.0 (November 19, 2025)

- Upgrade Mermaid to 11.12.1
- Add fullscreen graph view capabilities

## 1.0.0 (October 12, 2024)

- Upgrade Mermaid to 11.2.0
- Add support for ELK diagrams
- Add support for name parameter
- Add passthrough of mermaid frontmatter
- Convert to native namespace package
- Drop support for Python 3.7
- Convert default placeholder from div to pre
- Fix for tempfile encoding when containing non ascii characters
- Fix for mermaid sequence config arguments
- Default to jsdelivr (previously unpkg) for JS asset CDN

See full [set of changes](https://github.com/mgaitan/sphinxcontrib-mermaid/compare/1.0.0...0.9.2).

## 0.9.2 (May 28, 2023)

- Implemented zoom on diagrams functionality. Contributed by [Daniel
  Althviz Moré](https://github.com/dalthviz)
- Fix a bug on empty diagram generations. Contributed by [Kevin
  Deldycke](https://github.com/kdeldycke).
- Upgrade default to Mermaid 10.2.0.
- Implement automatic releases from Github Actions when a tag is pushed

See full [set of
changes](https://github.com/mgaitan/sphinxcontrib-mermaid/compare/0.9.2...0.8.1).

## 0.8.1 (Feb 25, 2023)

- Default to Mermaid 9.4.0 as 10.0 introduced incompatible changes. See
  [the
  discussion](https://github.com/mermaid-js/mermaid/discussions/4148).

## 0.8 (Feb 9, 2023)

- Moved CI to Github Actions
- Make the class diagram reproducible
- Allow the user to change the JS priority
- Drop support for Python 3.6
- Black formatting

See [full set of
changes](https://github.com/mgaitan/sphinxcontrib-mermaid/compare/0.7.1...0.8).

## 0.7.1 (July 17, 2021)

- Update docs and tests for markdown support

## 0.7 (May 31, 2021)

- Add compatibility with Sphinx 4.0
- `mermaid_init_js` is now included in an standard way.
- Documented how to use in Markdown documents

## 0.6.3 (February 21, 2021)

- Make it compatible with recent Sphinx versions
- Add basic (real) tests (So I stop breaking it!)

## 0.6.2 (February 18, 2021)

- fix regression
- setup travis

## 0.6.1 (February 8, 2021)

- Fix a problem when called mermaid-cli
- Fix typos on documentation
- Improve internal code formatting (via black)

## 0.6.0 (January 31, 2021)

- Drop support for Python version older than 3.6.
- Allow to include javascript lib locally
- Initialization code is now customizable
- The default version included from the CDN is always the latest
  available.

## 0.5.0 (September 24, 2020)

- Added mermaid_cmd_shell. Useful for Windows user.
- Reimplement inheritance diagrams.
- Fix UnicodeEncodeError on Python 2

## 0.4.0 (April 9, 2020)

- Added `mermaid_params`
- Added config file option
- Improved latex integration
- Added the `pdfcrop` functionality
- Mermaid version is configurable
- Several cleanups in the code

## 0.3.1 (Nov 22, 2017)

- Support the new Mermaid CLI by [Bastian
  Luettig](https://github.com/bastiedotorg)

## 0.3 (Oct 4, 2017)

- several improves and bugfixes contributed by [Alberto
  Berti](https://github.com/azazel75)

## 0.2.1 (Jun 4, 2017)

- Workaround for opacity issue with rtd's theme (thanks to [Anton
  Koldaev](http://github.com/iroller))

## 0.2 (Jun 4, 2017)

- Python 3 support fix (thanks to [Shakeeb
  Alireza](http://github.com/shakfu))
- In-browser diagram generation
- Autoclasstree directive. (Thanks to [Zulko](http://github.com/zulko))

## 0.1.1 (Jun 4, 2017)

- Better usage instructions
- Bugfix

## 0.1 (Jul 18, 2016)

- first public version
