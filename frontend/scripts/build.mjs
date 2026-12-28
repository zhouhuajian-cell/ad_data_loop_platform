import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const outDir = path.resolve(rootDir, "../dashboard/v2");

// 1) Try native Vite build first (works on Linux server & normal desktop shells)
const esbuildExe = path.join(rootDir, "node_modules", "@esbuild", "win32-x64", "esbuild.exe");
let canRunEsbuild = true;
if (process.platform === "win32" && fs.existsSync(esbuildExe)) {
  const probe = spawnSync(esbuildExe, ["--version"], { stdio: "ignore" });
  canRunEsbuild = probe.status === 0;
}

if (canRunEsbuild) {
  const res = spawnSync(process.execPath, [path.join(rootDir, "node_modules/vite/bin/vite.js"), "build"], {
    cwd: rootDir,
    stdio: "inherit",
  });
  if (res.status === 0) {
    process.exit(0);
  }
}

// 2) Pure Node Rollup + @vue/compiler-sfc + TypeScript builder (zero Go esbuild binary dependency)
console.log("[build] Using pure Node Rollup + @vue/compiler-sfc + TypeScript pipeline...");
const { rollup } = await import("rollup");
const sfc = await import("@vue/compiler-sfc");
const ts = (await import("typescript")).default;

const cssChunks = [];

function resolvePackageEntry(importee) {
  const pkgJsonPath = path.join(rootDir, "node_modules", importee, "package.json");
  if (fs.existsSync(pkgJsonPath)) {
    const pkg = JSON.parse(fs.readFileSync(pkgJsonPath, "utf8"));
    let rel = pkg.module;
    if (!rel && pkg.exports && pkg.exports["."]) {
      const dot = pkg.exports["."];
      rel = typeof dot === "string" ? dot : dot.import || dot.default;
    }
    rel = rel || pkg.main || "index.js";
    return path.join(rootDir, "node_modules", importee, rel);
  }
  return null;
}

