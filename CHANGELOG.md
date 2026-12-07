# Novedades por versión

El proyecto usa versiones semánticas `MAYOR.MENOR.PARCHE`:
**MAYOR** cuando un cambio obliga a modificar datos o procedimientos existentes, **MENOR** cuando se agregan funciones compatibles y **PARCHE** para correcciones. La versión instalada se ve en `/api/salud` y en *Mi cuenta*.

## 1.8.0 · 2026-12-07

### Nuevo
- **Incidencias que se resuelven con un comentario** (migración 012).
  - Cada «Reportar problema» abre una incidencia. Coordinación y administración la marcan **resuelta** con un comentario obligatorio de cómo se resolvió; la etapa sigue detenida hasta que el operario la reanude (reanudar también la cierra).
  - Se ven en la pestaña **Incidencias** del detalle de la orden (como las notas: lo que reportó el operario, quién y cuándo, y cómo se resolvió) y en la tarjeta de **Mi trabajo** («Resuelta por …» con el comentario).
  - La campana deja de avisar una incidencia ya resuelta y tiene su botón «Marcar resuelta».
- **Avisos por WhatsApp** (Meta Cloud API, ADR 0002).
  - Eventos: incidencia (con botón «Marcar resuelta»), diseño por revisar, orden atrasada y orden lista. Cada uno llega a quien tiene la capacidad correspondiente.
  - El aviso de incidencia dice quién la reportó, el producto, la etapa, la hora y el motivo. Al presionar «Marcar resuelta», WhatsApp pide el comentario y la respuesta resuelve la incidencia.
  - Cada persona registra su número y acepta recibirlos desde la campana; puede dejar de recibirlos y su número se borra.
  - La base encola los avisos en la misma transacción del evento; un despachador los envía con reintentos (1, 5, 15 y 60 min). El webhook solo acepta envíos firmados por Meta.
  - Sin datos de Meta, la app usa el **simulador** (`#/whatsapp-simulador`, administración): muestra los avisos como llegarían y permite responder.
- **Nueva orden en cinco pasos** (Trabajo, Productos, Proceso y plazo, Materiales, Revisar): un paso por pantalla, cada paso se valida al avanzar, Enter avanza, «Atrás» conserva lo escrito y el paso **Revisar** muestra todo antes de registrar. Lo escrito queda como **borrador** en el equipo hasta registrar o cerrar sesión.

### Cambiado
- El aviso de privacidad informa el teléfono voluntario, a Meta como encargado y la conservación de 90 días de los avisos. La exportación de datos personales incluye el teléfono, los avisos enviados y las incidencias resueltas.
- Capacidad nueva `resolver_incidencias` (coordinación y administración).

### Corregido (antes de publicar)
- El despachador y el webhook consultaban la base dentro del bucle de eventos: si el pool estaba ocupado, la API entera dejaba de responder hasta 30 s. Ahora esas consultas corren en un hilo.
- En Safari, el primer clic en «Siguiente» después de escribir en un campo no avanzaba: el botón se redibujaba entre que se presionaba y se soltaba. Ahora solo cambia cuando cambia su texto.
- Al presionar «Siguiente» dos veces seguidas, el paso se salía 10 px de la pantalla mientras deslizaba.
- Los SVG de la marca recibían la política de seguridad de la página, que bloqueaba su propio `<style>`: en Safari el logo podía verse sin sus degradados. Ahora llevan una política propia (sus estilos internos, nada más).

### Pruebas
- **CP-WSP-01** a **CP-WSP-09**: aviso con quién, producto y hora; consentimiento; firma del webhook; botón → comentario → resuelta; cancelar, pendiente vencido y otro número; vistas; reintentos; demás eventos una sola vez; permisos y reanudación.
- **CP-E2E-31** (formulario paso a paso con borrador) y **CP-E2E-32** (incidencia por WhatsApp en el simulador). CP-ACC-01 revisa también el simulador.
- La E2E cierra las pestañas de cada caso al terminar: WebKit baja de más de 40 minutos a unos 5 en local. WebKit de Playwright en Linux a veces pierde la pestaña del caso siguiente (también con la 1.7.0); solo ante ese error el caso se repite, hasta dos veces, y la evidencia anota los intentos.

