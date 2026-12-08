import { defineConfig } from 'vite';
import { readFile } from 'node:fs/promises';

export default defineConfig({
  build: { assetsInlineLimit: Infinity, cssCodeSplit: false, modulePreload: false },
  plugins: [{
    name: 'labna-preview-avatar',
    configureServer(server) {
      server.middlewares.use('/__labna_avatar', async (_, response) => {
        response.setHeader('Content-Type', 'text/plain; charset=utf-8');
        response.end(await readFile(new URL('../assets/avatar.html', import.meta.url)));
      });
    },
  }],
});
