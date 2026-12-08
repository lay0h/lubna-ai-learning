import { defineConfig } from 'vite';
import { loadCompanionDocument } from './companion-document.mjs';

export default defineConfig({
  build: { assetsInlineLimit: Infinity, cssCodeSplit: false, modulePreload: false },
  plugins: [{
    name: 'labna-preview-avatar',
    configureServer(server) {
      server.middlewares.use('/__labna_avatar', async (_, response) => {
        response.setHeader('Content-Type', 'text/plain; charset=utf-8');
        response.end(await loadCompanionDocument());
      });
    },
  }],
});