## 1.7.0 · 2026-12-06

Versión de arquitectura: el comportamiento para las personas es el mismo, pero cada regla vive en un solo lugar.
Decisión registrada en `docs/adr/0001-reglas-en-postgresql.md`; vocabulario en `GLOSSARY.md`.

### Cambiado
- **Qué se puede hacer con una etapa lo decide PostgreSQL** (migración 011).
  - `impedimento_etapa()` da la primera razón por la que una etapa no puede cambiar de estado. Con ella `cambiar_estado_etapa()` rechaza y `acciones_etapa()` avisa: la pantalla ofrece exactamente lo que la base acepta, con el mismo mensaje.
  - El detalle de la orden y *Mi trabajo* traen, por etapa, `disponible`, `bloqueo` (diseño sin aprobar o materiales faltantes) y `acciones`. La pantalla ya no repite reglas de rol, diseño ni materiales. `es_actual` pasa a llamarse `disponible`.
- **Los permisos por perfil viven en una tabla** (migración 010).
  - `capacidades_rol` es la matriz rol × capacidad; la leen las funciones de la base (`tiene_capacidad()`), la API (`requiere("crear_ordenes")`…) y la sesión, que ahora informa las capacidades.
  - La matriz es la misma de la 1.6.0. Cambiarla es una migración nueva y no cierra sesiones: tras un 403 la pantalla vuelve a leer las capacidades.
- **Un solo driver de Playwright** (`scripts/taller.py`): la E2E, las capturas y los scripts de la ES4 entran a Kotoduo con el mismo código.

### Corregido
- Al volver la conexión, la pantalla de ingreso se redibujaba: se cerraba la tarjeta y se borraba lo escrito. Al cerrar sesión, el ingreso se dibujaba dos veces.

### Pruebas
- **CP-ETA-01**: todas las etapas de la demostración × todas las personas × cada acción; lo ofrecido sin impedimento se acepta, lo ofrecido con impedimento se rechaza con el mismo mensaje y lo no ofrecido se rechaza. **CP-ETA-02** y **CP-ETA-03**: bloqueo por diseño y acciones según quién mira.
- **CP-AUZ-07** a **CP-AUZ-09**: copia explícita de la matriz rol × capacidad, capacidades en la sesión y ninguna capacidad mal escrita en el código.
- **CP-E2E-30**: lo escrito en el ingreso se mantiene al volver la conexión. El ensayo de la demo ya no necesita reintentos al ingresar.

## 1.6.0 · 2026-12-05

### Nuevo
- **«Iniciar sesión» despliega la tarjeta de ingreso**: la pantalla de ingreso se reorganiza para dar más impacto.
  - **Escenario:** el titular, el botón **«Iniciar sesión»** y la ruta de proceso quedan al centro; la K de fondo, a la derecha (en el teléfono, arriba).
  - **Animación:** al presionar el botón, el escenario se desvanece salvo la K; la K viaja al centro de la pantalla, se detiene y su rombo se abre hasta ser la tarjeta de ingreso, también centrada. Igual en computador y teléfono.
  - **Volver:** el botón «Volver» (×) o la tecla Esc cierran la tarjeta con la animación al revés y el foco vuelve a «Iniciar sesión».
  - **Accesibilidad:** la tarjeta es un diálogo con su título; al abrirse el foco va a «Usuario» y el escenario queda inerte; los controles del pie (pausar animación, modo oscuro) siguen disponibles. Con «reducir movimiento» o «Pausar animación», la tarjeta aparece sin animación.
  - **Código QR:** si se llega desde un QR sin sesión, la tarjeta ya está abierta.
  - **Acceso rápido** (solo en presentaciones): ahora va dentro de la tarjeta.
