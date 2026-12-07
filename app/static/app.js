'use strict';
/* Kotoduo · interfaz web adaptable.
 * Seguridad en el cliente: todo dato se inserta con textContent (nunca innerHTML), las
 * operaciones de escritura envían el token CSRF y los permisos se vuelven a validar en el servidor.
 */

// ------------------------------------------------------------------ utilidades
const $ = (s, r = document) => r.querySelector(s);

function h(tag, attrs = {}, ...hijos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k === 'value') el.value = v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const c of hijos.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

/* Iconos de trazo (24×24) dibujados en el propio código: sin librerías externas ni CDN. */
const ICONOS = {
  trabajo: ['M9 2h6v4H9z', 'M15 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2', 'm9 14 2 2 4-4'],
  tablero: ['M3 3h7v9H3z', 'M14 3h7v5h-7z', 'M14 12h7v9h-7z', 'M3 16h7v5H3z'],
  diseno: ['M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z', 'M11 9a2 2 0 1 1-4 0 2 2 0 0 1 4 0', 'm21 15-5-5L5 21'],
  nueva: ['M12 5v14', 'M5 12h14'],
  admin: ['M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2', 'M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0', 'M22 21v-2a4 4 0 0 0-3-3.87', 'M16 3.13a4 4 0 0 1 0 7.75'],
  buscar: ['m21 21-4.3-4.3', 'M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0'],
  check: ['M20 6 9 17l-5-5'],
  pausa: ['M9 5v14', 'M15 5v14'],
  play: ['M7 4v16l13-8z'],
  alerta: ['M12 9v4', 'M12 17h.01', 'M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0'],
  reloj: ['M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0', 'M12 6v6l4 2'],
  caja: ['M21 8 12 3 3 8v8l9 5 9-5z', 'm3 8 9 5 9-5', 'M12 13v8'],
  nota: ['M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z'],
  bandera: ['M4 22V4', 'M4 4h13l-2 4 2 4H4'],
  entrega: ['M14 18V6H3v12h2', 'M14 9h4l3 3v6h-2', 'M9 18h6', 'M9 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0', 'M19 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0'],
  salir: ['M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4', 'm16 17 5-5-5-5', 'M21 12H9'],
  flecha: ['M5 12h14', 'm13 6 6 6-6 6'],
  atras: ['M19 12H5', 'm11 18-6-6 6-6'],
  cerrar: ['M6 6l12 12', 'M18 6 6 18'],
  refrescar: ['M21 12a9 9 0 1 1-3-6.7L21 8', 'M21 3v5h-5'],
  mas: ['M12 5v14', 'M5 12h14'],
  editar: ['M12 20h9', 'M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z'],
  arriba: ['m18 15-6-6-6 6'],
  abajo: ['m6 9 6 6 6-6'],
  candado: ['M5 11h14v10H5z', 'M8 11V7a4 4 0 0 1 8 0v4'],
  ojo: ['M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12', 'M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0'],
  ojo_no: ['M3 3l18 18', 'M10.6 5.1A10.4 10.4 0 0 1 12 5c6.5 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.2', 'M6.6 6.6C3.8 8.4 2 12 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6', 'M9.9 9.9a3 3 0 0 0 4.2 4.2'],
  calendario: ['M3 5h18v16H3z', 'M16 3v4', 'M8 3v4', 'M3 10h18'],
  capas: ['m12 2-10 5 10 5 10-5z', 'm2 17 10 5 10-5', 'm2 12 10 5 10-5'],
  ruta: ['M6 19a2 2 0 1 1-4 0 2 2 0 0 1 4 0', 'M22 5a2 2 0 1 1-4 0 2 2 0 0 1 4 0', 'M4 17V9a4 4 0 0 1 4-4h10', 'M20 7v8a4 4 0 0 1-4 4H6'],
  puntos: ['M12 12h.01', 'M19 12h.01', 'M5 12h.01'],
  mano: ['M18 11V6a2 2 0 0 0-4 0v5', 'M14 10V4a2 2 0 0 0-4 0v6', 'M10 10.5V6a2 2 0 0 0-4 0v8', 'M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-6-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15'],
  usuario: ['M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2', 'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0'],
  cubo: ['M12 2 21 7v10l-9 5-9-5V7z', 'm3 7 9 5 9-5', 'M12 12v10'],
  grafico: ['M3 3v18h18', 'M7 15v2', 'M11 10v7', 'M15 12v5', 'M19 6v11'],
  escudo: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10'],
  descargar: ['M12 3v12', 'm7 10 5 5 5-5', 'M5 21h14'],
  basura: ['M3 6h18', 'M8 6V4h8v2', 'M19 6l-1 14H6L5 6', 'M10 11v6', 'M14 11v6'],
  imprimir: ['M6 9V2h12v7', 'M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2', 'M6 14h12v8H6z'],
  campana: ['M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9', 'M10.3 21a1.94 1.94 0 0 0 3.4 0'],
  subir: ['M12 15V3', 'm7 8 5-5 5 5', 'M5 21h14'],
  paralelo: ['M7 4v16', 'M17 4v16', 'M4 8h6', 'M14 16h6'],
  luna: ['M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z'],
  sol: ['M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0', 'M12 2v2', 'M12 20v2', 'm4.9 4.9 1.4 1.4', 'm17.7 17.7 1.4 1.4', 'M2 12h2', 'M20 12h2', 'm4.9 19.1 1.4-1.4', 'm17.7 6.3 1.4-1.4'],
  pantalla: ['M3 4h18v12H3z', 'M8 20h8', 'M12 16v4'],
  pedido: ['M9 3h6v3H9z', 'M8 4.5H5V21h14V4.5h-3', 'M8.5 11h7', 'M8.5 15h5'],
  pluma: ['m12 19 7-7 3 3-7 7z', 'm18 13-1.5-7.5L2 2l3.5 14.5L13 18z', 'M13 11a2 2 0 1 1-4 0 2 2 0 0 1 4 0'],
  polera: ['M8 3 3 6l2 4 2-1v12h10V9l2 1 2-4-5-3c-.6 1.6-2.1 2.6-4 2.6S8.6 4.6 8 3z'],
  camion: ['M3 7h11v9H3z', 'M14 10h4l3 3v3h-7', 'M8.6 18a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 0 1 3.2 0', 'M18.6 18a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 0 1 3.2 0'],
  ruta: ['M7.5 12a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0', 'M21.5 12a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0', 'M7.5 12h9'],
  sinred: ['m2 2 20 20', 'M8.5 16.5a5 5 0 0 1 7 0', 'M5 12.9a10 10 0 0 1 5.2-2.8', 'M19 12.9a10 10 0 0 0-2.3-1.6', 'M12 20h.01'],
};
function ic(nombre, clase = '') {
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('focusable', 'false');
  svg.setAttribute('class', ('ic ' + clase).trim());
  for (const d of ICONOS[nombre] || []) { const p = document.createElementNS(NS, 'path'); p.setAttribute('d', d); svg.append(p); }
  return svg;
}
/* SVG construido con DOM (sin innerHTML). */
function svg(tag, attrs = {}, ...hijos) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  hijos.flat().forEach(c => c && el.append(c));
  return el;
}
// ------------------------------------------------------------------ movimiento (Motion)
/* Motion (motion.dev, MIT, incluida en /static/vendor) da física de resorte a las transiciones.
   Si no cargó o la persona pidió reducir el movimiento, la app funciona igual, sin animar. */
const sinMovimiento = () => !window.Motion || matchMedia('(prefers-reduced-motion: reduce)').matches;
const RESORTE = { type: 'spring', stiffness: 300, damping: 28 };
const RESORTE_SUAVE = { type: 'spring', stiffness: 170, damping: 24 };
function mover(el, keyframes, opciones = RESORTE) {
  if (sinMovimiento() || !el || el.length === 0) return Promise.resolve();
  // Una animación nunca debe bloquear una acción: si Motion no avisa que terminó (por ejemplo, porque
  // se cruzó con la animación de entrada del mismo elemento), se continúa igual al vencer el plazo.
  const retraso = typeof opciones.delay === 'number' ? opciones.delay : 0.6;  // un escalonado (función) se cubre con 0,6 s
  const plazo = new Promise(r => setTimeout(r, ((opciones.duration || 0.8) + retraso) * 1000 + 300));
  try { return Promise.race([Promise.resolve(window.Motion.animate(el, keyframes, opciones)).catch(() => {}), plazo]); }
  catch { return Promise.resolve(); }
}
if (!sinMovimiento()) document.documentElement.classList.add('con-motion');

/* Entrada de pantalla: bloques y tarjetas llegan en cascada; las barras de avance se llenan. */
function animarEntrada(vista) {
  const seccion = vista.firstElementChild;
  // El ingreso tiene su propia coreografía (CSS: la K se traza y la ruta avanza).
  if (!seccion || sinMovimiento() || seccion.classList.contains('ingreso')) return;
  const { stagger } = window.Motion;
  mover([...seccion.children], { opacity: [0, 1], y: [14, 0] }, { ...RESORTE_SUAVE, delay: stagger(0.045) });
  // Lo que ya se ve entra en cascada; lo que está más abajo aparece al llegar a ello con el scroll
  // (como en kotoduo.cl: sube y aparece, con un pequeño retraso).
  const piezas = [...vista.querySelectorAll('.kpi, .trabajos > *, .piezas > *, .tabla tbody tr, .kanban-col, .version, .ruta > li, .linea-tiempo > li')];
  const alto = innerHeight;
  const abajo = piezas.filter(el => el.getBoundingClientRect().top > alto);
  const ahora = piezas.filter(el => !abajo.includes(el)).slice(0, 24);
  mover(ahora, { opacity: [0, 1], y: [18, 0], scale: [0.98, 1] }, { ...RESORTE, delay: stagger(0.035, { startDelay: 0.08 }) });
  if (abajo.length && window.Motion.inView) {
    abajo.forEach(el => { el.style.opacity = '0'; });
    window.Motion.inView(abajo, (a, b) => {
      const el = a instanceof Element ? a : (a?.target || b?.target);
      mover(el, { opacity: [0, 1], y: [28, 0] }, { ...RESORTE_SUAVE, delay: 0.08 });
    }, { margin: '0px 0px -6% 0px' });
  }
  mover(vista.querySelectorAll('.avance > div'), { scaleX: [0, 1] }, { type: 'spring', stiffness: 80, damping: 17, delay: 0.25 });
}

/* Una tarjeta de trabajo que se completa o se toma sale de la lista antes de redibujar. */
const despedirTarjeta = (boton) => mover(boton?.closest('.trabajo'), { opacity: 0, y: -14, scale: 0.96 }, { duration: 0.26, ease: [0.4, 0, 1, 1] });

/* Ingreso «Taller de noche»: la K del símbolo de Kotoduo (marca/simbolo.svg) se traza de fondo y una
   chispa la recorre con el color de la etapa que muestra la ruta de proceso. Todo es decorativo
   (aria-hidden), sin destellos (WCAG 2.3.1) y se detiene con «Pausar animación» o con «reducir movimiento». */
const K_LETRA = 'M52.67,37.6c.35.18.73.26,1.14.23.4-.03.67-.11.8-.23l6.91-6.89.89.88-10.27,10.24c-.69.69-1.67,1.08-2.95,1.18-.69.04-1.34-.02-1.95-.18-.62-.16-1.39-.45-2.32-.86-.45-.19-1.42-.86-2.91-2-2.11-1.64-3.74-1.89-4.88-.75l3.85,6.67c.8,1.4,1.15,2.82,1.04,4.26-.05.64-.16,1.19-.34,1.66-.17.47-.46.9-.84,1.28l-9.81,9.78-.89-.88,6.46-6.43c.17-.17.26-.5.25-.97,0-.48-.09-.79-.25-.95L18.57,20.72c-.8-1.4-1.15-2.82-1.04-4.26.05-.64.16-1.19.34-1.66.18-.47.46-.9.84-1.28L31.88.29l.88.88-9.82,9.88c-.17.17-.26.5-.25.97,0,.48.09.8.25.96l12.89,23.66c.56-.56.9-.97,1.03-1.23.13-.26.14-.74.04-1.44-.06-.36-.25-.85-.55-1.45-.09-.18-.24-.46-.45-.83-.48-1.12-.73-2.25-.73-3.37,0-1.33.38-2.39,1.16-3.16l9.81-9.78.89.88-6.46,6.43c-.17.17-.25.46-.23.87.02.41.1.76.22,1.06l2.36,5.83c.27.7.33,1.3.2,1.81-.09.3-.45.99-1.1,2.06.85-.53,1.54-.83,2.07-.9.53-.07,1.07.04,1.63.34l6.94,3.83Z';
const K_FACETA = 'M19.9,11L30.41.49c.65-.65,1.7-.65,2.35,0l29.92,29.92c.65.65.65,1.7,0,2.35l-21.24,21.24c-.65.65-1.7.65-2.35,0L19.9,13.34c-.65-.65-.65-1.7,0-2.35Z';
function marcaK() {
  const trazo = (clase, d, largo) => svg('path', largo ? { class: clase, d, pathLength: 100 } : { class: clase, d });
  return svg('svg', { class: 'marca-k', viewBox: '-6 -6 75.16 75.16', 'data-etapa': '2', 'aria-hidden': 'true', focusable: 'false' },
    svg('defs', {}, svg('linearGradient', { id: 'k-degradado', x1: 0, y1: 1, x2: 1, y2: 0 },
      svg('stop', { offset: 0, 'stop-color': '#5ba8d4' }), svg('stop', { offset: 0.55, 'stop-color': '#36dbe1' }),
      svg('stop', { offset: 1, 'stop-color': '#9af2f5' }))),
    trazo('guia', 'M31.58 -5 68.16 31.58 31.58 68.16 -5 31.58Z'),
    trazo('faceta', K_FACETA),
    trazo('rombo', 'M31.58 0.6 62.56 31.58 31.58 62.56 0.6 31.58Z', true),
    trazo('silueta', K_LETRA), trazo('letra', K_LETRA, true), trazo('estela', K_LETRA, true), trazo('chispa', K_LETRA, true));
}

/* En computador (puntero fino), la K y una luz tenue siguen al cursor con suavidad. Las posiciones se
   escriben con style.setProperty (CSSOM), que la CSP permite. Se suelta sola al salir del ingreso. */
function seguirCursor(marca, luz) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !matchMedia('(pointer: fine)').matches) return;
  const quieto = () => document.documentElement.classList.contains('quieto');
  let objX = 0, objY = 0, x = 0, y = 0, lx = innerWidth / 2, ly = innerHeight / 2, mx = lx, my = ly, andando = false;
  const cuadro = () => {
    if (quieto() || !marca.isConnected) { andando = false; return; }
    x += (objX - x) * 0.07; y += (objY - y) * 0.07;
    lx += (mx - lx) * 0.12; ly += (my - ly) * 0.12;
    marca.style.setProperty('--px', (x * 44).toFixed(2) + 'px');
    marca.style.setProperty('--py', (y * 32).toFixed(2) + 'px');
    marca.style.setProperty('--pr', (x * 3).toFixed(3) + 'deg');
    luz.style.setProperty('--lx', lx.toFixed(1) + 'px'); luz.style.setProperty('--ly', ly.toFixed(1) + 'px');
    const quieta = Math.abs(objX - x) < 0.0005 && Math.abs(objY - y) < 0.0005 && Math.abs(mx - lx) < 0.3 && Math.abs(my - ly) < 0.3;
    if (quieta) andando = false; else requestAnimationFrame(cuadro);
  };
  const despertar = () => { if (!andando && !quieto()) { andando = true; requestAnimationFrame(cuadro); } };
  const soltar = () => { removeEventListener('pointermove', alMover); document.documentElement.removeEventListener('pointerleave', alSalir); };
  function alMover(e) {
    if (!marca.isConnected) { soltar(); return; }
    mx = e.clientX; my = e.clientY; objX = e.clientX / innerWidth - 0.5; objY = e.clientY / innerHeight - 0.5;
    luz.classList.add('activa'); despertar();
  }
  function alSalir() {
    if (!marca.isConnected) { soltar(); return; }
    objX = 0; objY = 0; luz.classList.remove('activa'); despertar();
  }
  addEventListener('pointermove', alMover, { passive: true });
  document.documentElement.addEventListener('pointerleave', alSalir);
}

/* Ruta de proceso del ingreso: una ficha recorre las cinco etapas de un trabajo de ejemplo y vuelve a
   empezar. Las etapas se leen como lista; el texto que cambia es decorativo (no se anuncia). Un solo
   temporizador que no avanza en pausa, con la pestaña oculta ni tras salir del ingreso. */
function rutaProceso(marca) {
  const TOTAL = 60, MS_POR_PRENDA = 75;
  const pasos = [
    ['Ventas', 'Toma el pedido', 'pedido', 'toma el pedido de 60 poleras con logo bordado.', 2600],
    ['Diseño', 'Arte aprobado', 'pluma', 'prepara el arte y el cliente lo aprueba.', 2800],
    ['Bordado', 'Producción', 'polera', '', TOTAL * MS_POR_PRENDA + 900],
    ['Terminaciones', 'Revisión y empaque', 'cubo', 'revisa cada polera, la dobla y la empaca.', 2800],
    ['Despacho', 'Entrega', 'camion', 'listo para entregar al cliente.', 3600],
  ];
  const ficha = h('span', { class: 'rp-ficha', 'aria-hidden': 'true' }, ic('polera'), h('span', { class: 'rp-ficha-txt', text: 'OT-0101' }));
  const etapas = pasos.map(([titulo, detalle, icono]) =>
    h('li', {}, h('span', { class: 'rp-nodo', 'aria-hidden': 'true' }, ic(icono)), h('b', { text: titulo }), h('small', { text: detalle })));
  const pista = h('div', { class: 'rp-pista' }, h('div', { class: 'rp-via', 'aria-hidden': 'true' }, h('i')), ficha, h('ol', { class: 'rp-etapas' }, etapas));
  const texto = h('p');
  const barra = h('i');
  const medidor = h('div', { class: 'rp-medidor' }, barra);
  const el = h('section', { class: 'ruta-proceso', 'aria-labelledby': 'ruta-titulo' },
    h('div', { class: 'rp-barra' }, h('h2', { id: 'ruta-titulo' }, ic('ruta'), 'Así avanza cada trabajo'),
      h('span', { class: 'rp-ot', 'aria-hidden': 'true', text: 'OT-2026-0101 · 60 poleras' })),
    pista, h('div', { class: 'rp-estado', 'aria-hidden': 'true' }, texto, medidor));

  let paso = 2, transcurrido = 35 * MS_POR_PRENDA;
  const resaltar = () => { texto.classList.remove('cambia'); void texto.offsetWidth; texto.classList.add('cambia'); };
  const contar = () => {
    const buenas = Math.min(TOTAL, Math.floor(transcurrido / MS_POR_PRENDA));
    texto.replaceChildren(h('b', { text: 'Bordado:' }), ` ${buenas} de ${TOTAL} poleras buenas.`);
    barra.style.width = (buenas / TOTAL * 100).toFixed(1) + '%';
  };
  const pintar = (k) => {
    pista.style.setProperty('--k', String(k));
    marca.dataset.etapa = String(k);
    etapas.forEach((li, j) => {
      li.classList.toggle('hecha', j < k);
      li.classList.toggle('actual', j === k && k < 4);
      li.classList.toggle('entregada', j === 4 && k === 4);
    });
    ficha.classList.toggle('lista', k === 4);
    medidor.hidden = k !== 2;
    resaltar();
    if (k === 2) contar(); else texto.replaceChildren(h('b', { text: pasos[k][0] + ':' }), ' ' + pasos[k][3]);
  };
  pintar(paso);
  const quieto = () => document.documentElement.classList.contains('quieto') || matchMedia('(prefers-reduced-motion: reduce)').matches;
  let visto = false, esperas = 0;
  const id = setInterval(() => {
    if (el.isConnected) visto = true;
    else { if (visto || ++esperas > 100) clearInterval(id); return; }   // salió del ingreso (o nunca llegó)
    if (quieto() || document.hidden) return;
    transcurrido += 100;
    if (paso === 2) contar();
    if (transcurrido < pasos[paso][4]) return;
    transcurrido = 0;
    paso = (paso + 1) % pasos.length;
    if (paso === 0) {               // vuelve al inicio sin recorrer la pista hacia atrás
      pista.classList.add('salto'); pintar(0); void pista.offsetWidth;
      setTimeout(() => pista.classList.remove('salto'), 600);
    } else pintar(paso);
  }, 100);
  return el;
}

/* Ceja del pliego sobre el título de cada pantalla: marca de registro y rótulo con la fecha.
   Decorativa (aria-hidden): repite datos que ya están en pantalla. Mi trabajo y la orden ya traen su propia ceja. */
function cejaVista(vista) {
  const h1 = vista.querySelector('.encabezado h1');
  if (!h1 || h1.previousElementSibling || !yo) return;
  const fecha = new Date().toLocaleDateString('es-CL', { weekday: 'short', day: '2-digit', month: 'short', timeZone: 'America/Santiago' }).replace(/[.,]/g, '');
  h1.before(h('p', { class: 'ceja-vista', 'aria-hidden': 'true' }, h('i'), `Control de producción · ${fecha}`));
}

/* Reloj del taller (hora de Temuco), visible en todas las pantallas: en la barra, en el ingreso y en la
   píldora de las páginas públicas. Un único temporizador, alineado al cambio de minuto, pinta cada
   <time data-reloj>. No es una región viva: se lee al llegar a él, sin anunciarse cada minuto. */
const ZONA_TALLER = 'America/Santiago';
function pintarReloj(t, ahora = new Date()) {
  const hora = ahora.toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: ZONA_TALLER });
  t.dateTime = ahora.toLocaleString('sv-SE', { timeZone: ZONA_TALLER, hour12: false }).replace(' ', 'T').slice(0, 16);
  if (t.dataset.reloj !== 'largo') { t.textContent = hora; return; }
  const fecha = ahora.toLocaleDateString('es-CL', { weekday: 'short', day: 'numeric', month: 'short', timeZone: ZONA_TALLER }).replace(/[.,]/g, '');
  t.replaceChildren(h('span', { class: 'reloj-fecha', text: fecha }), h('span', { class: 'reloj-hora', text: hora }));
}
const pintarRelojes = () => { const ahora = new Date(); document.querySelectorAll('time[data-reloj]').forEach(t => pintarReloj(t, ahora)); };
/* formato: 'corto' (16:42) o 'largo' (sáb 5 dic · 16:42). */
function reloj(formato = 'corto') {
  const t = h('time', { class: 'reloj', 'data-reloj': formato });
  pintarReloj(t);
  return t;
}
function iniciarReloj() {
  let id = null;
  const programar = () => {
    clearTimeout(id);
    id = setTimeout(() => { pintarRelojes(); programar(); }, 60000 - (Date.now() % 60000) + 40);
  };
  pintarRelojes(); programar();
  // Al volver a la pestaña (o despertar el equipo) se corrige de inmediato.
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { pintarRelojes(); programar(); } });
}

/* Marcador a mano alzada bajo una palabra clave (como el titular de kotoduo.cl). Es CSS puro:
   funciona sin Motion y queda quieto con "reducir movimiento". repetir: se vuelve a dibujar en bucle. */
function marcado(texto, { repetir = false } = {}) {
  return h('span', { class: 'marcado' + (repetir ? ' repetir' : '') }, texto,
    svg('svg', { class: 'marcador', viewBox: '0 0 200 20', preserveAspectRatio: 'none', 'aria-hidden': 'true' },
      svg('path', { d: 'M4 14C42 7 96 5 196 9', pathLength: 1 }),
      svg('path', { d: 'M18 17C70 12 128 11 186 13', pathLength: 1 })));
}

/* Cinta de servicios del ingreso: avanza sin parar (dos copias para que el giro no se note). */
const SERVICIOS = ['Bordado', 'Sublimación', 'Letreros y estructuras', 'Impresión gran formato', 'Grabado láser',
  'Confección', 'Uniformes deportivos', 'Merchandising', 'Estandartes y banderines'];
let campoSeq = 0;
/* Etiqueta visible asociada a su campo (WCAG 1.3.1 y 4.1.2): el lector de pantalla la anuncia al
 * llegar al campo y tocar la etiqueta enfoca el campo. */
function campo(texto, el, clase) {
  if (!el.id) el.id = 'campo-' + (++campoSeq);
  return h('div', { class: clase || null }, h('label', { for: el.id, text: texto }), el);
}

/* Error de validación (WCAG 3.3.1 y 4.1.3): el mensaje se anuncia (role="alert" en .error-campo), queda
 * ligado al campo que falla (aria-describedby) y el campo se marca inválido hasta que se corrige. */
function marcarError(err, mensaje, campo) {
  if (!err.id) err.id = 'error-' + (++campoSeq);
  err.textContent = mensaje;
  if (!campo) return;
  campo.setAttribute('aria-invalid', 'true');
  campo.setAttribute('aria-describedby', err.id);
  campo.addEventListener('input', () => campo.removeAttribute('aria-invalid'), { once: true });
  campo.focus();
}

/* Pausar animaciones (WCAG 2.2.2): la cinta, la K trazada y la ruta del ingreso se mueven más de 5 s.
 * El botón las detiene en toda la app y la elección queda guardada en este equipo. Con «reducir
 * movimiento» del sistema no se mueven desde el principio. */
const QUIETO = 'kotoduo-sin-movimiento';
if (localStorage.getItem(QUIETO) === '1') document.documentElement.classList.add('quieto');
function botonPausarMovimiento() {
  const b = h('button', { type: 'button', class: 'pausar-mov' });
  const pintar = () => {
    const quieto = document.documentElement.classList.contains('quieto');
    b.setAttribute('aria-pressed', String(quieto));
    b.replaceChildren(ic(quieto ? 'play' : 'pausa'), quieto ? 'Reanudar animación' : 'Pausar animación');
  };
  b.onclick = () => {
    const quieto = document.documentElement.classList.toggle('quieto');
    localStorage.setItem(QUIETO, quieto ? '1' : '0');
    pintar();
  };
  pintar();
  return b;
}

/* Modo oscuro: la app sigue al sistema hasta que la persona elige; su elección (tema.js) manda sobre la
 * del sistema y queda guardada en este equipo. El botón es un interruptor (aria-pressed) con nombre fijo. */
const temaActual = () => window.kotoduoTema?.actual() || 'claro';
function pintarBotonTema(b) {
  const oscuro = temaActual() === 'oscuro';
  b.setAttribute('aria-pressed', String(oscuro));
  b.replaceChildren(ic(oscuro ? 'luna' : 'sol'), h('span', { class: b.classList.contains('compacto') ? 'oculto' : null, text: 'Modo oscuro' }));
}
function botonTema({ compacto = false, clase = '' } = {}) {
  const b = h('button', { type: 'button', class: `boton-tema ${compacto ? 'compacto' : ''} ${clase}`.trim(), 'data-boton-tema': '',
    title: compacto ? 'Modo oscuro' : null });
  b.onclick = () => window.kotoduoTema?.elegir(temaActual() === 'oscuro' ? 'claro' : 'oscuro');
  pintarBotonTema(b);
  return b;
}
/* «Mi cuenta»: además del interruptor, se puede volver a seguir el tema del sistema. */
function selectorTema() {
  const opciones = [[null, 'Como el sistema', 'pantalla'], ['claro', 'Claro', 'sol'], ['oscuro', 'Oscuro', 'luna']];
  const grupo = h('div', { class: 'segmentado selector-tema', role: 'group', 'aria-labelledby': 'tema-titulo' });
  const pintar = () => {
    const elegido = window.kotoduoTema?.elegido() || null;
    [...grupo.children].forEach((b, i) => b.setAttribute('aria-pressed', String(opciones[i][0] === elegido)));
  };
  grupo.append(...opciones.map(([valor, texto, icono]) =>
    h('button', { type: 'button', class: 'segmento', onclick: () => { window.kotoduoTema?.elegir(valor); pintar(); } }, ic(icono), texto)));
  pintar();
  return h('div', {}, h('p', { class: 'etiqueta', id: 'tema-titulo', text: 'Tema de la pantalla' }), grupo);
}
/* Botones de tema fijos de la página (barra y píldora pública) y sincronía de todos al cambiar. */
function prepararTema() {
  $('#reloj-barra').append(botonTema({ compacto: true }));
  $('#reloj-publico').append(botonTema({ compacto: true }));
  window.kotoduoTema?.alCambiar(() => document.querySelectorAll('[data-boton-tema]').forEach(pintarBotonTema));
}

const cintaServicios = () => h('div', { class: 'cinta', 'aria-hidden': 'true' },
  h('div', { class: 'cinta-pista' }, [0, 1].map(() => SERVICIOS.map(t => [h('span', { text: t }), h('i', { class: 'rombo' })]))));

// ------------------------------------------------------------------ visor 3D (model-viewer)
/* Modelos por tipo de trabajo (generados por scripts/modelos_3d.py). El material "estampado"
   recibe el arte del diseño; la tela de las prendas cambia de color. */
const MODELOS_3D = {
  BORDADO: { archivo: 'polera', nombre: 'Polera piqué', colores: [['Azul marino', '#1f2a4f'], ['Blanco', '#f2f1ec'], ['Negro', '#1c1c21'], ['Rojo', '#a61e2a'], ['Gris', '#8e9098']] },
  SUBLIMACION: { archivo: 'camiseta', nombre: 'Camiseta deportiva' },
  LETRERO: { archivo: 'letrero', nombre: 'Letrero 2 × 1 m' },
  GRABADO: { archivo: 'placa', nombre: 'Placa de acrílico' },
};
const imagenesDe = (archivos) => (archivos || []).filter(f => !f.tipo_mime || f.tipo_mime.startsWith('image/'));
const tiene3D = (tipo, archivos) => !!MODELOS_3D[tipo] && imagenesDe(archivos).length > 0;
// Se aplica el arte aislado (nombre "arte…") si existe; si no, la última imagen de la versión.
const artePreferido = (imgs) => imgs.find(f => /^arte/i.test(f.nombre || '')) || imgs[imgs.length - 1];

function soportaWebGL() {
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); }
  catch { return false; }
}
let cargaVisor = null;
function cargarVisor() {
  if (customElements.get('model-viewer')) return Promise.resolve();
  // Se descarga solo la primera vez que alguien abre la vista 3D (no pesa en el resto de la app).
  cargaVisor ??= import('/static/vendor/model-viewer.min.js').then(() => customElements.whenDefined('model-viewer'));
  return cargaVisor.catch((e) => { cargaVisor = null; throw e; });
}

const botonVer3D = (tipo, archivos, titulo, clase = '') => tiene3D(tipo, archivos)
  ? h('button', { type: 'button', class: ('ver3d ' + clase).trim(), onclick: () => verEn3D(tipo, archivos, titulo) }, ic('cubo'), 'Ver en 3D') : null;

