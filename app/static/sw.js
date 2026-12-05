'use strict';
/* Kotoduo · service worker: permite instalar la app en el teléfono y abrirla sin conexión.
 *
 * Estrategia "primero la red": mientras haya conexión siempre se usa la versión del servidor
 * (nunca se muestra una app vieja); la copia guardada solo se usa si no hay red. Los datos de la
 * API no se guardan en el teléfono: sin conexión la app avisa y no muestra información vencida.
 * El caché se llama como la versión de la app; al actualizarla, el caché anterior se borra.
 */
const VERSION = '__VERSION__';
const CACHE = 'kotoduo-' + VERSION;
const BASE = ['/', '/static/tema.js', '/static/styles.css', '/static/app.js', '/static/vendor/motion.js', '/static/icono.svg',
  '/static/manifest.webmanifest', '/static/marca/kotoduo-claro.svg', '/static/marca/kotoduo-oscuro.svg',
  '/static/fuentes/inter-latin.woff2', '/static/fuentes/montserrat-latin.woff2', '/static/iconos/icono-192.png'];

self.addEventListener('install', (ev) => {
  ev.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (ev) => {
  ev.waitUntil(caches.keys()
    .then(claves => Promise.all(claves.filter(k => k.startsWith('kotoduo-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const sinConexion = () => new Response(JSON.stringify({ detail: 'Sin conexión con el servidor del taller. Revisa la red e intenta de nuevo.' }),
  { status: 503, headers: { 'Content-Type': 'application/json' } });

self.addEventListener('fetch', (ev) => {
  const pedido = ev.request;
  const url = new URL(pedido.url);
  if (pedido.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) {
    // La API nunca se guarda: datos personales y estado del taller siempre al día.
    ev.respondWith(fetch(pedido).catch(sinConexion));
    return;
  }
  ev.respondWith(fetch(pedido).then((respuesta) => {
    if (respuesta.ok && respuesta.type === 'basic') {
      const copia = respuesta.clone();
      caches.open(CACHE).then(c => c.put(pedido.mode === 'navigate' ? '/' : pedido, copia));
    }
    return respuesta;
  }).catch(() => caches.match(pedido.mode === 'navigate' ? '/' : pedido).then(r => r || Response.error())));
});

// Al tocar una notificación se abre (o se enfoca) la app en la orden correspondiente.
self.addEventListener('notificationclick', (ev) => {
  ev.notification.close();
  const destino = ev.notification.data?.url || '/';
  ev.waitUntil(self.clients.matchAll({ type: 'window' }).then((ventanas) => {
    const abierta = ventanas.find(v => new URL(v.url).origin === self.location.origin);
    if (abierta) { abierta.navigate(destino); return abierta.focus(); }
    return self.clients.openWindow(destino);
  }));
});