- Prueba nueva **CP-E2E-29** (la K llega al centro y la tarjeta queda centrada, en computador y teléfono) y caso **CP-MEJ-24**. CP-ACC-01 y CP-ACC-05 revisan también el ingreso con la tarjeta abierta; CP-ACC-02 recorre «Iniciar sesión» con teclado.

## 1.5.0 · 2026-12-05

### Nuevo
- **Ingreso «Taller de noche»**: rediseño de la pantalla de ingreso, elegido entre cuatro maquetas.
  - **Fondo:** la K del símbolo de Kotoduo se traza y una chispa la recorre con el color de la etapa en curso. En computador, la K y una luz tenue siguen al cursor.
  - **Ruta de proceso animada:** una orden de ejemplo recorre Ventas → Diseño → Bordado → Terminaciones → Despacho, con su contador de prendas.
  - **Piezas del pliego que se conservan:** cinta de servicios, marcas de corte, tarjeta troquelada con registro y franja de tres tintas, y barra de control de color.
  - **Texto:** el titular tiene su subrayado a mano alzada y se agrega «¿Olvidaste tu contraseña? Pídela a administración».
  - **Modos:** de noche es vidrio oscuro; de día, «papel de imprenta».
  - **Sin canvas:** reemplaza la trama de semitono dibujada en canvas.
- **Modo oscuro a elección**:
  - La app sigue el modo claro u oscuro del sistema hasta que la persona elige con el botón **«Modo oscuro»**.
  - El botón está en el pie del ingreso, en la barra junto a la hora y en la píldora de las páginas públicas. En el teléfono, el tema también se elige en *Mi cuenta*.
  - La elección se guarda en el equipo y manda sobre la del sistema. En *Mi cuenta*, «Como el sistema» la deshace.
  - El tema se aplica antes de la primera pintura con `static/tema.js`, sin abrir la CSP.
- **Reloj del taller en todas las pantallas**:
  - Muestra la hora de Temuco en formato de 24 h.
  - Ubicación según la pantalla:
    - **Computador:** en el menú lateral, con la fecha.
    - **Teléfono:** en la barra superior, junto a la campana.
    - **Ingreso:** en la píldora «Taller en línea».
    - **Privacidad y accesibilidad sin sesión:** en una píldora.
  - Un único temporizador, alineado al cambio de minuto, lo actualiza.
  - No se anuncia cada minuto a los lectores de pantalla.
  - No se imprime.

### Corregido
- **Subrayado a mano alzada**: en Chromium recientes se dibujaba cortado en dos tramos (`vector-effect` junto con `pathLength`). Ahora el grosor va en unidades del dibujo.
- La hora del ingreso salía en formato de 12 h («04:57 p. m.»).

### Pruebas
- **CP-MEJ-22 y CP-MEJ-23:** casos de pytest para el tema previo a la pintura y para el reloj en la estructura fija.
- **E2E CP-E2E-27:** la elección del tema manda y se recuerda.
- **E2E CP-E2E-28:** el reloj se ve en todas las pantallas y no se imprime.
- **E2E CP-ACC-05:** axe en modo oscuro.
- **CP-ACC-03:** ahora comprueba que la K y la ruta se detienen con «Pausar animación».

## 1.4.2 · 2026-12-04
### Operación (sin cambios en la aplicación)
- **`desplegar.sh demo-restablecer BORRAR-TODO`**: antes de una presentación deja la base de demostración como recién instalada (respaldo a S3, esquema recreado con las migraciones y demostración recargada). Exige la palabra de confirmación porque borra todos los datos.
- **Plan de mantención y piloto al día con AWS**: instalación automática de versiones, respaldos en S3 y RDS, alarmas de CloudWatch, gasto mensual y la comparación del piloto ejecutada en la EC2.
- Evidencia de seguridad renovada sobre esta versión: OWASP ZAP (0 fallos, 65 controles aprobados) y pip-audit (0 vulnerabilidades en 29 paquetes).

## 1.4.1 · 2026-12-04

