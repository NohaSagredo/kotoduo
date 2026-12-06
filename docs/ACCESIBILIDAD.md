# Accesibilidad

Kotoduo apunta al **nivel AA de WCAG 2.2** (W3C, 2023) para que todas las personas del taller puedan
usarlo: con lector de pantalla, solo con teclado, con la pantalla ampliada, con baja visión o sin
movimiento. Marco normativo: **Ley 20.422** sobre igualdad de oportunidades e inclusión social de
personas con discapacidad. La app tiene una declaración pública en **#/accesibilidad**, enlazada desde
el ingreso y desde *Mi cuenta*.

## Auditoría inicial (v1.2.3, 04-12-2026)

axe-core 4.14.1 sobre 13 pantallas × 6 perfiles, en escritorio (1366 px), teléfono (390 px), 320 px y
modo oscuro, más un recorrido con teclado:

| Severidad | Hallazgo | Pantallas |
|---|---|---|
| Crítica | 6 campos sin etiqueta y 4 listas sin nombre (*Nueva orden*, *Administración*) | 4 |
| Grave | 41 controles cuyo nombre accesible no contiene el texto visible (logo, *Mi cuenta*, barra inferior) | 26 |
| Grave | 32 elementos con ARIA no permitido (bandera «Urgente», marcas de los gráficos) | 8 |
| Grave | 10 textos con contraste bajo («Ahora» en la ruta 4,43:1; hoja impresa 3,24:1) | 8 |
| Moderada | Títulos que saltan de h1 a h3 (mesa de diseño) | 2 |
| Manual | Sin «Saltar al contenido», título de pestaña fijo, foco sin mover al cambiar de vista, errores sin asociar al campo, cinta animada sin pausa, controles bajo 24 px, desborde a 320 px (2 px en Chromium, 298 px en Firefox), filas de tabla con foco sin rol | — |

Después de las correcciones de la versión 1.3.0: **0 incumplimientos** A/AA en 28 pantallas, en
Chromium, Firefox y WebKit (CP-ACC-01).

## Criterios, implementación y prueba