async function verEn3D(tipo, archivos, titulo) {
  const modelo = MODELOS_3D[tipo];
  const imgs = imagenesDe(archivos);
  let arte = artePreferido(imgs);
  const estado = h('p', { class: 'visor-estado', role: 'status' }, h('span', { class: 'visor-giro' }), 'Cargando vista 3D…');
  const marco = h('div', { class: 'visor3d' }, estado);
  const controles = h('div', { class: 'visor-controles' });
  const d = dialogo(`${modelo.nombre} · ${titulo}`, h('div', { class: 'stack' }, marco, controles), [
    h('button', { type: 'button', class: 'primario', text: 'Cerrar', onclick: () => d.close() })]);
  d.classList.add('ancho', 'con-visor');
  d.addEventListener('close', () => { d.classList.remove('ancho', 'con-visor'); marco.replaceChildren(); }, { once: true });

  const respaldo = (msg) => {
    marco.replaceChildren(h('img', { class: 'imagen-grande', src: `/api/archivos/${arte.id}`, alt: titulo }));
    controles.replaceChildren(h('div', { class: 'aviso info' }, ic('alerta'), h('span', { text: msg })));
  };
  if (!soportaWebGL()) return respaldo('Este equipo no puede mostrar 3D; se muestra la imagen del diseño.');
  try { await cargarVisor(); } catch { return respaldo('No se pudo cargar el visor 3D; se muestra la imagen del diseño.'); }
  if (!d.open) return;

  const vista = document.createElement('model-viewer');
  const atributos = {
    src: `/static/modelos/${modelo.archivo}.glb`, alt: `${modelo.nombre} con el diseño de ${titulo}`,
    'camera-controls': '', 'touch-action': 'pan-y', 'interaction-prompt': 'none', 'camera-orbit': '18deg 80deg auto',
    'shadow-intensity': '1', 'shadow-softness': '0.9', exposure: '1.05', 'environment-image': 'neutral',
    ar: '', 'ar-modes': 'webxr scene-viewer quick-look',
  };
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
    Object.assign(atributos, { 'auto-rotate': '', 'auto-rotate-delay': '2500', 'rotation-per-second': '14deg' });
  for (const [k, v] of Object.entries(atributos)) vista.setAttribute(k, v);

  const material = (nombre) => vista.model?.materials.find(m => m.name === nombre);
  const aplicarArte = async (archivo) => {
    const mat = material('estampado');
    if (!mat) return;
    const textura = await vista.createTexture(`/api/archivos/${archivo.id}`);
    mat.pbrMetallicRoughness.baseColorTexture.setTexture(textura);
    mat.pbrMetallicRoughness.setBaseColorFactor([1, 1, 1, tipo === 'GRABADO' ? 0.88 : 1]);
  };
  vista.addEventListener('error', () => respaldo('No se pudo abrir el modelo 3D; se muestra la imagen del diseño.'), { once: true });
  vista.addEventListener('load', async () => {
    try {
      await aplicarArte(arte);
      estado.remove();
      vista.classList.add('listo');
      vista.dataset.arte = String(arte.id);
      mover(vista, { opacity: [0, 1], scale: [0.94, 1] }, RESORTE_SUAVE);
    } catch { estado.textContent = 'No se pudo aplicar el arte al modelo.'; }
  }, { once: true });
  marco.replaceChildren(vista, estado);

  const grupo = (titulo, ...hijos) => h('div', { class: 'grupo-control', role: 'group', 'aria-label': titulo }, h('span', { class: 'control-titulo', text: titulo }), h('div', { class: 'fila' }, hijos));
  const elegir = (botones, actual) => botones.forEach(b => b.setAttribute('aria-pressed', b === actual ? 'true' : 'false'));
  if (imgs.length > 1) {
    const opciones = imgs.map(f => h('button', { type: 'button', class: 'opcion-arte mini-boton', 'aria-pressed': f === arte ? 'true' : 'false',
      onclick: async (ev) => { arte = f; elegir(opciones, ev.currentTarget); await aplicarArte(f); vista.dataset.arte = String(f.id); } },
      h('span', { class: 'corta', text: f.nombre || 'Imagen' })));
    controles.append(grupo('Arte aplicado', opciones));
  }
  if (modelo.colores) {
    const muestras = modelo.colores.map(([nombre, color], i) => {
      const punto = h('span'); punto.style.background = color;
      return h('button', { type: 'button', class: 'muestra', title: nombre, 'aria-label': 'Tela ' + nombre, 'aria-pressed': i === 0 ? 'true' : 'false',
        onclick: (ev) => { elegir(muestras, ev.currentTarget); material('tela')?.pbrMetallicRoughness.setBaseColorFactor(color); } }, punto);
    });
    controles.append(grupo('Color de la tela', muestras));
  }
  controles.append(h('button', { type: 'button', class: 'mini-boton vista-inicial', onclick: () => {
    vista.cameraOrbit = '18deg 80deg auto'; vista.fieldOfView = 'auto'; vista.resetTurntableRotation?.();
  } }, ic('refrescar'), 'Vista inicial'),
  h('p', { class: 'muted visor-ayuda', text: 'Arrastra para girar · pellizca o usa la rueda para acercar.' }));
}
const iniciales = (nombre) => nombre.split(/\s+/).filter(Boolean).slice(0, 2).map(p => p[0].toUpperCase()).join('');

const ROLES = { administracion: 'Administración', coordinacion: 'Coordinación', ventas: 'Ventas', diseno: 'Diseño', operacion: 'Operación' };
const ESTADOS = { sin_planificar: 'Sin planificar', pendiente: 'Pendiente', en_proceso: 'En proceso', pausada: 'Detenida', completada: 'Lista para entregar', entregada: 'Entregada', anulada: 'Anulada' };
const ESTADOS_ETAPA = { ...ESTADOS, completada: 'Completada' };
const CATEGORIAS = { insumos: 'Falta de insumos', maquina: 'Falla de máquina', diseno: 'Duda o error de diseño', personal: 'Falta de personal', calidad: 'Problema de calidad', otro: 'Otro' };
const DISENO = { sin_diseno: 'Sin diseño', pendiente: 'Por revisar', aprobado: 'Aprobado', rechazado: 'Corrección solicitada', no_requerido: 'No requiere' };
const ACCIONES = { crear: 'Creó', editar: 'Editó', agregar_etapa: 'Agregó etapa', editar_etapa: 'Modificó etapa', eliminar_etapa: 'Eliminó etapa', registrar_diseno: 'Registró diseño', revisar_diseno: 'Revisó diseño', inicio_sesion: 'Inició sesión', cierre_sesion: 'Cerró sesión', cambio_password: 'Cambió contraseña',
  tomar_etapa: 'Tomó etapa', mover_etapa: 'Reordenó etapa', entregar: 'Registró entrega', anular: 'Anuló la orden', adjuntar_archivo: 'Adjuntó archivo de diseño',
  agregar_material: 'Agregó material', marcar_material: 'Actualizó material', quitar_material: 'Quitó material',
  exportar_datos: 'Exportó datos personales', importar: 'Importó órdenes desde planilla', agregar_producto: 'Agregó producto', editar_producto: 'Editó producto', quitar_producto: 'Quitó producto',
  resolver_incidencia: 'Resolvió incidencia', activar_whatsapp: 'Activó avisos por WhatsApp', desactivar_whatsapp: 'Desactivó avisos por WhatsApp' };

/* Cómo empieza una etapa respecto de la anterior (migración 008). */
const FORMAS = { secuencial: 'Cuando termina la anterior', paralelo: 'Junto con la anterior (en paralelo)', traspaso: 'Con las primeras unidades de la anterior' };
const formaDe = (e) => e.en_paralelo ? 'paralelo' : e.traspaso_parcial ? 'traspaso' : 'secuencial';
const cuerpoForma = (v) => ({ en_paralelo: v === 'paralelo', traspaso_parcial: v === 'traspaso' });
const selectForma = (actual, attrs = {}) => h('select', attrs, Object.entries(FORMAS).map(([v, t]) => h('option', { value: v, text: t, selected: v === actual })));
const etiquetaForma = (e) => e.en_paralelo ? h('span', { class: 'forma-avance' }, ic('paralelo'), 'En paralelo con la anterior')
  : e.traspaso_parcial ? h('span', { class: 'forma-avance' }, ic('flecha'), 'Empieza con unidades parciales' + (e.recibidas != null ? ` · ${e.recibidas} recibidas` : '')) : null;

/* Lo que la persona puede hacer en todo el sistema llega con la sesión, desde la tabla capacidades_rol de la base
   (ADR 0001). Lo que puede hacer con una orden o etapa concreta llega con cada una (p. ej. e.acciones). */
const tiene = (capacidad) => !!yo?.capacidades?.includes(capacidad);
const puede = {
  crearOrden: () => tiene('crear_ordenes'),
  entregar: () => tiene('entregar_ordenes'),
  anular: () => tiene('anular_ordenes'),
  planificar: () => tiene('planificar'),
  registrarDiseno: () => tiene('registrar_diseno'),
  revisarDiseno: () => tiene('revisar_diseno'),
  verIndicadores: () => tiene('ver_indicadores'),
  administrar: () => tiene('administrar'),
};

const fmtFecha = (iso) => iso ? new Date(iso.length === 10 ? iso + 'T12:00:00' : iso).toLocaleDateString('es-CL', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';
const fmtHora = (iso) => new Date(iso).toLocaleString('es-CL', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
// Fecha local (no UTC): en Chile, después de las 21:00 toISOString() ya entrega el día siguiente (AUD-04).
const hoyISO = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const CERRADA = (estado) => ['entregada', 'anulada'].includes(estado);
const atrasada = (o) => !['completada', 'entregada', 'anulada'].includes(o.estado) && o.fecha_compromiso && o.fecha_compromiso < hoyISO();
const chip = (clase, texto) => h('span', { class: 'estado ' + clase, text: texto });
const chipUrgente = (o) => o.prioridad === 'urgente' ? chip('urgente', 'Urgente') : null;
// Tiempo transcurrido legible ("hace 3 h", "hace 2 días").
const hace = (iso) => { const m = Math.max(0, (Date.now() - new Date(iso)) / 60000); return m < 1 ? 'recién' : m < 60 ? `hace ${Math.round(m)} min` : m < 1440 ? `hace ${Math.round(m / 60)} h` : `hace ${Math.round(m / 1440)} días`; };
const textoDetencion = (categoria, motivo) => [categoria ? CATEGORIAS[categoria] : null, motivo].filter(Boolean).join(': ');

let yo = null;

/* Barra de carga superior: aparece solo si una solicitud tarda más de 150 ms. */
let pendientes = 0, cargaTimer;
function carga(delta) {
  pendientes = Math.max(0, pendientes + delta);
  const barra = $('#carga');
  if (!barra) return;
  clearTimeout(cargaTimer);
  if (pendientes) cargaTimer = setTimeout(() => barra.classList.add('activa'), 150);
  else { barra.classList.remove('activa'); }
}

async function api(metodo, url, cuerpo) {
  carga(1);
  try { return await apiSinCarga(metodo, url, cuerpo); } finally { carga(-1); }
}

/* Un 403 puede deberse a que cambiaron los permisos del rol (con una migración): se vuelven a leer las capacidades
   y, si cambiaron, se redibujan la barra y la vista. La sesión sigue abierta (ADR 0001). */
let releyendo = null;
function releerCapacidades() {
  releyendo ??= apiSinCarga('GET', '/api/sesion').then((s) => {
    if (!yo || !s) return;
    const cambiaron = (yo.capacidades || []).join() !== (s.capacidades || []).join();
    yo = { ...yo, ...s };
    if (cambiaron) { pintarBarra(); render(); }
  }).catch(() => { /* sin red o sin sesión: lo resuelve la próxima consulta */ }).finally(() => { releyendo = null; });
}

async function apiSinCarga(metodo, url, cuerpo) {
  const opciones = { method: metodo, headers: { Accept: 'application/json' }, credentials: 'same-origin' };
  if (cuerpo !== undefined) {
    opciones.headers['Content-Type'] = 'application/json';
    opciones.body = JSON.stringify(cuerpo);
  }
  if (metodo !== 'GET' && yo) opciones.headers['X-CSRF-Token'] = yo.csrf;
  let r;
  try { r = await fetch(url, opciones); }
  catch { throw new Error('Sin conexión con el servidor. Revisa la red e intenta de nuevo.'); }
  if (r.status === 401 && url !== '/api/sesion') {
    yo = null; location.hash = '#/acceso';
    throw new Error('Tu sesión terminó. Ingresa nuevamente.');
  }
  if (r.status === 403 && yo && url !== '/api/sesion') releerCapacidades();
  if (r.status === 204) return null;
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    let msg = datos.detail || 'Error ' + r.status;
    if (Array.isArray(datos.campos) && datos.campos.length) msg += ': ' + datos.campos.map(c => c.campo || 'dato').join(', ');
    const e = new Error(msg); e.status = r.status; e.campos = datos.campos; throw e;
  }
  return datos;
}

/* Sube un archivo de diseño como cuerpo binario (sin multipart); el servidor verifica su firma. */
async function subirArchivo(disenoId, archivo) {
  if (archivo.size > 5 * 1024 * 1024) throw new Error('El archivo supera 5 MB.');
  const r = await fetch(`/api/disenos/${disenoId}/archivos?nombre=${encodeURIComponent(archivo.name)}`, {
    method: 'POST', credentials: 'same-origin', body: archivo,
    headers: { 'Content-Type': archivo.type || 'application/octet-stream', 'X-CSRF-Token': yo.csrf, Accept: 'application/json' } });
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(datos.detail || 'Error ' + r.status);
  return datos;
}

/* Arte con fondo transparente (p. ej. un grabado blanco para acrílico): sobre un fondo claro sería invisible.
 * Al cargar se mide en miniatura (24 × 24): si al menos un 20 % es transparente, se muestra sobre un damero
 * oscuro cuando el arte es claro, o claro cuando es oscuro. Las imágenes son del mismo origen: el lienzo no queda bloqueado. */
function fondoSegunArte(img) {
  img.addEventListener('load', () => {
    try {
      const c = document.createElement('canvas'); c.width = c.height = 24;
      const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, 24, 24);
      const d = x.getImageData(0, 0, 24, 24).data;
      let transparentes = 0, luz = 0, opacos = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (d[i + 3] < 200) transparentes++;
        if (d[i + 3] > 40) { opacos++; luz += (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 255; }
      }
      if (transparentes < 24 * 24 * 0.2) return;
      img.classList.add('transparente', opacos && luz / opacos > 0.6 ? 'arte-claro' : 'arte-oscuro');
    } catch { /* sin lienzo: queda el fondo neutro */ }
  }, { once: true });
  return img;
}

/* Miniatura del diseño: al tocarla se ve en grande. Los PDF se abren aparte. */
function miniatura(archivo, titulo) {
  if (!archivo) return null;
  const url = `/api/archivos/${archivo.id}`;
  if (archivo.tipo_mime === 'application/pdf')
    return h('a', { class: 'pdf', href: url, download: archivo.nombre || 'diseno.pdf' }, 'PDF · ', archivo.nombre || 'Descargar diseño');
  return h('button', { type: 'button', class: 'miniatura', 'aria-label': 'Ver en grande: ' + titulo, onclick: () => verImagen(url, titulo) },
    fondoSegunArte(h('img', { src: url, alt: titulo, loading: 'lazy' })));
}

function verImagen(url, titulo) {
  const d = dialogo(titulo, fondoSegunArte(h('img', { class: 'imagen-grande', src: url, alt: titulo })), [
    h('button', { type: 'button', class: 'primario', text: 'Cerrar', onclick: () => d.close() })]);
  d.classList.add('ancho');
  d.addEventListener('close', () => d.classList.remove('ancho'), { once: true });
}

let toastTimer;
function aviso(msg, error = false) {
  const t = $('#toast');
  t.replaceChildren(ic(error ? 'alerta' : 'check'), h('span', { text: msg })); t.className = 'toast visible' + (error ? ' error' : '');
  // Un error se anuncia de inmediato (role="alert"); una confirmación, sin interrumpir (role="status") (4.1.3).
  if (error) { const a = $('#anuncio-error'); a.textContent = ''; setTimeout(() => { a.textContent = msg; }, 50); }
  const ocultar = () => { toastTimer = setTimeout(() => { t.className = 'toast'; }, error ? 6000 : 3200); };
  clearTimeout(toastTimer); ocultar();
  // Mientras el puntero o el foco están sobre el aviso, no desaparece (2.2.1).
  t.onmouseenter = t.onfocusin = () => clearTimeout(toastTimer);
  t.onmouseleave = t.onfocusout = ocultar;
}

/* Ejecuta una acción, muestra el resultado y vuelve a dibujar la vista. */
async function accion(fn, exito, boton) {
  if (boton) boton.disabled = true;
  try {
    await fn();
    if (exito) aviso(exito);
    await render();
  } catch (e) {
    aviso(e.message, true);
  } finally {
    if (boton && boton.isConnected) boton.disabled = false;
  }
}

// ------------------------------------------------------------------ incidencias (1.8)
/* Cada «Reportar problema» abre una incidencia. Coordinación la marca resuelta con un comentario (aquí o
 * desde el aviso de WhatsApp) y el operario ve el comentario en su trabajo. La etapa sigue detenida hasta
 * que la reanude quien la opera. */
const VIA_RESOLUCION = { web: 'desde Kotoduo', whatsapp: 'por WhatsApp', reanudacion: 'al reanudar la etapa' };
function resolverIncidencia(id, codigo) {
  const campo = h('textarea', { maxlength: 500, rows: 3, placeholder: 'Ej.: se cambió el hilo y se calibró la tensión' });
  return dialogoFormulario(`Resolver incidencia${codigo ? ' · ' + codigo : ''}`, [
    { id: 'dlg-resolucion', etiqueta: '¿Cómo se resolvió?', el: campo },
    { id: 'dlg-resolucion-ayuda', el: h('p', { class: 'muted', text: 'El operario verá este comentario en su trabajo. La etapa sigue detenida hasta que la reanude.' }) },
  ], 'Marcar resuelta', async () => {
    const t = campo.value.trim();
    if (t.length < 3) { campo.focus(); throw new Error('Escribe cómo se resolvió (al menos 3 caracteres).'); }
    await api('POST', `/api/incidencias/${id}/resolver`, { comentario: t });
    aviso('Incidencia resuelta');
    avisos = avisos.filter(a => a.incidencia_id !== id); pintarCampana();
  });
}
function lineaResolucion(i) {
  if (!i?.resuelta_en) return null;
  const cuando = h('time', { datetime: i.resuelta_en, text: fmtHora(i.resuelta_en) });
  return h('div', { class: 'resolucion' }, ic('check'), h('div', {},
    i.via === 'reanudacion' ? h('span', {}, 'Cerrada al reanudar la etapa · ', cuando)
      : h('span', {}, h('b', { text: `Resuelta por ${i.resuelta_por}` }), ` ${VIA_RESOLUCION[i.via]} · `, cuando),
    i.comentario ? h('div', { class: 'nota', text: i.comentario }) : null));
}
const botonResolver = (i, codigo) => tiene('resolver_incidencias') && i && !i.resuelta_en
  ? h('button', { type: 'button', class: 'secundario mini-boton resolver', onclick: () => resolverIncidencia(i.id, codigo) }, ic('check'), 'Marcar resuelta') : null;

// ------------------------------------------------------------------ diálogos
function dialogo(titulo, contenido, botones) {
  const d = $('#dialogo');
  d.replaceChildren(h('h2', { text: titulo }), contenido, h('div', { class: 'dlg-acciones' }, botones));
  d.showModal();
  const hoja = matchMedia('(max-width: 860px)').matches;  // en el teléfono el diálogo sube desde abajo
  mover(d, hoja ? { y: [80, 0], opacity: [0.6, 1] } : { opacity: [0, 1], y: [14, 0], scale: [0.97, 1] }, RESORTE);
  return d;
}

/* Pide un texto (p. ej., motivo de pausa). Devuelve null si se cancela. */
function pedirTexto(titulo, etiqueta, { obligatorio = true, max = 300, textoBoton = 'Confirmar', ayuda = '' } = {}) {
  return new Promise((resolve) => {
    const campo = h('textarea', { id: 'dlg-texto', maxlength: max, required: obligatorio });
    const err = h('p', { class: 'error-campo', role: 'alert' });
    const cuerpo = h('div', {}, ayuda ? h('p', { class: 'sub', text: ayuda }) : null, h('label', { for: 'dlg-texto', text: etiqueta }), campo, err);
    const d = dialogo(titulo, cuerpo, [
      h('button', { type: 'button', text: 'Cancelar', onclick: () => { d.close(); resolve(null); } }),
      h('button', { type: 'button', class: 'primario', text: textoBoton, onclick: () => {
        const v = campo.value.trim();
        if (obligatorio && !v) { marcarError(err, 'Este dato es obligatorio.', campo); return; }
        d.close(); resolve(v);
      } }),
    ]);
    d.addEventListener('cancel', () => resolve(null), { once: true });
    campo.focus();
  });
}

/* Detención: tipo de impedimento + detalle. Devuelve {categoria, motivo} o null. */
function pedirDetencion() {
  return new Promise((resolve) => {
    const tipo = h('select', { id: 'dlg-cat' }, Object.entries(CATEGORIAS).map(([v, t]) => h('option', { value: v, text: t })));
    const campo = h('textarea', { id: 'dlg-texto', maxlength: 300, placeholder: 'Ej.: falta tinta negra; se pidió al proveedor' });
    const err = h('p', { class: 'error-campo', role: 'alert' });
    const d = dialogo('Reportar un problema', h('div', { class: 'stack' },
      h('p', { class: 'sub', text: 'La etapa queda detenida. Coordinación lo ve en el tablero y el motivo queda en el historial.' }),
      h('div', {}, h('label', { for: 'dlg-cat', text: 'Tipo de impedimento' }), tipo),
      h('div', {}, h('label', { for: 'dlg-texto', text: '¿Qué impide continuar?' }), campo, err)), [
      h('button', { type: 'button', text: 'Cancelar', onclick: () => { d.close(); resolve(null); } }),
      h('button', { type: 'button', class: 'primario', text: 'Detener etapa', onclick: () => {
        const motivo = campo.value.trim();
        if (!motivo) { marcarError(err, 'Describe el impedimento.', campo); return; }
        d.close(); resolve({ categoria: tipo.value, motivo });
      } })]);
    d.addEventListener('cancel', () => resolve(null), { once: true });
    tipo.focus();
  });
}

/* Formulario genérico en diálogo. campos: [{id, etiqueta, el}]. leer() devuelve el cuerpo o lanza Error. */
function dialogoFormulario(titulo, campos, textoBoton, enviar) {
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const d = dialogo(titulo, h('div', { class: 'stack' },
    campos.map(c => { c.el.id = c.id; return h('div', {}, c.etiqueta ? h('label', { for: c.id, text: c.etiqueta }) : null, c.el); }), err), [
    h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }),
    h('button', { type: 'button', class: 'primario', text: textoBoton, onclick: async (ev) => {
      const b = ev.currentTarget; b.disabled = true; err.textContent = '';
      try { await enviar(); d.close(); render(); } catch (e) { err.textContent = e.message; } finally { b.disabled = false; }
    } })]);
  campos[0]?.el.focus();
  return d;
}

function confirmar(titulo, mensaje, textoBoton = 'Confirmar') {
  return new Promise((resolve) => {
    const d = dialogo(titulo, h('p', { text: mensaje }), [
      h('button', { type: 'button', text: 'Cancelar', onclick: () => { d.close(); resolve(false); } }),
      h('button', { type: 'button', class: 'primario', text: textoBoton, onclick: () => { d.close(); resolve(true); } }),
    ]);
    d.addEventListener('cancel', () => resolve(false), { once: true });
  });
}

function dialogoCuenta() {
  const version = h('span', { class: 'version-app', text: 'Kotoduo' });
  apiSinCarga('GET', '/api/salud').then(r => { version.textContent = `Kotoduo v${r.version}`; }).catch(() => {});
  const actual = h('input', { type: 'password', id: 'pw-actual', autocomplete: 'current-password' });
  const nueva = h('input', { type: 'password', id: 'pw-nueva', autocomplete: 'new-password', minlength: 10 });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const d = dialogo('Mi cuenta', h('div', { class: 'stack' },
    h('p', { class: 'sub' }, yo.nombre, ' · ', ROLES[yo.rol], ' · usuario ', h('b', { text: yo.identificador })),
    h('p', { class: 'muted' }, h('a', { href: '#/privacidad', onclick: () => d.close(), text: 'Aviso de privacidad y tus derechos' }), ' · ',
      h('a', { href: '#/accesibilidad', onclick: () => d.close(), text: 'Accesibilidad' }), ' · ', version),
    selectorTema(),
    h('div', {}, h('label', { for: 'pw-actual', text: 'Contraseña actual' }), actual),
    h('div', {}, h('label', { for: 'pw-nueva', text: 'Nueva contraseña (mínimo 10 caracteres)' }), nueva, err),
  ), [
    h('button', { type: 'button', class: 'peligro a-izquierda', onclick: async () => {
      d.close();
      try { await api('DELETE', '/api/sesion'); } catch { /* la sesión ya no es válida */ }
      Object.keys(localStorage).filter(k => k.startsWith(BORRADOR_ORDEN)).forEach(k => localStorage.removeItem(k));
      yo = null; avisos = []; avisosCargados = false;
      // Cambiar el hash ya dibuja el ingreso; llamar además a render() lo dibujaba dos veces.
      if (location.hash === '#/acceso') render(); else location.hash = '#/acceso';
    } }, ic('salir'), 'Cerrar sesión'),
    h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }),
    h('button', { type: 'button', class: 'primario', text: 'Cambiar contraseña', onclick: async () => {
      if (nueva.value.length < 10) { marcarError(err, 'La nueva contraseña debe tener al menos 10 caracteres.', nueva); return; }
      try {
        await api('POST', '/api/sesion/password', { actual: actual.value, nueva: nueva.value });
        yo = await api('GET', '/api/sesion');
        d.close(); aviso('Contraseña actualizada. Se cerraron tus otras sesiones.');
      } catch (e) { err.textContent = e.message; }
    } }),
  ]);
}

// ------------------------------------------------------------------ navegación
const NAV = [
  { href: '#/mi-trabajo', texto: 'Mi trabajo', icono: 'trabajo', capacidad: 'operar_etapas' },
  { href: '#/tablero', texto: 'Tablero', icono: 'tablero', capacidad: null },
  { href: '#/diseno', texto: 'Diseño', icono: 'diseno', capacidad: 'registrar_diseno' },
  { href: '#/nueva', texto: 'Nueva orden', icono: 'nueva', capacidad: 'crear_ordenes' },
  { href: '#/indicadores', texto: 'Indicadores', corto: 'Cifras', icono: 'grafico', capacidad: 'ver_indicadores' },
  { href: '#/admin', texto: 'Administración', corto: 'Cuentas', icono: 'admin', capacidad: 'administrar' },
];
const INICIO = { operacion: '#/mi-trabajo', diseno: '#/diseno', ventas: '#/tablero', coordinacion: '#/tablero', administracion: '#/tablero' };

function pintarBarra() {
  const barra = $('#barra');
  barra.hidden = !yo;
  if (!yo) return;
  const ruta = location.hash.split('?')[0];
  $('#nav').replaceChildren(...NAV.filter(n => !n.capacidad || tiene(n.capacidad)).map(n =>
    h('a', { href: n.href, title: n.texto, 'aria-current': ruta === n.href ? 'page' : null }, ic(n.icono), h('span', { class: n.corto ? 'largo' : null, text: n.texto }),
      // En el teléfono se ve el nombre corto: se anuncia primero lo que se ve («Cifras») y luego el nombre completo.
      n.corto ? h('span', { class: 'corto' }, n.corto, h('span', { class: 'oculto', text: ', ' + n.texto.toLowerCase() })) : null)));
  const b = $('#btn-cuenta');
  // Se anuncia lo que se ve (nombre y perfil) más «mi cuenta»; las iniciales son decorativas.
  b.replaceChildren(h('span', { class: 'avatar', 'aria-hidden': 'true', text: iniciales(yo.nombre) }),
    h('span', { class: 'quien' }, h('b', { text: yo.nombre.split(' ')[0] }), h('small', { text: ROLES[yo.rol] })),
    h('span', { class: 'oculto', text: `, mi cuenta de ${yo.nombre}` }));
  b.removeAttribute('aria-label');
  b.onclick = dialogoCuenta;
  pintarCampana();
}