### Corregido (auditoría visual ampliada: 51 casos × 4 anchos, con estados vacíos, sin conexión, errores y todos los diálogos)
- **Arte con fondo transparente** (p. ej. el grabado blanco de una placa de acrílico): era invisible sobre el fondo claro. Ahora se detecta al cargar y se muestra sobre un damero oscuro o claro según el arte, en la miniatura y en la vista en grande.
- **Miniaturas de diseño**: el arte se ve completo; un letrero ancho ya no se recorta.
- **Importar planilla**: selector de archivo propio; el texto del navegador («Sin archivos seleccionados») se cortaba en el teléfono. El nombre del archivo elegido se ve completo.
- **Hoja de trabajo de una orden sin etapas**: un aviso en vez de una tabla vacía con solo encabezados.
- **Editar ruta**: el texto de ayuda se montaba 3 px sobre el botón «Listo».
- **Aviso de privacidad (Ley 21.719)**: nueva sección «Dónde se guardan» que informa el alojamiento en AWS us-east-1 (Estados Unidos, transferencia internacional), AWS como encargado del tratamiento y el cifrado de base, disco y respaldos. `docs/DESPLIEGUE_AWS.md` ya lo daba por informado.
- **Títulos de sección con contador** («Sin diseño o con corrección pendiente 2»): el contador sigue a la última palabra en vez de quedar solo en otra línea.

## 1.4.0 · 2026-12-04

### Cambiado
- **El «pliego» del ingreso llega a toda la app**, quieto y de bajo contraste:
  - **Ceja con marca de registro** (⊕) sobre el título de cada pantalla: «Control de producción · vie 04 dic».
  - **Menú lateral** con la barra de control de color (cuatricromía y tintas de la marca) bajo el logo y una trama de semitono tenue al pie.
  - **Área de trabajo como pliego**: marcas de corte en las esquinas y trama de semitono fija en la esquina del fondo.
  - **Diálogos** con la franja tricolor (cian, azul, naranja) de la tarjeta de ingreso; en el teléfono, la cabecera termina en la misma franja.
  - Botones principales con el brillo de *Ingresar* al pasar el puntero (sin él con «reducir movimiento» o *Pausar animación*).
  - Nada de esto se imprime: la hoja de trabajo sale limpia.

### Corregido (auditoría visual: 24 pantallas y diálogos × 6 perfiles, a 1440, 1024, 390 y 320 px, claro y oscuro)
- **Portátil (861–1180 px)**: el menú lateral pasa a solo íconos (el nombre sigue disponible para lectores de pantalla y al pasar el puntero) y la tabla del tablero cabe sin desplazarse: responsable y motivo de detención en dos líneas, sin la flecha invisible de orden en cada encabezado.
- **Gráfico «Tiempo por etapa»**: la barra de trabajo heredaba el relleno de la tarjeta de *Mi trabajo* (mismo nombre de clase) y tapaba la duración.
- **Gráficos de indicadores**: se dibujan al ancho real de su tarjeta; el texto queda en 13 px a cualquier ancho (antes ≈ 8 px a 320 px y ≈ 21 px en portátil). El eje de entregas usa un paso parejo (0, 2, 4, 6).
- **Hoja de trabajo en el teléfono**: sin desborde de 200 px; el código de la orden no se parte, el área y el responsable van bajo cada etapa y «Visto bueno» queda solo en papel.
- **Tablero en el teléfono**: «Avance» junto a «Compromiso»; «Hoy y mañana» se apila con «…»; chips largos no invaden la celda vecina; la franja de indicadores ya no se pasa 2 px del borde.
- **Diálogos y botones**: *Mi cuenta* con dos acciones arriba y la principal ancha abajo; la última acción impar ocupa la fila completa; a 320 px las acciones van de a una y las de cada cuenta en dos filas.
- **Administración**: perfil y área legibles en portátil; nombre de área y «Desactivar» siempre alineados.
- Barra inferior a 320 px con nombres cortos («Cifras») sin cortes; ceja en una línea; campos con «…» cuando el texto de ejemplo no cabe.