const vueSfcPlugin = {
  name: "pure-vue-ts",
  resolveId(source, importer) {
    if (source.startsWith("\0")) return source;
    if (source.startsWith(".") || path.isAbsolute(source)) {
      const base = importer ? path.resolve(path.dirname(importer), source) : path.resolve(rootDir, source);
      for (const cand of [base, `${base}.ts`, `${base}.js`, `${base}.mjs`, `${base}.vue`, path.join(base, "index.ts"), path.join(base, "index.js")]) {
        if (fs.existsSync(cand) && fs.statSync(cand).isFile()) return cand;
      }
      return null;
    }
    return resolvePackageEntry(source);
  },
  load(id) {
    if (id.endsWith(".css")) {
      cssChunks.push(fs.readFileSync(id, "utf8"));
      return "export default {};";
    }
    if (!id.endsWith(".vue")) return null;

    const source = fs.readFileSync(id, "utf8");
    const { descriptor, errors } = sfc.parse(source, { filename: id });
    if (errors.length) {
      throw errors[0];
    }
    const scopeId = crypto.createHash("sha256").update(path.relative(rootDir, id)).digest("hex").slice(0, 8);

    for (const styleBlock of descriptor.styles) {
      const compiledStyle = sfc.compileStyle({
        source: styleBlock.content,
        filename: id,
        id: `data-v-${scopeId}`,
        scoped: Boolean(styleBlock.scoped),
      });
      if (compiledStyle.errors.length) throw compiledStyle.errors[0];
      cssChunks.push(compiledStyle.code);
    }

    const scopeCode = descriptor.styles.some(style => style.scoped) ? `_sfc_main.__scopeId = "data-v-${scopeId}";` : "";
    let scriptCode = "const _sfc_main = {};";
    let bindingMetadata = undefined;
    if (descriptor.script || descriptor.scriptSetup) {
      const compiledScript = sfc.compileScript(descriptor, {
        id: scopeId,
        inlineTemplate: true,
      });
      bindingMetadata = compiledScript.bindings;
      let rawContent = compiledScript.content;
      if (descriptor.script?.lang === "ts" || descriptor.scriptSetup?.lang === "ts") {
        rawContent = ts.transpileModule(rawContent, {
          compilerOptions: {
            target: ts.ScriptTarget.ES2020,
            module: ts.ModuleKind.ESNext,
            removeComments: true,
            verbatimModuleSyntax: false,
          },
        }).outputText;
      }
      scriptCode = rawContent.replace(/export\s+default\s+/, "const _sfc_main = ");
      if (!scriptCode.includes("const _sfc_main")) {
        scriptCode += "\nconst _sfc_main = {};";
      }
      return `${scriptCode}\n${scopeCode}\nexport default _sfc_main;\n`;
    }

    if (descriptor.template) {
      const compiledTpl = sfc.compileTemplate({
        source: descriptor.template.content,
        filename: id,
        id: scopeId,
        compilerOptions: { bindingMetadata },
      });
      if (compiledTpl.errors.length) throw compiledTpl.errors[0];
      return `${scriptCode}\n${compiledTpl.code}\n\n_sfc_main.render = render;\n${scopeCode}\nexport default _sfc_main;\n`;
    }

    return `${scriptCode}\n${scopeCode}\nexport default _sfc_main;\n`;
  },
  transform(code, id) {
    let out = code;
    if (id.endsWith(".ts")) {
      out = ts.transpileModule(out, {
        compilerOptions: {
          target: ts.ScriptTarget.ES2020,
          module: ts.ModuleKind.ESNext,
          verbatimModuleSyntax: false,
        },
      }).outputText;
    }
    if (out.includes("process.env.NODE_ENV") || out.includes("__VUE_")) {
      out = out
        .replace(/process\.env\.NODE_ENV/g, '"production"')
        .replace(/__VUE_OPTIONS_API__/g, "true")
        .replace(/__VUE_PROD_DEVTOOLS__/g, "false")
        .replace(/__VUE_PROD_HYDRATION_MISMATCH_DETAILS__/g, "false");
    }
    return { code: out, map: null };
  },
};

fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(path.join(outDir, "assets"), { recursive: true });

const bundle = await rollup({
  input: path.join(rootDir, "src/main.ts"),
  plugins: [vueSfcPlugin],
  onwarn(warning, warn) {
    if (warning.code === "CIRCULAR_DEPENDENCY") return;
    warn(warning);
  },
});

const { output } = await bundle.write({
  dir: outDir,
  format: "es",
  entryFileNames: "assets/index-[hash].js",
  chunkFileNames: "assets/[name]-[hash].js",
});
await bundle.close();

const entryChunk = output.find((o) => o.type === "chunk" && o.isEntry);
const cssCombined = cssChunks.join("\n");
const cssHash = crypto.createHash("sha256").update(cssCombined).digest("hex").slice(0, 8);
const cssRel = `assets/index-${cssHash}.css`;
fs.writeFileSync(path.join(outDir, cssRel), cssCombined, "utf8");

const indexHtml = `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>PerceptionSim 2.0 · 感知仿真平台</title>
    <script type="module" crossorigin src="/v2/${entryChunk.fileName}"></script>
    <link rel="stylesheet" crossorigin href="/v2/${cssRel}">
  </head>
  <body>
    <div id="app"></div>
    <script defer src="/static/tsr-loop/entry.js"></script>
    <script defer src="/static/eu-cz-gps/entry.js"></script>
    <script defer src="/static/bump-quality.js"></script>
  </body>
</html>
`;
fs.writeFileSync(path.join(outDir, "index.html"), indexHtml, "utf8");

console.log(`[build] Success -> ${outDir}`);
for (const item of output) {
  if (item.type === "chunk") {
    console.log(`  /v2/${item.fileName} (${(Buffer.byteLength(item.code) / 1024).toFixed(1)} KB)`);
  }
}
console.log(`  /v2/${cssRel} (${(Buffer.byteLength(cssCombined) / 1024).toFixed(1)} KB)`);