const RUTAS = [
  [/^#\/acceso$/, vistaAcceso],
  [/^#\/mi-trabajo$/, vistaMiTrabajo],
  [/^#\/tablero$/, vistaTablero],
  [/^#\/diseno$/, vistaDiseno],
  [/^#\/nueva$/, vistaNuevaOrden],
  [/^#\/whatsapp-simulador$/, vistaSimuladorWhatsapp],
  [/^#\/orden\/(\d+)$/, vistaOrden],
  [/^#\/orden\/(\d+)\/imprimir$/, vistaHoja],
  [/^#\/admin$/, vistaAdmin],
  [/^#\/indicadores$/, vistaIndicadores],
  [/^#\/privacidad$/, vistaPrivacidad],
  [/^#\/accesibilidad$/, vistaAccesibilidad],
];

let renderando = 0;
let rutaAnterior = null;
let entrando = false;  // true cuando se llega a una pantalla nueva (no al refrescar tras una acción)

function esqueleto() {
  const linea = (ancho, alto = 14) => { const d = h('div', { class: 'hueso' }); d.style.width = ancho; d.style.height = alto + 'px'; return d; };
  return h('section', { class: 'esqueleto', 'aria-busy': 'true', 'aria-label': 'Cargando' },
    h('div', { class: 'stack' }, linea('120px', 12), linea('320px', 30), linea('460px', 14)),
    h('div', { class: 'kpis' }, Array.from({ length: 4 }, () => h('div', { class: 'card' }, linea('60%'), linea('40%', 26)))),
    h('div', { class: 'card stack' }, Array.from({ length: 5 }, (_, i) => linea(`${90 - i * 9}%`, 16))));
}

const PUBLICAS = ['#/acceso', '#/privacidad', '#/accesibilidad'];  // se ven sin iniciar sesión

async function render() {
  const turno = ++renderando;
  const vista = $('#vista');
  const clave = location.hash.split('?')[0];
  const primeraCarga = rutaAnterior === null;
  entrando = clave !== rutaAnterior;
  rutaAnterior = clave;
  if (!yo && !PUBLICAS.includes(location.hash)) {
    try { yo = await api('GET', '/api/sesion'); } catch { yo = null; }
    if (!yo) {
      // Se recuerda adónde iba (p. ej., la orden de un código QR) para llevarlo ahí al ingresar.
      if (location.hash && location.hash !== '#/inicio') sessionStorage.setItem('kotoduo-destino', location.hash);
      location.hash = '#/acceso'; return;
    }
  }
  iniciarAvisos();
  if (yo && (!location.hash || location.hash === '#/inicio' || location.hash === '#/acceso')) {
    location.hash = INICIO[yo.rol]; return;
  }
  pintarBarra();
  document.body.classList.toggle('con-barra', !!yo && location.hash !== '#/acceso');
  // Sin sesión, la privacidad y la accesibilidad no tienen barra: el reloj y el tema van en una píldora.
  $('#reloj-publico').hidden = !!yo || location.hash === '#/acceso';
  const ruta = RUTAS.find(([re]) => re.test(location.hash));
  if (!ruta) { location.hash = yo ? INICIO[yo.rol] : '#/acceso'; return; }
  // El ingreso que ya está en pantalla no se vuelve a dibujar: borraría lo que la persona está escribiendo
  // (pasaba al cerrar sesión o cuando una sesión vencía con una consulta en curso).
  if (clave === '#/acceso' && !entrando && vista.querySelector('section.ingreso')) return;
  const params = location.hash.match(ruta[0]).slice(1);
  // Si la pantalla nueva tarda, se muestra su silueta en vez de dejar la anterior congelada.
  const silueta = entrando ? setTimeout(() => { if (turno === renderando) vista.replaceChildren(esqueleto()); }, 180) : null;
  try {
    const nodo = await ruta[1](...params);
    clearTimeout(silueta);
    if (turno !== renderando) return;  // llegó otra navegación mientras se cargaba
    vista.classList.toggle('entrar', entrando && !window.Motion);
    vista.replaceChildren(nodo);
    // Título de la pestaña según la vista (2.4.2): «Tablero · Kotoduo», «OT-2026-0101 · Kotoduo».
    cejaVista(vista);
    const titulo = vista.querySelector('h1');
    document.title = titulo ? `${titulo.dataset.titulo || titulo.textContent.trim()} · Kotoduo` : 'Kotoduo';
    if (entrando) {
      window.scrollTo({ top: 0 }); animarEntrada(vista); animarNumeros(vista);
      // Al llegar a otra pantalla, el foco va a su título (2.4.3): el lector de pantalla anuncia dónde está
      // y la siguiente tecla Tab sigue desde ahí. En la primera carga no se mueve.
      if (!primeraCarga && titulo) { titulo.tabIndex = -1; titulo.focus({ preventScroll: true }); }
    }
  } catch (e) {
    clearTimeout(silueta);
    if (turno !== renderando) return;
    vista.replaceChildren(h('div', { class: 'card vacio' }, h('p', { text: e.message }),
      h('a', { href: '#/inicio', text: 'Volver al inicio' })));
  }
}

/* Los indicadores cuentan desde cero al entrar a la pantalla (respeta "reducir movimiento"). */
function animarNumeros(raiz) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  raiz.querySelectorAll('[data-contar]').forEach(el => {
    const final = Number(el.dataset.contar);
    if (!final) return;
    if (window.Motion) {
      el.textContent = '0';
      window.Motion.animate(0, final, { duration: 0.9, ease: [0.2, 0.8, 0.2, 1], delay: 0.1, onUpdate: (v) => { el.textContent = Math.round(v); } });
      return;
    }
    const inicio = performance.now(), dur = 700;
    const paso = (t) => {
      const k = Math.min(1, (t - inicio) / dur);
      el.textContent = Math.round(final * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(paso);
    };
    el.textContent = '0';
    requestAnimationFrame(paso);
  });
}

window.addEventListener('hashchange', render);   // el foco lo mueve render() al título de la vista nueva
/* Saltar al contenido: la navegación usa el hash, así que se mueve el foco sin cambiar la dirección. */
document.addEventListener('click', (ev) => {
  if (!ev.target.closest?.('.saltar')) return;
  ev.preventDefault();
  const destino = $('#vista h1') || $('#vista');
  if (destino.tagName === 'H1') destino.tabIndex = -1;
  destino.focus();
});
window.addEventListener('DOMContentLoaded', () => { iniciarReloj(); prepararTema(); render(); });

// ------------------------------------------------------------------ avisos
/* Lo que cada perfil necesita saber sin preguntar (una etapa quedó disponible, otra se detuvo,
 * una orden quedó lista). Se consulta cada minuto mientras la app está a la vista; con HTTPS y
 * permiso, también llegan como notificación del teléfono. */
let avisos = [], avisosCargados = false, avisosTimer = null, consultando = false;
const TITULO_AVISO = {
  disponible: (a) => `Ya puedes iniciar «${a.actividad}»`,
  diseno_aprobado: (a) => `Diseño aprobado (${a.detalle})`,
  detenida: (a) => `Detenida: «${a.actividad}»`,
  lista: () => 'Lista para entregar',
  diseno_pendiente: (a) => `Diseño por revisar (${a.detalle})`,
};
const ICONO_AVISO = { disponible: 'play', diseno_aprobado: 'diseno', detenida: 'pausa', lista: 'entrega', diseno_pendiente: 'diseno' };
const detalleAviso = (a) => a.tipo === 'detenida' ? `${a.codigo} · ${a.reporto ? a.reporto + ': ' : ''}${textoDetencion(a.categoria, a.detalle)}`
  : a.tipo === 'lista' && a.detalle ? `${a.codigo} · ${a.detalle}` : a.codigo;
const claveVisto = () => `kotoduo-avisos-${yo?.id}`;
const noVistos = () => { const visto = localStorage.getItem(claveVisto()) || ''; return avisos.filter(a => a.ocurrido_en > visto); };

function iniciarAvisos() {
  if (!avisosTimer) {
    avisosTimer = setInterval(consultarAvisos, 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) consultarAvisos(); });
  }
  if (!avisosCargados) consultarAvisos();   // recién ingresó: no esperar al primer minuto
}

async function consultarAvisos() {
  if (!yo || consultando || document.hidden || !navigator.onLine) return;
  consultando = true;
  try {
    const nuevos = await apiSinCarga('GET', '/api/avisos');
    const conocidos = new Set(avisos.map(a => a.id));
    const recientes = avisosCargados ? nuevos.filter(a => !conocidos.has(a.id)) : [];
    avisos = nuevos; avisosCargados = true;
    pintarCampana();
    if (!recientes.length) return;
    recientes.slice(0, 3).forEach(notificar);
    aviso(`${TITULO_AVISO[recientes[0].tipo](recientes[0])} · ${recientes[0].codigo}`);
    // Quien está mirando su lista de trabajo la ve al día sin tocar "Actualizar".
    if (['#/mi-trabajo', '#/tablero'].includes(location.hash)) render();
  } catch { /* sin red o sesión vencida: se reintenta en el próximo ciclo */ } finally { consultando = false; }
}

function notificar(a) {
  if (!('Notification' in window) || Notification.permission !== 'granted' || !navigator.serviceWorker) return;
  navigator.serviceWorker.ready.then(r => r.showNotification('Kotoduo · ' + TITULO_AVISO[a.tipo](a), {
    body: detalleAviso(a), tag: a.id, icon: '/static/iconos/icono-192.png', data: { url: `/#/orden/${a.orden_id}` } })).catch(() => {});
}

function pintarCampana() {
  const b = $('#btn-avisos');
  if (!b || !yo) return;
  const n = noVistos().length;
  b.replaceChildren(...[ic('campana'), n ? h('span', { class: 'insignia', text: n > 9 ? '9+' : n }) : null].filter(Boolean));
  b.classList.toggle('con-nuevos', n > 0);
  b.setAttribute('aria-label', n ? `Avisos: ${n} ${n === 1 ? 'nuevo' : 'nuevos'}` : 'Avisos');
  b.onclick = dialogoAvisos;
}

function dialogoAvisos() {
  const visto = localStorage.getItem(claveVisto()) || '';
  if (avisos.length) localStorage.setItem(claveVisto(), avisos[0].ocurrido_en);
  pintarCampana();
  const permiso = !('Notification' in window) ? null
    : !window.isSecureContext ? h('p', { class: 'muted', text: 'Las notificaciones del teléfono necesitan la conexión segura (https).' })
    : Notification.permission === 'default' ? h('button', { type: 'button', class: 'secundario', onclick: async (ev) => {
        const r = await Notification.requestPermission(); ev.currentTarget.replaceWith(h('p', { class: 'muted', text: r === 'granted' ? 'Notificaciones activadas.' : 'Notificaciones no permitidas.' }));
      } }, ic('campana'), 'Recibir avisos aunque la app esté cerrada')
    : null;
  const zonaWhatsapp = h('section', { class: 'stack ajustes-whatsapp', 'aria-label': 'Avisos por WhatsApp' });
  const d = dialogo('Avisos', h('div', { class: 'stack' },
    avisos.length ? h('ul', { class: 'lista-avisos' }, avisos.map(a => h('li', { class: 'aviso-' + a.tipo + (a.ocurrido_en > visto ? ' nuevo' : '') },
      h('span', { class: 'aviso-ic', 'aria-hidden': 'true' }, ic(ICONO_AVISO[a.tipo])),
      h('a', { href: `#/orden/${a.orden_id}`, onclick: () => d.close() }, h('b', { text: TITULO_AVISO[a.tipo](a) }), h('span', { text: detalleAviso(a) })),
      h('time', { datetime: a.ocurrido_en, text: hace(a.ocurrido_en) }),
      a.tipo === 'detenida' && a.incidencia_id && tiene('resolver_incidencias')
        ? h('button', { type: 'button', class: 'secundario mini-boton resolver', onclick: () => { d.close(); resolverIncidencia(a.incidencia_id, a.codigo); } },
            ic('check'), 'Marcar resuelta') : null)))
      : h('p', { class: 'muted', text: 'No hay avisos de los últimos tres días.' }),
    permiso, zonaWhatsapp), [h('button', { type: 'button', class: 'primario', text: 'Cerrar', onclick: () => d.close() })]);
  ajustesWhatsapp(zonaWhatsapp, () => d.close());
}

/* Avisos por WhatsApp: cada persona registra su número y da (o retira) su consentimiento (Ley 21.719). */
async function ajustesWhatsapp(cont, cerrar) {
  let w;
  try { w = await apiSinCarga('GET', '/api/sesion/whatsapp'); } catch { return; }
  if (!w.activo || !w.eventos.length) return;
  const titulo = h('h3', { text: 'Avisos por WhatsApp' });
  const lista = h('p', { class: 'muted', text: 'Te llegan cuando: ' + w.eventos.map(e => e.descripcion.charAt(0).toLowerCase() + e.descripcion.slice(1)).join('; ') + '.' });
  const simulador = w.proveedor === 'simulado' && tiene('administrar')
    ? h('a', { href: '#/whatsapp-simulador', onclick: cerrar }, 'Abrir el simulador de WhatsApp') : null;
  if (w.whatsapp_desde) {
    cont.replaceChildren(titulo, h('p', {}, 'Activados en el número ', h('b', { text: '+' + w.telefono }), '.'), lista,
      h('div', { class: 'fila entre' }, simulador || h('span'), h('button', { type: 'button', class: 'quiet peligro', onclick: async () => {
        try { await api('DELETE', '/api/sesion/whatsapp'); aviso('Ya no recibirás avisos por WhatsApp'); ajustesWhatsapp(cont, cerrar); } catch (e) { aviso(e.message, true); }
      } }, 'Dejar de recibir')));
    return;
  }
  const tel = h('input', { id: 'wsp-telefono', type: 'tel', inputmode: 'tel', autocomplete: 'tel', placeholder: '+56 9 1234 5678', maxlength: 20 });
  const acepto = h('input', { id: 'wsp-acepto', type: 'checkbox' });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  cont.replaceChildren(titulo, lista,
    h('div', {}, h('label', { for: 'wsp-telefono', text: 'Tu número de WhatsApp' }), tel),
    h('label', { class: 'check', for: 'wsp-acepto' }, acepto,
      'Acepto que Kotoduo use este número solo para avisarme del trabajo del taller. Meta (WhatsApp) procesa el envío fuera de Chile. Puedo dejar de recibirlos cuando quiera.'),
    err, h('div', { class: 'fila entre' }, simulador || h('span'), h('button', { type: 'button', class: 'secundario', onclick: async () => {
      if (!/^\+?[0-9 ]{8,20}$/.test(tel.value.trim())) return marcarError(err, 'Escribe el número con código de país, por ejemplo +56 9 1234 5678.', tel);
      if (!acepto.checked) return marcarError(err, 'Para recibir avisos tienes que aceptar el uso de tu número.', acepto);
      try { await api('PUT', '/api/sesion/whatsapp', { telefono: tel.value.trim(), acepto: true }); aviso('Avisos por WhatsApp activados'); ajustesWhatsapp(cont, cerrar); }
      catch (e) { marcarError(err, e.message, tel); }
    } }, ic('check'), 'Recibir avisos por WhatsApp')));
}

/* Simulador de WhatsApp (solo administración y con WHATSAPP_PROVEEDOR=simulado): muestra los avisos como
 * llegarían al teléfono y permite presionar «Marcar resuelta» y responder. Pasa por el mismo webhook firmado. */
async function vistaSimuladorWhatsapp() {
  if (!tiene('administrar')) throw new Error('El simulador es solo para administración.');
  const conversaciones = await api('GET', '/api/whatsapp/simulador');
  const enviar = (tel, cuerpo, boton) => accion(() => api('POST', `/api/whatsapp/simulador/${tel}`, cuerpo), null, boton);
  const chat = (c) => {
    const texto = h('input', { id: 'sim-' + c.telefono, maxlength: 500, placeholder: 'Escribe una respuesta', autocomplete: 'off' });
    const mensajes = h('ol', { class: 'chat-mensajes', 'aria-label': `Conversación con ${c.nombre || c.telefono}` }, c.mensajes.map(m => h('li', { class: 'globo de-' + m.de },
      h('p', { text: m.texto }),
      m.boton ? h('button', { type: 'button', class: 'globo-boton', onclick: (ev) => enviar(c.telefono, { token: m.token }, ev.currentTarget) }, m.boton) : null,
      h('time', { datetime: m.en, text: fmtHora(m.en) }))));
    // Como en el teléfono: la conversación muestra primero lo más reciente.
    requestAnimationFrame(() => { mensajes.scrollTop = mensajes.scrollHeight; });
    return h('article', { class: 'card chat' },
      h('header', { class: 'chat-cabecera' }, h('span', { class: 'avatar', text: (c.nombre || '?').slice(0, 1) }),
        h('div', {}, h('b', { text: c.nombre || 'Número sin cuenta' }), h('span', { class: 'muted', text: ' +' + c.telefono }))),
      mensajes,
      h('form', { class: 'chat-responder', onsubmit: (ev) => { ev.preventDefault(); const t = texto.value.trim(); if (t) enviar(c.telefono, { texto: t }, ev.submitter); } },
        h('label', { for: texto.id, class: 'oculto', text: `Responder como ${c.nombre || c.telefono}` }), texto,
        h('button', { type: 'submit', class: 'primario' }, ic('flecha'), 'Enviar')));
  };
  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {}, h('h1', { text: 'Simulador de WhatsApp' }),
      h('p', { class: 'sub', text: 'Modo de prueba: los avisos no salen a WhatsApp. Aquí se ven como llegarían al teléfono de cada persona.' })),
      h('button', { type: 'button', class: 'secundario', onclick: () => render() }, ic('refrescar'), 'Actualizar')),
    conversaciones.length ? h('div', { class: 'chats' }, conversaciones.map(chat))
      : h('div', { class: 'card vacio', text: 'Todavía no hay avisos. Activa WhatsApp desde la campana y reporta un problema desde Mi trabajo.' }));
}

// ------------------------------------------------------------------ instalación y conexión
/* Service worker: la app se puede instalar en el teléfono y abre aunque se caiga la red (solo en
 * conexión segura: https o este mismo equipo). Sin conexión se avisa; los datos nunca quedan guardados. */
if ('serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
}
function estadoRed() {
  const banda = $('#sin-red');
  if (banda) banda.hidden = navigator.onLine;
}
window.addEventListener('online', () => { estadoRed(); aviso('Conexión recuperada'); render(); });
window.addEventListener('offline', estadoRed);
window.addEventListener('DOMContentLoaded', estadoRed);

// ------------------------------------------------------------------ acceso
/* Ingreso «Taller de noche» (versión 1.5): de noche, vidrio oscuro sobre la K trazada; de día, «papel de
   imprenta». Sigue el tema de la app (botón «Modo oscuro» en el pie). Conserva las piezas del pliego:
   cinta de servicios, marcas de corte, tarjeta troquelada con registro y franja, y barra de color.
   Desde la 1.6 la tarjeta no está a la vista: el escenario (titular, «Iniciar sesión» y la ruta de proceso)
   ocupa la pantalla, y el botón despliega la tarjeta: la K viaja al centro y su rombo se abre en ella. */
async function vistaAcceso() {
  const usuario = h('input', { id: 'usuario', autocomplete: 'username', required: true, maxlength: 80, autocapitalize: 'none', spellcheck: 'false' });
  const clave = h('input', { id: 'clave', type: 'password', autocomplete: 'current-password', required: true, maxlength: 128 });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const mayus = h('p', { class: 'aviso-mayus', 'aria-live': 'polite' });
  const boton = h('button', { type: 'submit', class: 'ingresar' }, h('span', { text: 'Ingresar' }), ic('flecha'));
  // Mostrar la contraseña (WCAG 3.3.8): permite revisar lo escrito sin depender de la memoria.
  const verClave = h('button', { type: 'button', class: 'ver-clave', 'aria-controls': 'clave' });
  const pintarVer = () => {
    const visible = clave.type === 'text';
    verClave.setAttribute('aria-pressed', String(visible));
    verClave.setAttribute('aria-label', visible ? 'Ocultar contraseña' : 'Mostrar contraseña');
    verClave.replaceChildren(ic(visible ? 'ojo_no' : 'ojo'), h('span', { text: visible ? 'Ocultar' : 'Mostrar' }));
  };
  verClave.onclick = () => { clave.type = clave.type === 'password' ? 'text' : 'password'; pintarVer(); };
  pintarVer();
  const revisarMayus = (ev) => {
    if (!ev.getModifierState) return;
    const activo = ev.getModifierState('CapsLock');
    if (activo !== (mayus.textContent !== '')) mayus.textContent = activo ? 'Bloq Mayús está activado.' : '';
  };
  clave.addEventListener('keydown', revisarMayus); clave.addEventListener('keyup', revisarMayus);
  const form = h('form', { class: 'ingreso-campos', onsubmit: async (ev) => {
    ev.preventDefault(); err.textContent = ''; boton.disabled = true; boton.classList.add('cargando');
    try {
      const sesion = await api('POST', '/api/sesion', { identificador: usuario.value.trim(), password: clave.value });
      yo = sesion;
      const destino = sessionStorage.getItem('kotoduo-destino');
      sessionStorage.removeItem('kotoduo-destino');
      location.hash = destino && RUTAS.some(([re]) => re.test(destino)) ? destino : INICIO[yo.rol];
    } catch (e) {
      clave.value = ''; marcarError(err, e.message, clave);
      mover(form.closest('.acceso-tarjeta'), { x: [0, -10, 9, -6, 4, 0] }, { duration: 0.42, ease: 'easeOut' });
      usuario.closest('.acceso-tarjeta')?.scrollIntoView?.({ block: 'nearest' });
    }
    finally { boton.disabled = false; boton.classList.remove('cargando'); }
  } },
    err,
    h('div', { class: 'campo-ingreso' }, h('label', { for: 'usuario', text: 'Usuario' }), usuario),
    h('div', { class: 'campo-ingreso' }, h('label', { for: 'clave', text: 'Contraseña' }), h('div', { class: 'campo-clave' }, clave, verClave), mayus),
    boton);
  const rapido = await tarjetasAccesoRapido((identificador, password) => {
    usuario.value = identificador; clave.value = password; form.requestSubmit();
  });
  // Barra de control de color del pliego: cuatricromía y tintas de la marca (decorativa).
  const barraColor = h('span', { class: 'barra-color', 'aria-hidden': 'true' },
    ['c', 'm', 'y', 'k', 'naranja', 'azul', 'cian'].map(t => h('i', { class: 'tinta-' + t })),
    [100, 75, 50, 25].map(n => h('i', { class: 'tinta-naranja t' + n })));
  const version = h('span', { class: 'ingreso-version' });
  apiSinCarga('GET', '/api/salud').then(r => { version.textContent = `Versión ${r.version}`; }).catch(() => {});
  const luz = h('div', { class: 'luz' });
  const marca = marcaK();
  const kCaja = h('div', { class: 'k-caja' }, marca);
  const abrirBtn = h('button', { type: 'button', class: 'abrir-ingreso', 'aria-expanded': 'false', 'aria-controls': 'acceso-tarjeta' },
    'Iniciar sesión', ic('flecha'));
  const cerrarBtn = h('button', { type: 'button', class: 'cerrar-ingreso', 'aria-label': 'Volver' }, ic('cerrar'));
  const tarjeta = h('div', { class: 'acceso-tarjeta', id: 'acceso-tarjeta', role: 'dialog', 'aria-labelledby': 'acceso-titulo' },
    h('span', { class: 'registro', 'aria-hidden': 'true' }), h('span', { class: 'franja-tarjeta', 'aria-hidden': 'true' }),
    cerrarBtn,
    h('p', { class: 'sello' }, ic('candado'), 'Acceso del personal'),
    h('h2', { class: 'acceso-titulo', id: 'acceso-titulo', text: 'Ingreso al taller' }),
    h('p', { class: 'ingreso-ayuda', text: 'Usa la cuenta que te entregó administración.' }),
    form,
    h('p', { class: 'olvido', text: '¿Olvidaste tu contraseña? Pídela a administración.' }),
    rapido,
    h('p', { class: 'pie-acceso' }, ic('escudo'), h('span', {}, h('a', { href: '#/privacidad', text: 'Aviso de privacidad' }), ': qué datos guardamos y para qué. ',
      h('a', { href: '#/accesibilidad', text: 'Accesibilidad' }), '.')));
  const lamina = h('div', { class: 'ingreso-lamina', 'aria-hidden': 'true' });
  const capa = h('div', { class: 'ingreso-capa', hidden: true }, lamina, tarjeta);
  const cinta = cintaServicios();
  const escena = h('div', { class: 'ingreso-cuerpo' },
    h('div', { class: 'ingreso-texto' },
      h('p', { class: 'ingreso-kicker', text: 'Control de producción · Temuco' }),
      // data-titulo: la pestaña dice «Ingreso al taller · Kotoduo», no el titular completo.
      h('h1', { class: 'ingreso-titular', 'data-titulo': 'Ingreso al taller' }, 'Cada trabajo, ', h('em', { text: 'a la vista' }), ' de ',
        h('span', { class: 'sin-corte' }, marcado('todo el taller', { repetir: true }), '.')),
      h('p', { class: 'ingreso-bajada', text: 'Qué hacer, con qué diseño y hacia dónde sigue: desde el teléfono de cada operario hasta el tablero de coordinación.' })),
    h('div', { class: 'ingreso-cta' }, abrirBtn, h('p', { class: 'ingreso-cta-nota', text: 'Acceso del personal del taller' })),
    rutaProceso(marca));
  const seccion = h('section', { class: 'ingreso' },
    h('div', { class: 'ingreso-fondo', 'aria-hidden': 'true' }, luz, kCaja, cinta),
    ['sup-izq', 'sup-der', 'inf-izq', 'inf-der'].map(e => h('span', { class: 'corte ' + e, 'aria-hidden': 'true' })),
    h('header', { class: 'ingreso-cabeza' },
      h('img', { class: 'logo-marca para-oscuro', src: '/static/marca/kotoduo-oscuro.svg', alt: 'Kotoduo' }),
      h('img', { class: 'logo-marca para-claro', src: '/static/marca/kotoduo-claro.svg', alt: 'Kotoduo' }),
      h('p', { class: 'en-linea' }, h('i', { 'aria-hidden': 'true' }), h('span', { class: 'en-linea-txt', text: 'Taller en línea' }),
        h('span', { class: 'en-linea-sep', 'aria-hidden': 'true', text: ' · ' }), h('span', { class: 'oculto', text: ', hora en Temuco: ' }), reloj('corto'))),
    escena,
    h('footer', { class: 'ingreso-pie' },
      h('div', { class: 'pliego-pie' }, barraColor, h('span', { class: 'pliego-ref', text: 'Pliego 01 · trama 45° · Kotoduo Productora Publicitaria' })),
      h('div', { class: 'ingreso-controles' }, botonPausarMovimiento(), botonTema()),
      version),
    capa);
  seguirCursor(marca, luz);
  desplegarIngreso({ seccion, escena, cinta, kCaja, marca, capa, lamina, tarjeta, abrirBtn, cerrarBtn, usuario });
  return seccion;
}

/* «Iniciar sesión» despliega la tarjeta: el escenario se desvanece, la K viaja al centro de la pantalla y,
   ya detenida, su rombo se abre hasta ser la tarjeta (también centrada). «Volver» o Esc lo hace al revés y
   devuelve el foco al botón. Todo es Web Animations (la CSP lo permite) en una sola línea de tiempo con
   retrasos; al terminar, la clase .abierto sostiene el estado y las animaciones se cancelan. Sin movimiento
   (sistema o «Pausar animación») la tarjeta aparece y desaparece al instante. Si hay un destino pendiente
   (un QR abierto sin sesión), la tarjeta ya está abierta al llegar. */
function desplegarIngreso({ seccion, escena, cinta, kCaja, marca, capa, lamina, tarjeta, abrirBtn, cerrarBtn, usuario }) {
  const sinMov = () => document.documentElement.classList.contains('quieto') || matchMedia('(prefers-reduced-motion: reduce)').matches
    || typeof Element.prototype.animate !== 'function';
  const piezasEscena = () => [...escena.children, cinta];
  const piezasTarjeta = () => [...tarjeta.children].filter(e => !e.matches('.registro, .franja-tarjeta'));
  const anim = (el, kf, op) => el.animate(kf, { fill: 'both', ...op });
  const fin = (a) => a.finished.then(() => {}, () => {});
  const limpiar = (els) => els.forEach(e => e.getAnimations().forEach(a => a.cancel()));
  const todo = () => [...piezasEscena(), kCaja, lamina, tarjeta, ...piezasTarjeta()];
  let abierto = false, animando = false;

  // Rombo de 8 puntos (vértices y puntos medios) y rectángulo de 8 puntos: la misma cantidad de puntos
  // permite interpolar el clip-path de uno a otro en los tres motores.
  const pts = (l) => 'polygon(' + l.map(([x, y]) => x.toFixed(1) + 'px ' + y.toFixed(1) + 'px').join(', ') + ')';
  const rombo8 = (cx, cy, h) => pts([[cx, cy - h], [cx + h / 2, cy - h / 2], [cx + h, cy], [cx + h / 2, cy + h / 2],
    [cx, cy + h], [cx - h / 2, cy + h / 2], [cx - h, cy], [cx - h / 2, cy - h / 2]]);
  const rect8 = (t) => pts([[t.left + t.width / 2, t.top], [t.right, t.top], [t.right, t.top + t.height / 2], [t.right, t.bottom],
    [t.left + t.width / 2, t.bottom], [t.left, t.bottom], [t.left, t.top + t.height / 2], [t.left, t.top]]);

  // La K en reposo se ancla por su centro (left/top con translate -50 %): su centro y su ancho salen del estilo
  // calculado, sin el flotado ni el cursor. El rombo ocupa 61,96 de las 75,16 unidades del viewBox. El destino
  // es el centro de la capa fija, que mide exactamente la pantalla visible (sin la barra de desplazamiento).
  function medir() {
    limpiar([kCaja]);
    const cs = getComputedStyle(marca), caja = kCaja.getBoundingClientRect(), pantalla = capa.getBoundingClientRect();
    const cx = caja.left + parseFloat(cs.left), cy = caja.top + parseFloat(cs.top);
    const destino = { x: pantalla.left + pantalla.width / 2, y: pantalla.top + pantalla.height / 2 };
    const t = tarjeta.getBoundingClientRect();
    const lado = Math.min(t.width, t.height, pantalla.height * .8) * .96;
    kCaja.style.setProperty('transform-origin', cx + 'px ' + cy + 'px');
    const dx = destino.x - cx, dy = destino.y - cy, s = lado / (parseFloat(cs.width) * 61.96 / 75.16);
    return { t, lado, destino, ir: `translate(${dx}px, ${dy}px) scale(${s})`, mas: `translate(${dx}px, ${dy}px) scale(${s * 1.22})` };
  }
  const quietarK = () => ['--px', '--py', '--pr'].forEach(v => marca.style.removeProperty(v));

  function estado(abrir) {
    abierto = abrir;
    seccion.classList.toggle('abierto', abrir);
    capa.hidden = !abrir;
    escena.inert = abrir;
    abrirBtn.setAttribute('aria-expanded', String(abrir));
    if (!abrir) marca.classList.remove('protagonista');
  }

  async function abrir() {
    if (abierto || animando) return;
    if (sinMov()) { estado(true); usuario.focus(); return; }
    animando = true;
    capa.hidden = false; escena.inert = true; abrirBtn.setAttribute('aria-expanded', 'true');
    quietarK(); marca.classList.add('protagonista'); seccion.classList.add('desplegando');
    const g = medir();
    // 1 · el escenario se desvanece (la K no)
    piezasEscena().forEach((el, i) => anim(el, [{ opacity: 1, transform: 'none', filter: 'blur(0)' }, { opacity: 0, transform: 'translateY(12px)', filter: 'blur(6px)' }],
      { duration: 320, delay: i * 50, easing: 'cubic-bezier(.4, 0, 1, 1)' }));
    // 2 · la K viaja al centro de la pantalla (220–980 ms) y se detiene
    anim(kCaja, [{ transform: 'none' }, { transform: g.ir }], { duration: 760, delay: 220, easing: 'cubic-bezier(.65, 0, .25, 1)' });
    // 3 · recién detenida, su rombo se abre hasta ser la tarjeta (1120–1680 ms) y la K se disuelve en ella
    const desde = rombo8(g.destino.x, g.destino.y, g.lado / 2);
    const morf = anim(lamina, [{ clipPath: desde, opacity: 0 }, { clipPath: desde, opacity: 1, offset: .12 }, { clipPath: rect8(g.t), opacity: 1 }],
      { duration: 560, delay: 1120, easing: 'cubic-bezier(.22, .8, .2, 1)' });
    anim(kCaja, [{ transform: g.ir, opacity: 1 }, { transform: g.mas, opacity: 0 }], { duration: 420, delay: 1180, easing: 'cubic-bezier(.3, 0, .2, 1)', fill: 'forwards' });
    // 4 · la tarjeta ocupa su lugar y su contenido entra en cascada
    anim(tarjeta, [{ opacity: 0 }, { opacity: 1 }], { duration: 1, delay: 1680 });
    anim(lamina, [{ opacity: 1 }, { opacity: 0 }], { duration: 260, delay: 1760, fill: 'forwards' });
    const piezas = piezasTarjeta();
    const entradas = piezas.map((p, i) => anim(p, [{ opacity: 0, transform: 'translateY(10px)' }, { opacity: 1, transform: 'none' }],
      { duration: 320, delay: 1680 + i * 45, easing: 'cubic-bezier(.2, .8, .2, 1)' }));
    await fin(morf);
    if (!seccion.isConnected) return;
    // El foco va a «Usuario», salvo que la persona ya haya entrado a la tarjeta (con Tab o tocando un campo).
    setTimeout(() => { if (animando && !tarjeta.contains(document.activeElement)) usuario.focus({ preventScroll: true }); }, 200);
    await Promise.all(entradas.map(fin));
    estado(true); seccion.classList.remove('desplegando');
    limpiar(todo());
    animando = false;
    // Si el temporizador llegó tarde (equipo lento), el foco igual termina en «Usuario».
    if (!tarjeta.contains(document.activeElement)) usuario.focus({ preventScroll: true });
  }

  async function cerrar() {
    if (!abierto || animando) return;
    if (sinMov()) { estado(false); abrirBtn.focus(); return; }
    animando = true;
    const t = tarjeta.getBoundingClientRect();
    seccion.classList.add('desplegando');
    // Todo se programa antes de quitar .abierto: el relleno hacia atrás sostiene cada pieza oculta hasta su turno.
    piezasTarjeta().forEach(p => anim(p, [{ opacity: 1 }, { opacity: 0 }], { duration: 140 }));
    anim(tarjeta, [{ opacity: 1 }, { opacity: 0 }], { duration: 1, delay: 110 });
    const vuelta = piezasEscena().map((el, i) => anim(el, [{ opacity: 0, transform: 'translateY(12px)', filter: 'blur(6px)' }, { opacity: 1, transform: 'none', filter: 'blur(0)' }],
      { duration: 340, delay: 1220 + i * 50, easing: 'cubic-bezier(.2, .8, .2, 1)' }));
    quietarK(); marca.classList.add('protagonista');
    const g = medir();
    const hacia = rombo8(g.destino.x, g.destino.y, g.lado / 2);
    // la tarjeta se cierra en el rombo; la K se rearma en el centro y vuelve a su lugar
    const morf = anim(lamina, [{ clipPath: rect8(t), opacity: 1 }, { clipPath: hacia, opacity: 1, offset: .82 }, { clipPath: hacia, opacity: 0 }],
      { duration: 420, delay: 110, easing: 'cubic-bezier(.5, 0, .75, 0)' });
    anim(kCaja, [{ transform: g.mas, opacity: 0 }, { transform: g.ir, opacity: 1 }], { duration: 380, delay: 230, easing: 'cubic-bezier(.2, .8, .2, 1)' });
    anim(kCaja, [{ transform: g.ir }, { transform: 'none' }], { duration: 560, delay: 660, easing: 'cubic-bezier(.65, 0, .25, 1)', fill: 'forwards' });
    seccion.classList.remove('abierto');
    await fin(morf);
    marca.classList.remove('protagonista');
    await Promise.all(vuelta.map(fin));
    if (!seccion.isConnected) return;
    estado(false); seccion.classList.remove('desplegando');
    limpiar(todo());
    animando = false;
    abrirBtn.focus({ preventScroll: true });
  }

  abrirBtn.addEventListener('click', abrir);
  cerrarBtn.addEventListener('click', cerrar);
  seccion.addEventListener('keydown', (e) => { if (e.key === 'Escape' && abierto && !animando) { e.preventDefault(); cerrar(); } });
  // Llegó desde un QR sin sesión (o desde un enlace a una pantalla interna): la tarjeta ya está abierta.
  if (sessionStorage.getItem('kotoduo-destino')) {
    estado(true);
    requestAnimationFrame(() => { if (seccion.isConnected && abierto) usuario.focus({ preventScroll: true }); });
  }
}


// Presentaciones con la base de demostración: una tarjeta por cuenta que entra con un toque.
// El servidor solo las entrega si se inició con --acceso-rapido (KOTODUO_ACCESO_RAPIDO).
async function tarjetasAccesoRapido(entrar) {
  let datos;
  try {
    const r = await fetch('/api/sesion/acceso-rapido', { credentials: 'same-origin' });
    if (!r.ok) return null;
    datos = await r.json();
  } catch { return null; }
  if (!datos.cuentas?.length) return null;
  return h('div', { class: 'acceso-rapido' },
    h('div', { class: 'fila entre' }, h('h3', { text: 'Acceso rápido' }), h('span', { class: 'etiqueta-demo', text: 'Demostración' })),
    h('p', { class: 'muted', text: 'Toca una cuenta para entrar con ella.' }),
    h('div', { class: 'cuentas-rapidas' }, datos.cuentas.map(c => h('button', {
      type: 'button', class: 'cuenta-rapida rol-' + c.rol, 'aria-label': `Entrar como ${c.nombre}, ${ROLES[c.rol]}`,
      onclick: () => entrar(c.identificador, datos.password) },
      h('span', { class: 'avatar', text: iniciales(c.nombre) }),
      h('span', { class: 'cuenta-texto' }, h('b', { text: c.nombre }), h('small', { text: ROLES[c.rol] + (c.area && c.area !== ROLES[c.rol] ? ' · ' + c.area : '') }))))));
}

// ------------------------------------------------------------------ mi trabajo (operario)
/* Botones de una etapa: el servidor decide cuáles corresponden a esta persona y, si algo lo impide por ahora,
   con qué mensaje (acciones_etapa en la base, ADR 0001). Aquí solo se muestran. */
function botonesEtapa(e, contexto) {
  const transicion = (estado, mensaje) => (ev) => accion(
    () => api('POST', `/api/etapas/${e.id}/transicion`, { estado }), mensaje, ev.currentTarget);
  const pausar = async (ev) => {
    const boton = ev.currentTarget;
    const r = await pedirDetencion();
    if (r) accion(() => api('POST', `/api/etapas/${e.id}/transicion`, { estado: 'pausada', ...r }), 'Etapa detenida; coordinación lo verá en el tablero', boton);
  };
  const completar = async (ev) => {
    const boton = ev.currentTarget;
    if (await confirmar('Completar etapa', `¿Confirmas que terminaste "${e.actividad}"?`, 'Completar'))
      accion(async () => { await api('POST', `/api/etapas/${e.id}/transicion`, { estado: 'completada' }); await despedirTarjeta(boton); },
        contexto?.siguiente ? `Listo. Sigue: ${contexto.siguiente}` : 'Etapa completada', boton);
  };
  const acciones = Object.fromEntries((e.acciones || []).map(a => [a.accion, a]));
  const impedimento = (e.acciones || []).find(a => a.impedimento)?.impedimento;
  const boton = (nombre, atributos, ...hijos) => acciones[nombre]
    ? h('button', { ...atributos, disabled: !!acciones[nombre].impedimento }, ...hijos) : null;
  return [
    impedimento ? h('div', { class: 'aviso info' }, ic('candado'), h('span', { text: impedimento + '.' })) : null,
    boton('iniciar', { class: 'primario grande', onclick: transicion('en_proceso', 'Etapa iniciada') }, ic('play'), 'Iniciar etapa'),
    boton('reanudar', { class: 'primario grande', onclick: transicion('en_proceso', 'Etapa reanudada') }, ic('play'), 'Reanudar etapa'),
    boton('completar', { class: 'primario grande', onclick: completar }, ic('check'), 'Completar etapa'),
    boton('registrar', { onclick: () => dialogoProduccion(e, contexto?.total) }, ic('caja'), 'Registrar producción'),
    boton('detener', { class: 'suave-pausa', onclick: pausar }, ic('alerta'), 'Reportar problema')];
}

/* Unidades buenas y merma de una etapa ("Registrar producción" / "Registrar merma"). */
function dialogoProduccion(e, total) {
  const buenas = h('input', { id: 'pr-buenas', type: 'number', min: 0, max: 100000, value: 0, inputmode: 'numeric' });
  const merma = h('input', { id: 'pr-merma', type: 'number', min: 0, max: 100000, value: 0, inputmode: 'numeric' });
  const nota = h('input', { id: 'pr-nota', maxlength: 300, placeholder: 'Obligatoria si hay merma' });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const ajustar = (campo, delta) => h('button', { type: 'button', text: (delta > 0 ? '+' : '−') + Math.abs(delta), 'aria-label': `${delta > 0 ? 'Sumar' : 'Restar'} ${Math.abs(delta)}`,
    onclick: () => { campo.value = Math.max(0, (Number(campo.value) || 0) + delta); } });
  const d = dialogo('Registrar producción', h('div', { class: 'stack' },
    h('p', { class: 'sub', text: `${e.actividad}` + (total ? ` · llevan ${e.buenas || 0} de ${total} unidades buenas` : '')
      + (e.recibidas != null ? ` · recibidas de la etapa anterior: ${e.recibidas}` : '') }),
    h('div', {}, h('label', { for: 'pr-buenas', text: 'Unidades buenas' }), h('div', { class: 'contador' }, ajustar(buenas, -1), buenas, ajustar(buenas, 1), ajustar(buenas, 10))),
    h('div', {}, h('label', { for: 'pr-merma', text: 'Merma (unidades perdidas)' }), h('div', { class: 'contador' }, ajustar(merma, -1), merma, ajustar(merma, 1))),
    h('div', {}, h('label', { for: 'pr-nota', text: 'Explicación de la merma' }), nota, err)), [
    h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }),
    h('button', { type: 'button', class: 'primario', text: 'Registrar', onclick: async () => {
      const cuerpo = { buenas: Number(buenas.value) || 0, merma: Number(merma.value) || 0, nota: nota.value.trim() || null };
      if (cuerpo.buenas + cuerpo.merma === 0) { marcarError(err, 'Indica unidades buenas o merma.', buenas); return; }
      if (cuerpo.merma > 0 && !cuerpo.nota) { marcarError(err, 'Explica la causa de la merma.', nota); return; }
      try {
        const r = await api('POST', `/api/etapas/${e.id}/produccion`, cuerpo);
        d.close(); aviso(`Registrado: ${r.buenas} de ${r.cantidad_total} buenas · ${r.merma} merma`); render();
      } catch (ex) { err.textContent = ex.message; }
    } })]);
  buenas.select();
}

function avance(e, total) {
  if (!total || (!e.buenas && !e.merma)) return null;
  const barra = h('div');
  barra.style.width = Math.min(100, 100 * e.buenas / total) + '%';
  return h('div', { class: 'produccion' },
    h('div', { class: 'fila entre' }, h('span', {}, h('b', { text: `${e.buenas} de ${total}` }), ' buenas'),
      e.merma ? h('span', { class: 'merma', text: `${e.merma} merma` }) : null),
    h('div', { class: 'avance' }, barra));
}

const FECHA_LARGA = new Intl.DateTimeFormat('es-CL', { weekday: 'long', day: 'numeric', month: 'long' });
function saludo() {
  const hora = new Date().getHours();
  return `${hora < 12 ? 'Buenos días' : hora < 20 ? 'Buenas tardes' : 'Buenas noches'}, ${yo.nombre.split(' ')[0]}`;
}

function tarjetaTrabajo(e) {
  const archivo = e.diseno_archivo_id ? { id: e.diseno_archivo_id, tipo_mime: e.diseno_tipo } : null;
  // En el trabajo actual, el diseño es lo primero que se ve: es lo que hay que producir.
  const destacada = e.disponible && archivo && archivo.tipo_mime !== 'application/pdf';
  const titulo = `${e.codigo} · diseño v${e.diseno_version}`;
  return h('article', { class: 'card trabajo est-' + e.estado + (e.disponible ? ' actual' : '') + (e.prioridad === 'urgente' ? ' urgente' : '') + (destacada ? ' con-arte' : '') },
    destacada ? h('div', { class: 'arte' }, miniatura(archivo, titulo),
      h('span', { class: 'arte-etiqueta' }, ic('diseno'), `Diseño v${e.diseno_version} · ${DISENO[e.estado_diseno]}`),
      botonVer3D(e.tipo_codigo, e.diseno_imagenes, titulo, 'sobre-arte')) : null,
    h('div', { class: 'trabajo-cuerpo' },
      h('div', { class: 'fila entre' },
        h('a', { class: 'codigo', href: `#/orden/${e.orden_id}`, text: e.codigo }),
        h('div', { class: 'fila' }, chipUrgente(e), chip(e.estado, ESTADOS_ETAPA[e.estado]))),
      h('div', { class: archivo && !destacada ? 'con-diseno' : '' },
        h('div', {},
          h('div', { class: 'area-etiqueta', text: e.area }),
          h('div', { class: 'actividad', text: e.actividad }),
          etiquetaForma(e),
          h('p', { class: 'muted' }, e.cliente ? e.cliente + ' · ' : '', e.descripcion)),
        archivo && !destacada ? h('figure', {}, miniatura(archivo, titulo), h('figcaption', { text: `Diseño v${e.diseno_version}` })) : null),
      e.estado === 'pausada' && e.motivo_pausa ? h('div', { class: 'aviso' + (e.incidencia?.resuelta_en ? ' resuelta' : '') }, ic('alerta'), h('div', { class: 'stack-mini' },
        h('span', {}, h('b', { text: 'Detenida: ' }), textoDetencion(e.categoria_pausa, e.motivo_pausa)),
        lineaResolucion(e.incidencia), botonResolver(e.incidencia, e.codigo))) : null,
      avance(e, e.cantidad_total),
      h('div', { class: 'siguiente' }, h('span', { class: 'sig-ic' }, ic('flecha')), h('div', {}, h('b', { text: 'Después de esta etapa' }),
        h('span', { text: e.siguiente_actividad && e.disponible ? `${e.siguiente_actividad} · ${e.siguiente_area}` : (e.disponible ? 'Orden terminada' : 'Ver ruta completa en la orden') }))),
      h('div', { class: 'meta' },
        h('span', { class: 'meta-item' + (e.fecha_compromiso && e.fecha_compromiso < hoyISO() ? ' vence' : '') }, ic('calendario'), fmtFecha(e.fecha_compromiso)),
        destacada ? null : chip(e.estado_diseno, 'Diseño: ' + DISENO[e.estado_diseno]),
        e.notas ? h('a', { class: 'meta-item enlace-notas', href: `#/orden/${e.orden_id}`, onclick: () => { pestanaOrden = { id: String(e.orden_id), nombre: 'notas' }; } }, ic('nota'), `${e.notas} ${e.notas === 1 ? 'nota' : 'notas'}`) : null,
        e.incidencias ? h('a', { class: 'meta-item enlace-notas', href: `#/orden/${e.orden_id}`, onclick: () => { pestanaOrden = { id: String(e.orden_id), nombre: 'incidencias' }; } }, ic('alerta'), `${e.incidencias} ${e.incidencias === 1 ? 'incidencia' : 'incidencias'}`) : null),
      h('div', { class: 'acciones' }, botonesEtapa(e, { siguiente: e.siguiente_actividad, total: e.cantidad_total }))));
}

async function vistaMiTrabajo() {
  const datos = await api('GET', '/api/mi-trabajo');
  const actuales = datos.asignadas.filter(e => e.disponible);
  const proximas = datos.asignadas.filter(e => !e.disponible);
  // Para hacer ahora: alguna acción sin impedimento (las demás esperan diseño o materiales).
  const hacer = actuales.filter(e => e.acciones.some(a => !a.impedimento)).length;
  const bloqueadas = actuales.length - hacer;
  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {},
      h('p', { class: 'saludo' }, h('b', { text: saludo() }), ' · ', FECHA_LARGA.format(new Date())),
      hacer ? h('h1', {}, 'Tienes ', marcado(`${hacer} ${hacer === 1 ? 'trabajo' : 'trabajos'}`), ' para hacer ahora')
        : h('h1', { text: 'No tienes trabajos para hacer ahora' }),
      bloqueadas ? h('p', { class: 'sub', text: `${bloqueadas} más ${bloqueadas === 1 ? 'espera' : 'esperan'} diseño aprobado o materiales.` }) : null),
      h('button', { class: 'quiet icono refrescar', title: 'Actualizar (también se actualiza sola)', 'aria-label': 'Actualizar', onclick: () => render() }, ic('refrescar'))),
    actuales.length ? h('div', { class: 'trabajos' }, actuales.map(tarjetaTrabajo))
      : h('div', { class: 'card vacio' }, h('span', { class: 'vacio-ic' }, ic('check')), h('b', { text: 'Todo al día' }), h('span', { text: 'Cuando una etapa asignada a ti quede disponible aparecerá aquí.' })),
    proximas.length ? [h('h2', { class: 'titulo-seccion' }, 'Próximas', h('span', { class: 'contador-sec', text: proximas.length }), h('small', { text: 'Esperan etapas anteriores' })),
      h('div', { class: 'trabajos' }, proximas.map(tarjetaTrabajo))] : null,
    datos.sin_asignar_area.length ? [h('h2', { class: 'titulo-seccion' }, 'En mi área sin responsable', h('span', { class: 'contador-sec', text: datos.sin_asignar_area.length }),
        h('small', { text: 'Si puedes hacerlo, tómalo: queda a tu nombre' })),
      h('div', { class: 'trabajos' }, datos.sin_asignar_area.map(e => h('article', { class: 'card trabajo libre' + (e.prioridad === 'urgente' ? ' urgente' : '') },
        h('div', { class: 'trabajo-cuerpo' },
          h('div', { class: 'fila entre' }, h('a', { class: 'codigo', href: `#/orden/${e.orden_id}`, text: e.codigo }),
            h('div', { class: 'fila' }, chipUrgente(e), chip(e.estado, ESTADOS_ETAPA[e.estado]))),
          h('div', {}, h('div', { class: 'area-etiqueta', text: e.area }), h('div', { class: 'actividad', text: e.actividad }),
            h('p', { class: 'muted' }, e.cliente ? e.cliente + ' · ' : '', e.descripcion)),
          h('div', { class: 'meta' }, h('span', { class: 'meta-item' }, ic('calendario'), 'Compromiso ', h('b', { text: fmtFecha(e.fecha_compromiso) }))),
          h('button', { class: 'primario grande', onclick: (ev) => { const b = ev.currentTarget; accion(async () => { await api('POST', `/api/etapas/${e.id}/tomar`); await despedirTarjeta(b); }, `"${e.actividad}" quedó a tu nombre`, b); } },
            ic('mano'), 'Tomar este trabajo')))))] : null);
}

// ------------------------------------------------------------------ tablero
const filtros = { q: '', estado: '', area_id: '', diseno: '' };
const POR_PAGINA = 25;
let visibles = POR_PAGINA;
let ordenTabla = { col: null, dir: 1 };
let modoTablero = 'lista';  // 'lista' | 'areas'
const RANGO_ESTADO = { pausada: 0, en_proceso: 1, pendiente: 2, sin_planificar: 3, completada: 4, entregada: 5, anulada: 6 };
const DISENO_CORTO = { sin_diseno: 'Sin diseño', pendiente: 'Por revisar', aprobado: 'Aprobado', rechazado: 'Corrección', no_requerido: 'No requiere' };
const COLUMNAS = [
  { t: 'Orden', clave: (o) => o.codigo },
  { t: 'Estado', clave: (o) => RANGO_ESTADO[o.estado] ?? 9 },
  { t: 'Etapa actual → siguiente' },
  { t: 'Responsable', clave: (o) => o.responsable_actual || '~' },
  { t: 'Diseño', clave: (o) => o.estado_diseno },
  { t: 'Compromiso', clave: (o) => o.fecha_compromiso || '9999' },
  { t: 'Avance', clave: (o) => o.total ? o.completadas / o.total : -1 },
];
// Indicador seleccionado: aplica exactamente el mismo criterio con que se cuenta (AUD-02).
const INDICADORES = {
  en_proceso: { estado: ['en_proceso'] },
  pausadas: { estado: ['pausada'] },
  por_iniciar: { estado: ['pendiente', 'sin_planificar'] },
  diseno_pendiente: { diseno: ['pendiente', 'sin_diseno', 'rechazado'] },
  atrasadas: { atrasadas: true },
  urgentes: { prioridad: 'urgente' },
  completadas: { estado: ['completada'] },
};
let indicador = null;

const avatar = (nombre) => nombre
  ? h('span', { class: 'avatar mini', title: nombre, 'aria-hidden': 'true', text: iniciales(nombre) })
  : h('span', { class: 'avatar mini nadie', title: 'Sin responsable', 'aria-hidden': 'true', text: '–' });
const puntoDiseno = (estado) => h('span', { class: 'punto ' + estado, title: 'Diseño: ' + DISENO[estado] }, DISENO_CORTO[estado]);
/* Avance de la ruta como anillo: ocupa poco y se lee de un vistazo (completo = verde). */
const barraAvance = (o) => {
  if (!o.total) return '—';
  const f = o.completadas / o.total, C = 2 * Math.PI * 15;
  return h('span', { class: 'anillo' + (f === 1 ? ' lleno' : ''), title: `${o.completadas} de ${o.total} etapas`, role: 'img', 'aria-label': `${o.completadas} de ${o.total} etapas` },
    svg('svg', { viewBox: '0 0 36 36', 'aria-hidden': 'true' },
      svg('circle', { class: 'anillo-fondo', cx: 18, cy: 18, r: 15 }),
      svg('circle', { class: 'anillo-valor', cx: 18, cy: 18, r: 15, 'stroke-dasharray': `${(C * f).toFixed(1)} ${C.toFixed(1)}` })),
    h('span', { class: 'avance-num', text: `${o.completadas}/${o.total}` }));
};
const irA = (o) => () => { location.hash = `#/orden/${o.id}`; };

/* Franja de vencimientos: lo que vence hoy o mañana (y lo ya vencido) sin buscarlo. */
function franjaVencimientos(todas) {
  const hoy = hoyISO();
  const d = new Date(); d.setDate(d.getDate() + 1);
  const manana = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const proximas = todas.filter(o => !['completada', 'entregada', 'anulada'].includes(o.estado) && o.fecha_compromiso && o.fecha_compromiso <= manana)
    .sort((a, b) => a.fecha_compromiso.localeCompare(b.fecha_compromiso));
  const cuando = (f) => f < hoy ? ['vencida', 'Vencida'] : f === hoy ? ['hoy', 'Hoy'] : ['manana', 'Mañana'];
  return h('div', { class: 'franja' },
    h('div', { class: 'franja-titulo' }, ic('reloj'), h('b', { text: 'Hoy y mañana' })),
    proximas.length ? h('div', { class: 'franja-items' }, proximas.map(o => {
      const [clase, texto] = cuando(o.fecha_compromiso);
      return h('button', { type: 'button', class: 'vence-item ' + clase, onclick: irA(o), title: `${o.codigo} · ${o.descripcion}` },
        h('span', { class: 'vence-cuando', text: texto }), h('b', { text: o.codigo }), h('span', { class: 'vence-desc', text: o.actividad_actual || ESTADOS[o.estado] }));
    })) : h('span', { class: 'muted', text: 'Nada vence hoy ni mañana.' }));
}

function vistaLista(ordenes) {
  const columna = COLUMNAS.find(c => c.t === ordenTabla.col);
  if (columna) ordenes = [...ordenes].sort((a, b) => { const x = columna.clave(a), y = columna.clave(b); return (x < y ? -1 : x > y ? 1 : 0) * ordenTabla.dir; });
  const mostradas = ordenes.slice(0, visibles);
  // Con el teclado y el lector de pantalla se entra por el enlace del código (4.1.2); con el mouse o el
  // dedo, toda la fila abre la orden.
  const filas = mostradas.map(o => h('tr', { class: o.prioridad === 'urgente' ? 'urgente' : '', onclick: irA(o) },
    h('td', { 'data-k': 'Orden', class: 'col-orden' }, h('a', { class: 'codigo', href: `#/orden/${o.id}`, text: o.codigo }),
      o.prioridad === 'urgente' ? h('span', { class: 'bandera', role: 'img', title: 'Urgente', 'aria-label': 'Urgente' }, ic('bandera')) : null,
      h('small', { class: 'corta', title: o.cliente || '', text: o.cliente || '—' })),
    h('td', { 'data-k': 'Estado' }, chip(o.estado, ESTADOS[o.estado]),
      o.estado === 'pausada' && o.motivo_detencion ? h('small', { class: 'detencion corta', title: textoDetencion(o.categoria_detencion, o.motivo_detencion),
        text: `${CATEGORIAS[o.categoria_detencion] || 'Detenida'} · ${hace(o.detenida_desde)}` }) : null),
    h('td', { 'data-k': 'Etapa', class: 'col-etapa' }, o.actividad_actual
      ? h('div', { class: 'etapa-flujo', title: `${o.actividad_actual} (${o.area_actual}) → ${o.siguiente_actividad || 'fin'}` },
          h('span', { class: 'corta', text: o.actividad_actual }), ic('flecha'), h('span', { class: 'corta sig', text: o.siguiente_actividad || 'Fin' }))
      : h('span', { class: 'muted', text: '—' }),
      o.area_actual ? h('small', { text: o.area_actual }) : null),
    h('td', { 'data-k': 'Responsable' }, o.actividad_actual ? h('div', { class: 'persona' }, avatar(o.responsable_actual),
      h('span', { class: 'corta', text: o.responsable_actual || 'Sin asignar' })) : '—'),
    h('td', { 'data-k': 'Diseño' }, puntoDiseno(o.estado_diseno)),
    h('td', { 'data-k': 'Compromiso', class: atrasada(o) ? 'vence' : '' }, fmtFecha(o.fecha_compromiso)),
    h('td', { 'data-k': 'Avance', class: 'col-avance' }, barraAvance(o))));
  return h('div', { class: 'card tabla-card' }, ordenes.length ? [h('table', { class: 'tabla compacta' },
    h('thead', {}, h('tr', {}, COLUMNAS.map(c => {
      const activa = ordenTabla.col === c.t;
      if (!c.clave) return h('th', { text: c.t });
      return h('th', { 'aria-sort': activa ? (ordenTabla.dir > 0 ? 'ascending' : 'descending') : 'none' },
        h('button', { type: 'button', class: 'orden-col' + (activa ? ' activa' : ''), title: 'Ordenar por ' + c.t.toLowerCase(),
          onclick: () => { ordenTabla = activa ? (ordenTabla.dir > 0 ? { col: c.t, dir: -1 } : { col: null, dir: 1 }) : { col: c.t, dir: 1 }; render(); } },
          c.t, ic(activa && ordenTabla.dir < 0 ? 'abajo' : 'arriba')));
    }))),
    h('tbody', {}, filas)),
    h('div', { class: 'pie-tabla' }, h('span', { class: 'muted', text: `Mostrando ${mostradas.length} de ${ordenes.length} ${ordenes.length === 1 ? 'orden' : 'órdenes'}` }),
      ordenes.length > mostradas.length ? h('button', { type: 'button', class: 'secundario', onclick: () => { visibles += POR_PAGINA; render(); } },
        ic('abajo'), `Mostrar ${Math.min(POR_PAGINA, ordenes.length - mostradas.length)} más`) : null)]
    : h('div', { class: 'vacio' }, h('span', { class: 'vacio-ic' }, ic('buscar')), h('b', { text: 'Sin resultados' }), h('span', { text: 'No hay órdenes con estos filtros.' })));
}

/* Vista por área: una columna por área productiva con las órdenes que están en ella. */
function vistaAreas(ordenes, areas) {
  const grupos = new Map();
  const agregar = (clave, titulo, o, orden) => { if (!grupos.has(clave)) grupos.set(clave, { titulo, orden, items: [] }); grupos.get(clave).items.push(o); };
  const nombres = Object.fromEntries(areas.map(a => [a.id, a.nombre]));
  for (const o of ordenes) {
    if (o.estado === 'sin_planificar') agregar('sp', 'Sin planificar', o, -1);
    else if (['completada', 'entregada', 'anulada'].includes(o.estado)) agregar('fin', ESTADOS[o.estado === 'completada' ? 'completada' : o.estado], o, 999);
    else agregar(o.area_actual_id, nombres[o.area_actual_id] || o.area_actual, o, 0);
  }
  const columnas = [...grupos.values()].sort((a, b) => a.orden - b.orden || a.titulo.localeCompare(b.titulo));
  if (!columnas.length) return h('div', { class: 'card vacio' }, h('span', { class: 'vacio-ic' }, ic('buscar')), h('b', { text: 'Sin resultados' }), h('span', { text: 'No hay órdenes con estos filtros.' }));
  return h('div', { class: 'kanban', role: 'list', 'aria-label': 'Órdenes por área' }, columnas.map(c => {
    const detenidas = c.items.filter(o => o.estado === 'pausada').length;
    return h('section', { class: 'kanban-col', role: 'listitem', 'aria-label': `${c.titulo}: ${c.items.length} órdenes` },
      h('header', {}, h('b', { text: c.titulo }), h('span', { class: 'contador-sec', text: c.items.length }),
        detenidas ? h('span', { class: 'insignia pausa', title: 'Detenidas', text: `${detenidas} detenida${detenidas > 1 ? 's' : ''}` }) : null),
      h('div', { class: 'kanban-items' }, c.items.map(o => h('button', { type: 'button', class: 'kanban-card est-' + o.estado + (o.prioridad === 'urgente' ? ' urgente' : ''), onclick: irA(o) },
        h('div', { class: 'fila entre' }, h('span', { class: 'codigo', text: o.codigo }), chip(o.estado, ESTADOS[o.estado])),
        h('span', { class: 'kc-actividad', text: o.actividad_actual || o.descripcion }),
        h('span', { class: 'muted corta', text: o.cliente || '—' }),
        o.estado === 'pausada' && o.motivo_detencion ? h('span', { class: 'detencion kc-motivo', text: textoDetencion(o.categoria_detencion, o.motivo_detencion) }) : null,
        h('div', { class: 'fila entre kc-pie' },
          h('div', { class: 'persona' }, avatar(o.responsable_actual), puntoDiseno(o.estado_diseno)),
          h('span', { class: 'meta-item' + (atrasada(o) ? ' vence' : '') }, ic('calendario'), fmtFecha(o.fecha_compromiso))),
        o.total ? h('div', { class: 'avance' }, (() => { const b = h('div'); b.style.width = (100 * o.completadas / o.total) + '%'; return b; })()) : null))));
  }));
}

/* Los filtros del tablero quedan fijos arriba al hacer scroll y se compactan (cabecera fija de kotoduo.cl).
   Un marcador invisible justo antes de la barra indica cuándo ya se pasó de largo. */
function filtrosFijos() {
  const marca = h('div', { class: 'centinela-filtros', 'aria-hidden': 'true' });
  requestAnimationFrame(() => {
    const barra = marca.nextElementSibling;
    if (!barra || !('IntersectionObserver' in window)) return;
    // Estado inicial antes de pintar: al redibujar mientras se busca, la barra no "salta".
    barra.classList.toggle('fija', marca.getBoundingClientRect().top < 0);
    const obs = new IntersectionObserver(([e]) => {
      if (!marca.isConnected) return obs.disconnect();
      barra.classList.toggle('fija', !e.isIntersecting && e.boundingClientRect.top < 0);
    });
    obs.observe(marca);
  });
  return marca;
}

async function vistaTablero() {
  const qs = new URLSearchParams(Object.entries(filtros).filter(([, v]) => v));
  if (indicador) {
    const f = INDICADORES[indicador];
    (f.estado || []).forEach(v => qs.append('estado', v));
    (f.diseno || []).forEach(v => qs.append('diseno', v));
    if (f.atrasadas) qs.set('atrasadas', 'true');
    if (f.prioridad) qs.set('prioridad', f.prioridad);
  }
  qs.set('limite', '500');
  const filtrado = [...qs.keys()].some(k => k !== 'limite');
  const [ordenes, kpi, areas, todas] = await Promise.all([
    api('GET', '/api/ordenes?' + qs), api('GET', '/api/ordenes/resumen'), api('GET', '/api/areas'),
    filtrado ? api('GET', '/api/ordenes?limite=500') : Promise.resolve(null)]);

  const tarjeta = (texto, clave, icono, tono) => h('button', {
    type: 'button', class: `kpi tono-${tono}` + (indicador === clave ? ' activo' : '') + (kpi[clave] ? '' : ' cero'), 'aria-pressed': indicador === clave ? 'true' : 'false',
    onclick: () => { indicador = indicador === clave ? null : clave; Object.assign(filtros, { estado: '', diseno: '' }); visibles = POR_PAGINA; render(); } },
  h('span', { class: 'kpi-ic' }, ic(icono)), h('span', { class: 'kpi-txt', text: texto }), h('b', { text: kpi[clave], dataset: { contar: kpi[clave] } }));

  const selector = (clave, opciones, etiqueta) => h('div', {},
    h('label', { for: 'f-' + clave, text: etiqueta }),
    h('select', { id: 'f-' + clave, onchange: (ev) => { filtros[clave] = ev.target.value; if (clave !== 'area_id') indicador = null; visibles = POR_PAGINA; render(); } },
      h('option', { value: '', text: 'Todos' }),
      opciones.map(([v, t]) => h('option', { value: v, text: t, selected: String(filtros[clave]) === String(v) }))));

  let espera;
  const buscar = h('input', { id: 'f-q', type: 'search', placeholder: 'Código, cliente o descripción', value: filtros.q, maxlength: 60,
    oninput: (ev) => { clearTimeout(espera); espera = setTimeout(async () => { filtros.q = ev.target.value.trim(); visibles = POR_PAGINA; await render(); const b = $('#f-q'); if (b) { b.focus(); b.setSelectionRange(b.value.length, b.value.length); } }, 300); } });

  const modo = (clave, texto, icono) => h('button', { type: 'button', class: 'segmento', 'aria-pressed': modoTablero === clave ? 'true' : 'false',
    onclick: () => { modoTablero = clave; render(); } }, ic(icono), texto);

  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {},
      h('h1', { text: 'Tablero de producción' }),
      h('p', { class: 'sub', text: 'Dónde está cada trabajo, quién lo tiene y qué sigue.' })),
      puede.crearOrden() ? h('a', { href: '#/nueva', class: 'boton primario' }, ic('mas'), 'Nueva orden') : null),
    h('div', { class: 'kpis' },
      tarjeta('En proceso', 'en_proceso', 'play', 'proceso'),
      tarjeta('Detenidas', 'pausadas', 'pausa', 'pausa'),
      tarjeta('Por iniciar', 'por_iniciar', 'capas', 'neutro'),
      tarjeta('Diseño por resolver', 'diseno_pendiente', 'diseno', 'diseno'),
      tarjeta('Atrasadas', 'atrasadas', 'reloj', 'alerta'),
      tarjeta('Urgentes', 'urgentes', 'bandera', 'alerta'),
      tarjeta('Listas para entregar', 'completadas', 'entrega', 'ok')),
    franjaVencimientos(todas || ordenes),
    filtrosFijos(),
    h('div', { class: 'barra-filtros' },
      h('div', { class: 'filtros' },
        h('div', {}, h('label', { for: 'f-q', text: 'Buscar' }), h('div', { class: 'campo-ic' }, ic('buscar'), buscar)),
        selector('estado', Object.entries(ESTADOS), 'Estado'),
        selector('area_id', areas.filter(a => a.activa).map(a => [a.id, a.nombre]), 'Área actual'),
        selector('diseno', Object.entries(DISENO), 'Diseño')),
      h('div', { class: 'segmentado', role: 'group', 'aria-label': 'Forma de ver las órdenes' },
        modo('lista', 'Lista', 'capas'), modo('areas', 'Por área', 'tablero'))),
    modoTablero === 'areas' ? vistaAreas(ordenes, areas) : vistaLista(ordenes));
}