## 1.3.2 · 2026-12-04

### Cambiado
- **Ingreso «pliego en calma», pensado para personas con epilepsia fotosensible.** La versión 1.3.1 no tenía destellos (WCAG 2.3.1), pero combinaba factores de riesgo conocidos: una trama densa de alto contraste en media pantalla, bordes rojo y cian saturados que se movían con el puntero y movimiento continuo desde el primer instante. Ahora la «k» se imprime **una sola vez** (≈ 1 s) en **azul tenue de bajo contraste** y queda quieta; el puntero solo agranda con suavidad los puntos cercanos. Se quitaron las planchas de color, el brillo que recorría la pantalla y el temblor de colores ante una clave errónea (se mantiene el aviso y el leve movimiento de la tarjeta). En reposo no se dibuja ningún cuadro.

## 1.3.1 · 2026-12-04

### Cambiado
- **Pantalla de ingreso rediseñada: «pliego de imprenta».** La pantalla es un pliego de producción: una «k» gigante impresa en trama de semitono (puntos) con dos planchas de color, cian y naranja, que en registro se suman en blanco. El puntero agranda los puntos cercanos y revela la trama del pliego; si se mueve rápido, las planchas salen de registro y vuelven con un resorte. Con una clave errónea se descalzan; al ingresar, la tinta se carga al 100 %. Alrededor: marcas de corte, marca de registro sobre la tarjeta, barra de control de color (cuatricromía y tintas de la marca) y la cinta de servicios como rótulo del pliego. Se dibuja en canvas a 60 cuadros por segundo sin GPU; con «reducir movimiento» o **Pausar animación** queda como imagen fija. Detrás del texto la trama pasa a un azul tenue para no restar legibilidad.
- Tarjeta de ingreso: **Mostrar contraseña** (con estado anunciado), aviso de **Bloq Mayús activado**, botón *Ingresar* con indicador de carga y hora del taller en la ceja.

### Corregido
- La animación del ingreso nunca arrancaba: se iniciaba antes de que la vista estuviera en la página. Ahora espera a estar en el documento y CP-ACC-03 comprueba que la trama se dibuja.

## 1.3.0 · 2026-12-04

### Nuevo
- **Accesibilidad WCAG 2.2 nivel AA** ([docs/ACCESIBILIDAD.md](docs/ACCESIBILIDAD.md)). La auditoría inicial con axe-core encontró 10 problemas críticos y 83 graves en 26 pantallas; ahora no hay incumplimientos A/AA en 28 pantallas, en Chromium, Firefox y WebKit.
  - **Saltar al contenido** como primer elemento del teclado; al cambiar de pantalla el foco va a su título y la pestaña del navegador dice dónde estás («OT-2026-0101 · Kotoduo»).
  - Cada campo con su etiqueta; los errores se anuncian, quedan ligados al campo que falla y lo marcan como no válido.
  - Los avisos de error se anuncian de inmediato y los de confirmación sin interrumpir; el aviso no desaparece mientras el puntero o el foco están sobre él.
  - **Pausar animación** en el ingreso: detiene el movimiento en toda la app y se recuerda en el equipo.
  - Nombres que coinciden con lo que se ve (útil también para el control por voz), contraste ≥ 4,5:1, controles de al menos 24 px y sin desplazamiento horizontal a 320 px.
  - En el tablero se entra a cada orden por el enlace de su código; las pestañas de la orden aceptan Inicio y Fin.
- **Declaración de accesibilidad** pública (`#/accesibilidad`), enlazada desde el ingreso y *Mi cuenta*: nivel, cómo se evaluó, límites conocidos y cómo reportar una barrera (Ley 20.422).
- Pruebas **CP-ACC-01** (axe-core en cada pantalla y perfil), **CP-ACC-02** (recorrido solo con teclado) y **CP-ACC-03** (320 px, tamaño de controles y pausa) en la E2E de los tres navegadores.

