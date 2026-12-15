import { defineConfig, type Plugin } from 'vite';
import preact from '@preact/preset-vite';
import { VitePWA } from 'vite-plugin-pwa';

/**
 * O'zbek imlosi: manba kodda oddiy apostrof (o', g', ta'lim) yoziladi,
 * yig'ishda esa to'g'ri belgilarga aylantiriladi: oʻ, gʻ (U+02BB) va tutuq belgisi ʼ (U+02BC).
 * Shu sababli src ichida JS satrlari faqat qo'sh tirnoq yoki backtick bilan yoziladi.
 */
function uzbekTypography(): Plugin {
  return {
    name: 'uz-typography',
    enforce: 'pre',
    transform(code, id) {
      if (!/\/src\/.*\.(tsx?|json)$/.test(id)) return null;
      return {
        code: code.replace(/([oOgG])'/g, '$1\u02BB').replace(/([A-Za-z\u02BB\u02BC])'([A-Za-z])/g, '$1\u02BC$2'),
        map: null,
      };
    },
  };
}

/** Android ilovasida Google Fonts havolalari kerak emas — shriftlar ilova ichida */
function localFonts(): Plugin {
  return {
    name: 'local-fonts',
    transformIndexHtml: (html) => html.replace(/\s*<link[^>]+fonts\.(googleapis|gstatic)\.com[^>]*>/g, ''),
  };
}

// "single" rejimi: service worker'siz, ko'rib chiqish (preview) uchun yig'ma.
// "android" rejimi: Capacitor ilovasi uchun — service worker'siz, shriftlar ichida.
export default defineConfig(({ mode }) => ({
  base: './',
  plugins: [
    uzbekTypography(),
    preact(),
    mode === 'android' && localFonts(),
    mode !== 'single' &&
      mode !== 'android' &&
      VitePWA({
        registerType: 'autoUpdate',
        injectRegister: 'auto',
        includeAssets: ['icon.svg'],
        manifest: {
          name: 'Ihyo — Sunnatni tiriltir',
          short_name: 'Ihyo',
          description:
            "Payg'ambarimiz Muhammad (s.a.v.) sunnatlarini kundalik rejangizga moslab, oson tatbiq etish ilovasi",
          lang: 'uz',
          start_url: './',
          scope: './',
          display: 'standalone',
          orientation: 'portrait',
          background_color: '#ffffff',
          theme_color: '#0f4c3a',
          icons: [
            { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        workbox: {
          globPatterns: ['**/*.{js,css,html,svg,png,json}'],
          runtimeCaching: [
            {
              urlPattern: /^https:\/\/fonts\.(googleapis|gstatic)\.com\//,
              handler: 'StaleWhileRevalidate',
              options: { cacheName: 'fonts', expiration: { maxEntries: 30 } },
            },
            {
              urlPattern: /^https:\/\/(cdn\.jsdelivr\.net|raw\.githubusercontent\.com)\/.*hadith-api/,
              handler: 'CacheFirst',
              options: {
                cacheName: 'hadith',
                expiration: { maxEntries: 600, maxAgeSeconds: 60 * 60 * 24 * 365 },
                cacheableResponse: { statuses: [0, 200] },
              },
            },
          ],
        },
      }),
  ],
  build: {
    target: 'es2020',
    assetsInlineLimit: mode === 'single' ? 100_000_000 : 4096,
    cssCodeSplit: mode !== 'single',
    rollupOptions: mode === 'single' ? { output: { inlineDynamicImports: true } } : undefined,
  },
}));