// ------------------------------------------------------------------ diseño
async function vistaDiseno() {
  const lista = await api('GET', '/api/disenos/pendientes');
  const porRevisar = lista.filter(o => o.estado_diseno === 'pendiente');
  const otros = lista.filter(o => o.estado_diseno !== 'pendiente');
  const porRevisarIds = new Set(porRevisar.map(o => o.orden_id));
  // Acción de subida según el estado: agregar imagen a la versión por revisar o subir una versión nueva.
  const subir = (o) => porRevisarIds.has(o.orden_id)
    ? ((o.archivos?.length || 0) < 4 ? (f) => adjuntarArchivo(o.diseno_id, f) : null)
    : (f) => dialogoDiseno(o.orden_id, f);
  const tarjeta = (o) => { const alSubir = puede.registrarDiseno() ? subir(o) : null; const t = h('article', { class: 'card pieza-diseno' + (alSubir ? ' acepta-archivo' : '') },
    h('div', { class: 'lienzo' + (o.archivos?.length ? '' : ' vacio-lienzo') },
      o.archivos?.length ? miniatura(o.archivos[0], `${o.codigo} · versión ${o.version}`)
        : h('div', {}, ic('diseno'), h('span', { text: o.diseno_id ? 'Versión sin imagen' : 'Sin diseño todavía' })),
      o.archivos?.length ? h('span', { class: 'lienzo-velo', 'aria-hidden': 'true' }, h('span', {}, ic('buscar'), 'Ver en grande')) : null,
      botonVer3D(o.tipo_codigo, o.archivos, `${o.codigo} · versión ${o.version}`, 'sobre-arte'),
      o.archivos?.length > 1 ? h('span', { class: 'lienzo-extra', text: `+${o.archivos.length - 1}` }) : null),
    h('div', { class: 'pieza-cuerpo' },
      h('div', { class: 'fila entre' }, h('a', { class: 'codigo', href: `#/orden/${o.orden_id}`, text: o.codigo }),
        h('div', { class: 'fila' }, chipUrgente(o), chip(o.estado_diseno, DISENO[o.estado_diseno]))),
      h('div', {}, h('h3', { class: 'pieza-titulo', text: o.descripcion }),
        h('p', { class: 'meta' }, h('span', { class: 'meta-item' }, ic('usuario'), o.cliente || 'Sin cliente'), h('span', { class: 'meta-item' }, ic('calendario'), fmtFecha(o.fecha_compromiso)))),
      o.diseno_id ? h('p', { class: 'version-linea' }, h('b', { text: `Versión ${o.version}` }), ' · ', o.diseno) : null,
      o.estado_diseno === 'pendiente' && !o.archivos?.length ? h('div', { class: 'aviso info' }, ic('alerta'), h('span', { text: 'Falta la imagen: agrégala antes de aprobar.' })) : null,
    o.estado_diseno === 'rechazado' && o.observaciones ? h('div', { class: 'aviso' }, ic('alerta'), h('span', {}, h('b', { text: 'Corrección pedida: ' }), o.observaciones)) : null,
    h('div', { class: 'acciones' },
      o.estado_diseno === 'pendiente' && puede.revisarDiseno() ? [
        h('button', { class: 'primario', text: 'Aprobar', onclick: (ev) => accion(() => api('POST', `/api/disenos/${o.diseno_id}/revision`, { decision: 'aprobado' }), `Diseño de ${o.codigo} aprobado: producción puede iniciar`, ev.currentTarget) }),
        h('button', { text: 'Pedir corrección', onclick: async (ev) => { const b = ev.currentTarget; const obs = await pedirTexto('Pedir corrección', '¿Qué debe corregirse?', { max: 500, textoBoton: 'Enviar' }); if (obs) accion(() => api('POST', `/api/disenos/${o.diseno_id}/revision`, { decision: 'rechazado', observaciones: obs }), 'Corrección solicitada', b); } }),
      ] : null,
      o.estado_diseno === 'pendiente' && alSubir ? h('button', { onclick: () => alSubir() }, ic('subir'), 'Agregar imagen') : null,
      o.estado_diseno !== 'pendiente' && alSubir ? h('button', { class: o.diseno_id ? '' : 'primario', onclick: () => alSubir() }, ic('subir'), o.diseno_id ? 'Subir nueva versión' : 'Subir diseño') : null)));
    return alSubir ? recibeArchivo(t, alSubir) : t; };
  const sinVersion = otros.filter(o => o.estado_diseno !== 'pendiente');
  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {},
      h('h1', { text: porRevisar.length ? `${porRevisar.length} ${porRevisar.length === 1 ? 'diseño espera' : 'diseños esperan'} revisión` : 'No hay diseños por revisar' }),
      h('p', { class: 'sub', text: 'Producción no puede iniciar una orden hasta que su última versión de diseño esté aprobada. Puedes arrastrar un archivo sobre una tarjeta.' })),
      puede.registrarDiseno() && sinVersion.length ? h('button', { class: 'primario', onclick: () => dialogoDiseno(null, null, sinVersion) }, ic('subir'), 'Subir diseño') : null),
    // Título de sección para el lector de pantalla (el h1 ya lo dice a la vista): h1 → h2 → h3 sin saltos.
    porRevisar.length ? [h('h2', { class: 'oculto', text: 'Por revisar' }), h('div', { class: 'piezas' }, porRevisar.map(tarjeta))] : null,
    otros.length ? [h('h2', { class: 'titulo-seccion' }, 'Sin diseño o con corrección pendiente', h('span', { class: 'contador-sec', text: otros.length })), h('div', { class: 'piezas' }, otros.map(tarjeta))] : null,
    !lista.length ? h('div', { class: 'card vacio', text: 'Todas las órdenes tienen su diseño aprobado.' }) : null);
}