| Criterio WCAG 2.2 | Nivel | Implementación | Dónde | Prueba |
|---|---|---|---|---|
| 1.1.1 Contenido no textual | A | Imágenes de diseño con «OT · versión»; QR «Código QR de OT-…»; íconos decorativos `aria-hidden`; marcas de gráficos con `role="img"` y su valor; cada gráfico tiene su tabla de datos | `app.js` | CP-ACC-01, CP-E2E-15 |
| 1.3.1 Información y relaciones | A | Etiqueta asociada a cada campo (`campo()`), grupos con `aria-labelledby`, tablas con encabezados, títulos h1 → h2 → h3 sin saltos, pestañas con `tablist/tab/tabpanel` | `campo()`, vistas | CP-ACC-01 |
| 1.3.5 Propósito de los campos | AA | `autocomplete` en usuario y contraseñas | ingreso, *Mi cuenta*, cuentas | CP-ACC-01 |
| 1.4.1 Uso del color | A | Estados y urgencia con texto o ícono además del color | chips, bandera | Revisión |
| 1.4.3 Contraste mínimo | AA | Texto ≥ 4,5:1 en modo claro y oscuro; acento oscuro `--hilo-2` (5:1) para texto sobre fondo suave; hoja impresa en #b93810 (5,8:1) | `styles.css` | CP-ACC-01 |
| 1.4.4 y 1.4.10 Cambio de tamaño y reflujo | AA | Sin desplazamiento horizontal a 320 px (equivale a 400 % de zoom); franjas de indicadores y pestañas se desplazan dentro de su espacio (`minmax(0, 1fr)`) | `styles.css` | CP-ACC-03 |
| 1.4.11 Contraste de componentes | AA | Bordes de campos y anillo de foco medidos en ambos modos | `--anillo` | CP-ACC-01, CP-ACC-05 |
| 1.4.3 y 1.4.11 Contraste en modo claro y oscuro, a elección | AA | Sigue al sistema hasta que la persona elige con «Modo oscuro» (`aria-pressed`) o en *Mi cuenta*; la elección se recuerda y se aplica antes de pintar (`tema.js`); axe revisa ambos modos | `tema.js`, `botonTema()` | CP-E2E-27, CP-ACC-05 |
| 2.1.1 y 2.1.2 Teclado, sin trampas | A | Todo se alcanza con Tab; Enter/Espacio activan; las filas del tablero se abren por el enlace del código; diálogos nativos (`showModal`) se cierran con Esc; en el ingreso, «Iniciar sesión» (`aria-expanded`, `aria-controls`) abre la tarjeta y Esc o «Volver» la cierran | vistas, `dialogo()`, `desplegarIngreso()` | CP-ACC-02, CP-E2E-29 |
| 2.2.1 Tiempo ajustable | A | El aviso flotante no desaparece mientras el puntero o el foco están sobre él | `aviso()` | Revisión |
| 2.2.2 Pausar, detener, ocultar | A | Botón «Pausar animación» en el ingreso (detiene la K trazada, la ruta de proceso, la cinta y toda animación, y se recuerda; sigue disponible con la tarjeta abierta); el despliegue de la tarjeta dura menos de 2,5 s y, en pausa o con «reducir movimiento», la tarjeta aparece sin animación; pulso de «en proceso» limitado a < 5 s; «reducir movimiento» del sistema respetado | `botonPausarMovimiento()` | CP-ACC-03 |
| 2.3.1 Umbral de tres destellos | A | Nada destella; la K del ingreso es un trazo de bajo contraste que se dibuja una vez y la recorre una chispa lenta (un ciclo cada 9 s); la ruta de proceso cambia de etapa cada 2,6 s o más: sin patrones intensos ni parpadeos | `marcaK()`, `rutaProceso()` | CP-ACC-03, revisión |
| 2.4.1 Saltar bloques | A | «Saltar al contenido», primer elemento con foco | `index.html` | CP-ACC-02 |
| 2.4.2 Título de página | A | `document.title` = título de la vista + «· Kotoduo» | `render()` | CP-ACC-02 |
| 2.4.3 Orden del foco | A | Al cambiar de pantalla el foco va al h1; al cerrar un diálogo vuelve a quien lo abrió; la tarjeta de ingreso (`role="dialog"` con su título) lleva el foco a «Usuario», deja inerte el escenario y al cerrarse lo devuelve a «Iniciar sesión» | `render()`, `desplegarIngreso()` | CP-ACC-02, CP-E2E-29 |
| 2.4.6 Encabezados y etiquetas | AA | Títulos descriptivos por vista y sección | vistas | CP-ACC-01 |
| 2.4.7 Foco visible | AA | Anillo de foco en todo control (`:focus-visible`) | `styles.css` | CP-ACC-02 |
| 2.4.11 Foco no oculto | AA | `scroll-padding` del alto de la cabecera y la barra inferior | `styles.css` | Revisión |
| 2.5.3 Etiqueta en el nombre | A | El nombre accesible empieza con el texto visible («Cifras, indicadores»; «Paula Coordinación, mi cuenta de …») | barra, *Mi cuenta*, logo | CP-ACC-01 |
| 2.5.7 Movimientos de arrastre | AA | Subir diseño: botón «Subir» además de arrastrar; visor 3D: la imagen del diseño siempre visible | mesa de diseño, orden | CP-E2E-25 |
| 2.5.8 Tamaño del objetivo | AA | Controles ≥ 24 × 24 px (enlaces de tarjeta, «Volver», casillas) | `styles.css` | CP-ACC-03 |
| 3.1.1 Idioma | A | `<html lang="es">` | `index.html` | CP-ACC-01 |
| 3.3.1 y 3.3.3 Identificación de errores y sugerencia | A/AA | `marcarError()`: mensaje que dice cómo corregir, `aria-invalid` y `aria-describedby` en el campo, foco al campo | `marcarError()` | CP-E2E-10, CP-E2E-03 |
| 3.3.8 Autenticación accesible | AA | Ingreso sin pruebas cognitivas: `autocomplete` para el gestor de contraseñas, pegar permitido y **Mostrar contraseña** (`aria-pressed`); aviso de Bloq Mayús | ingreso | CP-ACC-01, revisión |
| 3.3.2 Etiquetas o instrucciones | A | Etiqueta visible en cada campo; formatos indicados («mínimo 10 caracteres») | formularios | CP-ACC-01 |
| 4.1.2 Nombre, función, valor | A | Roles nativos; `aria-pressed` en botones conmutables; `aria-selected` en pestañas; sin ARIA prohibido | vistas | CP-ACC-01 |
| 4.1.3 Mensajes de estado | AA | Confirmaciones en `role="status"` (sin interrumpir); errores en `role="alert"`; resultado de importación con `aria-live` | `aviso()`, `.error-campo` | CP-ACC-01 |

