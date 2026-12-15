import { ICONS } from "./icons";
import type { PanZoom } from "./panzoom";
import type { Diagram } from "./types";

/** The diagram's :alt: text, else its Mermaid accTitle, to tell its controls apart. */
export function diagramName(d: Diagram): string | null {
  return (
    d.el.getAttribute("aria-label") ||
    d.svg?.querySelector(":scope > title")?.textContent?.trim() ||
    null
  );
}

export function button(
  label: string,
  icon: string,
  onClick: () => void,
  name: string | null = null,
): HTMLButtonElement {
  const el = document.createElement("button");
  el.type = "button";
  el.className = "mermaid-toolbar-button";
  el.setAttribute("aria-label", name ? `${label}: ${name}` : label);
  el.title = label;
  el.innerHTML = icon;
  el.addEventListener("click", onClick);
  return el;
}

export function createToolbar(opts: {
  zoom: PanZoom | null;
  fullscreen: ((trigger: HTMLElement) => void) | null;
  close?: () => void;
  mode: "always" | "hover";
  name?: string | null;
}): HTMLElement {
  const bar = document.createElement("div");
  bar.className = "mermaid-toolbar";
  bar.dataset.mode = opts.mode;
  const { zoom, fullscreen, close, name = null } = opts;
  if (zoom) {
    bar.append(
      button("Zoom out", ICONS.zoomOut, () => zoom.zoomBy(0.8), name),
      button("Zoom in", ICONS.zoomIn, () => zoom.zoomBy(1.25), name),
      button("Reset zoom", ICONS.reset, () => zoom.reset(), name),
    );
  }
  if (fullscreen) {
    const open = button(
      "View fullscreen",
      ICONS.fullscreen,
      () => fullscreen(open),
      name,
    );
    bar.append(open);
  }
  if (close) bar.append(button("Close fullscreen", ICONS.close, close));
  return bar;
}