const TIPOS_ARCHIVO = 'image/png,image/jpeg,image/webp,application/pdf';
const MAX_DISENO = 5 * 1024 * 1024;

/* Zona para elegir o soltar el archivo del diseño, con vista previa. Devuelve { el, archivo() }. */
function zonaArchivo(id, inicial = null) {
  let elegido = null;
  const input = h('input', { id, type: 'file', accept: TIPOS_ARCHIVO, class: 'oculto' });
  const previa = h('div', { class: 'zona-previa' });
  const texto = h('span', { class: 'zona-texto' });
  const zona = h('label', { for: id, class: 'zona-archivo' }, input, previa,
    h('span', { class: 'zona-ic', 'aria-hidden': 'true' }, ic('subir')), texto);
  const pintar = () => {
    zona.classList.toggle('con-archivo', !!elegido);
    previa.replaceChildren();
    if (!elegido) {
      texto.replaceChildren(h('b', { text: 'Arrastra aquí la imagen o el PDF' }), h('small', { text: 'o toca para elegirlo · PNG, JPEG, WebP o PDF · hasta 5 MB' }));
      return;
    }
    if (elegido.type.startsWith('image/')) {
      // Como data: (permitido por la CSP de la app), no blob:.
      const img = h('img', { alt: 'Vista previa del diseño' }), lector = new FileReader(), este = elegido;
      lector.onload = () => { if (este === elegido) img.src = lector.result; };
      lector.readAsDataURL(elegido);
      previa.append(img);
    }
    const kb = Math.max(1, Math.round(elegido.size / 1024));
    texto.replaceChildren(h('b', { text: elegido.name }), h('small', { text: `${kb >= 1024 ? (kb / 1024).toFixed(1).replace('.', ',') + ' MB' : kb + ' KB'} · toca para cambiarlo` }));
  };
  const tomar = (f) => { if (f) { elegido = f; pintar(); } };
  input.addEventListener('change', () => tomar(input.files[0]));
  zona.addEventListener('dragover', (ev) => { ev.preventDefault(); zona.classList.add('encima'); });
  zona.addEventListener('dragleave', () => zona.classList.remove('encima'));
  zona.addEventListener('drop', (ev) => { ev.preventDefault(); zona.classList.remove('encima'); tomar(ev.dataTransfer.files[0]); });
  elegido = inicial; pintar();
  return { el: zona, archivo: () => elegido };
}

/* Subir una versión nueva. Sin ordenId (desde el encabezado de la mesa) primero se elige la orden. */
function dialogoDiseno(ordenId, inicial = null, ordenes = null) {
  const orden = ordenId ? null : h('select', { id: 'dz-orden' }, h('option', { value: '', text: 'Elige la orden…' }),
    (ordenes || []).map(o => h('option', { value: o.orden_id, text: `${o.codigo} · ${o.cliente || 'Sin cliente'} · ${o.descripcion}` })));
  const desc = h('textarea', { id: 'dz-desc', maxlength: 500, placeholder: 'Ej.: Escudo institucional v2, 8 cm, hilos azul y amarillo' });
  const zona = zonaArchivo('dz-archivo', inicial);
  const ref = h('input', { id: 'dz-ref', maxlength: 300, placeholder: 'Ej.: Drive / Diseños / Colegio San José / escudo-v3.ai' });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const d = dialogo('Subir diseño', h('div', { class: 'stack' },
    orden ? h('div', {}, h('label', { for: 'dz-orden', text: 'Orden' }), orden) : null,
    h('div', {}, h('span', { class: 'etiqueta', text: 'Imagen o PDF del diseño' }), zona.el,
      h('p', { class: 'muted', text: 'Es lo que verá diseño al revisar y el operario al producir.' })),
    h('div', {}, h('label', { for: 'dz-desc', text: 'Descripción de la versión' }), desc),
    h('div', {}, h('label', { for: 'dz-ref', text: 'Archivo fuente en la carpeta compartida (opcional)' }), ref, err)), [
    h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }),
    h('button', { type: 'button', class: 'primario', text: 'Subir', onclick: async (ev) => {
      const b = ev.currentTarget;
      const destino = ordenId || Number(orden.value);
      if (!destino) { marcarError(err, 'Elige la orden.', orden); return; }
      if (!desc.value.trim()) { marcarError(err, 'Describe la versión.', desc); return; }
      const f = zona.archivo();
      if (f && f.size > MAX_DISENO) { err.textContent = 'El archivo supera 5 MB.'; return; }
      b.disabled = true;
      try {
        const v = await api('POST', `/api/ordenes/${destino}/disenos`, { descripcion: desc.value.trim(), referencia: ref.value.trim() || null });
        if (f) {
          try { await subirArchivo(v.id, f); }
          catch (e) { d.close(); aviso(`Versión registrada, pero el archivo no se subió: ${e.message}. Usa "Agregar imagen".`, true); render(); return; }
        }
        d.close(); aviso(f ? 'Diseño subido; queda por revisar' : 'Versión registrada sin imagen; agrégala antes de revisar'); render();
      } catch (e) { err.textContent = e.message; } finally { b.disabled = false; }
    } })]);
  (orden || desc).focus();
}

/* Agregar otra imagen a la versión por revisar (hasta 4). */
function adjuntarArchivo(disenoId, inicial = null) {
  const zona = zonaArchivo('adj-archivo', inicial);
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const d = dialogo('Agregar imagen al diseño', h('div', { class: 'stack' }, zona.el, err), [
    h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }),
    h('button', { type: 'button', class: 'primario', text: 'Subir', onclick: async (ev) => {
      const b = ev.currentTarget, f = zona.archivo();
      if (!f) { err.textContent = 'Elige o arrastra un archivo.'; return; }
      b.disabled = true;
      try { await subirArchivo(disenoId, f); d.close(); aviso('Imagen agregada'); render(); }
      catch (e) { err.textContent = e.message; } finally { b.disabled = false; }
    } })]);
}

/* Soltar un archivo sobre una tarjeta de la mesa abre el diálogo que corresponde, con el archivo ya elegido. */
function recibeArchivo(el, alSoltar) {
  el.addEventListener('dragover', (ev) => { if ([...ev.dataTransfer.types].includes('Files')) { ev.preventDefault(); el.classList.add('soltar-aqui'); } });
  el.addEventListener('dragleave', (ev) => { if (!el.contains(ev.relatedTarget)) el.classList.remove('soltar-aqui'); });
  el.addEventListener('drop', (ev) => { ev.preventDefault(); el.classList.remove('soltar-aqui'); const f = ev.dataTransfer.files[0]; if (f) alSoltar(f); });
  return el;
}

// ------------------------------------------------------------------ nueva orden
const TALLAS = ['XS', 'S', 'M', 'L', 'XL', 'XXL'];

/* Nueva orden como formulario progresivo: un paso por pantalla, cada paso se valida al avanzar y lo
 * escrito se guarda como borrador en este equipo (se borra al registrar la orden o al cerrar sesión). */
const PASOS_ORDEN = ['Trabajo', 'Productos', 'Proceso y plazo', 'Materiales', 'Revisar'];
const BORRADOR_ORDEN = 'kotoduo-borrador-orden-';
const CODIGO_VALIDO = /^[A-Z0-9][A-Z0-9-]{1,29}$/;

async function vistaNuevaOrden() {
  if (!puede.crearOrden()) throw new Error('Tu perfil no registra órdenes.');
  const tipos = await api('GET', '/api/tipos-trabajo');
  const claveBorrador = BORRADOR_ORDEN + yo.id;
  const campo = (id, etiqueta, el, ayuda) => { el.id = id; return h('div', {}, h('label', { for: id, text: etiqueta }), el, ayuda ? h('p', { class: 'muted ayuda', text: ayuda }) : null); };
  const codigo = h('input', { required: true, maxlength: 30, placeholder: 'OT-2026-0107', autocapitalize: 'characters', enterkeyhint: 'next' });
  const cliente = h('input', { maxlength: 120, placeholder: 'Organización (sin datos de contacto)', enterkeyhint: 'next' });
  const desc = h('textarea', { required: true, maxlength: 500, rows: 3, placeholder: 'Qué se fabrica y para qué' });
  const fecha = h('input', { type: 'date', min: hoyISO() });
  const tipo = h('select', {}, h('option', { value: '', text: 'Sin tipo (definir ruta después)' }), tipos.map(t => h('option', { value: t.id, text: t.nombre })));
  const reqDiseno = h('input', { type: 'checkbox', id: 'n-diseno', checked: true });
  const prioridad = h('select', {}, h('option', { value: 'normal', text: 'Normal' }), h('option', { value: 'urgente', text: 'Urgente (pasa primero en la cola)' }));
  const materiales = h('div', { class: 'stack' });
  const nuevoMaterial = (d = '', c = '', enfocar = true) => {
    const fila = h('div', { class: 'kv' },
      h('input', { maxlength: 120, placeholder: 'Material o insumo', 'aria-label': 'Material', value: d }),
      h('input', { maxlength: 40, placeholder: 'Cantidad (ej.: 2 conos)', 'aria-label': 'Cantidad', value: c }),
      h('button', { type: 'button', class: 'quiet icono', 'aria-label': 'Quitar material', onclick: () => { fila.remove(); actualizar(); } }, ic('basura')));
    materiales.append(fila); if (enfocar) fila.querySelector('input').focus();
  };
  const vistaRuta = h('ol', { class: 'vista-ruta' });
  const pintarRuta = () => {
    const t = tipos.find(x => String(x.id) === tipo.value);
    vistaRuta.replaceChildren(...(t ? t.etapas.map((e, i) => h('li', { class: i && formaDe(e) !== 'secuencial' ? 'forma-' + formaDe(e) : '' },
      h('b', { text: e.actividad }), h('span', { text: e.area + (i && e.en_paralelo ? ' · en paralelo' : i && e.traspaso_parcial ? ' · traspaso parcial' : '') }))) : []));
    return t;
  };
  tipo.addEventListener('change', () => { const t = pintarRuta(); if (t) reqDiseno.checked = t.requiere_diseno; });

  // --- productos, con tabla de tallas opcional (suma sola la cantidad total)
  const lineas = h('div', { class: 'stack' });
  const nuevaLinea = (datos = null) => {
    const producto = h('input', { maxlength: 120, placeholder: 'Ej.: Polera piqué azul', value: datos?.producto || '' });
    const cantidad = h('input', { type: 'number', min: 1, max: 100000, value: datos ? (datos.cantidad || '') : 1, inputmode: 'numeric' });
    const idSpecs = 'specs-' + (++campoSeq);
    const specs = h('div', { class: 'stack', role: 'group', 'aria-labelledby': idSpecs });
    let tabla = null;
    const nuevaSpec = (k = '', v = '') => {
      const fila = h('div', { class: 'kv' },
        h('input', { maxlength: 40, placeholder: 'Dato (color, medida…)', value: k, 'aria-label': 'Nombre del dato' }),
        h('input', { maxlength: 200, placeholder: 'Valor', value: v, 'aria-label': 'Valor' }),
        h('button', { type: 'button', class: 'quiet icono', 'aria-label': 'Quitar dato', onclick: () => fila.remove() }, ic('basura')));
      specs.append(fila);
    };
    (datos?.specs || [['talla', ''], ['color', '']]).forEach(([k, v]) => nuevaSpec(k, v));
    const zonaTallas = h('div', {});
    const sumarTallas = () => { const n = tabla.reduce((s, i) => s + (Number(i.value) || 0), 0); cantidad.value = n || ''; };
    const abrirTallas = (valores) => {
      tabla = TALLAS.map((t, i) => h('input', { type: 'number', min: 0, max: 100000, inputmode: 'numeric', placeholder: '0', 'aria-label': `Cantidad talla ${t}`,
        value: valores?.[i] || '', oninput: () => { sumarTallas(); actualizar(); } }));
      zonaTallas.replaceChildren(h('div', { class: 'tallas' }, TALLAS.map((t, i) => h('label', { class: 'talla' }, h('span', { text: t }), tabla[i]))));
      cantidad.readOnly = true; botonTallas.setAttribute('aria-pressed', 'true');
      // La fila "talla" de texto libre deja de tener sentido con la tabla.
      [...specs.children].forEach(f => { if (f.querySelector('input').value.trim().toLowerCase() === 'talla') f.remove(); });
      sumarTallas();
    };
    const botonTallas = h('button', { type: 'button', class: 'secundario mini-boton', 'aria-pressed': 'false', onclick: () => {
      if (tabla) { tabla = null; zonaTallas.replaceChildren(); cantidad.readOnly = false; botonTallas.setAttribute('aria-pressed', 'false'); actualizar(); return; }
      abrirTallas(); tabla[2].focus(); actualizar();
    } }, ic('capas'), 'Tabla de tallas');
    if (datos?.tallas) abrirTallas(datos.tallas);
    const bloque = h('div', { class: 'linea-form' },
      h('div', { class: 'grid-producto' }, campo(`producto-${++campoSeq}`, 'Producto', producto), campo(`cantidad-${campoSeq}`, 'Cantidad total', cantidad)),
      h('div', { class: 'fila entre' }, h('span', { class: 'muted', text: 'Tallas' }), botonTallas), zonaTallas,
      h('p', { class: 'etiqueta', id: idSpecs, text: 'Especificaciones (color, medidas, ubicación del logo…)' }), specs,
      h('div', { class: 'fila entre' },
        h('button', { type: 'button', class: 'quiet', onclick: () => nuevaSpec() }, ic('mas'), 'Dato'),
        h('button', { type: 'button', class: 'quiet peligro', onclick: () => { if (lineas.children.length > 1) { bloque.remove(); actualizar(); } } }, ic('basura'), 'Quitar producto')));
    bloque._leer = () => {
      const especificaciones = Object.fromEntries([...specs.children].map(f => [...f.querySelectorAll('input')].map(i => i.value.trim())).filter(([k, v]) => k && v));
      if (tabla) {
        const detalle = TALLAS.map((t, i) => [t, Number(tabla[i].value) || 0]).filter(([, n]) => n > 0);
        if (detalle.length) especificaciones.tallas = detalle.map(([t, n]) => `${t} ${n}`).join(' · ');
      }
      return { producto: producto.value.trim(), cantidad: Number(cantidad.value), especificaciones };
    };
    // Lo que se guarda en el borrador: tal como está en pantalla, también los datos a medio escribir.
    bloque._borrador = () => ({ producto: producto.value, cantidad: cantidad.value,
      specs: [...specs.children].map(f => [...f.querySelectorAll('input')].map(i => i.value)), tallas: tabla ? tabla.map(i => i.value) : null });
    bloque._campos = () => [producto, cantidad];
    lineas.append(bloque);
  };

  // --- pasos
  let paso = 0, visto = 0, turnoAnimacion = 0;
  const errores = PASOS_ORDEN.map(() => h('p', { class: 'error-campo', role: 'alert' }));
  const anuncio = h('p', { class: 'oculto', 'aria-live': 'polite' });
  const r = { codigo: h('b'), cliente: h('span'), fecha: h('span'), prioridad: h('span'), unidades: h('b'), productos: h('span'), ruta: h('span'), diseno: h('span'), materiales: h('span') };
  const pasosNav = PASOS_ORDEN.map((t, i) => h('button', { type: 'button', class: 'paso-nav', onclick: () => irA(i) },
    h('span', { class: 'paso-num', text: i + 1 }), h('span', { text: t }), h('span', { class: 'oculto paso-estado' })));
  const avanceTexto = h('span', { class: 'progreso-texto' });
  const avanceBarra = h('span', { class: 'progreso-barra' }, h('span', {}));
  const progreso = h('div', { class: 'progreso-form' }, avanceTexto, avanceBarra);
  const revision = h('div', { class: 'revision stack' });
  const atras = h('button', { type: 'button', class: 'secundario', onclick: () => irA(paso - 1) }, ic('atras'), 'Atrás');
  const siguiente = h('button', { type: 'button', class: 'primario siguiente', onclick: () => irA(paso + 1) });
  const boton = h('button', { type: 'submit', class: 'primario grande' }, ic('check'), 'Registrar orden');
  const acciones = h('div', { class: 'form-acciones' }, atras, siguiente, boton);
  const seccion = (n, titulo, sub, ...hijos) => h('div', { class: 'card stack seccion-form', 'data-paso': n },
    h('div', { class: 'seccion-titulo' }, h('span', { class: 'paso-num', text: n }),
      h('div', {}, h('h2', { text: titulo, tabindex: -1 }), sub ? h('p', { class: 'muted', text: sub }) : null)), ...hijos, errores[n - 1]);
  const secciones = [
    seccion(1, 'Trabajo', 'Qué se fabrica y para quién. No registres teléfonos, correos ni montos: quedan fuera del sistema.',
      h('div', { class: 'grid2' }, campo('n-codigo', 'Código de orden', codigo, 'Letras, números y guiones (ej.: OT-2026-0107).'), campo('n-cliente', 'Cliente (opcional)', cliente)),
      campo('n-desc', 'Descripción del trabajo', desc)),
    seccion(2, 'Productos', 'Usa la tabla de tallas para prendas: suma sola la cantidad total.',
      lineas, h('button', { type: 'button', class: 'secundario', onclick: () => { nuevaLinea(); actualizar(); lineas.lastElementChild.querySelector('input').focus(); } }, ic('mas'), 'Agregar producto')),
    seccion(3, 'Proceso y plazo', 'El tipo carga la ruta de etapas habitual; coordinación puede ajustarla.',
      campo('n-tipo', 'Tipo de trabajo', tipo), vistaRuta,
      h('label', { class: 'check', for: 'n-diseno' }, reqDiseno, 'Requiere aprobación de diseño antes de producir'),
      h('div', { class: 'grid2' }, campo('n-fecha', 'Fecha de compromiso (opcional)', fecha), campo('n-prioridad', 'Prioridad', prioridad))),
    seccion(4, 'Materiales e insumos', 'Opcional: si no hace falta conseguir nada, sigue a revisar. Quedan como «falta» hasta marcarlos disponibles; la primera etapa no inicia sin ellos.',
      materiales, h('button', { type: 'button', class: 'secundario', onclick: () => { nuevoMaterial(); actualizar(); } }, ic('mas'), 'Agregar material')),
    seccion(5, 'Revisar y registrar', 'Revisa los datos antes de registrar. Usa «Editar» para volver a un paso.', revision),
  ];

  // Cada paso dice qué le falta: [mensaje, campo] o null si está completo.
  const fechaMala = () => fecha.value && (fecha.value < hoyISO() || fecha.value > '2100-12-31');
  const revisar = [
    () => {
      const c = codigo.value.trim().toUpperCase();
      if (!c) return ['Escribe el código de la orden.', codigo];
      if (!CODIGO_VALIDO.test(c)) return ['El código lleva de 2 a 30 letras, números o guiones, y empieza con letra o número.', codigo];
      if (!desc.value.trim()) return ['Describe el trabajo: qué se fabrica y para qué.', desc];
      return null;
    },
    () => {
      for (const b of lineas.children) {
        const l = b._leer(); const [prod, cant] = b._campos();
        if (!l.producto) return ['Cada producto necesita un nombre.', prod];
        if (!(l.cantidad > 0)) return ['La cantidad debe ser mayor que cero.', cant.readOnly ? b.querySelector('.tallas input') : cant];
      }
      return null;
    },
    () => fechaMala() ? ['La fecha de compromiso no puede ser anterior a hoy.', fecha] : null,
    () => null,
    () => null,
  ];
  const completos = () => revisar.map(f => !f());

  function irA(destino, { enfocar = true } = {}) {
    if (destino < 0 || destino >= PASOS_ORDEN.length || destino === paso) return;
    // Hacia adelante solo se pasa si los pasos anteriores están completos: se queda en el primero que falte.
    if (destino > paso) {
      for (let i = 0; i < destino; i++) {
        const falta = revisar[i]();
        if (falta) { if (i !== paso) mostrar(i, enfocar); marcarError(errores[i], falta[0], falta[1]); return; }
      }
    }
    mostrar(destino, enfocar);
  }
  function mostrar(n, enfocar = true) {
    const dir = n > paso ? 1 : -1;
    paso = n; visto = Math.max(visto, n);
    errores.forEach(e => { e.textContent = ''; });
    secciones.forEach((s, i) => { s.hidden = i !== n; });
    if (n === 4) pintarRevision();
    pintarPasos();
    guardarBorrador();
    if (!enfocar) return;
    secciones[n].querySelector('h2').focus({ preventScroll: true });
    secciones[n].scrollIntoView({ block: 'nearest' });
    if (progreso.getBoundingClientRect().top < 0) progreso.scrollIntoView({ block: 'start' });
    anuncio.textContent = `Paso ${n + 1} de ${PASOS_ORDEN.length}: ${PASOS_ORDEN[n]}`;
    // Mientras desliza, el paso no debe asomar por el borde (en el teléfono abría un desplazamiento horizontal).
    // Si se avanza dos veces seguidas, el fin del deslizamiento anterior no quita el recorte del actual.
    const caja = secciones[n].parentElement, turno = ++turnoAnimacion;
    caja.style.overflowX = 'clip';
    mover(secciones[n], { opacity: [0, 1], x: [dir * 24, 0] }, { duration: 0.18, ease: 'easeOut' })
      .then(() => { if (turno === turnoAnimacion) caja.style.overflowX = ''; });
  }
  function pintarPasos() {
    const ok = completos();
    pasosNav.forEach((b, i) => {
      if (i === paso) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
      const hecho = i < 4 && i !== paso && i <= visto && ok[i];
      b.classList.toggle('hecho', !!hecho);
      b.querySelector('.paso-estado').textContent = i === paso ? ' (paso actual)' : hecho ? ' (completo)' : '';
      b.querySelector('.paso-num').textContent = hecho ? '✓' : i + 1;
    });
    avanceTexto.textContent = `Paso ${paso + 1} de ${PASOS_ORDEN.length} · ${PASOS_ORDEN[paso]}`;
    avanceBarra.firstChild.style.setProperty('--avance', (paso + 1) / PASOS_ORDEN.length);
    atras.hidden = paso === 0;
    siguiente.hidden = paso === 4;
    boton.hidden = paso !== 4;
    const nMat = [...materiales.children].filter(f => f.querySelector('input').value.trim()).length;
    const etiqueta = paso === 3 ? (nMat ? 'Revisar' : 'Omitir y revisar') : 'Siguiente';
    // Solo si cambia: al salir de un campo, el «change» llega entre que se presiona y se suelta el botón;
    // si en ese momento se rehace su contenido, Safari no entrega el clic.
    if (siguiente.dataset.etiqueta !== etiqueta) { siguiente.dataset.etiqueta = etiqueta; siguiente.replaceChildren(etiqueta, ic('flecha')); }
  }
  function pintarRevision() {
    const ls = [...lineas.children].map(b => b._leer());
    const t = tipos.find(x => String(x.id) === tipo.value);
    const mats = [...materiales.children].map(f => [...f.querySelectorAll('input')].map(i => i.value.trim())).filter(([d]) => d);
    const bloqueRev = (n, titulo, ...filas) => h('section', { class: 'revision-bloque' },
      h('div', { class: 'fila entre' }, h('h3', { text: titulo }),
        h('button', { type: 'button', class: 'quiet mini-boton', 'aria-label': `Editar ${PASOS_ORDEN[n].toLowerCase()}`, onclick: () => irA(n) }, ic('editar'), 'Editar')),
      h('dl', {}, ...filas));
    const fila = (k, v) => [h('dt', { text: k }), h('dd', {}, v)];
    revision.replaceChildren(
      bloqueRev(0, 'Trabajo', ...fila('Código', codigo.value.trim().toUpperCase()), ...fila('Cliente', cliente.value.trim() || 'Sin cliente'),
        ...fila('Descripción', desc.value.trim())),
      bloqueRev(1, 'Productos', ...ls.flatMap(l => fila(`${l.cantidad.toLocaleString('es-CL')} ×`,
        h('span', {}, h('b', { text: l.producto }), Object.keys(l.especificaciones).length
          ? h('small', { class: 'muted', text: ' · ' + Object.entries(l.especificaciones).map(([k, v]) => `${k}: ${v}`).join(' · ') }) : null)))),
      bloqueRev(2, 'Proceso y plazo', ...fila('Ruta', t ? `${t.nombre} · ${t.etapas.length} etapas` : 'Se define después'),
        ...fila('Diseño', reqDiseno.checked ? 'Requiere aprobación' : 'No requiere'),
        ...fila('Compromiso', fecha.value ? fmtFecha(fecha.value) : 'Sin fecha'),
        ...fila('Prioridad', prioridad.value === 'urgente' ? chip('urgente', 'Urgente') : 'Normal')),
      bloqueRev(3, 'Materiales', ...(mats.length ? mats.flatMap(([d, c]) => fila(c || '—', d)) : fila('Ninguno', 'No hay que conseguir insumos'))));
  }

  // --- resumen lateral (escritorio): se actualiza mientras se escribe
  function actualizar() {
    const ls = [...lineas.children].map(b => b._leer());
    const unidades = ls.reduce((s, l) => s + (l.cantidad > 0 ? l.cantidad : 0), 0);
    const t = tipos.find(x => String(x.id) === tipo.value);
    const nMat = [...materiales.children].filter(f => f.querySelector('input').value.trim()).length;
    r.codigo.textContent = codigo.value.trim().toUpperCase() || 'Sin código';
    r.cliente.textContent = cliente.value.trim() || 'Sin cliente';
    r.fecha.textContent = fecha.value ? fmtFecha(fecha.value) : 'Sin fecha';
    r.prioridad.replaceChildren(prioridad.value === 'urgente' ? chip('urgente', 'Urgente') : document.createTextNode('Normal'));
    r.unidades.textContent = unidades.toLocaleString('es-CL');
    r.productos.textContent = `${ls.length} ${ls.length === 1 ? 'producto' : 'productos'}`;
    r.ruta.textContent = t ? `${t.etapas.length} etapas · ${t.nombre}` : 'Se define después';
    r.diseno.textContent = reqDiseno.checked ? 'Requiere aprobación' : 'No requiere';
    r.materiales.textContent = nMat ? `${nMat} por conseguir` : 'Ninguno';
    pintarPasos();
    programarBorrador();
  }

  // --- borrador: lo escrito sobrevive a recargar la página o a salir de la vista
  let reloj = null;
  const programarBorrador = () => { clearTimeout(reloj); reloj = setTimeout(guardarBorrador, 400); };
  const conDatos = () => codigo.value.trim() || cliente.value.trim() || desc.value.trim() || [...lineas.children].some(b => b._leer().producto);
  function guardarBorrador() {
    clearTimeout(reloj);
    if (!conDatos()) return;
    try {
      localStorage.setItem(claveBorrador, JSON.stringify({ guardado: new Date().toISOString(), paso,
        codigo: codigo.value, cliente: cliente.value, desc: desc.value, fecha: fecha.value, tipo: tipo.value, diseno: reqDiseno.checked,
        prioridad: prioridad.value, lineas: [...lineas.children].map(b => b._borrador()),
        materiales: [...materiales.children].map(f => [...f.querySelectorAll('input')].map(i => i.value)) }));
    } catch { /* sin espacio o almacenamiento bloqueado: el formulario sigue funcionando */ }
  }
  function cargarBorrador(b) {
    codigo.value = b.codigo || ''; cliente.value = b.cliente || ''; desc.value = b.desc || ''; fecha.value = b.fecha || '';
    tipo.value = tipos.some(t => String(t.id) === b.tipo) ? b.tipo : ''; pintarRuta();
    reqDiseno.checked = b.diseno !== false; prioridad.value = b.prioridad === 'urgente' ? 'urgente' : 'normal';
    lineas.replaceChildren(); (b.lineas?.length ? b.lineas : [null]).forEach(l => nuevaLinea(l));
    materiales.replaceChildren(); (b.materiales || []).forEach(([d, c]) => nuevoMaterial(d, c, false));
    actualizar();
  }
  let previo = null;
  try { previo = JSON.parse(localStorage.getItem(claveBorrador) || 'null'); } catch { previo = null; }
  nuevaLinea();
  const avisoBorrador = previo ? h('div', { class: 'card borrador fila entre', role: 'region', 'aria-label': 'Orden sin terminar' },
    h('p', {}, h('b', { text: 'Tienes una orden sin terminar' }),
      h('span', { class: 'muted', text: ` · ${previo.codigo ? previo.codigo.toUpperCase() + ' · ' : ''}guardada el ${fmtHora(previo.guardado)}` })),
    h('div', { class: 'fila' },
      h('button', { type: 'button', class: 'quiet', onclick: () => { localStorage.removeItem(claveBorrador); avisoBorrador.remove(); codigo.focus(); } }, 'Descartar'),
      h('button', { type: 'button', class: 'primario', onclick: () => {
        avisoBorrador.remove(); cargarBorrador(previo);
        const destino = Math.min(Math.max(Number(previo.paso) || 0, 0), 4);
        paso = -1; mostrar(0, false); irA(destino);
        if (paso === 0) secciones[0].querySelector('h2').focus();
      } }, 'Continuar'))) : null;
  // Escribir sin elegir deja atrás el borrador anterior.
  if (avisoBorrador) setTimeout(() => form.addEventListener('input', () => avisoBorrador.remove(), { once: true }));

  // Errores del servidor: se vuelve al paso del campo que falla.
  const PASO_DE_CAMPO = { codigo: 0, cliente: 0, descripcion: 0, lineas: 1, tipo_trabajo_id: 2, requiere_diseno: 2, fecha_compromiso: 2, prioridad: 2, materiales: 3 };
  const CAMPO_DE = { codigo, cliente, descripcion: desc, tipo_trabajo_id: tipo, fecha_compromiso: fecha, prioridad };

  const form = h('form', { class: 'form-pasos progresivo', novalidate: true, oninput: actualizar, onchange: actualizar,
    onkeydown: (ev) => {
      // Enter en un campo de una línea avanza al paso siguiente en vez de enviar el formulario.
      if (ev.key !== 'Enter' || ev.isComposing || ev.target.tagName !== 'INPUT' || ['checkbox', 'button', 'submit'].includes(ev.target.type)) return;
      ev.preventDefault();
      if (paso < 4) irA(paso + 1);
    },
    onsubmit: async (ev) => {
      ev.preventDefault();
      if (paso < 4) { irA(paso + 1); return; }
      for (let i = 0; i < 4; i++) { const falta = revisar[i](); if (falta) { mostrar(i); marcarError(errores[i], falta[0], falta[1]); return; } }
      const cuerpo = {
        codigo: codigo.value.trim().toUpperCase(), cliente: cliente.value.trim() || null, descripcion: desc.value.trim(),
        fecha_compromiso: fecha.value || null, tipo_trabajo_id: tipo.value ? Number(tipo.value) : null,
        requiere_diseno: reqDiseno.checked, lineas: [...lineas.children].map(b => b._leer()), prioridad: prioridad.value,
        materiales: [...materiales.children].map(f => [...f.querySelectorAll('input')].map(i => i.value.trim()))
          .filter(([d]) => d).map(([descripcion, cantidad]) => ({ descripcion, cantidad: cantidad || null })),
      };
      boton.disabled = true;
      try {
        const o = await api('POST', '/api/ordenes', cuerpo);
        localStorage.removeItem(claveBorrador);
        aviso(`Orden ${o.codigo} registrada`);
        location.hash = `#/orden/${o.id}`;
      } catch (e) {
        if (e.status === 409) { mostrar(0); marcarError(errores[0], `${e.message} Usa otro código.`, codigo); return; }
        const primero = (e.campos || []).map(c => String(c.campo || '').split('.')).find(([raiz]) => raiz in PASO_DE_CAMPO);
        if (primero) {
          const [raiz, idx, sub] = primero; const n = PASO_DE_CAMPO[raiz];
          let el = CAMPO_DE[raiz];
          if (raiz === 'lineas') el = lineas.children[Number(idx)]?._campos()[sub === 'cantidad' ? 1 : 0];
          if (raiz === 'materiales') el = materiales.children[Number(idx)]?.querySelector('input');
          mostrar(n); marcarError(errores[n], e.message, el); return;
        }
        marcarError(errores[4], e.message);
      } finally { boton.disabled = false; }
    } },
    h('div', { class: 'stack' }, avisoBorrador, progreso, ...secciones, acciones, anuncio),
    h('aside', { class: 'card resumen', 'aria-label': 'Resumen de la orden' },
      h('h2', { text: 'Resumen' }),
      h('nav', { class: 'pasos-nav', 'aria-label': 'Pasos del formulario' }, pasosNav),
      h('div', { class: 'resumen-datos' },
        [['Código', r.codigo], ['Cliente', r.cliente], ['Compromiso', r.fecha], ['Prioridad', r.prioridad],
        ['Unidades', r.unidades], ['Productos', r.productos], ['Ruta', r.ruta], ['Diseño', r.diseno], ['Materiales', r.materiales]]
        .map(([etiqueta, valor]) => h('div', { class: 'resumen-dato' }, h('span', { class: 'muted', text: etiqueta }), valor)))));
  mostrar(0, false);
  actualizar();
  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {}, h('h1', { text: 'Nueva orden de trabajo' }),
      h('p', { class: 'sub', text: 'Cinco pasos cortos; lo que escribes queda guardado en este equipo hasta registrar la orden.' })),
      h('button', { type: 'button', class: 'secundario', onclick: dialogoImportar }, ic('subir'), 'Importar planilla')),
    form);
}

