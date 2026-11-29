import { test, expect } from "./fixtures.js";

test("a plugin that fails to load does not block other diagrams", async ({
  guarded,
}) => {
  const { page } = guarded;
  await page.route("**/mermaid-zenuml.esm.min.mjs", (route) =>
    route.fulfill({ status: 404, body: "" }),
  );
  await page.goto("/index.html");
  await expect(page.locator("#small")).toHaveAttribute(
    "data-mermaid-state",
    "rendered",
  );
  await expect(page.locator("#zen")).toHaveAttribute(
    "data-mermaid-state",
    "error",
  );
});

test("the load event firing while plugins load does not start Mermaid's own render", async ({
  guarded,
}) => {
  const { page } = guarded;
  // Plugins are imported after Mermaid. Firefox can fire load between the two.
  await page.route("**/mermaid-layout-tidy-tree.esm.min.mjs", async (route) => {
    await page.evaluate(() => window.dispatchEvent(new Event("load")));
    await route.continue();
  });
  await page.goto("/index.html");
  await expect(page.locator("#small")).toHaveAttribute(
    "data-mermaid-state",
    "rendered",
  );
  await expect(page.locator("#small svg").first()).toHaveAttribute(
    "id",
    /^mermaid-svg-/,
  );
});