### Corregido
- En Firefox, a 320 px de ancho, la vista de una orden se salía 298 px hacia el lado (las pestañas ensanchaban la columna).
- **Indicadores: al abrir «Ver tabla de datos» la tarjeta se ensanchaba**, el gráfico crecía y tapaba la tarjeta vecina (la tabla heredaba el ancho mínimo de 960 px de la lista del tablero). Ahora la tabla cabe en su tarjeta con las unidades en el encabezado («Espera (h)»), los números alineados a la derecha y, en el teléfono, sigue siendo tabla con encabezados (antes se convertía en tarjetas sin ellos).
- En el teléfono, la etiqueta de la barra más larga («9,2 días · 13 veces») ya no sobresale del gráfico.
- «Saltar al contenido» legible también en modo oscuro.
- Barra inferior del teléfono: la etiqueta de la sección activa tenía contraste 4,43:1 (mínimo 4,5:1); solo WebKit lo detectaba. Ahora usa el naranja de texto.

## 1.2.3 · 2026-12-04

### Corregido
- **A veces, justo después de ingresar, la app volvía a la pantalla de ingreso** con los campos vacíos. El servidor respondía «sesión iniciada» antes de confirmar la sesión en la base de datos, y la consulta inmediata siguiente (los avisos) recibía «sesión terminada». Lo mismo podía mostrar por un instante el dato anterior después de una acción (p. ej., las unidades recién registradas). Ahora cada solicitud confirma su transacción antes de responder (`Depends(conexion, scope="function")`). Se reproducía en 5 de 60 ingresos en Chromium; con la corrección, 0 de 60. Era también la causa de las fallas intermitentes de la prueba E2E en GitHub Actions.
- Prueba de regresión CP-MEJ-21.

## 1.2.2 · 2026-12-04

### Seguridad
- **Materiales con permisos según el momento**: marcar un material como disponible (lo que desbloquea una etapa) lo hacen solo coordinación y administración. Ventas agrega o quita materiales únicamente mientras la orden no empieza producción, y siempre quedan como «falta». Nadie cambia los materiales de una etapa que ya comenzó (un material general pertenece a la primera etapa). Antes, ventas podía marcar, agregar o quitar materiales de una orden en producción.
- La cuenta de la aplicación ya no escribe directo en `materiales_orden`: lo hace con funciones de la base de datos que validan el perfil (`agregar_material`, `marcar_material`, `quitar_material`).
- Migración `009_permisos_materiales.sql` (instalaciones existentes: ver [docs/IMPLEMENTACION.md](docs/IMPLEMENTACION.md)).

### Nuevo
- **Acceso rápido para presentaciones** (`scripts/servidor_local.py --acceso-rapido`): el ingreso muestra una tarjeta por cuenta de demostración que entra con un toque. Apagado por defecto; no se usa con cuentas reales.
- **Kotoduo en AWS** ([docs/DESPLIEGUE_AWS.md](docs/DESPLIEGUE_AWS.md)): EC2 con la API y HTTPS de Let's Encrypt, RDS PostgreSQL 16 cifrada y sin acceso público, respaldos diarios en S3 con prueba de restauración semanal, IP fija y alarmas de CloudWatch. Todo se crea, actualiza, detiene y borra con `deploy/aws/desplegar.sh`, sin abrir el puerto 22.
- **Actualización automática en AWS**: el servidor instala solo las versiones publicadas con etiqueta y con la integración continua en verde, respalda antes de migrar y vuelve a la versión anterior si la nueva no responde.

### Corregido
- **Administración en el teléfono**: la barra inferior muestra las seis secciones (con nombres cortos «Cifras» y «Cuentas»; antes la sección actual quedaba fuera de la pantalla). Cada cuenta es una tarjeta compacta: nombre y estado arriba, perfil y área lado a lado, y las acciones en una fila pareja. Las rutas modelo se leen como un recorrido vertical sin trazos sueltos, las áreas largas no desplazan su botón, el formulario de áreas tiene etiquetas y ninguna tarjeta queda marcada después de tocarla.
- En el escritorio, las acciones de cada cuenta caben en una sola fila.