/* Importa los trabajos vigentes desde la planilla Excel (guardada como CSV): primero revisa y
 * muestra los errores fila por fila; solo guarda cuando todo está correcto (todo o nada). */
async function enviarPlanilla(contenido, probar) {
  carga(1);
  try {
    const r = await fetch(`/api/ordenes/importar?probar=${probar}`, { method: 'POST', credentials: 'same-origin', body: contenido,
      headers: { 'Content-Type': 'text/csv', 'X-CSRF-Token': yo.csrf, Accept: 'application/json' } });
    const datos = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(datos.detail || 'Error ' + r.status);
    return datos;
  } finally { carga(-1); }
}

function dialogoImportar() {
  // El campo nativo queda oculto a la vista pero sigue siendo el que recibe el foco y el teclado: su texto
  // («Sin archivos seleccionados») lo dibuja el navegador y se cortaba en pantallas angostas.
  const archivo = h('input', { type: 'file', id: 'imp-archivo', accept: '.csv,text/csv', class: 'oculto' });
  const nombreArchivo = h('span', { class: 'archivo-nombre', text: 'Ningún archivo elegido' });
  const resultado = h('div', { class: 'stack resultado-importacion', 'aria-live': 'polite' });
  const err = h('p', { class: 'error-campo', role: 'alert' });
  const importar = h('button', { type: 'button', class: 'primario', disabled: true, text: 'Importar' });
  let contenido = null;
  const mostrar = (r) => {
    const n = r.ordenes.length;
    resultado.replaceChildren(...[
      h('p', {}, h('b', { text: `${n} ${n === 1 ? 'orden lista' : 'órdenes listas'} para importar` }),
        r.errores.length ? ` · ${r.errores.length} ${r.errores.length === 1 ? 'fila con error' : 'filas con errores'}: corrígelas en la planilla y vuelve a elegir el archivo.` : ''),
      r.errores.length ? h('ul', { class: 'errores-importacion' }, r.errores.map(e => h('li', {}, h('b', { text: `Fila ${e.fila}${e.codigo ? ' · ' + e.codigo : ''}: ` }), e.mensaje))) : null,
      n ? h('div', { class: 'tabla-scroll' }, h('table', { class: 'tabla compacta' },
        h('thead', {}, h('tr', {}, ['Fila', 'Código', 'Cliente', 'Tipo', 'Compromiso', 'Unidades'].map(t => h('th', { text: t })))),
        h('tbody', {}, r.ordenes.map(o => h('tr', {}, h('td', { text: o.fila }), h('td', {}, h('b', { text: o.codigo }), o.prioridad === 'urgente' ? ' · urgente' : ''),
          h('td', { text: o.cliente || '—' }), h('td', { text: o.tipo || 'Sin tipo' }), h('td', { text: fmtFecha(o.fecha_compromiso) }), h('td', { text: o.unidades }))))))
        : null].filter(Boolean));
    importar.disabled = !n || r.errores.length > 0;
    importar.textContent = n ? `Importar ${n} ${n === 1 ? 'orden' : 'órdenes'}` : 'Importar';
  };
  archivo.addEventListener('change', async () => {
    err.textContent = ''; resultado.replaceChildren(); importar.disabled = true;
    const f = archivo.files[0];
    nombreArchivo.textContent = f ? f.name : 'Ningún archivo elegido';
    if (!f) return;
    if (f.size > 1024 * 1024) { err.textContent = 'El archivo supera 1 MB.'; return; }
    contenido = await f.arrayBuffer();
    try { mostrar(await enviarPlanilla(contenido, true)); } catch (e) { err.textContent = e.message; }
  });
  importar.addEventListener('click', async () => {
    importar.disabled = true; err.textContent = '';
    try {
      const r = await enviarPlanilla(contenido, false);
      d.close(); aviso(`${r.importadas} ${r.importadas === 1 ? 'orden importada' : 'órdenes importadas'}`);
      location.hash = '#/tablero';
    } catch (e) { err.textContent = e.message; importar.disabled = false; }
  });
  const d = dialogo('Importar órdenes desde una planilla', h('div', { class: 'stack' },
    h('p', { class: 'sub', text: 'Guarda la planilla de Excel como CSV con las columnas de la plantilla: una fila por producto; las filas con el mismo código forman una orden. Primero se revisa y nada se guarda hasta que confirmes.' }),
    h('a', { class: 'boton secundario', href: '/api/ordenes/plantilla.csv', download: 'plantilla-ordenes-kotoduo.csv' }, ic('descargar'), 'Descargar plantilla'),
    h('div', {}, h('label', { for: 'imp-archivo', text: 'Archivo CSV (hasta 1 MB)' }),
      h('div', { class: 'selector-archivo' }, archivo,
        h('span', { class: 'boton secundario falso-boton', 'aria-hidden': 'true', onclick: () => archivo.click() }, ic('subir'), 'Elegir archivo'),
        nombreArchivo)), err, resultado),
    [h('button', { type: 'button', text: 'Cancelar', onclick: () => d.close() }), importar]);
  d.classList.add('ancho');
  d.addEventListener('close', () => d.classList.remove('ancho'), { once: true });
}

// ------------------------------------------------------------------ detalle de orden
/* Menú "⋯": se abre con clic o teclado y se cierra al elegir, con Escape o al hacer clic fuera. */
function menuMas(etiqueta, items) {
  const lista = h('div', { class: 'menu-lista', role: 'menu', hidden: true });
  const boton = h('button', { type: 'button', class: 'secundario icono-solo', 'aria-haspopup': 'menu', 'aria-expanded': 'false', 'aria-label': etiqueta, title: etiqueta }, ic('puntos'));
  const cerrar = () => { lista.hidden = true; boton.setAttribute('aria-expanded', 'false'); document.removeEventListener('click', fuera, true); document.removeEventListener('keydown', escape); };
  const fuera = (ev) => { if (!caja.contains(ev.target)) cerrar(); };
  const escape = (ev) => { if (ev.key === 'Escape') { cerrar(); boton.focus(); } };
  boton.addEventListener('click', () => {
    if (!lista.hidden) return cerrar();
    lista.hidden = false; boton.setAttribute('aria-expanded', 'true');
    document.addEventListener('click', fuera, true); document.addEventListener('keydown', escape);
    lista.querySelector('button')?.focus();
  });
  items.forEach(it => lista.append(h('button', { type: 'button', role: 'menuitem', class: 'menu-item' + (it.peligro ? ' peligro' : ''),
    onclick: (ev) => { cerrar(); it.accion(ev); } }, ic(it.icono), it.texto)));
  const caja = h('div', { class: 'menu' }, boton, lista);
  return caja;
}

/* Duración legible: "35 min", "3 h 20 min", "2 d 4 h". */
function duracion(ms) {
  const min = Math.round(ms / 60000);
  if (min < 1) return 'menos de 1 min';
  if (min < 60) return `${min} min`;
  const hrs = Math.floor(min / 60);
  if (hrs < 24) return `${hrs} h${min % 60 ? ` ${min % 60} min` : ''}`;
  return `${Math.floor(hrs / 24)} d${hrs % 24 ? ` ${hrs % 24} h` : ''}`;
}

/* Línea de tiempo por etapa: cuánto se trabajó y cuánto estuvo detenida cada una. */
function lineaTiempoEtapas(o) {
  const ahora = Date.now();
  const tramos = o.etapas.map(e => {
    const eventos = o.historial.filter(ev => ev.etapa_id === e.id).sort((a, b) => a.ocurrido_en.localeCompare(b.ocurrido_en));
    const partes = [];
    let desde = null, tipo = null;
    for (const ev of eventos) {
      const t = new Date(ev.ocurrido_en).getTime();
      if (desde !== null) partes.push({ tipo, desde, hasta: t });
      desde = t; tipo = ev.estado_nuevo === 'pausada' ? 'pausa' : ev.estado_nuevo === 'en_proceso' ? 'trabajo' : null;
      if (ev.estado_nuevo === 'completada') { desde = null; tipo = null; }
    }
    if (desde !== null && tipo) partes.push({ tipo, desde, hasta: ahora, abierto: true });
    const trabajo = partes.filter(p => p.tipo === 'trabajo').reduce((s, p) => s + p.hasta - p.desde, 0);
    const pausa = partes.filter(p => p.tipo === 'pausa').reduce((s, p) => s + p.hasta - p.desde, 0);
    return { e, partes, trabajo, pausa };
  });
  const todas = tramos.flatMap(t => t.partes);
  if (!todas.length) return null;
  const ini = Math.min(...todas.map(p => p.desde)), fin = Math.max(...todas.map(p => p.hasta));
  const rango = Math.max(fin - ini, 60000);
  return h('div', { class: 'card' }, h('div', { class: 'fila entre' }, h('h2', { text: 'Tiempo por etapa' }),
      h('span', { class: 'leyenda' }, h('i', { class: 'l-trabajo' }), 'Trabajo', h('i', { class: 'l-pausa' }), 'Detenida')),
    h('ol', { class: 'gantt' }, tramos.map(({ e, partes, trabajo, pausa }) => h('li', {},
      h('div', { class: 'gantt-etiqueta' }, h('b', { class: 'corta', text: e.actividad }), h('span', { class: 'muted', text: e.area })),
      h('div', { class: 'gantt-pista' }, partes.map(p => {
        const b = h('span', { class: 'gantt-tramo ' + p.tipo + (p.abierto ? ' abierto' : ''), title: `${p.tipo === 'pausa' ? 'Detenida' : 'Trabajo'}: ${duracion(p.hasta - p.desde)}` });
        b.style.left = (100 * (p.desde - ini) / rango) + '%';
        b.style.width = `max(6px, ${100 * (p.hasta - p.desde) / rango}%)`;
        return b;
      })),
      h('div', { class: 'gantt-dur' }, partes.length ? [h('b', { text: duracion(trabajo) }), pausa ? h('span', { class: 'detencion', text: ` + ${duracion(pausa)} detenida` }) : null]
        : h('span', { class: 'muted', text: ESTADOS_ETAPA[e.estado] }))))),
    h('p', { class: 'muted', text: `Desde ${fmtHora(new Date(ini).toISOString())} hasta ${partes0(tramos) ? 'ahora' : fmtHora(new Date(fin).toISOString())}.` }));
}
const partes0 = (tramos) => tramos.some(t => t.partes.some(p => p.abierto));

let pestanaOrden = { id: null, nombre: 'trabajo' };
let editandoRuta = false;

async function vistaOrden(id) {
  if (pestanaOrden.id !== id) { pestanaOrden = { id, nombre: 'trabajo' }; editandoRuta = false; }
  const [o, personas, areas] = await Promise.all([
    api('GET', `/api/ordenes/${id}`),
    puede.planificar() ? api('GET', '/api/personas') : Promise.resolve([]),
    puede.planificar() ? api('GET', '/api/areas') : Promise.resolve([])]);
  const cerrada = CERRADA(o.estado);
  const vigente = o.disenos[0];
  const sinIniciar = o.etapas.every(e => e.estado === 'pendiente');
  const editable = puede.crearOrden() && !cerrada;

  // --- ruta
  const itemsRuta = o.etapas.map((e, i) => {
    // Disponible: ya empezó o la ruta permite iniciarla (en orden, en paralelo o con traspaso parcial).
    const esActual = e.disponible;
    const planifica = puede.planificar() && !cerrada && editandoRuta;
    const selector = planifica && e.estado !== 'completada' ? h('select', { class: 'mini', 'aria-label': 'Responsable de ' + e.actividad,
      onchange: (ev) => accion(() => api('PATCH', `/api/etapas/${e.id}`, ev.target.value ? { responsable_id: Number(ev.target.value) } : { quitar_responsable: true }), 'Responsable actualizado') },
      h('option', { value: '', text: 'Sin responsable' }),
      personas.map(p => h('option', { value: p.id, text: `${p.nombre}${p.area ? ' · ' + p.area : ''}`, selected: p.id === e.responsable_id }))) : null;
    const mover = (direccion) => (ev) => accion(() => api('POST', `/api/etapas/${e.id}/mover`, { direccion }), 'Ruta reordenada', ev.currentTarget);
    const anterior = o.etapas[i - 1], siguiente = o.etapas[i + 1];
    return h('li', { class: e.estado + (esActual ? ' actual' : '') },
      h('span', { class: 'paso' }, e.estado === 'completada' ? ic('check') : e.estado === 'pausada' ? ic('pausa') : String(i + 1)),
      h('div', { class: 'stack' },
        h('div', { class: 'fila entre' }, h('div', {}, h('b', { text: e.actividad }), h('div', { class: 'muted', text: e.area + (selector ? '' : ' · ' + (e.responsable || 'Sin responsable')) }), i ? etiquetaForma(e) : null), chip(e.estado, ESTADOS_ETAPA[e.estado])),
        e.estado === 'pausada' && e.motivo_pausa ? h('div', { class: 'aviso' + (e.incidencia?.resuelta_en ? ' resuelta' : '') }, h('div', { class: 'stack-mini' },
          h('span', {}, h('b', { text: 'Detenida: ' }), textoDetencion(e.categoria_pausa, e.motivo_pausa)),
          lineaResolucion(e.incidencia), botonResolver(e.incidencia, o.codigo))) : null,
        e.estado === 'pendiente' && e.materiales_faltantes.length ? h('div', { class: 'aviso info', text: 'Faltan materiales: ' + e.materiales_faltantes.join(', ') }) : null,
        avance(e, o.cantidad_total),
        selector ? h('div', { class: 'fila mini' }, selector,
          e.estado === 'pendiente' ? [
            h('button', { class: 'quiet icono', title: 'Subir', 'aria-label': `Subir "${e.actividad}"`, disabled: !anterior || anterior.estado !== 'pendiente', onclick: mover('subir') }, ic('arriba')),
            h('button', { class: 'quiet icono', title: 'Bajar', 'aria-label': `Bajar "${e.actividad}"`, disabled: !siguiente, onclick: mover('bajar') }, ic('abajo')),
            h('button', { class: 'quiet icono', title: 'Editar', 'aria-label': `Editar "${e.actividad}"`, onclick: () => editarEtapa(e, areas, i === 0) }, ic('editar')),
            h('button', { class: 'quiet peligro icono', title: 'Quitar', 'aria-label': `Quitar "${e.actividad}"`, onclick: async (ev) => { const b = ev.currentTarget; if (await confirmar('Quitar etapa', `¿Quitar "${e.actividad}" de la ruta?`, 'Quitar')) accion(() => api('DELETE', `/api/etapas/${e.id}`), 'Etapa quitada', b); } }, ic('basura'))] : null) : null,
        esActual && e.acciones.length ? h('div', { class: 'acciones' }, botonesEtapa(e, { siguiente: o.siguiente_actividad, total: o.cantidad_total })) : null));
  });

  let agregar = null;
  if (puede.planificar() && !cerrada && editandoRuta) {
    const act = h('input', { maxlength: 120, placeholder: 'Actividad', 'aria-label': 'Actividad de la nueva etapa' });
    const area = h('select', { 'aria-label': 'Área' }, areas.filter(a => a.activa).map(a => h('option', { value: a.id, text: a.nombre })));
    const resp = h('select', { 'aria-label': 'Responsable' }, h('option', { value: '', text: 'Sin responsable' }), personas.map(p => h('option', { value: p.id, text: p.nombre })));
    const forma = selectForma('secuencial');
    agregar = h('form', { class: 'stack', onsubmit: (ev) => { ev.preventDefault(); if (!act.value.trim()) return aviso('Escribe la actividad', true);
      accion(() => api('POST', `/api/ordenes/${o.id}/etapas`, { actividad: act.value.trim(), area_id: Number(area.value), responsable_id: resp.value ? Number(resp.value) : null,
        ...(o.etapas.length ? cuerpoForma(forma.value) : {}) }), 'Etapa agregada al final de la ruta'); } },
      h('h3', { text: 'Agregar etapa al final' }), act, h('div', { class: 'grid2' }, area, resp),
      o.etapas.length ? campo('Empieza', forma) : null, h('button', { type: 'submit' }, ic('mas'), 'Agregar etapa'));
    agregar.classList.add('agregar-etapa');
  }

  // --- diseño
  const bloqueDiseno = h('div', { class: 'card stack b-diseno' },
    h('div', { class: 'fila entre' }, h('h2', { text: 'Diseño' }), chip(o.estado_diseno, DISENO[o.estado_diseno])),
    o.estado_diseno === 'no_requerido' ? h('p', { class: 'muted', text: 'Este trabajo no requiere aprobación de diseño.' }) : null,
    o.etapas.some(e => e.bloqueo?.causa === 'diseno') ? h('div', { class: 'aviso info', text: 'La producción queda bloqueada hasta aprobar la última versión.' }) : null,
    o.disenos.map((d, i) => h('div', { class: 'version' + (i === 0 ? ' vigente' : '') },
      h('div', { class: 'fila entre' }, h('b', { text: `Versión ${d.version}` }), chip(d.estado, DISENO[d.estado])),
      h('p', { text: d.descripcion }),
      d.archivos.length ? h('div', { class: 'galeria' }, d.archivos.map(f => h('figure', {}, miniatura(f, `${o.codigo} · versión ${d.version}`),
        h('figcaption', { title: 'Huella SHA-256: ' + f.sha256, text: `${f.nombre} · ${Math.max(1, Math.round(f.tamano / 1024))} KB · ${f.sha256.slice(0, 8)}` })))) : null,
      botonVer3D(o.tipo_codigo, d.archivos, `${o.codigo} · versión ${d.version}`, 'mini-boton'),
      d.referencia ? h('p', { class: 'muted' }, 'Archivo fuente: ', d.referencia) : null,
      d.observaciones ? h('div', { class: 'aviso' }, h('b', { text: 'Observaciones: ' }), d.observaciones) : null,
      h('p', { class: 'muted', text: `Registró ${d.registrado_por} · ${fmtHora(d.registrado_en)}${d.revisado_por ? ` — revisó ${d.revisado_por} · ${fmtHora(d.revisado_en)}` : ''}` }),
      i === 0 && d.estado === 'pendiente' && !cerrada ? h('div', { class: 'acciones' },
        puede.revisarDiseno() ? [
          h('button', { class: 'primario', text: 'Aprobar', onclick: (ev) => accion(() => api('POST', `/api/disenos/${d.id}/revision`, { decision: 'aprobado' }), 'Diseño aprobado', ev.currentTarget) }),
          h('button', { text: 'Pedir corrección', onclick: async (ev) => { const b = ev.currentTarget; const obs = await pedirTexto('Pedir corrección', '¿Qué debe corregirse?', { max: 500, textoBoton: 'Enviar' }); if (obs) accion(() => api('POST', `/api/disenos/${d.id}/revision`, { decision: 'rechazado', observaciones: obs }), 'Corrección solicitada', b); } })] : null,
        puede.registrarDiseno() && d.archivos.length < 4 ? h('button', { onclick: () => adjuntarArchivo(d.id) }, ic('subir'), 'Agregar imagen') : null) : null)),
    !cerrada && o.requiere_diseno && puede.registrarDiseno() && sinIniciar && (!vigente || vigente.estado !== 'pendiente')
      ? h('button', { class: vigente ? '' : 'primario', onclick: () => dialogoDiseno(o.id) }, ic('subir'), vigente ? 'Subir nueva versión' : 'Subir diseño') : null);

  // --- materiales
  // Quién toca los materiales y cuándo (la base de datos aplica la misma regla):
  // ventas solo antes de que empiece la producción; coordinación y administración mientras la etapa
  // del material no comience (un material general pertenece a la primera etapa); marcar disponible,
  // solo coordinación y administración.
  const pendientes = o.etapas.filter(e => e.estado === 'pendiente');
  const primera = o.etapas.reduce((a, e) => (!a || e.posicion < a.posicion ? e : a), null);
  const etapaLibre = (etapaId) => { const e = etapaId ? o.etapas.find(x => x.id === etapaId) : primera; return !e || e.estado === 'pendiente'; };
  const cambiaMateriales = !cerrada && (puede.planificar() || (puede.crearOrden() && sinIniciar));
  const marcaMateriales = !cerrada && puede.planificar();
  let formMaterial = null;
  if (cambiaMateriales && pendientes.length) {
    const desc = h('input', { maxlength: 120, placeholder: 'Material o insumo', 'aria-label': 'Material' });
    const cant = h('input', { maxlength: 40, placeholder: 'Cantidad', 'aria-label': 'Cantidad' });
    const etapa = h('select', { 'aria-label': 'Se necesita para' }, etapaLibre(null) ? h('option', { value: '', text: 'Para iniciar la orden' }) : null,
      pendientes.map(e => h('option', { value: e.id, text: 'Para: ' + e.actividad })));
    formMaterial = h('form', { class: 'stack', onsubmit: (ev) => { ev.preventDefault(); if (!desc.value.trim()) return aviso('Escribe el material', true);
      accion(() => api('POST', `/api/ordenes/${o.id}/materiales`, { descripcion: desc.value.trim(), cantidad: cant.value.trim() || null, etapa_id: etapa.value ? Number(etapa.value) : null }), 'Material agregado'); } },
      h('div', { class: 'grid2' }, desc, cant), etapa, h('button', { type: 'submit' }, ic('mas'), 'Agregar material'));
  }
  const faltantes = o.materiales.filter(m => !m.disponible).length;
  const bloqueMateriales = (o.materiales.length || cambiaMateriales) ? h('div', { class: 'card stack b-materiales' },
    h('div', { class: 'fila entre' }, h('h2', { text: 'Materiales e insumos' }),
      o.materiales.length ? chip(faltantes ? 'pausada' : 'completada', faltantes ? `${faltantes} ${faltantes === 1 ? 'falta' : 'faltan'}` : 'Todo disponible') : null),
    o.materiales.length ? h('ul', { class: 'materiales' }, o.materiales.map(m => h('li', { class: m.disponible ? 'ok' : 'falta' },
      marcaMateriales ? h('input', { type: 'checkbox', checked: m.disponible, 'aria-label': `${m.descripcion} disponible`,
        onchange: (ev) => accion(() => api('PATCH', `/api/materiales/${m.id}`, { disponible: ev.target.checked }), ev.target.checked ? `${m.descripcion}: disponible` : `${m.descripcion}: marcado como faltante`) })
        : h('span', { class: 'marca-material', text: m.disponible ? '✓' : '!' }),
      h('div', {}, h('b', { text: m.descripcion }), m.cantidad ? ' · ' + m.cantidad : '',
        h('div', { class: 'muted', text: `${m.etapa ? 'Para: ' + m.etapa : 'Para iniciar la orden'} · ${m.disponible ? 'disponible' : 'falta'} · ${m.actualizado_por}` })),
      cambiaMateriales && etapaLibre(m.etapa_id) ? h('button', { class: 'quiet peligro icono', title: 'Quitar', 'aria-label': 'Quitar ' + m.descripcion,
        onclick: (ev) => accion(() => api('DELETE', `/api/materiales/${m.id}`), 'Material quitado', ev.currentTarget) }, ic('basura')) : null)))
      : h('p', { class: 'muted', text: 'Sin materiales registrados.' }),
    !cerrada && puede.crearOrden() && !puede.planificar() ? h('p', { class: 'muted', text: sinIniciar
      ? 'Coordinación confirma cuando cada material llega al taller.'
      : 'La producción ya comenzó: los materiales los ajusta coordinación.' }) : null,
    formMaterial) : null;

  // --- productos
  const editarProductos = editable && sinIniciar;
  const bloqueProductos = h('div', { class: 'card stack b-productos' }, h('div', { class: 'fila entre' }, h('h2', { text: 'Productos' }),
      h('span', { class: 'muted', text: `${o.cantidad_total} unidades` })),
    o.lineas.map(l => h('div', { class: 'producto' },
      h('div', { class: 'fila entre' }, h('b', { text: `${l.cantidad} × ${l.producto}` }),
        editarProductos ? h('div', { class: 'fila mini' },
          h('button', { class: 'quiet icono', title: 'Editar', 'aria-label': `Editar "${l.producto}"`, onclick: () => dialogoProducto(o.id, l) }, ic('editar')),
          o.lineas.length > 1 ? h('button', { class: 'quiet peligro icono', title: 'Quitar', 'aria-label': `Quitar "${l.producto}"`, onclick: async (ev) => { const b = ev.currentTarget; if (await confirmar('Quitar producto', `¿Quitar "${l.producto}" de la orden?`, 'Quitar')) accion(() => api('DELETE', `/api/lineas/${l.id}`), 'Producto quitado', b); } }, ic('basura')) : null) : null),
      Object.keys(l.especificaciones).length ? h('div', { class: 'specs' }, Object.entries(l.especificaciones).map(([k, v]) => h('span', { class: 'spec' }, h('b', { text: k + ': ' }), v))) : null)),
    editarProductos ? h('button', { onclick: () => dialogoProducto(o.id, null) }, ic('mas'), 'Agregar producto')
      : (editable ? h('p', { class: 'muted', text: 'La producción ya comenzó: los productos quedan fijos.' }) : null));

  // --- notas
  const textoNota = h('textarea', { id: 'nota-texto', maxlength: 500, placeholder: 'Ej.: el cliente pide entregar el viernes en la mañana', rows: 2 });
  const notas = h('div', { class: 'card stack b-notas' }, h('h2', { text: `Notas (${o.notas.length})` }),
    h('form', { class: 'stack', onsubmit: (ev) => { ev.preventDefault(); const t = textoNota.value.trim(); if (!t) return aviso('Escribe la nota', true);
      accion(() => api('POST', `/api/ordenes/${o.id}/notas`, { texto: t }), 'Nota publicada', ev.submitter); } },
      h('label', { for: 'nota-texto', class: 'oculto', text: 'Nueva nota' }), textoNota, h('button', { type: 'submit', class: 'publicar' }, ic('nota'), 'Publicar nota')),
    o.notas.length ? h('ol', { class: 'linea-tiempo' }, o.notas.map(n => h('li', {},
      h('time', { datetime: n.creada_en, text: fmtHora(n.creada_en) }), h('b', { text: n.autor }), ` · ${ROLES[n.rol_autor]}`,
      h('div', { class: 'nota', text: n.texto })))) : h('p', { class: 'muted', text: 'Sin notas. Úsalas para avisos entre áreas en vez de mensajes sueltos.' }));

  // --- incidencias: lo que reportó el operario y cómo se resolvió (como las notas, del más reciente al más antiguo)
  const productosOrden = o.lineas.map(l => `${l.cantidad} × ${l.producto}`).join(', ');
  const incidencias = h('div', { class: 'card stack b-incidencias' }, h('h2', { text: `Incidencias (${o.incidencias.length})` }),
    h('p', { class: 'muted', text: 'Cada problema que reportó un operario y cómo se resolvió. Coordinación las resuelve aquí o desde el aviso de WhatsApp.' }),
    o.incidencias.length ? h('ol', { class: 'linea-tiempo lista-incidencias' }, o.incidencias.map(i => h('li', { class: i.resuelta_en ? 'resuelta' : 'abierta' },
      h('time', { datetime: i.abierta_en, text: fmtHora(i.abierta_en) }),
      h('div', { class: 'fila entre' }, h('b', { text: `${i.actividad} · ${i.area}` }), chip(i.resuelta_en ? 'completada' : 'pausada', i.resuelta_en ? 'Resuelta' : 'Abierta')),
      h('div', { class: 'muted', text: `Reportó ${i.reporto} · ${productosOrden}` }),
      h('div', { class: 'nota', text: textoDetencion(i.categoria, i.motivo) }),
      lineaResolucion(i), botonResolver(i, o.codigo))))
      : h('p', { class: 'muted', text: 'Sin incidencias: ninguna etapa de esta orden se ha detenido.' }));

  // --- historial
  const tiempos = lineaTiempoEtapas(o);
  const historial = h('div', { class: 'card b-historial' }, h('h2', { text: 'Historial de avance' }),
    o.historial.length ? h('ol', { class: 'linea-tiempo' }, o.historial.map(ev => h('li', {},
      h('time', { datetime: ev.ocurrido_en, text: fmtHora(ev.ocurrido_en) }),
      h('b', { text: ev.actor }), ` cambió "${ev.actividad}" (${ev.area}) de ${ESTADOS_ETAPA[ev.estado_anterior].toLowerCase()} a ${ESTADOS_ETAPA[ev.estado_nuevo].toLowerCase()}`,
      ev.motivo ? h('div', { class: 'muted' }, 'Motivo: ', textoDetencion(ev.categoria, ev.motivo)) : null)))
      : h('p', { class: 'muted', text: 'Todavía no hay avances registrados.' }));

  const produccion = o.produccion.length ? h('div', { class: 'card b-produccion' }, h('h2', { text: 'Registro de producción' }),
    h('ol', { class: 'linea-tiempo' }, o.produccion.map(p => h('li', {},
      h('time', { datetime: p.ocurrido_en, text: fmtHora(p.ocurrido_en) }),
      h('b', { text: p.actor }), ` · ${p.actividad}: ${p.buenas} buenas`, p.merma ? `, ${p.merma} merma` : '',
      p.nota ? h('div', { class: 'muted' }, 'Nota: ', p.nota) : null)))) : null;

  const auditoria = o.auditoria.length ? h('details', { class: 'card b-auditoria' },
    h('summary', { text: `Registro de cambios administrativos (${o.auditoria.length})` }),
    h('ol', { class: 'linea-tiempo' }, o.auditoria.map(a => h('li', {},
      h('time', { text: fmtHora(a.ocurrido_en) }), h('b', { text: a.actor || 'Sistema' }), ' · ', ACCIONES[a.accion] || a.accion)))) : null;

  // --- cierre y acciones de la orden
  const entregar = async (ev) => {
    const b = ev.currentTarget;
    if (await confirmar('Registrar entrega', `¿Confirmas que ${o.codigo} fue entregada al cliente? La orden queda cerrada.`, 'Registrar entrega'))
      accion(() => api('POST', `/api/ordenes/${o.id}/cierre`, { cierre: 'entregada' }), `${o.codigo} entregada`, b);
  };
  const anular = async (ev) => {
    const b = ev.currentTarget;
    const motivo = await pedirTexto('Anular orden', '¿Por qué se anula?', { ayuda: 'La orden sale del tablero y de "Mi trabajo". No se puede deshacer.', textoBoton: 'Anular orden' });
    if (motivo) accion(() => api('POST', `/api/ordenes/${o.id}/cierre`, { cierre: 'anulada', motivo }), `${o.codigo} anulada`, b);
  };
  const accionesOrden = h('div', { class: 'fila' },
    h('a', { class: 'boton secundario', href: `#/orden/${o.id}/imprimir` }, ic('imprimir'), 'Hoja de trabajo'),
    editable ? h('button', { class: 'secundario', onclick: () => editarOrden(o) }, ic('editar'), 'Editar datos') : null,
    o.estado === 'completada' && puede.entregar() ? h('button', { class: 'primario', onclick: entregar }, ic('entrega'), 'Registrar entrega') : null,
    // Las acciones destructivas van en un menú aparte para no tocarlas por error.
    !cerrada && puede.anular() ? menuMas('Más acciones de la orden', [{ texto: 'Anular orden', icono: 'basura', peligro: true, accion: anular }]) : null);

  const bannerCierre = cerrada ? h('div', { class: 'card siguiente ' + o.estado },
    h('b', { text: o.estado === 'entregada' ? `Entregada el ${fmtHora(o.cerrada_en)}` : `Anulada el ${fmtHora(o.cerrada_en)}` }),
    `Registró ${o.cerrada_por}.`, o.motivo_cierre ? h('div', {}, 'Motivo: ', o.motivo_cierre) : null) : null;

  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {},
      h('div', { class: 'migas' }, h('a', { href: '#/tablero', class: 'volver' }, ic('atras'), 'Tablero'), o.tipo_trabajo ? ' · ' + o.tipo_trabajo : ''),
      h('h1', { text: o.codigo }),
      h('p', { class: 'sub' }, o.cliente ? h('b', { text: o.cliente + ' · ' }) : null, o.descripcion)),
      h('div', { class: 'stack derecha' },
        h('div', { class: 'fila' }, chipUrgente(o), chip(o.estado, ESTADOS[o.estado]), atrasada(o) ? chip('atrasada', 'Atrasada') : null,
          h('span', { class: 'muted', text: 'Compromiso ' + fmtFecha(o.fecha_compromiso) })),
        accionesOrden)),
    bannerCierre,
    !cerrada && o.estado !== 'completada' && o.actividad_actual ? h('div', { class: 'flujo' },
      h('div', { class: 'flujo-paso ahora est-' + o.estado }, h('small', { text: 'Ahora' }), h('b', { text: o.actividad_actual }),
        h('span', { text: `${o.area_actual} · ${o.responsable_actual || 'Sin responsable asignado'}` })),
      h('span', { class: 'flujo-flecha' }, ic('flecha')),
      h('div', { class: 'flujo-paso despues' }, h('small', { text: 'Después' }), h('b', { text: o.siguiente_actividad || 'Fin de la ruta' }),
        h('span', { text: o.siguiente_area || 'Es la última etapa' })),
      h('div', { class: 'flujo-avance' }, h('span', { text: `${o.completadas} de ${o.total} etapas` }),
        h('div', { class: 'avance' }, (() => { const b = h('div'); b.style.width = (o.total ? 100 * o.completadas / o.total : 0) + '%'; return b; })()))) : null,
    o.estado === 'completada' ? h('div', { class: 'card siguiente' }, h('b', { text: 'Producción terminada' }),
      puede.entregar() ? 'Todas las etapas están completas. Registra la entrega cuando el cliente retire.' : 'Todas las etapas están completas; queda por entregar.') : null,
    pestanas(o, faltantes, {
      trabajo: h('div', { class: 'cols' },
        h('div', { class: 'card b-ruta' },
          h('div', { class: 'fila entre' }, h('h2', { text: 'Ruta de etapas' }),
            puede.planificar() && !cerrada
              ? h('button', { type: 'button', class: editandoRuta ? 'primario mini-boton' : 'secundario mini-boton', 'aria-pressed': editandoRuta ? 'true' : 'false',
                  onclick: () => { editandoRuta = !editandoRuta; render(); } }, ic(editandoRuta ? 'check' : 'editar'), editandoRuta ? 'Listo' : 'Editar ruta')
              : h('span', { class: 'muted', text: `${o.completadas} de ${o.total} completadas` })),
          editandoRuta ? h('p', { class: 'muted ayuda-edicion', text: 'Asigna responsables, reordena o quita etapas pendientes. Las etapas iniciadas no se mueven.' }) : null,
          o.etapas.length ? h('ol', { class: 'ruta' }, itemsRuta) : h('p', { class: 'muted', text: 'La orden aún no tiene etapas. Usa "Editar ruta" para definirla.' }),
          agregar),
        bloqueDiseno),
      materiales: h('div', { class: 'cols' }, bloqueMateriales || h('div', { class: 'card vacio', text: 'Sin materiales registrados.' }), bloqueProductos),
      notas,
      incidencias,
      historial: h('div', { class: 'stack' }, tiempos, historial, produccion, auditoria),
    }));
}

