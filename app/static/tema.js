// Tema claro u oscuro. Se carga sin defer en <head>, antes de la hoja de estilos, para que la primera
// pintura ya salga con el tema correcto (la CSP no permite scripts en línea).
// Por defecto se sigue la preferencia del sistema; si la persona elige un tema con el botón, esa
// elección se guarda en este equipo y manda sobre la del sistema hasta que elija «usar el del sistema».
(function () {
  'use strict';
  const CLAVE = 'kotoduo-tema';
  const COLOR = { claro: '#f1f4f5', oscuro: '#0b0d10' };
  const sistema = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  const avisos = new Set();

  function guardado() {
    try { const v = localStorage.getItem(CLAVE); return v === 'claro' || v === 'oscuro' ? v : null; } catch (e) { return null; }
  }
  const delSistema = () => (sistema && sistema.matches ? 'oscuro' : 'claro');
  const actual = () => document.documentElement.dataset.tema || delSistema();

  function aplicar() {
    const tema = guardado() || delSistema();
    const raiz = document.documentElement;
    raiz.dataset.tema = tema;
    raiz.style.colorScheme = tema === 'oscuro' ? 'dark' : 'light';
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', COLOR[tema]);
    avisos.forEach(f => { try { f(tema); } catch (e) { /* un oyente roto no detiene a los demás */ } });
  }

  // tema: 'claro' | 'oscuro' | null (null = volver a seguir al sistema).
  function elegir(tema) {
    try {
      if (tema === 'claro' || tema === 'oscuro') localStorage.setItem(CLAVE, tema);
      else localStorage.removeItem(CLAVE);
    } catch (e) { /* sin almacenamiento: el cambio dura hasta recargar */ }
    if (tema === 'claro' || tema === 'oscuro') {
      document.documentElement.dataset.tema = tema;
      document.documentElement.style.colorScheme = tema === 'oscuro' ? 'dark' : 'light';
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute('content', COLOR[tema]);
      avisos.forEach(f => { try { f(tema); } catch (e) { /* idem */ } });
    } else aplicar();
  }

  if (sistema) {
    const cambio = () => { if (!guardado()) aplicar(); };
    if (sistema.addEventListener) sistema.addEventListener('change', cambio); else if (sistema.addListener) sistema.addListener(cambio);
  }
  // Otra pestaña cambió el tema: se aplica aquí también.
  window.addEventListener('storage', e => { if (e.key === CLAVE) aplicar(); });

  window.kotoduoTema = {
    actual,
    elegido: guardado,          // 'claro' | 'oscuro' | null si sigue al sistema
    elegir,
    alCambiar: f => { avisos.add(f); return () => avisos.delete(f); },
  };
  aplicar();
})();
