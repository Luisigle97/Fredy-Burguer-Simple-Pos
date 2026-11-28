import fs from 'node:fs';
import path from 'node:path';
import { minify as terserMinify } from 'terser';
import JavaScriptObfuscator from 'javascript-obfuscator';
import { minify as htmlMinify } from 'html-minifier-terser';

const ROOT = process.cwd();
const SRC_HTML = path.join(ROOT, 'frontend', 'index.html');
const OUT_DIR = path.join(ROOT, 'hostinger-deploy');
const OUT_JS = path.join(OUT_DIR, 'assets', 'js', 'app.min.js');
const OUT_HTML = path.join(OUT_DIR, 'index.html');

const ANTI_INSPECT_SNIPPET = `
(function () {
  if (typeof window === 'undefined') return;
  window.__POS_ENV__ = 'production';
  if (window.__POS_ENV__ !== 'production') return;

  document.addEventListener('contextmenu', function (e) {
    e.preventDefault();
  }, { capture: true });

  document.addEventListener('keydown', function (e) {
    var k = (e.key || '').toUpperCase();
    var ctrlOrMeta = e.ctrlKey || e.metaKey;
    if (
      k === 'F12' ||
      (ctrlOrMeta && e.shiftKey && (k === 'I' || k === 'J' || k === 'C')) ||
      (ctrlOrMeta && k === 'U')
    ) {
      e.preventDefault();
      e.stopPropagation();
      return false;
    }
  }, { capture: true });
})();
`;

async function main() {
  const rawHtml = fs.readFileSync(SRC_HTML, 'utf8').replace(/\r\n/g, '\n');
  const scriptMarker = '  <script>\n';
  const scriptStart = rawHtml.lastIndexOf(scriptMarker);
  const scriptEnd = rawHtml.lastIndexOf('</script>');
  if (scriptStart === -1 || scriptEnd === -1 || scriptEnd <= scriptStart) {
    throw new Error('Could not locate main inline <script> block in frontend/index.html');
  }

  const rawJs = rawHtml.slice(scriptStart + scriptMarker.length, scriptEnd);
  const combinedJs = ANTI_INSPECT_SNIPPET + '\n' + rawJs;

  const terserOut = await terserMinify(combinedJs, {
    compress: {
      drop_console: true,
      drop_debugger: false,
      passes: 2,
    },
    mangle: true,
    format: {
      comments: false,
    },
    sourceMap: false,
  });

  if (!terserOut.code) {
    throw new Error('Terser returned empty output');
  }

  const obfOut = JavaScriptObfuscator.obfuscate(terserOut.code, {
    compact: true,
    controlFlowFlattening: true,
    controlFlowFlatteningThreshold: 0.45,
    deadCodeInjection: false,
    debugProtection: false,
    disableConsoleOutput: true,
    identifierNamesGenerator: 'hexadecimal',
    log: false,
    numbersToExpressions: true,
    renameGlobals: false,
    selfDefending: false,
    simplify: true,
    splitStrings: true,
    splitStringsChunkLength: 10,
    stringArray: true,
    stringArrayCallsTransform: true,
    stringArrayEncoding: ['base64'],
    stringArrayIndexShift: true,
    stringArrayRotate: true,
    stringArrayShuffle: true,
    stringArrayWrappersCount: 1,
    stringArrayWrappersType: 'variable',
    stringArrayThreshold: 0.75,
    unicodeEscapeSequence: false,
    sourceMap: false,
  });

  fs.mkdirSync(path.dirname(OUT_JS), { recursive: true });
  fs.writeFileSync(OUT_JS, obfOut.getObfuscatedCode(), 'utf8');

  // Remove any .map files in hostinger-deploy
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith('.map')) fs.unlinkSync(full);
    }
  };
  walk(OUT_DIR);

  const buildVer = Date.now();
  const htmlWithExternalScript =
    (rawHtml.slice(0, scriptStart) +
    `  <script src="assets/js/app.min.js?v=${buildVer}"></script>` +
    rawHtml.slice(scriptEnd + '</script>'.length))
    .replace('href="assets/css/app.css"', `href="assets/css/app.css?v=${buildVer}"`);

  const minHtml = await htmlMinify(htmlWithExternalScript, {
    collapseWhitespace: true,
    removeComments: true,
    minifyCSS: true,
    minifyJS: false,
    keepClosingSlash: true,
  });

  fs.writeFileSync(OUT_HTML, minHtml, 'utf8');

  const jsKb = (fs.statSync(OUT_JS).size / 1024).toFixed(1);
  const htmlKb = (fs.statSync(OUT_HTML).size / 1024).toFixed(1);
  console.log(`Production build complete: app.min.js (${jsKb} KB), index.html (${htmlKb} KB), sourcemaps=false`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