/* Hoja de trabajo imprimible (N-05): acompaña al trabajo en el taller. El código QR abre la orden
 * en el sistema (con el estado al día); las columnas en blanco permiten anotar a mano si se cae la red. */
async function vistaHoja(id) {
  const o = await api('GET', `/api/ordenes/${id}`);
  const vigente = o.disenos[0];
  const lamina = vigente ? imagenesDe(vigente.archivos).find(f => !/^arte/i.test(f.nombre || '')) || imagenesDe(vigente.archivos)[0] : null;
  const dato = (etiqueta, valor) => h('div', { class: 'hoja-dato' }, h('small', { text: etiqueta }), h('b', { text: valor || '—' }));
  const tabla = (cabeceras, filas, clase = '') => h('table', { class: 'hoja-tabla ' + clase },
    h('thead', {}, h('tr', {}, cabeceras.map(c => h('th', { text: c })))), h('tbody', {}, filas));
  const diseno = o.estado_diseno === 'no_requerido' ? 'No requiere'
    : vigente ? `${DISENO[o.estado_diseno]} · versión ${vigente.version}` : DISENO[o.estado_diseno];
  return h('section', { class: 'hoja-pantalla' },
    h('div', { class: 'fila entre no-imprimir' },
      h('a', { href: `#/orden/${o.id}`, class: 'volver' }, ic('atras'), o.codigo),
      h('button', { type: 'button', class: 'primario', onclick: () => window.print() }, ic('imprimir'), 'Imprimir')),
    h('article', { class: 'hoja', 'aria-label': `Hoja de trabajo ${o.codigo}` },
      h('header', { class: 'hoja-cab' },
        h('div', {}, h('img', { class: 'hoja-logo', src: '/static/marca/kotoduo-claro.svg', alt: 'Kotoduo' }),
          h('p', { class: 'hoja-tipo', text: 'Hoja de trabajo' + (o.tipo_trabajo ? ' · ' + o.tipo_trabajo : '') }),
          h('h1', {}, o.codigo, o.prioridad === 'urgente' ? h('span', { class: 'hoja-urgente', text: 'URGENTE' }) : null),
          h('p', { class: 'hoja-desc', text: o.descripcion })),
        h('figure', { class: 'hoja-qr' }, h('img', { src: `/api/ordenes/${o.id}/qr.svg`, alt: `Código QR de ${o.codigo}` }),
          h('figcaption', { text: 'Escanea para ver el estado al día' }))),
      h('div', { class: 'hoja-datos' }, dato('Cliente', o.cliente), dato('Compromiso', fmtFecha(o.fecha_compromiso)),
        dato('Unidades', String(o.cantidad_total)), dato('Diseño', diseno)),
      h('h2', { text: 'Productos' }),
      tabla(['Cant.', 'Producto', 'Especificaciones'], o.lineas.map(l => h('tr', {}, h('td', { text: l.cantidad }), h('td', { text: l.producto }),
        h('td', { text: Object.entries(l.especificaciones).map(([k, v]) => `${k}: ${v}`).join(' · ') })))),
      h('h2', { text: 'Ruta de etapas' }),
      !o.etapas.length ? h('p', { class: 'hoja-vacia', text: 'Aún sin etapas: la ruta se define en el sistema antes de empezar.' }) :
      tabla(['#', 'Etapa', 'Área', 'Responsable', 'Estado hoy', 'Buenas', 'Merma', 'Visto bueno'], o.etapas.map((e, i) => h('tr', {},
        h('td', { text: i + 1 }), h('td', {}, h('b', { text: e.actividad }),
          // En pantallas angostas el área y el responsable van bajo la etapa (sus columnas se ocultan).
          h('small', { class: 'solo-angosta', text: [e.area, e.responsable].filter(Boolean).join(' · ') }),
          i && formaDe(e) !== 'secuencial' ? h('small', { text: e.en_paralelo ? 'en paralelo con la anterior' : 'empieza con unidades parciales' }) : null),
        h('td', { text: e.area }), h('td', { text: e.responsable || '' }), h('td', { text: ESTADOS_ETAPA[e.estado] }),
        h('td', { class: 'anotar', text: e.buenas || '' }), h('td', { class: 'anotar', text: e.merma || '' }), h('td', { class: 'anotar' }))), 'ruta'),
      h('div', { class: 'hoja-pie' },
        lamina ? h('figure', { class: 'hoja-diseno' }, h('img', { src: `/api/archivos/${lamina.id}`, alt: `Diseño de ${o.codigo}` }),
          h('figcaption', { text: `Diseño versión ${vigente.version}${vigente.revisado_por ? ' · revisó ' + vigente.revisado_por : ''}` })) : null,
        o.materiales.length ? h('div', {}, h('h2', { text: 'Materiales' }), h('ul', { class: 'hoja-materiales' }, o.materiales.map(m =>
          h('li', {}, h('span', { class: 'casilla', text: m.disponible ? '✓' : '' }), `${m.descripcion}${m.cantidad ? ' · ' + m.cantidad : ''}`, m.etapa ? h('small', { text: ' (para ' + m.etapa + ')' }) : null)))) : null),
      h('p', { class: 'hoja-impresa', text: `Impresa el ${fmtHora(new Date().toISOString())} por ${yo.nombre}. Lo vigente está en el sistema: escanea el código.` })));
}

/* Pestañas del detalle: cambian sin volver a consultar el servidor y recuerdan la elegida. */
function pestanas(o, faltantes, paneles) {
  const defs = [
    ['trabajo', 'Ruta y diseño', 'ruta', null],
    ['materiales', 'Materiales y productos', 'caja', faltantes ? { n: faltantes, tono: 'pausa' } : null],
    ['notas', 'Notas', 'nota', o.notas.length ? { n: o.notas.length } : null],
    ['incidencias', 'Incidencias', 'alerta', (() => { const abiertas = o.incidencias.filter(i => !i.resuelta_en).length;
      return abiertas ? { n: abiertas, tono: 'pausa' } : o.incidencias.length ? { n: o.incidencias.length } : null; })()],
    ['historial', 'Historial', 'reloj', null],
  ];
  const cont = h('div', { class: 'panel-pestanas' });
  const botones = defs.map(([clave, texto, icono, insignia]) => h('button', {
    type: 'button', role: 'tab', id: 'tab-' + clave, 'aria-controls': 'panel-' + clave, class: 'pestana',
    'aria-selected': pestanaOrden.nombre === clave ? 'true' : 'false', tabindex: pestanaOrden.nombre === clave ? 0 : -1,
    onclick: () => elegir(clave), onkeydown: (ev) => {
      const i = defs.findIndex(d => d[0] === clave);
      // Patrón de pestañas WAI-ARIA: flechas para moverse; Inicio y Fin para la primera y la última.
      const destino = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: defs.length - 1 }[ev.key];
      if (destino !== undefined) { ev.preventDefault(); const k = defs[(destino + defs.length) % defs.length][0]; elegir(k); $('#tab-' + k).focus(); }
    } }, ic(icono), h('span', { text: texto }), insignia ? h('span', { class: 'insignia' + (insignia.tono ? ' ' + insignia.tono : ''), text: insignia.n }) : null));
  const panelesEl = defs.map(([clave]) => {
    const p = h('div', { role: 'tabpanel', id: 'panel-' + clave, 'aria-labelledby': 'tab-' + clave, class: 'panel', hidden: pestanaOrden.nombre !== clave }, paneles[clave]);
    return p;
  });
  // La pestaña activa se marca con una píldora que se desliza (Motion); sin Motion, con CSS.
  const pildora = h('span', { class: 'pildora', 'aria-hidden': 'true' });
  const ubicar = (animar) => {
    const b = botones.find(x => x.getAttribute('aria-selected') === 'true');
    if (!b || !window.Motion || !pildora.isConnected) return;
    window.Motion.animate(pildora, { x: b.offsetLeft, width: b.offsetWidth + 'px' }, animar && !sinMovimiento() ? RESORTE : { duration: 0 });
  };
  function elegir(clave) {
    pestanaOrden.nombre = clave;
    botones.forEach(b => { const sel = b.id === 'tab-' + clave; b.setAttribute('aria-selected', sel); b.tabIndex = sel ? 0 : -1; });
    panelesEl.forEach(p => { p.hidden = p.id !== 'panel-' + clave; if (!p.hidden) { p.classList.remove('aparece'); void p.offsetWidth; p.classList.add('aparece'); } });
    ubicar(true);
  }
  cont.append(h('div', { class: 'pestanas', role: 'tablist', 'aria-label': 'Secciones de la orden' }, pildora, botones), ...panelesEl);
  requestAnimationFrame(() => ubicar(false));
  const alCambiarTamano = () => { if (!pildora.isConnected) return removeEventListener('resize', alCambiarTamano); ubicar(false); };
  addEventListener('resize', alCambiarTamano);
  return cont;
}

function editarOrden(o) {
  const cliente = h('input', { maxlength: 120, value: o.cliente || '' });
  const desc = h('textarea', { maxlength: 500, value: o.descripcion });
  const fecha = h('input', { type: 'date', value: o.fecha_compromiso || '' });
  const prioridad = h('select', {}, ['normal', 'urgente'].map(p => h('option', { value: p, text: p === 'urgente' ? 'Urgente' : 'Normal', selected: o.prioridad === p })));
  dialogoFormulario(`Editar ${o.codigo}`, [
    { id: 'e-cliente', etiqueta: 'Cliente', el: cliente }, { id: 'e-desc', etiqueta: 'Descripción', el: desc },
    { id: 'e-fecha', etiqueta: 'Fecha de compromiso', el: fecha }, { id: 'e-prioridad', etiqueta: 'Prioridad', el: prioridad }], 'Guardar', async () => {
    if (!desc.value.trim()) throw new Error('La descripción es obligatoria.');
    await api('PATCH', `/api/ordenes/${o.id}`, { cliente: cliente.value.trim() || null, descripcion: desc.value.trim(),
      fecha_compromiso: fecha.value || null, prioridad: prioridad.value });
    aviso('Orden actualizada');
  });
}

function editarEtapa(e, areas, primera = false) {
  const act = h('input', { maxlength: 120, value: e.actividad });
  const area = h('select', {}, areas.filter(a => a.activa || a.id === e.area_id).map(a => h('option', { value: a.id, text: a.nombre, selected: a.id === e.area_id })));
  const forma = selectForma(formaDe(e));
  const campos = [{ id: 'et-act', etiqueta: 'Actividad', el: act }, { id: 'et-area', etiqueta: 'Área', el: area }];
  // La primera etapa empieza con la orden; las demás pueden ir en paralelo o con traspaso parcial.
  if (!primera) campos.push({ id: 'et-forma', etiqueta: 'Empieza', el: forma });
  dialogoFormulario('Editar etapa', campos, 'Guardar', async () => {
    if (!act.value.trim()) throw new Error('Escribe la actividad.');
    await api('PATCH', `/api/etapas/${e.id}`, { actividad: act.value.trim(), area_id: Number(area.value), ...(primera ? {} : cuerpoForma(forma.value)) });
    aviso('Etapa actualizada');
  });
}

/* Alta o edición de un producto. Las especificaciones se escriben "dato: valor", una por línea. */
function dialogoProducto(ordenId, linea) {
  const producto = h('input', { maxlength: 120, value: linea?.producto || '' });
  const cantidad = h('input', { type: 'number', min: 1, max: 100000, inputmode: 'numeric', value: linea?.cantidad || 1 });
  const specs = h('textarea', { rows: 4, placeholder: 'talla: S a XL\ncolor: azul marino',
    value: linea ? Object.entries(linea.especificaciones).map(([k, v]) => `${k}: ${v}`).join('\n') : '' });
  dialogoFormulario(linea ? 'Editar producto' : 'Agregar producto', [
    { id: 'p-producto', etiqueta: 'Producto', el: producto }, { id: 'p-cantidad', etiqueta: 'Cantidad', el: cantidad },
    { id: 'p-specs', etiqueta: 'Especificaciones (una por línea, "dato: valor")', el: specs }], linea ? 'Guardar' : 'Agregar', async () => {
    const especificaciones = Object.fromEntries(specs.value.split('\n').map(l => l.split(':')).filter(p => p.length > 1 && p[0].trim())
      .map(([k, ...v]) => [k.trim().slice(0, 40), v.join(':').trim().slice(0, 200)]));
    const cuerpo = { producto: producto.value.trim(), cantidad: Number(cantidad.value), especificaciones };
    if (!cuerpo.producto || !(cuerpo.cantidad > 0)) throw new Error('Indica producto y una cantidad mayor que cero.');
    if (linea) await api('PATCH', `/api/lineas/${linea.id}`, cuerpo);
    else await api('POST', `/api/ordenes/${ordenId}/lineas`, cuerpo);
    aviso(linea ? 'Producto actualizado' : 'Producto agregado');
  });
}

// ------------------------------------------------------------------ indicadores de gestión
/* Gráficos SVG dibujados con DOM (sin librerías ni innerHTML). Cada uno trae su tabla de datos
 * (accesible y para quien no distingue colores), leyenda con texto y detalle al pasar el mouse o
 * al enfocarlo con el teclado. Los colores se validaron para daltonismo en modo claro y oscuro. */
let periodoIndicadores = 90;
const num = (v, dec = 0) => v === null || v === undefined ? '—' : Number(v).toLocaleString('es-CL', { minimumFractionDigits: dec, maximumFractionDigits: dec });
const horas = (v) => v >= 48 ? `${num(v / 24, 1)} días` : `${num(v, 1)} h`;

let tipGrafico;
function mostrarTip(ev, texto) {
  if (!tipGrafico) { tipGrafico = h('div', { class: 'tip-grafico', role: 'tooltip' }); document.body.append(tipGrafico); }
  tipGrafico.textContent = texto;
  const r = ev.currentTarget.getBoundingClientRect();
  const x = ev.clientX ?? (r.left + r.width / 2), y = ev.clientY ?? r.top;
  tipGrafico.style.left = Math.min(window.innerWidth - 12, Math.max(12, x)) + 'px';
  tipGrafico.style.top = (y - 10) + 'px';
  tipGrafico.classList.add('visible');
}
const ocultarTip = () => tipGrafico?.classList.remove('visible');
/* Marca interactiva: el área sensible es la marca más un margen (o toda la fila). */
function conTip(el, texto) {
  el.setAttribute('tabindex', '0');
  el.setAttribute('role', 'img');   // un g o rect del SVG no admite nombre sin rol (WCAG 4.1.2)
  el.setAttribute('aria-label', texto);
  el.addEventListener('pointermove', (ev) => mostrarTip(ev, texto));
  el.addEventListener('pointerleave', ocultarTip);
  el.addEventListener('focus', (ev) => mostrarTip(ev, texto));
  el.addEventListener('blur', ocultarTip);
  return el;
}
const leyenda = (series) => h('ul', { class: 'leyenda' }, series.map(([clase, texto]) =>
  h('li', {}, h('span', { class: 'serie-muestra ' + clase, 'aria-hidden': 'true' }), texto)));
const tablaDatos = (cabeceras, filas) => h('details', { class: 'datos-grafico' }, h('summary', { text: 'Ver tabla de datos' }),
  h('table', { class: 'tabla compacta' }, h('thead', {}, h('tr', {}, cabeceras.map(c => h('th', { text: c })))),
    h('tbody', {}, filas.map(f => h('tr', {}, f.map(c => h('td', { text: c })))))));
const tarjetaGrafico = (titulo, bajada, ...contenido) => h('article', { class: 'card grafico' },
  h('h2', { text: titulo }), h('p', { class: 'sub', text: bajada }), ...contenido);
const sinDatos = () => h('p', { class: 'muted vacio-grafico', text: 'Sin datos en este período.' });

/* Ancho interior de una tarjeta de la grilla .graficos (auto-fit, mínimo 460 px, separación 14 px), medido sobre
 * el área de contenido actual: el SVG se dibuja a ese ancho para que 1 unidad ≈ 1 px y el texto quede en 13 px
 * tanto a 320 px (sin encogerse) como en un portátil con una sola columna (sin agrandarse). */
function anchoGrafico() {
  const v = $('#vista'), cs = getComputedStyle(v);
  const contenido = v.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const cols = Math.max(1, Math.floor((contenido + 14) / (460 + 14)));
  const columna = (contenido - 14 * (cols - 1)) / cols;
  const relleno = window.innerWidth <= 860 ? 18 : 22;
  return Math.round(Math.min(720, Math.max(250, columna - 2 * relleno - 2)));
}

/* Barras horizontales apiladas: una fila por categoría, segmentos separados por 2 px. */
function barrasHorizontales(filas, series, { formato, total = true, etiqueta }) {
  // En el teléfono el gráfico se dibuja más angosto para que el texto conserve su tamaño legible.
  const ANCHO = anchoGrafico(), angosto = ANCHO < 420;
  const ETQ = ANCHO < 300 ? 104 : angosto ? 122 : 150, FILA = 34, ALTO_BARRA = 18;
  // Espacio a la derecha para el valor de la barra más larga (≈ 7,4 unidades por carácter a 13 px), sin salirse del gráfico.
  const largo = total ? Math.max(0, ...filas.map(f => formato(f).length)) : 0;
  const DER = Math.max(angosto ? 90 : 116, Math.ceil(largo * 7.4) + 12);
  const lim = ANCHO < 300 ? 13 : 17;
  const corta = (t) => angosto && t.length > lim ? t.slice(0, lim - 1) + '…' : t;
  const max = Math.max(...filas.map(f => series.reduce((a, [k]) => a + (f[k] || 0), 0)), 0.0001);
  const escala = (ANCHO - ETQ - DER) / max;
  const alto = filas.length * FILA + 8;
  const g = svg('svg', { viewBox: `0 0 ${ANCHO} ${alto}`, class: 'svg-grafico', role: 'img', 'aria-label': etiqueta });
  filas.forEach((f, i) => {
    const y = i * FILA + 4;
    const fila = svg('g', { class: 'fila-grafico' });
    fila.append(svg('text', { x: ETQ - 10, y: y + ALTO_BARRA / 2 + 1, class: 'eje-etq', 'text-anchor': 'end', 'dominant-baseline': 'middle' }, document.createTextNode(corta(f.etiqueta))));
    let x = ETQ;
    const visibles = series.filter(([k]) => f[k] > 0);
    visibles.forEach(([k, clase], j) => {
      const w = Math.max(2, f[k] * escala - (j < visibles.length - 1 ? 2 : 0));
      // Solo el último segmento lleva las puntas redondeadas (4 px), el inicio queda en la base.
      const ultimo = j === visibles.length - 1;
      fila.append(svg('path', { class: 'marca ' + clase, d: ultimo
        ? `M${x},${y}h${Math.max(0, w - 4)}a4,4 0 0 1 4,4v${ALTO_BARRA - 8}a4,4 0 0 1 -4,4h${-Math.max(0, w - 4)}z`
        : `M${x},${y}h${w}v${ALTO_BARRA}h${-w}z` }));
      x += w + 2;
    });
    if (total) fila.append(svg('text', { x: x + 6, y: y + ALTO_BARRA / 2 + 1, class: 'valor-etq', 'dominant-baseline': 'middle' }, document.createTextNode(formato(f))));
    fila.append(svg('rect', { x: 0, y: y - 6, width: ANCHO, height: FILA, class: 'zona' }));
    g.append(conTip(fila, `${f.etiqueta}: ${f.tip}`));
  });
  return g;
}