## 1.2.1 · 2026-12-04

### Mejorado
- **Subir el diseño es evidente**: botón **Subir diseño** en el encabezado de la mesa de diseño (se elige la orden), **Subir diseño** o **Subir nueva versión** en cada tarjeta, y **Agregar imagen** en las versiones por revisar (antes solo se podía desde la orden). La acción se llama «Subir» en toda la app.
- **Arrastrar y soltar**: el archivo se puede soltar en la zona del diálogo o directamente sobre la tarjeta de la orden, con vista previa antes de subirlo.

## 1.2.0 · 2026-12-04

### Nuevo
- **Hoja de trabajo imprimible con código QR**: acompaña al trabajo en el taller con los productos, la ruta, el diseño vigente, los materiales y columnas para anotar a mano. Al escanear el QR se abre la orden en el sistema (si no hay sesión abierta, primero pide ingresar y luego lleva a la orden).
- **Etapas en paralelo y traspaso parcial**: una etapa puede empezar junto con la anterior (p. ej., bordar mientras se preparan los parches) o con las primeras unidades que la anterior entrega, sin producir nunca más de lo recibido. Una etapa no se completa antes que las anteriores. Se configura al editar la ruta de una orden o la ruta modelo.
- **Tipos de trabajo y rutas modelo desde Administración**: crear tipos, ordenar sus etapas, elegir el área y cómo empieza cada una, y activarlos o desactivarlos. Las órdenes ya creadas conservan la ruta que copiaron.
- **Importación desde la planilla del taller** (ventas y coordinación): CSV de Excel con separador `;` o `,`, codificación de Windows o UTF-8 y fechas DD-MM-AAAA. Primero se revisa y se muestran los errores fila por fila; luego se importa todo o nada (hasta 500 órdenes). Plantilla descargable.
- **Avisos**: campana con lo nuevo para cada perfil (etapa disponible, diseño aprobado o por revisar, detenciones con su causa, órdenes listas para entregar). Con HTTPS y permiso, llegan como notificación del teléfono aunque la app esté cerrada. *Mi trabajo* y el tablero se actualizan solos.
- **App instalable** (service worker y manifiesto con íconos): se agrega a la pantalla de inicio del teléfono y abre aunque se corte la red, con un aviso de que los datos pueden no estar al día. Nunca guarda datos del taller en el teléfono.
- **HTTPS en la red local** con Caddy y su autoridad local (`scripts/https_local.sh <IP>`), listo para pasar a un dominio con Let's Encrypt cambiando dos variables.
- **Indicadores para Excel**: descarga CSV con las mismas cifras de la vista (separador `;`, coma decimal) y períodos con fecha de inicio y término.
- **Piloto en el taller**: protocolo de cuatro semanas, encuesta y `scripts/comparar_piloto.py`, que compara la línea base medida a mano con las cifras del sistema ([docs/PILOTO.md](docs/PILOTO.md)).

### Cambiado
- La app trata de **tú**, igual que la marca.
- **Interfaz más clara y atractiva**: el tablero muestra completas la etapa actual y la siguiente, y el avance como anillo (verde al terminar); las tarjetas de indicadores se tiñen según su tono y el cero se atenúa; en el teléfono los indicadores son una franja que se desliza. La campana se mueve cuando llega algo nuevo y cada aviso lleva un ícono según su tipo. Las rutas modelo se ven como un recorrido unido por la puntada de la marca. El ingreso en el teléfono muestra para qué sirve la app, y *Mi trabajo* deja el botón de actualizar como un ícono discreto.
- El taller recibe una **copia reducida** (1200 px) de las imágenes de diseño; el original en alta resolución queda para diseño, ventas, coordinación y administración.