## Cómo se prueba

- **CP-ACC-01**: axe-core (`scripts/vendor/axe.min.js`, MPL-2.0, sin modificar) en cada pantalla y
  perfil, escritorio y teléfono (el ingreso, con la tarjeta cerrada y abierta). Se inyecta con `bypass_csp` solo en la prueba: la CSP de la app no cambia.
- **CP-ACC-02**: recorrido completo solo con teclado.
- **CP-ACC-03**: 320 px sin desborde, controles ≥ 24 px y pausa de la animación.
- **CP-ACC-04** (pytest, sin navegador): idioma, «Saltar al contenido» como primer elemento y zonas de anuncio en la página base.

Corren en la prueba E2E en **Chromium, Firefox y WebKit** en cada cambio (GitHub Actions): una
regresión de accesibilidad deja la versión en rojo y la actualización automática no la instala.

## Revisión con lector de pantalla (manual, ≈ 10 minutos)

Las herramientas automáticas detectan cerca de un tercio de los problemas posibles. Antes de cada
versión MENOR, una persona recorre la app con **NVDA** (Windows, gratuito) u **Orca** (Linux):

1. Ingreso: se anuncia «Saltar al contenido», el titular (encabezado nivel 1) y el botón «Iniciar sesión, contraído». Al activarlo se anuncia el diálogo «Ingreso al taller» y luego «Usuario, edición» y «Contraseña, edición protegida». Con una clave errónea se anuncia el error. Esc cierra el diálogo y el foco vuelve al botón.
2. Al ingresar se anuncia el título «Tablero de producción, encabezado nivel 1».
3. En el tablero, con la tecla H se recorren los títulos; con Tab se llega al código de cada orden («enlace, OT-2026-…»).
4. En una orden, las pestañas se anuncian como «pestaña, seleccionada, 1 de 4» y se cambian con las flechas.
5. *Registrar producción*: al confirmar sin explicar la merma se anuncia «Explica la causa de la merma» y el campo queda «no válido».
6. Al registrar, se anuncia la confirmación sin cortar la lectura.
7. *Mi cuenta*: el diálogo anuncia su título; Esc lo cierra y el foco vuelve al botón.
8. *Indicadores*: cada barra anuncia su valor; la tabla de datos se lee por filas y columnas.

Registrar el resultado (fecha, lector, navegador, observaciones) en `docs/REGISTRO_PRUEBAS.md`.

## Límites conocidos

- **Vista 3D**: girar el modelo requiere arrastrar o usar las flechas; la misma información está en la
  imagen del diseño, siempre visible junto al modelo.
- **Hoja de trabajo impresa**: pensada para el papel; la versión accesible es la orden en pantalla.
- **Imágenes de diseño**: se describen por orden y versión; el detalle del arte depende del archivo.
