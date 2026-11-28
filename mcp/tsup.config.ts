import { defineConfig } from "tsup";

export default defineConfig({
  entry: ["src/index.ts"],
  format: ["esm"],
  platform: "node",
  target: "node18",
  dts: false,
  sourcemap: false,
  clean: true,
  // Unlike dev-tasks-mcp, every dependency is bundled: the plugin and the vendored copies in
  // each repo run dist/index.js with no node_modules beside it. dist/ is committed for that reason.
  noExternal: [/.*/],
  banner: {
    js: [
      "#!/usr/bin/env node",
      // Bundled CommonJS dependencies call require(); give the ESM bundle a real one.
      'import { createRequire as __bhtCreateRequire } from "node:module";',
      "const require = __bhtCreateRequire(import.meta.url);",
    ].join("\n"),
  },
});
