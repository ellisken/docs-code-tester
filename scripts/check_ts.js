// Type-checks TypeScript doc samples against the packages installed in a project.
// Reads {project, blocks: [{id, lang, code, local}]} on stdin and prints {error} or {results}.
// Nothing is executed or written to disk: blocks are virtual files inside the project.
const path = require("path");
const fs = require("fs");
const { createRequire } = require("module");

const job = JSON.parse(fs.readFileSync(0, "utf8"));
const project = fs.realpathSync(job.project);
let ts;
try {
  ts = createRequire(path.join(project, "package.json"))("typescript");
} catch (e) {
  console.log(JSON.stringify({ error: "typescript is not installed in " + job.project }));
  process.exit(0);
}
if (typeof ts.createProgram !== "function") {
  console.log(JSON.stringify({ error: "typescript " + ts.version + " has no compiler API; install typescript@5" }));
  process.exit(0);
}

const options = {
  target: ts.ScriptTarget.ESNext,
  module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler,
  moduleDetection: ts.ModuleDetectionKind.Force,
  jsx: ts.JsxEmit.Preserve,
  allowJs: true,
  noEmit: true,
  strict: false, // samples omit annotations; only report API mismatches
  skipLibCheck: true,
  esModuleInterop: true,
  resolveJsonModule: true,
  experimentalDecorators: true,
};

// Diagnostics that mean "the documented API isn't there". Other type errors are usually
// caused by context the sample leaves out, so they are ignored.
const API_ERRORS = new Map([
  [2305, "import"], [2614, "import"], [2724, "import"], [1192, "import"], [2613, "import"], // missing export
  [2339, "attribute"], [2551, "attribute"], [2694, "attribute"],                            // missing member
  [2353, "options"], [2561, "options"],                                                     // unknown object key
]);
const MISSING_MODULE = new Set([2307, 2792, 2882]);

const virtual = new Map();
const cache = new Map();
const host = ts.createCompilerHost(options);
host.getCurrentDirectory = () => project;
const base = { getSourceFile: host.getSourceFile, fileExists: host.fileExists, readFile: host.readFile };
host.fileExists = (f) => virtual.has(f) || base.fileExists(f);
host.readFile = (f) => (virtual.has(f) ? virtual.get(f) : base.readFile(f));
host.getSourceFile = (f, opts, ...rest) => {
  if (virtual.has(f)) return ts.createSourceFile(f, virtual.get(f), opts, true);
  if (!cache.has(f)) cache.set(f, base.getSourceFile(f, opts, ...rest));
  return cache.get(f);
};

const text = (d) => ts.flattenDiagnosticMessageText(d.messageText, " ").split(project + path.sep).join("");
const line = (d) => (d.file ? d.file.getLineAndCharacterOfPosition(d.start).line + 1 : 0);

function syntaxErrors(name, code) {
  virtual.set(name, code);
  const sf = ts.createSourceFile(name, code, options.target, true);
  return sf.parseDiagnostics || [];
}

// Doc samples are often deliberate fragments. Try mechanical repairs, as the Python checker does.
function* repairs(code) {
  const angle = code.replace(/(^|[^\w)\]])<[A-Za-z][\w -]*[ _-][\w -]*>/g, "$1undefined");
  if (angle !== code) yield ["uses `<placeholder>` values", angle];
  const dots = code.replace(/([:=]\s*)\.\.\.(?=\s*[,;)}\]\n])/g, "$1undefined").replace(/^[ \t]*\.\.\.[ \t]*,?[ \t]*$/gm, "").replace(/,?\s*\.\.\.(?=\s*[,)}\]])/g, "");
  if (dots !== code) yield ["uses `...` in place of other code or values", dots];
  for (const c of dots === code ? [code] : [code, dots]) {
    yield ["is a class member without its class", "declare const _Base: any; class _Fragment extends _Base {" + c + "\n}"];
    yield ["is part of an object literal", "({" + c + "\n})"];
  }
}

function packageDir(spec) {
  const name = spec.split("/").slice(0, spec.startsWith("@") ? 2 : 1).join("/");
  for (let dir = project; ; dir = path.dirname(dir)) {
    const candidate = path.join(dir, "node_modules", name);
    if (fs.existsSync(candidate)) return { name, dir: candidate };
    if (dir === path.dirname(dir)) return { name, dir: null };
  }
}

const results = {};
const checked = [];
job.blocks.forEach((b) => {
  const out = (results[b.id] = []);
  const ext = b.lang === "tsx" ? ".tsx" : b.lang === "jsx" ? ".jsx" : ".ts";
  let name = path.join(project, "__docs_block_" + b.id + ext);
  let errors = syntaxErrors(name, b.code);
  if (errors.length && ext === ".ts") {
    // JSX in a `ts` fence is a labelling slip, not a broken sample.
    const tsx = name + "x";
    if (!syntaxErrors(tsx, b.code).length) {
      virtual.delete(name);
      name = tsx;
      errors = [];
      out.push({ status: "note", check: "fence", detail: "contains JSX but is tagged `" + b.lang + "`; use `tsx`" });
    } else virtual.delete(tsx);
  }
  if (errors.length) {
    const first = "line " + line(errors[0]) + ": " + text(errors[0]);
    let fixed = false;
    for (const [why, code] of repairs(b.code)) {
      if (!syntaxErrors(name, code).length) {
        out.push({ status: "note", check: "fragment", detail: "doesn't parse as pasted (" + first + "); " + why });
        fixed = true;
        break;
      }
    }
    if (!fixed) {
      virtual.delete(name);
      out.push({ status: "fail", check: "syntax", detail: first });
      return;
    }
  } else out.push({ status: "pass", check: "syntax", detail: "" });
  checked.push({ block: b, name });
});

// One program per block, so ambient declarations in one sample can't affect another. Library files are cached.
let previous;
for (const { block, name } of checked) {
  const program = ts.createProgram([name], options, host, previous);
  previous = program;
  const out = results[block.id];
  const seen = new Set();
  for (const d of program.getSemanticDiagnostics(program.getSourceFile(name))) {
    let status = "fail";
    let check = API_ERRORS.get(d.code);
    let detail = "block line " + line(d) + ": " + text(d);
    if (MISSING_MODULE.has(d.code)) {
      const spec = (/'([^']+)'/.exec(text(d)) || [])[1] || "";
      check = "import";
      if (/^(\.|\/|@\/|~\/|#)/.test(spec) || (block.local || []).includes(spec)) {
        status = "note";
        detail = "skipped local import: `" + spec + "`";
      } else {
        const pkg = packageDir(spec);
        if (pkg.dir && spec !== pkg.name) detail = "`" + pkg.name + "` is installed but has no `" + spec + "` entry point";
        else {
          status = "env";
          detail = pkg.dir ? "`" + spec + "` has no type declarations or entry point" : "`" + spec + "` is not installed";
        }
      }
    }
    if (!check || seen.has(detail)) continue;
    seen.add(detail);
    out.push({ status, check, detail });
  }
}
console.log(JSON.stringify({ version: ts.version, results }));
