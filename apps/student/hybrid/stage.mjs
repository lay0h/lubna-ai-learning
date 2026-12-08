import { readFile, writeFile } from 'node:fs/promises';

const dist = new URL('./dist/', import.meta.url);
let html = await readFile(new URL('index.html', dist), 'utf8');
for (const match of html.matchAll(/<(script|link)[^>]+(?:src|href)="\/?(assets\/[^"]+)"[^>]*>(?:<\/script>)?/g)) {
  const source = await readFile(new URL(match[2], dist), 'utf8');
  if (/<\/script/i.test(source) && match[1] === 'script') {
    throw new Error('Unexpected closing script in bundle');
  }
  html = html.replace(match[0], () => match[1] === 'script'
    ? `<script type="module">${source}</script>`
    : `<style>${source}</style>`);
}
// An inline, self-contained document can run in an opaque-origin sandbox.
html = html.replace('<head>', `<head>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; frame-src about:; connect-src 'none'; base-uri 'none'; form-action 'none'">`);
// Normalize generated shader whitespace without changing shader tokens.
html = html.replace(/[ \t]+(?=\r?$)/gm, '')
  .replace(/^[ \t]* [ \t]*\t[ \t]*/gm, indent => indent.replace(/\t/g, '  '));
await writeFile(new URL('../assets/worlds/hybrid_experience.html', import.meta.url), html);