/* Columnas apiladas por semana (a tiempo abajo, atrasadas arriba). */
function columnasSemanas(semanas) {
  const ANCHO = anchoGrafico(), ALTO = 230, IZQ = 30, ABAJO = 26, ARRIBA = 14;
  // Eje con paso entero parejo (0, 2, 4, 6…): el tope se redondea al múltiplo siguiente del paso.
  const mayor = Math.max(...semanas.map(s => s.a_tiempo + s.atrasadas), 1);
  const pasoEje = Math.max(1, Math.ceil(mayor / 4)), max = pasoEje * Math.ceil(mayor / pasoEje);
  const paso = (ANCHO - IZQ) / semanas.length, w = Math.min(36, paso - 8);
  const ey = (v) => ALTO - ABAJO - v * (ALTO - ABAJO - ARRIBA) / max;
  const g = svg('svg', { viewBox: `0 0 ${ANCHO} ${ALTO}`, class: 'svg-grafico', role: 'img',
    'aria-label': 'Entregas por semana, a tiempo y atrasadas' });
  for (let v = 0; v <= max; v += pasoEje) {
    const y = ey(v);
    g.append(svg('line', { x1: IZQ, x2: ANCHO, y1: y, y2: y, class: 'grilla' }),
      svg('text', { x: IZQ - 8, y, class: 'eje-etq', 'text-anchor': 'end', 'dominant-baseline': 'middle' }, document.createTextNode(v)));
  }
  semanas.forEach((s, i) => {
    const x = IZQ + i * paso + (paso - w) / 2;
    const col = svg('g', { class: 'fila-grafico' });
    const yA = ey(s.a_tiempo), yT = ey(s.a_tiempo + s.atrasadas);
    const base = ALTO - ABAJO;
    if (s.a_tiempo) col.append(svg('path', { class: 'marca s-ok', d: s.atrasadas
      ? `M${x},${base}V${yA}h${w}V${base}z`
      : `M${x},${base}V${yA + 4}a4,4 0 0 1 4,-4h${w - 8}a4,4 0 0 1 4,4V${base}z` }));
    if (s.atrasadas) {
      const fondo = s.a_tiempo ? yA - 2 : base;
      col.append(svg('path', { class: 'marca s-alerta', d: `M${x},${fondo}V${yT + 4}a4,4 0 0 1 4,-4h${w - 8}a4,4 0 0 1 4,4V${fondo}z` }));
    }
    const fecha = new Date(s.semana + 'T12:00:00');
    if (i % Math.ceil(semanas.length / (ANCHO < 300 ? 4 : ANCHO < 400 ? 5 : 8)) === 0)
      col.append(svg('text', { x: x + w / 2, y: ALTO - 8, class: 'eje-etq', 'text-anchor': 'middle' },
        document.createTextNode(fecha.toLocaleDateString('es-CL', { day: 'numeric', month: 'short' }))));
    col.append(svg('rect', { x: IZQ + i * paso, y: ARRIBA, width: paso, height: ALTO - ARRIBA - ABAJO, class: 'zona' }));
    g.append(conTip(col, `Semana del ${fecha.toLocaleDateString('es-CL', { day: 'numeric', month: 'long' })}: ${s.a_tiempo} a tiempo, ${s.atrasadas} atrasadas`));
  });
  g.append(svg('line', { x1: IZQ, x2: ANCHO, y1: ALTO - ABAJO, y2: ALTO - ABAJO, class: 'eje' }));
  return g;
}

function cifra(titulo, valor, detalle, icono, dec = 0, sufijo = '') {
  return h('div', { class: 'cifra card' },
    h('span', { class: 'cifra-tit' }, ic(icono), titulo),
    h('b', {}, valor === null ? '—' : num(valor, dec), sufijo ? h('small', { text: sufijo }) : null),
    h('span', { class: 'cifra-det', text: detalle }));
}

async function vistaIndicadores() {
  if (!puede.verIndicadores()) throw new Error('Solo coordinación y administración ven los indicadores.');
  const d = await api('GET', `/api/indicadores?dias=${periodoIndicadores}`);
  const r = d.resumen;
  const periodo = (dias, texto) => h('button', { type: 'button', class: 'segmento', 'aria-pressed': periodoIndicadores === dias ? 'true' : 'false',
    onclick: () => { periodoIndicadores = dias; render(); } }, texto);

  const tiempos = d.por_area.map(a => ({ etiqueta: a.area, espera: a.espera_h, trabajo: a.trabajo_h, detenida: a.detenida_h,
    tip: `espera ${horas(a.espera_h)}, trabajo ${horas(a.trabajo_h)}, detenida ${horas(a.detenida_h)} (promedio de ${a.etapas} etapas)` }));
  const merma = d.merma.map(m => ({ etiqueta: m.area, tasa: m.tasa, merma: m.merma, buenas: m.buenas,
    tip: `${num(m.tasa, 1)} % de merma: ${num(m.merma)} unidades perdidas de ${num(m.buenas + m.merma)}` }));
  const det = d.detenciones.map(x => ({ etiqueta: CATEGORIAS[x.categoria] || x.categoria, horas: x.horas, veces: x.veces,
    tip: `${x.veces} ${x.veces === 1 ? 'detención' : 'detenciones'}, ${horas(x.horas)} en total` }));
  const cuello = d.por_area[0];

  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {},
      h('h1', { text: 'Indicadores del taller' }),
      h('p', { class: 'sub', text: 'Calculados con lo que el taller ya registra al trabajar: no hay que digitar nada más.' })),
      h('div', { class: 'fila' },
        h('div', { class: 'segmentado', role: 'group', 'aria-label': 'Período' },
          periodo(30, '30 días'), periodo(90, '90 días'), periodo(365, '12 meses')),
        h('a', { class: 'boton secundario', href: `/api/indicadores.csv?dias=${periodoIndicadores}`, download: '',
          title: 'Las mismas cifras en una planilla para Excel' }, ic('descargar'), 'Descargar planilla'))),
    h('div', { class: 'cifras' },
      cifra('Entregas a tiempo', r.cumplimiento, `${r.a_tiempo} de ${r.entregadas} órdenes entregadas`, 'entrega', 1, '%'),
      cifra('Del ingreso a la entrega', r.dias_promedio, 'días en promedio por orden', 'reloj', 1, 'días'),
      cifra('Merma', r.tasa_merma, `${num(r.unidades_merma)} de ${num(r.unidades_buenas + r.unidades_merma)} unidades`, 'alerta', 1, '%'),
      cifra('Detenciones', r.detenciones, r.anuladas ? `${r.anuladas} órdenes anuladas en el período` : 'etapas detenidas con motivo', 'pausa')),
    cuello ? h('div', { class: 'aviso info hallazgo' }, ic('grafico'), h('span', {},
      h('b', { text: `${cuello.area} es donde más se demora un trabajo: ` }),
      `${horas(cuello.espera_h + cuello.trabajo_h + cuello.detenida_h)} por etapa en promedio, de las que ${horas(cuello.espera_h)} son espera antes de comenzar.`)) : null,
    h('div', { class: 'graficos' },
      tarjetaGrafico('Dónde se demora el trabajo', 'Promedio por etapa terminada en cada área: espera antes de iniciar, trabajo y tiempo detenida.',
        tiempos.length ? [leyenda([['s-espera', 'Espera'], ['s-trabajo', 'Trabajo'], ['s-detenida', 'Detenida']]),
          barrasHorizontales(tiempos, [['espera', 's-espera'], ['trabajo', 's-trabajo'], ['detenida', 's-detenida']],
            { formato: (f) => horas(f.espera + f.trabajo + f.detenida), etiqueta: 'Tiempo promedio por área' }),
          tablaDatos(['Área', 'Espera (h)', 'Trabajo (h)', 'Detenida (h)', 'Etapas'], d.por_area.map(a => [a.area, num(a.espera_h, 1), num(a.trabajo_h, 1), num(a.detenida_h, 1), a.etapas]))] : sinDatos()),
      tarjetaGrafico('Entregas por semana', 'Órdenes entregadas, según si se cumplió la fecha comprometida.',
        d.entregas_semana.length ? [leyenda([['s-ok', 'A tiempo'], ['s-alerta', 'Atrasada']]), columnasSemanas(d.entregas_semana),
          tablaDatos(['Semana', 'A tiempo', 'Atrasadas'], d.entregas_semana.map(s => [fmtFecha(s.semana), s.a_tiempo, s.atrasadas]))] : sinDatos()),
      tarjetaGrafico('Merma por área', 'Porcentaje de unidades perdidas sobre lo producido.',
        merma.length ? [barrasHorizontales(merma, [['tasa', 's-trabajo']], { formato: (f) => `${num(f.tasa, 1)} % · ${num(f.merma)} u`, etiqueta: 'Merma por área' }),
          tablaDatos(['Área', 'Buenas', 'Merma', '% merma'], d.merma.map(m => [m.area, num(m.buenas), num(m.merma), num(m.tasa, 1) + ' %']))] : sinDatos()),
      tarjetaGrafico('Por qué se detiene el trabajo', 'Horas detenidas según la causa informada por el operario.',
        det.length ? [barrasHorizontales(det, [['horas', 's-trabajo']], { formato: (f) => `${horas(f.horas)} · ${f.veces} ${f.veces === 1 ? 'vez' : 'veces'}`, etiqueta: 'Horas detenidas por causa' }),
          tablaDatos(['Causa', 'Veces', 'Horas'], det.map(x => [x.etiqueta, x.veces, num(x.horas, 1)]))] : sinDatos())));
}

// ------------------------------------------------------------------ aviso de privacidad (Ley 21.719)
function vistaPrivacidad() {
  const bloque = (titulo, ...contenido) => h('section', { class: 'card stack' }, h('h2', { text: titulo }), ...contenido);
  const lista = (...items) => h('ul', { class: 'lista-texto' }, items.map(t => h('li', {}, t)));
  return h('section', { class: 'privacidad' },
    h('div', { class: 'encabezado' }, h('div', {},
      h('h1', { text: 'Aviso de privacidad' }),
      h('p', { class: 'sub', text: 'Qué datos personales guarda este sistema, para qué y cómo ejercer tus derechos (Ley 19.628 y Ley 21.719).' })),
      h('a', { class: 'boton', href: yo ? INICIO[yo.rol] : '#/acceso' }, ic('atras'), yo ? 'Volver' : 'Volver al ingreso')),
    bloque('Quién es responsable',
      h('p', { text: 'Kotoduo, taller de confección y publicidad de Temuco, es responsable de los datos que se registran en este sistema. Las solicitudes se dirigen a administración del taller.' })),
    bloque('Qué datos guardamos',
      lista(h('span', {}, h('b', { text: 'De tu cuenta: ' }), 'usuario, nombre, perfil y área. La contraseña se guarda solo como un resumen irreversible (Argon2id): nadie puede leerla.'),
        h('span', {}, h('b', { text: 'Del acceso: ' }), 'fecha, dirección IP y resultado de cada ingreso, para detectar intentos de acceso indebido.'),
        h('span', {}, h('b', { text: 'De tu trabajo: ' }), 'quién inició, detuvo o terminó cada etapa, la producción y merma registradas, las notas, los diseños revisados y las incidencias que resolviste, con tu comentario.'),
        h('span', {}, h('b', { text: 'Si activas los avisos por WhatsApp: ' }), 'tu número de teléfono, la fecha en que aceptaste y los avisos que se te enviaron. Es voluntario: sin tu aceptación no se guarda el número.'),
        h('span', {}, h('b', { text: 'De los clientes: ' }), 'solo el nombre de la entidad que encarga el trabajo. No se guardan RUT, teléfonos, direcciones ni montos.'))),
    bloque('Para qué los usamos',
      h('p', { text: 'Para organizar la producción, saber en qué etapa está cada trabajo y quién lo tiene, y proteger el acceso. El historial sirve para resolver problemas del flujo de trabajo; no se usa para vigilar a las personas ni para calcular remuneraciones.' }),
      h('p', { text: 'Tu número de WhatsApp se usa solo para avisarte de incidencias, diseños por revisar, órdenes atrasadas u órdenes listas, según tu perfil, y para recibir tu respuesta cuando marcas una incidencia como resuelta.' })),
    bloque('Cuánto tiempo',
      lista('Las sesiones vencen a las 10 horas y se eliminan.',
        'Los registros de ingreso se eliminan a los 30 días.',
        'El historial de cada orden se conserva mientras exista la orden, porque es la evidencia de cómo se fabricó.',
        'Las cuentas de quien deja la empresa se desactivan: no pueden ingresar y su historial se conserva.',
        'Los avisos enviados por WhatsApp se eliminan a los 90 días. Si dejas de recibirlos (campana → «Dejar de recibir»), tu número se borra de inmediato.')),
    bloque('Tus derechos',
      h('p', { text: 'Puedes pedir a administración:' }),
      lista(h('span', {}, h('b', { text: 'Acceso y portabilidad: ' }), 'una copia de todos tus datos en un archivo (Administración → "Sus datos").'),
        h('span', {}, h('b', { text: 'Rectificación: ' }), 'corregir tu nombre, perfil o área.'),
        h('span', {}, h('b', { text: 'Supresión, oposición y bloqueo: ' }), 'desactivar tu cuenta. Los registros de producción en que participaste se conservan, porque son necesarios para la trazabilidad de los trabajos.')),
      h('p', { text: 'Cada exportación de datos queda en la bitácora de auditoría. Si tu solicitud no es atendida, puedes reclamar ante la Agencia de Protección de Datos Personales.' })),
    bloque('Dónde se guardan',
      lista('Los datos se alojan en Amazon Web Services (AWS), en la región us-east-1 (Virginia del Norte, Estados Unidos): es una transferencia internacional de datos.',
        'AWS actúa como encargado del tratamiento: guarda y procesa los datos por cuenta del taller, según su acuerdo de tratamiento de datos.',
        'La base de datos, el disco del servidor y los respaldos están cifrados (AES-256).',
        'Los avisos por WhatsApp los envía Meta Platforms (WhatsApp Business), que también actúa como encargado y procesa el número y el texto del aviso fuera de Chile. Solo se le envía lo necesario: el número y el texto del aviso.')),
    bloque('Cómo se protegen',
      lista('Cada persona tiene su propia cuenta y solo ve y hace lo que su perfil permite.',
        'Los permisos se verifican en el servidor y otra vez en la base de datos.',
        'En producción, la conexión va cifrada (HTTPS) y la base de datos no es accesible desde fuera del servidor.',
        'Se respalda la base de datos todos los días.')));
}

/* Declaración de accesibilidad: nivel, cómo se evaluó, límites conocidos y cómo reportar una barrera. */
function vistaAccesibilidad() {
  const bloque = (titulo, ...contenido) => h('section', { class: 'card stack' }, h('h2', { text: titulo }), ...contenido);
  const lista = (...items) => h('ul', { class: 'lista-texto' }, items.map(t => h('li', {}, t)));
  const b = (t) => h('b', { text: t });
  return h('section', { class: 'privacidad' },
    h('div', { class: 'encabezado' }, h('div', {},
      h('h1', { text: 'Accesibilidad' }),
      h('p', { class: 'sub', text: 'Kotoduo se diseña para que todas las personas del taller puedan usarlo, también con lector de pantalla, solo con el teclado, con la pantalla ampliada o sin movimiento.' })),
      h('a', { class: 'boton', href: yo ? INICIO[yo.rol] : '#/acceso' }, ic('atras'), yo ? 'Volver' : 'Volver al ingreso')),
    bloque('Nivel de cumplimiento',
      h('p', {}, 'El objetivo es el nivel ', b('AA de las Pautas de Accesibilidad para el Contenido Web (WCAG) 2.2'), ' del W3C, en línea con la ',
        b('Ley 20.422'), ' sobre igualdad de oportunidades e inclusión social de personas con discapacidad.'),
      h('p', { text: 'Estado: cumple con las excepciones indicadas más abajo. Evaluado en la versión 1.3.0 (diciembre de 2026).' })),
    bloque('Qué puedes hacer',
      lista(h('span', {}, b('Usar solo el teclado: '), 'Tab avanza, Mayús+Tab retrocede, Enter y Espacio activan, Esc cierra los diálogos. El primer Tab muestra «Saltar al contenido». En el ingreso, «Iniciar sesión» abre la tarjeta con el cursor en «Usuario» y Esc la cierra.'),
        h('span', {}, b('Usar un lector de pantalla: '), 'cada pantalla tiene su título, los campos están etiquetados, los avisos y errores se anuncian solos y los gráficos tienen su tabla de datos.'),
        h('span', {}, b('Ampliar la pantalla: '), 'hasta 400 % o en un teléfono de 320 px de ancho, sin perder información.'),
        h('span', {}, b('Detener el movimiento: '), 'el botón «Pausar animación» del ingreso detiene en toda la app las animaciones (la K de fondo, la ruta de proceso y la cinta); en pausa, la tarjeta de ingreso aparece sin animación. Con «reducir movimiento» activado en el teléfono o computador, no se mueven desde el principio.'),
        h('span', {}, b('Elegir modo claro u oscuro: '), 'la app sigue la preferencia del sistema hasta que eliges con el botón «Modo oscuro» (en la barra, junto a la hora, o en «Mi cuenta»); tu elección se recuerda en este equipo y «Como el sistema» la deshace. Ambos modos cumplen el contraste mínimo.'),
        h('span', {}, b('Hora del taller: '), 'la hora de Temuco está siempre a la vista (en la barra, en el ingreso y en estas páginas); no se anuncia cada minuto para no interrumpir al lector de pantalla.'))),
    bloque('Cómo se evaluó',
      lista('Revisión automática con axe-core en cada pantalla y perfil, en escritorio y teléfono, en Chromium, Firefox y WebKit (el motor de Safari), en cada cambio del sistema.',
        'Recorrido completo solo con teclado: ingreso, tablero, orden, diálogos y pestañas.',
        'Contraste medido en modo claro y oscuro; tamaño mínimo de los botones (24 px); pantalla de 320 px sin desplazamiento horizontal.',
        'Revisión manual con lector de pantalla (NVDA u Orca) según la lista de docs/ACCESIBILIDAD.md.')),
    bloque('Límites conocidos',
      lista(h('span', {}, b('Vista 3D del producto: '), 'girar el modelo requiere arrastrar o usar las flechas; la misma información está en la imagen del diseño, que siempre se muestra junto al modelo.'),
        h('span', {}, b('Hoja de trabajo impresa: '), 'está pensada para el papel; su contenido es el mismo de la orden en pantalla, que es la versión accesible.'),
        h('span', {}, b('Imágenes de diseño: '), 'se describen por orden y versión; el detalle visual del arte depende del archivo que sube diseño.'))),
    bloque('Reportar una barrera',
      h('p', { text: 'Si algo no puedes leer, alcanzar o usar, avisa a administración del taller indicando la pantalla y qué intentabas hacer. Se registra como un problema de severidad alta según el plan de mantención y se responde en un máximo de 2 días hábiles; mientras tanto, coordinación te ayuda a completar la tarea.' })));
}

// ------------------------------------------------------------------ administración
/* Alta o edición de un tipo de trabajo con su ruta modelo: actividades en orden, área y cómo empieza cada una. */
function dialogoTipo(tipo, areas) {
  const activas = areas.filter(a => a.activa);
  const codigo = h('input', { maxlength: 20, placeholder: 'Ej.: SERIGRAFIA', autocapitalize: 'characters' });
  const nombre = h('input', { maxlength: 60, value: tipo?.nombre || '', placeholder: 'Ej.: Serigrafía textil' });
  const diseno = h('input', { type: 'checkbox', checked: tipo ? tipo.requiere_diseno : true });
  const lista = h('ol', { class: 'editor-ruta' });
  const renumerar = () => [...lista.children].forEach((li, i) => {
    li.querySelector('.paso').textContent = i + 1;
    const f = li.querySelector('select.forma'); f.disabled = i === 0; if (i === 0) f.value = 'secuencial';
    li.querySelector('.subir').disabled = i === 0; li.querySelector('.bajar').disabled = i === lista.children.length - 1;
  });
  const fila = (e = {}) => {
    const act = h('input', { maxlength: 120, value: e.actividad || '', placeholder: 'Actividad', 'aria-label': 'Actividad' });
    const area = h('select', { 'aria-label': 'Área' }, activas.map(a => h('option', { value: a.id, text: a.nombre, selected: a.id === e.area_id })));
    const forma = selectForma(formaDe(e), { class: 'forma', 'aria-label': 'Empieza' });
    const li = h('li', {}, h('span', { class: 'paso' }), h('div', { class: 'stack' }, act, h('div', { class: 'grid2' }, area, forma)),
      h('div', { class: 'fila mini' },
        h('button', { type: 'button', class: 'quiet icono subir', 'aria-label': 'Subir etapa', onclick: () => { li.previousElementSibling?.before(li); renumerar(); } }, ic('arriba')),
        h('button', { type: 'button', class: 'quiet icono bajar', 'aria-label': 'Bajar etapa', onclick: () => { li.nextElementSibling?.after(li); renumerar(); } }, ic('abajo')),
        h('button', { type: 'button', class: 'quiet peligro icono', 'aria-label': 'Quitar etapa', onclick: () => { if (lista.children.length > 1) { li.remove(); renumerar(); } } }, ic('basura'))));
    li._leer = () => ({ actividad: act.value.trim(), area_id: Number(area.value), ...cuerpoForma(forma.value) });
    lista.append(li);
  };
  (tipo?.etapas.length ? tipo.etapas : [{}]).forEach(fila);
  renumerar();
  const campos = [
    ...(tipo ? [] : [{ id: 'tt-codigo', etiqueta: 'Código (mayúsculas, sin espacios)', el: codigo }]),
    { id: 'tt-nombre', etiqueta: 'Nombre', el: nombre },
    { id: 'tt-diseno', el: h('label', { class: 'check' }, diseno, ' Requiere diseño aprobado antes de producir') },
    { id: 'tt-ruta', etiqueta: 'Ruta modelo', el: h('div', { class: 'stack' }, lista,
      h('button', { type: 'button', class: 'secundario', onclick: () => { fila(); renumerar(); lista.lastElementChild.querySelector('input').focus(); } }, ic('mas'), 'Agregar etapa')) },
  ];
  const d = dialogoFormulario(tipo ? `Ruta de ${tipo.nombre}` : 'Nuevo tipo de trabajo', campos, 'Guardar', async () => {
    const etapas = [...lista.children].map(li => li._leer());
    if (!nombre.value.trim()) throw new Error('Escribe el nombre del tipo de trabajo.');
    if (etapas.some(e => !e.actividad)) throw new Error('Cada etapa necesita su actividad.');
    const cuerpo = { nombre: nombre.value.trim(), requiere_diseno: diseno.checked, etapas };
    if (tipo) await api('PATCH', `/api/admin/tipos-trabajo/${tipo.id}`, cuerpo);
    else await api('POST', '/api/admin/tipos-trabajo', { codigo: codigo.value.trim(), ...cuerpo });
    aviso(tipo ? 'Ruta modelo actualizada; aplica a las órdenes nuevas' : 'Tipo de trabajo creado');
  });
  d.classList.add('ancho');
  d.addEventListener('close', () => d.classList.remove('ancho'), { once: true });
}

async function vistaAdmin() {
  if (!puede.administrar()) throw new Error('Solo administración accede a esta sección.');
  const [usuarios, areas, auditoria, tipos] = await Promise.all([api('GET', '/api/admin/usuarios'), api('GET', '/api/areas'),
    api('GET', '/api/admin/auditoria?limite=30'), api('GET', '/api/admin/tipos-trabajo')]);
  const opcionesArea = (sel) => [h('option', { value: '', text: 'Sin área' }), areas.filter(a => a.activa).map(a => h('option', { value: a.id, text: a.nombre, selected: a.id === sel }))];

  const filasUsuarios = usuarios.map(u => h('tr', {},
    h('td', { 'data-k': 'Persona', class: 'c-persona' }, h('b', { text: u.nombre }), h('small', { text: u.identificador })),
    h('td', { 'data-k': 'Perfil' }, h('select', { class: 'mini', 'aria-label': 'Perfil de ' + u.nombre, disabled: u.id === yo.id,
      onchange: (ev) => accion(() => api('PATCH', `/api/admin/usuarios/${u.id}`, { rol: ev.target.value }), 'Perfil actualizado; la persona debe ingresar de nuevo') },
      Object.entries(ROLES).map(([v, t]) => h('option', { value: v, text: t, selected: v === u.rol })))),
    h('td', { 'data-k': 'Área' }, h('select', { class: 'mini', 'aria-label': 'Área de ' + u.nombre,
      onchange: (ev) => accion(() => api('PATCH', `/api/admin/usuarios/${u.id}`, ev.target.value ? { area_id: Number(ev.target.value) } : { quitar_area: true }), 'Área actualizada') }, opcionesArea(u.area_id))),
    h('td', { 'data-k': 'Estado', class: 'c-estado' }, u.activo ? chip('completada', 'Activa') : chip('pausada', 'Desactivada')),
    h('td', { 'data-k': 'Acciones', class: 'c-acciones' }, h('div', { class: 'fila mini acciones-cuenta' },
      h('button', { class: 'quiet', onclick: async () => { const p = await pedirTexto('Asignar contraseña', `Nueva contraseña para ${u.nombre} (mínimo 10 caracteres)`, { max: 128, textoBoton: 'Asignar' }); if (p) accion(() => api('PATCH', `/api/admin/usuarios/${u.id}`, { password: p }), 'Contraseña asignada; se cerraron sus sesiones'); } }, ic('candado'), 'Contraseña'),
      h('a', { class: 'boton quiet', href: `/api/admin/usuarios/${u.id}/datos`, download: `datos-${u.identificador}.json`,
        title: 'Todos los datos personales de esta persona en un archivo (derecho de acceso, Ley 21.719)',
        onclick: () => setTimeout(render, 800) }, ic('descargar'), 'Sus datos'),
      u.id !== yo.id ? h('button', { class: 'quiet' + (u.activo ? ' peligro' : ''), text: u.activo ? 'Desactivar' : 'Activar',
        onclick: (ev) => accion(() => api('PATCH', `/api/admin/usuarios/${u.id}`, { activo: !u.activo }), u.activo ? 'Cuenta desactivada' : 'Cuenta activada', ev.currentTarget) }) : null))));

  const nu = { id: h('input', { maxlength: 40, placeholder: 'usuario', autocapitalize: 'none' }), nombre: h('input', { maxlength: 80 }),
    rol: h('select', {}, Object.entries(ROLES).map(([v, t]) => h('option', { value: v, text: t, selected: v === 'operacion' }))),
    area: h('select', {}, opcionesArea(null)), pw: h('input', { type: 'password', minlength: 10, maxlength: 128, autocomplete: 'new-password' }) };
  const errU = h('p', { class: 'error-campo', role: 'alert' });
  const formUsuario = h('form', { class: 'stack', onsubmit: async (ev) => { ev.preventDefault(); errU.textContent = '';
    try { await api('POST', '/api/admin/usuarios', { identificador: nu.id.value.trim(), nombre: nu.nombre.value.trim(), rol: nu.rol.value, area_id: nu.area.value ? Number(nu.area.value) : null, password: nu.pw.value });
      aviso('Cuenta creada'); render(); } catch (e) { errU.textContent = e.message; } } },
    h('h2', { text: 'Crear cuenta' }),
    h('div', { class: 'grid2' }, campo('Usuario', nu.id), campo('Nombre', nu.nombre)),
    h('div', { class: 'grid2' }, campo('Perfil', nu.rol), campo('Área habitual', nu.area)),
    campo('Contraseña inicial (mín. 10)', nu.pw), errU, h('button', { type: 'submit', class: 'primario', text: 'Crear cuenta' }));

  const na = { codigo: h('input', { maxlength: 20, placeholder: 'Ej.: SER', 'aria-label': 'Código del área' }), nombre: h('input', { maxlength: 60, placeholder: 'Ej.: Serigrafía', 'aria-label': 'Nombre del área' }) };
  const formArea = h('form', { class: 'stack', onsubmit: (ev) => { ev.preventDefault();
    accion(() => api('POST', '/api/admin/areas', { codigo: na.codigo.value.trim(), nombre: na.nombre.value.trim() }), 'Área creada'); } },
    h('h2', { text: 'Áreas' }),
    h('ul', { class: 'ruta lista-areas' }, areas.map(a => h('li', { class: a.activa ? '' : 'inactiva' }, h('span', { class: 'paso', text: a.codigo.slice(0, 2) }),
      h('div', { class: 'fila entre' }, h('span', {}, h('b', { text: a.nombre }), a.activa ? '' : ' (inactiva)'),
        h('button', { type: 'button', class: 'mini quiet', text: a.activa ? 'Desactivar' : 'Activar', onclick: () => accion(() => api('PATCH', `/api/admin/areas/${a.id}`, { activa: !a.activa }), 'Área actualizada') }))))),
    h('div', { class: 'grid2' }, campo('Código', na.codigo), campo('Nombre', na.nombre)),
    h('button', { type: 'submit' }, ic('mas'), 'Agregar área'));

  return h('section', {},
    h('div', { class: 'encabezado' }, h('div', {}, h('h1', { text: 'Cuentas, perfiles y áreas' }),
      h('p', { class: 'sub', text: 'Los cambios de perfil, estado o contraseña cierran las sesiones abiertas de esa persona.' }))),
    h('div', { class: 'card' }, h('table', { class: 'tabla cuentas' },
      h('thead', {}, h('tr', {}, ['Persona', 'Perfil', 'Área', 'Estado', 'Acciones'].map(t => h('th', { text: t })))), h('tbody', {}, filasUsuarios))),
    h('div', { class: 'cols' }, h('div', { class: 'card' }, formUsuario), h('div', { class: 'card' }, formArea)),
    h('div', { class: 'card stack tipos-trabajo' },
      h('div', { class: 'fila entre' }, h('div', {}, h('h2', { text: 'Tipos de trabajo y rutas modelo' }),
        h('p', { class: 'muted', text: 'Cada orden nueva copia la ruta de su tipo. Cambiarla no altera las órdenes ya creadas.' })),
        h('button', { type: 'button', class: 'secundario', onclick: () => dialogoTipo(null, areas) }, ic('mas'), 'Nuevo tipo')),
      h('ul', { class: 'lista-tipos' }, tipos.map(t => h('li', { class: t.activo ? '' : 'inactivo' },
        h('div', { class: 'fila entre' },
          h('div', { class: 'tipo-titulo' }, h('b', { text: t.nombre }), h('small', { text: `${t.codigo} · ${t.ordenes}\u00a0${t.ordenes === 1 ? 'orden' : 'órdenes'}` }),
            t.requiere_diseno ? null : chip('no_requerido', 'Sin diseño'), t.activo ? null : chip('pausada', 'Inactivo')),
          h('div', { class: 'fila mini acciones-tipo' },
            h('button', { type: 'button', class: 'quiet', onclick: () => dialogoTipo(t, areas) }, ic('editar'), 'Editar ruta'),
            h('button', { type: 'button', class: 'quiet' + (t.activo ? ' peligro' : ''), text: t.activo ? 'Desactivar' : 'Activar',
              onclick: (ev) => accion(() => api('PATCH', `/api/admin/tipos-trabajo/${t.id}`, { activo: !t.activo }), t.activo ? 'Tipo desactivado: ya no aparece al crear órdenes' : 'Tipo activado', ev.currentTarget) }))),
        h('ol', { class: 'vista-ruta' }, t.etapas.map((e, i) => h('li', { class: i && formaDe(e) !== 'secuencial' ? 'forma-' + formaDe(e) : '' },
          h('b', { text: e.actividad }), h('span', { text: e.area + (i && e.en_paralelo ? ' · en paralelo' : i && e.traspaso_parcial ? ' · traspaso parcial' : '') })))))))),
    h('details', { class: 'card' }, h('summary', { text: 'Bitácora de auditoría (últimos 30 eventos)' }),
      h('ol', { class: 'linea-tiempo' }, auditoria.map(a => h('li', {}, h('time', { text: fmtHora(a.ocurrido_en) }),
        h('b', { text: a.actor || 'Sistema' }), ` · ${ACCIONES[a.accion] || a.accion} · ${a.entidad} #${a.entidad_id ?? ''}`)))));
}
