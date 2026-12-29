import { build } from "esbuild";
import { fileURLToPath } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));
const app = fileURLToPath(new URL("../../../../desktop/src/App.tsx", import.meta.url));

// The packages come from this folder, so the comparison does not depend on what desktop/ has installed.
const packages = {
  name: "packages",
  setup(b) {
    b.onResolve({ filter: /^[^./]/ }, ({ path, pluginData, kind }) =>
      pluginData === "ours" || kind === "entry-point" ? undefined : b.resolve(path, { resolveDir: here, kind, pluginData: "ours" }),
    );
  },
};

await build({
  entryPoints: [app],
  outfile: `${here}.build/app.cjs`,
  bundle: true,
  format: "cjs",
  platform: "browser",
  jsx: "automatic",
  external: ["react", "react/*", "react-dom", "react-dom/*"],
  define: { "import.meta.env.VITE_APP_VERSION": '"9.9.9"' },
  plugins: [packages],
});
