import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const here = (p) => fileURLToPath(new URL(p, import.meta.url));

// The packages come from this folder, so the comparison does not depend on what desktop/ has installed.
const packages = {
  name: "packages",
  setup(b) {
    b.onResolve({ filter: /^[^./]/ }, ({ path, pluginData, kind }) =>
      pluginData === "ours" || kind === "entry-point" ? undefined : b.resolve(path, { resolveDir: here("."), kind, pluginData: "ours" }),
    );
  },
};

await build({
  stdin: {
    contents: `export { Preferences } from ${JSON.stringify(here("../../../../desktop/src/components/Preferences.tsx"))};
      export { act, createElement } from "react";
      export { createRoot } from "react-dom/client";`,
    resolveDir: here("."),
  },
  bundle: true,
  format: "esm",
  jsx: "automatic",
  plugins: [packages],
  define: { "process.env.NODE_ENV": '"development"' },
  outfile: here(".build/original.mjs"),
  logLevel: "error",
});