### Seguridad
- Las imágenes de diseño se vuelven a codificar al subirlas: se eliminan el EXIF (ubicación GPS del teléfono, modelo), XMP y datos añadidos; se aplica la orientación y se rechazan imágenes de más de 40 megapíxeles (bombas de descompresión).
- El bloqueo por intentos fallidos se cuenta **por cuenta y equipo**: equivocarse a propósito con la cuenta de un compañero ya no le impide entrar desde su teléfono. Ante intentos desde muchos equipos se aplica una **demora creciente** (15 s, 30 s, 60 s…) en vez de un bloqueo.
- Detrás de Caddy, la IP real del cliente se toma solo del proxy de confianza; una cabecera `X-Forwarded-For` falsificada se ignora.
- CSP con `worker-src 'self'` y `manifest-src 'self'`.

### Mantención
- GitHub Actions actualizadas (fin del soporte de Node 20 en los *runners*); prueba E2E en **Chromium, Firefox y WebKit** en cada cambio.
- `httpx` → `httpx2` en las pruebas y uvicorn sin WebSockets: la suite corre con las advertencias de obsolescencia tratadas como error.
- Migración `008_mejoras_taller.sql` (instalaciones existentes: ver [docs/IMPLEMENTACION.md](docs/IMPLEMENTACION.md)).

### Pruebas
- 137 ejecuciones automatizadas (19 nuevas) y 24 pasos E2E (8 nuevos) en tres navegadores.

## 1.1.0 · 2026-12-03

### Nuevo
- **Indicadores del taller** (coordinación y administración): entregas a tiempo, días del ingreso a la entrega, merma, detenciones, y cuatro gráficos (dónde se demora el trabajo por área, entregas por semana, merma por área y causas de detención), cada uno con su tabla de datos y detalle al pasar el mouse o con el teclado. Período de 30 días, 90 días o 12 meses.
- **Aviso de privacidad** público (Ley 19.628 y Ley 21.719, vigente desde el 1 de diciembre de 2026), enlazado desde el ingreso y desde *Mi cuenta*.
- **Exportación de datos personales**: administración descarga en JSON todo lo que el sistema guarda de una persona (derecho de acceso y portabilidad). Queda en la bitácora.
- **Historial de demostración** (`database/demo/historico.sql`): 46 órdenes cerradas en las últimas 13 semanas, sintéticas y reproducibles, para probar los indicadores.
- **Mantención automatizada**: integración continua en GitHub (pruebas + construcción de la imagen Docker), Dependabot semanal, script de respaldo diario con verificación de restauración (`scripts/respaldo.sh`) y [plan de mantención](docs/PLAN_MANTENCION.md).
- Versión visible en `/api/salud` y en *Mi cuenta*.
- Identidad oficial de Kotoduo (logo, Montserrat y paleta de kotoduo.cl).

### Seguridad
- FastAPI 0.115.12 → 0.165.1 (Starlette 0.46.2 → 1.10.0): corrige 7 vulnerabilidades publicadas de Starlette detectadas con `pip-audit` (AUD-07).
- Cabeceras `Cross-Origin-Embedder-Policy` y `Cross-Origin-Resource-Policy`, recomendadas por el escaneo de OWASP ZAP (AUD-08).

### Corregido
- Una acción podía quedar sin terminar si la animación de la tarjeta se cruzaba con la animación de entrada (por ejemplo, al tomar un trabajo apenas abierta la pantalla): ahora toda animación tiene un plazo máximo (AUD-09).

### Pruebas
- 118 ejecuciones automatizadas (13 nuevas: indicadores, coherencia del historial y datos personales) y 16 pasos E2E (2 nuevos).

## 1.0.0 · 2026-11-27

Primera versión completa: órdenes con productos y tabla de tallas, rutas por tipo de trabajo, diseño versionado con imagen y aprobación obligatoria, materiales que habilitan el inicio, registro de producción y merma, detenciones clasificadas, notas entre áreas, toma de trabajo libre, entrega y anulación, tablero con indicadores y vista por área, vista 3D del diseño, administración de cuentas y bitácora. Seguridad por capas (Argon2id, sesiones de servidor, CSRF, CSP, mínimo privilegio en la base de datos) y 105 pruebas automatizadas más 14 recorridos E2E.
