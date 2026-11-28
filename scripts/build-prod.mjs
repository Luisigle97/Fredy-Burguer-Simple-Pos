import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { minify } from 'terser';
import JavaScriptObfuscator from 'javascript-obfuscator';

const root = process.cwd();
const srcHtmlPath = path.join(root, 'frontend', 'index.html');
const outHtmlPath = path.join(root, 'hostinger-deploy', 'index.html');
const outJsPath = path.join(root, 'hostinger-deploy', 'assets', 'js', 'app.min.js');

async function main() {
  console.log('[build-prod] Compiling minified Tailwind CSS (no sourcemap)...');
  execSync('npx tailwindcss -i ./src/input.css -o ./hostinger-deploy/assets/css/app.css --minify', {
    stdio: 'inherit',
  });
  fs.copyFileSync(
    path.join(root, 'hostinger-deploy', 'assets', 'css', 'app.css'),
    path.join(root, 'frontend', 'assets', 'css', 'app.css')
  );

  let html = fs.readFileSync(srcHtmlPath, 'utf8');
  const scriptMatch = html.match(/  <script>\r?\n(?=\s*const IS_PROD_BUILD = false;)/);
  if (!scriptMatch) {
    throw new Error('Could not find main <script> block in frontend/index.html');
  }
  const startIdx = scriptMatch.index;
  const endTag = '  </script>';
  const endIdx = html.indexOf(endTag, startIdx);
  if (endIdx === -1) {
    throw new Error('Could not find closing </script> for main script');
  }

  const rawJs = html.slice(startIdx + scriptMatch[0].length, endIdx);
  const prodJs = rawJs.replace('const IS_PROD_BUILD = false;', 'const IS_PROD_BUILD = true;');

  console.log('[build-prod] Minifying JS with Terser (drop_console, no comments, no sourcemap)...');
  const terserRes = await minify(prodJs, {
    compress: {
      drop_console: true,
      drop_debugger: true,
      dead_code: true,
      passes: 2,
    },
    mangle: {
      toplevel: false,
    },
    format: {
      comments: false,
    },
    sourceMap: false,
  });
  if (!terserRes.code) {
    throw new Error('Terser returned empty output');
  }

  console.log('[build-prod] Obfuscating JS with javascript-obfuscator...');
  const obfRes = JavaScriptObfuscator.obfuscate(terserRes.code, {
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
    selfDefending: true,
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
    stringArrayThreshold: 0.75,
    sourceMap: false,
  });

  const finalJs = obfRes.getObfuscatedCode();
  fs.mkdirSync(path.dirname(outJsPath), { recursive: true });
  fs.writeFileSync(outJsPath, finalJs, 'utf8');

  // Replace inline script with external obfuscated bundle & strip HTML comments
  let prodHtml =
    html.slice(0, startIdx) +
    '  <script src="assets/js/app.min.js"></script>' +
    html.slice(endIdx + endTag.length);

  prodHtml = prodHtml.replace(/<!--[\s\S]*?-->/g, '');
  prodHtml = prodHtml.replace(/\n{3,}/g, '\n\n');

  fs.writeFileSync(outHtmlPath, prodHtml, 'utf8');

  // Ensure zero .map files exist in hostinger-deploy
  const walkAndRemoveMaps = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walkAndRemoveMaps(full);
      else if (entry.name.endsWith('.map')) fs.unlinkSync(full);
    }
  };
  walkAndRemoveMaps(path.join(root, 'hostinger-deploy'));

  console.log(`[build-prod] Done! app.min.js=${(finalJs.length / 1024).toFixed(1)} KB, index.html=${(prodHtml.length / 1024).toFixed(1)} KB`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
