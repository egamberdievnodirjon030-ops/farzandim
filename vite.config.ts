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
        code: code
          .replace(/([oOgG])'/g, '$1\u02BB')
          .replace(/([A-Za-z\u02BB\u02BC])'([A-Za-z])/g, '$1\u02BC$2')
          // so'z boshidagi ayn: 'alaa, 'abduka
          .replace(/(^|[\s\u00AB("`>-])'(?=[A-Za-z])/gm, '$1\u02BC'),
        map: null,
      };
    },
  };
}

/** Joy belgilash xaritasi faqat Android ilovasida: boshqa yig'malarga kutubxonasi umuman qo'shilmaydi */
function noMap(): Plugin {
  return {
    name: 'no-map',
    enforce: 'pre',
    resolveId: (id) => (id.startsWith('maplibre-gl/') ? '\0no-map' : null),
    load: (id) => (id === '\0no-map' ? 'export default null' : null),
  };
}

// "single" rejimi: service worker'siz, ko'rib chiqish (preview) uchun yig'ma.
// "android" rejimi: Capacitor ilovasi uchun — service worker'siz.
export default defineConfig(({ mode }) => ({
  base: './',
  // tilovat tahlili faqat protsessorda: og'ir WebGPU yig'masi (28 MB) kerak emas
  resolve: { alias: { 'onnxruntime-web/all': 'onnxruntime-web/wasm' } },
  worker: { format: 'es' },
  plugins: [
    uzbekTypography(),
    preact(),
    mode !== 'android' && noMap(),
    mode !== 'single' &&
      mode !== 'android' &&
      VitePWA({
        registerType: 'autoUpdate',
        injectRegister: 'auto',
        includeAssets: ['icon.svg'],
        manifest: {
          name: 'Ihyo — Sunnatga amal qiling',
          short_name: 'Ihyo',
          description:
            "Payg'ambarimiz Muhammad (s.a.v.) sunnatlarini kundalik rejangizga moslab, oson tatbiq etish ilovasi",
          lang: 'uz',
          start_url: './',
          scope: './',
          display: 'standalone',
          orientation: 'portrait',
          background_color: '#0b2a20',
          theme_color: '#f3f5f2',
          icons: [
            { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
            { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        workbox: {
          // Suratlarning statik ko'rinishi (webp) oldindan, jonli qatlamlari (avif) ko'rilganda saqlanadi
          globPatterns: ['**/*.{js,css,html,svg,png,json,woff2,ttf,webp}'],
          globIgnores: ['**/ref-v3*.json'],
          maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
          runtimeCaching: [
            {
              // tilovat tahlili fayllari birinchi ishlatilganda saqlanadi
              urlPattern: /\/assets\/.*(\.onnx|\.wasm|ref-v3.*\.json)$/,
              handler: 'CacheFirst',
              options: { cacheName: 'tilovat', expiration: { maxEntries: 6 }, cacheableResponse: { statuses: [0, 200] } },
            },
            {
              urlPattern: /\/art\/.*\.avif$/,
              handler: 'CacheFirst',
              options: { cacheName: 'art', expiration: { maxEntries: 1800 }, cacheableResponse: { statuses: [0, 200] } },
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
