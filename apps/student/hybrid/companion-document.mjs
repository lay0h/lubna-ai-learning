import { readFile } from 'node:fs/promises';

export async function loadCompanionDocument() {
  const assets = new URL('../assets/', import.meta.url);
  const [html, mesh, props, poster] = await Promise.all([
    readFile(new URL('entry_mascot.html', assets), 'utf8'),
    readFile(new URL('companion.glb', assets), 'base64'),
    readFile(new URL('companion_accessories.glb', assets), 'base64'),
    readFile(new URL('entry_mascot_poster.png', assets), 'base64'),
  ]);
  const args = JSON.stringify([mesh, props, 'data:image/png;base64,' + poster]);
  return html.replace('data-companion-mode="asset"', 'data-companion-mode="bundled"')
    .replace('<!-- bundled-companion -->', '<script>window.installBundledCompanion(...' + args + ');</script>');
}
