# Manual de usuario · Kotoduo

Guía para las personas que usan Kotoduo en el taller, ordenada por perfil. Cada sección dice **qué ves**, **qué puedes hacer** y **cómo hacerlo**, con los nombres exactos de los botones.

> ¿Necesitas instalar, encender o respaldar el sistema? Eso está en el [Manual de uso del sistema](MANUAL_USO.md).

---

## 1. Conceptos básicos

| Término | Qué significa |
|---|---|
| **Orden de trabajo (OT)** | Un trabajo pedido por un cliente, por ejemplo "OT-2026-0101 · Poleras con escudo bordado". |
| **Producto** | Lo que se fabrica dentro de la orden, con su cantidad y especificaciones (color, medidas, tallas…). |
| **Ruta de etapas** | Los pasos que sigue la orden: preparar matriz → bordar → revisar calidad → embalar. Cada etapa tiene un **área** y un **responsable**. |
| **Cómo empieza una etapa** | Normalmente **cuando termina la anterior**. También puede ir **en paralelo** (empieza junto con la anterior) o con **traspaso parcial** (empieza apenas la anterior entrega las primeras unidades buenas). |
| **Etapa actual / siguiente** | La etapa que se está haciendo ahora y la que viene después. Kotoduo siempre muestra ambas. |
| **Diseño** | La imagen que hay que producir. Si el trabajo lo requiere, **no se puede iniciar la producción hasta que diseño lo apruebe**. |
| **Merma** | Unidades perdidas o defectuosas. Siempre se registra con una explicación. |
| **Prioridad urgente** | La orden aparece primero, marcada con una bandera roja. |

**Estados de una etapa y su color:**

| Estado | Color | Significa |
|---|---|---|
| Pendiente | gris | Aún no comienza. |
| En proceso | azul | Alguien la está haciendo. |
| Detenida | ámbar | Hay un problema que impide continuar. Se muestra el motivo. |
| Completada | verde | Terminada. |
| Atrasada / Urgente | rojo | Pasó la fecha de compromiso o es prioritaria. |

**Estados de una orden:** Sin planificar → Por iniciar → En proceso / Detenida → Lista para entregar → **Entregada** o **Anulada**. Una orden entregada o anulada ya no se puede modificar.

---

## 2. Ingresar, instalar la app y salir

<img src="capturas/01_acceso_movil.png" alt="Pantalla de ingreso con el botón Iniciar sesión" width="260"> <img src="capturas/01b_acceso_movil_tarjeta.png" alt="Tarjeta de ingreso abierta, con Usuario y Contraseña" width="260">

1. Abre en el navegador la dirección que te dio administración, por ejemplo `https://192.168.1.10`.
2. Toca **Iniciar sesión**. La K de Kotoduo va al centro de la pantalla y se abre en la tarjeta de ingreso.
3. Escribe tu **Usuario** y **Contraseña** y toca **Ingresar**. Para volver sin ingresar, toca **×** (o la tecla Esc).
4. Verás automáticamente la pantalla principal de tu perfil.

- **Instalar la app en el teléfono:** en Chrome (Android) toca **⋮ → Instalar app** o **Agregar a la pantalla de inicio**; en Safari (iPhone), **Compartir → Agregar a inicio**. Se abre como cualquier app, a pantalla completa.
- **Sin conexión:** si se corta el Wi-Fi, la app abre igual y muestra la franja "Sin conexión con el servidor del taller". Lo que ves puede no estar al día; cuando vuelve la red, se actualiza sola.
- **Si te equivocas 5 veces** con la contraseña desde el mismo teléfono, debes esperar 15 minutos. Si alguien se equivoca con tu cuenta desde otro equipo, tú igual puedes entrar desde el tuyo.
- **Tu sesión dura un turno** (10 horas). Si ves "Tu sesión terminó. Ingresa nuevamente.", vuelve a ingresar.
- **Cambiar tu contraseña:** toca tu nombre (abajo a la izquierda en el computador, o el círculo con tus iniciales arriba a la derecha en el teléfono) → **Mi cuenta** → **Cambiar contraseña**. La nueva debe tener al menos 10 caracteres. Al cambiarla se cierran tus otras sesiones abiertas.
- **Salir:** en **Mi cuenta** → **Cerrar sesión**. Hazlo siempre en equipos compartidos.
- **Hora del taller:** la hora de Temuco está siempre a la vista: en el ingreso («Taller en línea · 16:42»), en el menú lateral del computador (con la fecha) y en la barra superior del teléfono, junto a la campana.
- **Modo claro u oscuro:** la app usa el modo de tu teléfono o computador. Para cambiarlo, toca **Modo oscuro** (en el pie del ingreso o junto a la hora en el menú) o elige **Claro**, **Oscuro** o **Como el sistema** en **Mi cuenta**. Tu elección queda guardada en ese equipo.
- **Accesibilidad:** la app se puede usar solo con el teclado (el primer Tab muestra **Saltar al contenido**), con lector de pantalla, con la pantalla ampliada y en modo oscuro. El botón **Pausar animación** del ingreso detiene el movimiento en toda la app. El enlace **Accesibilidad** (en la tarjeta de ingreso, o en **Mi cuenta**) explica qué se puede hacer y cómo avisar si algo no se puede usar.
- **Tus datos personales:** el enlace **Aviso de privacidad** (en la tarjeta de ingreso, o en **Mi cuenta**) explica qué datos guarda el sistema, para qué, por cuánto tiempo y cómo pedir una copia o su corrección. En **Mi cuenta** también se ve la versión instalada.

<img src="capturas/21_acceso_escritorio_oscuro.png" alt="Ingreso en modo oscuro" width="420"> <img src="capturas/22_tablero_oscuro.png" alt="Tablero en modo oscuro, con la hora y el botón Modo oscuro en el menú" width="420">

### 2.1 Avisos

![Avisos](capturas/18_avisos.png)

La **campana** junto a tu nombre muestra cuántos avisos nuevos tienes. Al tocarla ves los de los últimos tres días; cada uno abre su orden.

| Perfil | Te avisa cuando… |
|---|---|
| Operación | una etapa tuya **queda disponible** para iniciar; se **aprueba el diseño** de un trabajo tuyo. |
| Coordinación | una etapa se **detiene** (con su causa); una orden queda **lista para entregar**. |
| Ventas | una orden queda **lista para entregar**. |
| Diseño | hay una versión de diseño **por revisar**. |
| Administración | detenciones, órdenes listas y diseños por revisar. |

Con la app abierta, los avisos se revisan cada minuto y **Mi trabajo** y el tablero se actualizan solos. Si entras por `https` y tocas **Recibir avisos aunque la app esté cerrada**, también llegan como notificación del teléfono.

**Avisos por WhatsApp.** En la misma ventana de la campana, la sección **WhatsApp** te permite recibirlos en tu teléfono:
1. Escribe tu número (por ejemplo `+56 9 1234 5678`; si es un celular chileno basta con `9 1234 5678`).
2. Marca la casilla **Acepto que Kotoduo use este número…** y toca **Recibir avisos por WhatsApp**.
3. Para dejar de recibirlos toca **Dejar de recibir**: tu número se borra de inmediato.

| Aviso por WhatsApp | Lo recibe |
|---|---|
| **Incidencia** en una etapa: orden, producto, etapa, quién la reportó, a qué hora y el motivo. Trae el botón **Marcar resuelta**. | Coordinación y administración |
| **Diseño por revisar**: orden, versión, quién la subió y a qué hora. | Diseño y administración |
| **Orden atrasada**: pasó su fecha de compromiso y cuántas etapas le faltan. | Coordinación y administración |
| **Orden lista** para entregar. | Quien entrega órdenes |

Cada aviso llega una sola vez por persona.

**Menú según el perfil:**

| Perfil | Mi trabajo | Tablero | Diseño | Nueva orden | Indicadores | Administración |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Operación | ✔ | ✔ | | | | |
| Diseño | | ✔ | ✔ | | | |
| Ventas | | ✔ | ✔ | ✔ | | |
| Coordinación | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Administración | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

En el teléfono el menú está en la barra inferior.

---

## 3. Operación (operarios del taller)

Tu pantalla es **Mi trabajo**: lo que te toca, en qué etapa está y qué sigue.

![Mi trabajo en el computador](capturas/12_operario_mi_trabajo_escritorio.png)

### 3.1 Lo que ves
- **Saludo y resumen:** "Tienes 1 trabajo para hacer ahora".
- **Tarjeta del trabajo actual:**
  - la **imagen del diseño aprobado**, para que sepas exactamente qué producir, con el botón **Ver en 3D** (ver 7.4);
  - el código, el cliente y la actividad;
  - si la etapa va **en paralelo** o **empieza con unidades parciales**, y cuántas unidades has recibido de la etapa anterior;
  - el avance de producción ("35 de 60 buenas", y la merma);
  - el recuadro **Después de esta etapa**, con la actividad y el área a la que pasa el trabajo cuando termines;
  - la fecha de compromiso y la cantidad de notas;
  - las etiquetas **Urgente**, **En proceso** o **Detenida**.
- **Próximas:** etapas tuyas que todavía no se pueden iniciar.
- **En mi área sin responsable:** trabajos de tu área que nadie ha tomado.

<p>
<img src="capturas/02_operario_mi_trabajo_movil.png" alt="Mi trabajo en el teléfono" width="260">
<img src="capturas/03_operario_detenida_movil.png" alt="Trabajo detenido" width="260">
</p>

### 3.2 Iniciar una etapa
Toca **Iniciar etapa**. El botón aparece **deshabilitado, con la explicación**, cuando:
- "El diseño de esta orden aún no está aprobado; no se puede iniciar.";
- faltan materiales (se indica cuáles);
- "Existen etapas anteriores sin completar.";
- "La etapa anterior aún no entrega unidades." (etapas con traspaso parcial).

### 3.3 Registrar producción (unidades buenas y merma)

![Registrar producción](capturas/10_registrar_produccion_movil.png)

1. Toca **Registrar producción**.
2. En **Unidades buenas** usa los botones **+1**, **+10** y **−1**, o escribe el número.
3. Si hubo pérdidas, anótalas en **Merma (unidades perdidas)** y escribe la **Explicación de la merma**. Es obligatoria cuando hay merma.
4. Toca **Registrar**.

Puedes registrar varias veces durante el turno; se van sumando. El sistema no deja superar la cantidad total de la orden ni, con traspaso parcial, las unidades que ya te entregó la etapa anterior.

### 3.4 Completar la etapa
Cuando termines, toca **Completar etapa**. Kotoduo te confirma la actividad y el área siguientes, y la persona responsable de esa etapa recibe un aviso. Una etapa en paralelo o con traspaso parcial se completa después de que terminen las anteriores.

### 3.5 Reportar un problema (detener la etapa)
Si algo te impide continuar:
1. Toca **Reportar problema**.
2. Elige el tipo: **Falta de insumos**, **Falla de máquina**, **Duda o error de diseño**, **Falta de personal**, **Problema de calidad** u **Otro**.
3. Escribe **¿Qué impide continuar?**, por ejemplo "falta tinta negra; se pidió al proveedor".
4. Toca **Detener etapa**.

Cada problema reportado abre una **incidencia**. Coordinación recibe el aviso de inmediato (en la campana y, si lo activó, por WhatsApp), con el motivo, quién lo reportó y la hora.

Cuando coordinación la marca resuelta, tu tarjeta muestra **«Resuelta por … por WhatsApp» (o «desde Kotoduo»)** con el comentario de cómo se resolvió. La etapa sigue detenida: toca **Reanudar etapa** para continuar. Si la reanudas antes, la incidencia se cierra sola.

El enlace **N incidencias** de la tarjeta abre la pestaña **Incidencias** de la orden.

### 3.6 Tomar un trabajo libre
En **En mi área sin responsable** aparecen etapas de tu área que nadie tiene asignadas. Si puedes hacerlo, toca **Tomar este trabajo**: queda a tu nombre. Si otra persona lo tomó un segundo antes, el sistema te avisa.

### 3.7 Ver el detalle, la hoja de trabajo y dejar notas
Toca el código de la orden para ver su detalle (sección 5). Si el trabajo tiene **hoja impresa**, escanea su **código QR** con la cámara del teléfono: se abre la orden al día (si no habías ingresado, primero te pide tu usuario y luego te lleva a ella). En la pestaña **Notas** puedes dejar avisos para otras áreas, por ejemplo "Cambié la aguja 3; la bordadora quedó funcionando bien."

---

## 4. Coordinación (encargada de producción)

### 4.1 Tablero de producción

![Tablero de producción](capturas/04_coordinacion_tablero.png)

- **Indicadores:** En proceso · Detenidas · Por iniciar · Diseño por resolver · Atrasadas · Urgentes · Listas para entregar. **Al tocar un indicador, el tablero se filtra** para mostrar exactamente esas órdenes.
- **Hoy y mañana:** franja con lo que vence hoy o mañana, y lo ya vencido.
- **Filtros:** **Buscar** (código, cliente o descripción), **Estado**, **Área actual** y **Diseño**.
- **Vista Lista:** una fila por orden, con la etapa actual → siguiente, el responsable (iniciales), el diseño, el compromiso y el avance. Toca el título de una columna para ordenar por ella. Se muestran 25 órdenes por página. Las urgentes van primero, con una franja roja.
- **Vista Por área (Kanban):** una columna por área productiva, con cuántas órdenes tiene y cuántas están detenidas. Sirve para ver dónde se acumula el trabajo.

![Vista por área](capturas/11_tablero_por_area.png)

### 4.2 Planificar la ruta y asignar responsables
1. Abre la orden y, en la pestaña **Ruta y diseño**, toca **Editar ruta**.
2. Para cada etapa puedes:
   - elegir el **Responsable** (personas de operación o coordinación);
   - **Subir** o **Bajar** la etapa para cambiar el orden;
   - **Editar etapa**: actividad, área y **Empieza**: *Cuando termina la anterior*, *Junto con la anterior (en paralelo)* o *Con las primeras unidades de la anterior*;
   - **Quitar etapa**.
3. Para agregar un paso, usa **Agregar etapa al final** (también eliges cómo empieza).
4. Toca **Listo** para salir del modo edición.

Una etapa ya iniciada no se puede quitar, mover, cambiar de área ni de forma de empezar.

**Ejemplos:** bordar las poleras mientras otra persona prepara los parches → la segunda etapa **en paralelo**. Planchar las primeras 20 camisetas mientras se siguen sublimando las demás → planchado con **traspaso parcial**.

### 4.3 Hoja de trabajo con QR

![Hoja de trabajo](capturas/17_hoja_trabajo.png)

En el detalle de la orden, **Hoja de trabajo** muestra una hoja lista para imprimir (A4) con el código QR, los datos de la orden, los productos, la ruta con columnas para anotar unidades y visto bueno, el diseño vigente y los materiales. Toca **Imprimir**. La hoja acompaña al trabajo por el taller; lo vigente siempre está en el sistema, al que se llega escaneando el QR.

### 4.4 Materiales e insumos
En la pestaña **Materiales y productos**:
- **Agregar material:** escribe el material, la cantidad (por ejemplo "2 conos") y, si quieres, **Se necesita para**: la etapa que lo requiere.
- Marca la casilla cuando el material esté **disponible** en el taller. Mientras falte, **la etapa que lo necesita no se puede iniciar** y la orden muestra "N faltan". Solo coordinación y administración marcan esta casilla.
- Puedes agregar o quitar materiales de una etapa que todavía no comienza. Los de una etapa iniciada quedan fijos (un material «para iniciar la orden» pertenece a la primera etapa).

### 4.5 Atender detenciones
Te llega un aviso en la campana y, si lo activaste, por WhatsApp. También puedes tocar el indicador **Detenidas**: cada orden muestra el tipo, el motivo y desde cuándo está detenida.

Cuando el problema esté resuelto, márcalo con un **comentario de cómo se resolvió** (es obligatorio; el operario lo verá en su tarjeta):
- **Desde Kotoduo:** toca **Marcar resuelta** en la campana, en la tarjeta de Mi trabajo o en la pestaña **Incidencias** de la orden, escribe **¿Cómo se resolvió?** y confirma.
- **Desde WhatsApp:** toca **Marcar resuelta** en el aviso. WhatsApp te pide el comentario: escríbelo en un mensaje y llega la confirmación. Si te arrepientes, responde **cancelar**. Tienes 30 minutos para escribirlo.

Si otra persona ya la resolvió, se te informa quién y con qué comentario. Resolver la incidencia no reanuda la etapa: eso lo hace el operario (o tú desde el detalle).

### 4.6 Entregar o anular una orden
- **Entregar:** cuando todas las etapas están completadas, la orden aparece en **Listas para entregar** (y llega un aviso). Abre la orden y toca **Registrar entrega**.
- **Anular:** en el detalle, toca **⋯** (Más acciones de la orden) → **Anular orden**, escribe **¿Por qué se anula?** y confirma.

En ambos casos la orden sale del tablero y de "Mi trabajo". **No se puede deshacer:** la orden queda guardada para consulta, pero ya no admite cambios.

### 4.7 Mi trabajo
Coordinación también puede ejecutar etapas y registrar producción desde **Mi trabajo**, igual que operación.

### 4.8 Indicadores del taller

![Indicadores](capturas/14_indicadores.png)

Menú **Indicadores** (coordinación y administración). Se calculan solos con lo que el taller registra al trabajar; elige el período arriba a la derecha (**30 días**, **90 días** o **12 meses**).

| Qué muestra | Para qué sirve |
|---|---|
| **Entregas a tiempo** (%), **Del ingreso a la entrega** (días), **Merma** (%) y **Detenciones** | Ver de un vistazo si se cumple al cliente y cuánto se pierde. |
| Aviso **"… es donde más se demora un trabajo"** | El área que más tiempo suma por etapa: el primer lugar donde mirar. |
| **Dónde se demora el trabajo** | Por área: **Espera** (desde que la etapa queda disponible hasta que alguien la inicia), **Trabajo** y **Detenida**. Mucha espera indica falta de personas o de prioridad en esa área. |
| **Entregas por semana** | Órdenes entregadas a tiempo y atrasadas cada semana. |
| **Merma por área** | Porcentaje de unidades perdidas y cuántas. |
| **Por qué se detiene el trabajo** | Horas detenidas y veces, según la causa que informó el operario. |

Pasa el mouse (o el foco del teclado) sobre una barra para ver el detalle. **Ver tabla de datos**, bajo cada gráfico, muestra las mismas cifras en una tabla. **Descargar planilla** baja las mismas cifras del período en un archivo que se abre en Excel.

> En la instalación de demostración, el historial de los indicadores es **sintético**: sirve para conocer la vista, no describe al taller.

---

## 5. Detalle de una orden (todos los perfiles)

![Detalle de una orden](capturas/05_detalle_orden.png)

- **Encabezado:** código, cliente, prioridad, estado y fecha de compromiso. Debajo, los recuadros **Ahora** y **Después**, con la barra de avance ("1 de 4 etapas").
- **Botones superiores (según el perfil):** **Hoja de trabajo**, **Editar datos** y **⋯** (anular).
- **Pestañas:**

| Pestaña | Contenido |
|---|---|
| **Ruta y diseño** | Etapas con su estado, responsable y forma de empezar; acciones de las etapas disponibles; versiones del diseño con su imagen y observaciones. |
| **Materiales y productos** | Materiales (disponibles o faltantes) y productos con sus especificaciones y tallas. |
| **Notas** | Avisos entre áreas. Escribe en **Nueva nota** y toca **Publicar nota**. Las notas no se pueden borrar. |
| **Incidencias** | Cada problema reportado: la etapa, quién lo reportó y cuándo, el motivo y, si ya se resolvió, quién, cuándo, por dónde (Kotoduo o WhatsApp) y el comentario. La insignia cuenta las abiertas. |
| **Historial** | **Historial de avance**: quién hizo cada cambio, cuándo y por qué. **Tiempo por etapa**: barras con el tiempo trabajado (azul) y detenido (ámbar). Coordinación ve además la bitácora de la orden. |

---

## 6. Ventas

### 6.1 Registrar una orden nueva

![Nueva orden](capturas/07_ventas_nueva_orden.png)

Menú **Nueva orden**. El formulario va **paso a paso**: se ve un paso a la vez, con «Paso N de 5» arriba y los botones **Atrás** y **Siguiente** abajo (en el teléfono quedan fijos sobre el menú). En el computador, a la derecha, el **Resumen de la orden** marca cada paso completo y permite volver a uno anterior.

1. **Trabajo:**
   - **Código de orden**, por ejemplo `OT-2026-0107`. Se convierte a mayúsculas automáticamente.
   - **Cliente:** el nombre de la organización. **No registres teléfonos, correos ni montos**: quedan fuera del sistema.
   - **Descripción del trabajo**.
2. **Productos:**
   - Para cada uno, el **Producto** (por ejemplo "Polera piqué azul"), la **Cantidad** y las especificaciones (color, medidas, ubicación del logo…).
   - Toca **Tabla de tallas** para usar la tabla **XS · S · M · L · XL · XXL**: la cantidad total se suma sola.
   - Usa **Agregar producto** para añadir más.
3. **Proceso y plazo:**
   - El **tipo de trabajo** (Bordado industrial, Sublimación, Letreros…) carga la ruta de etapas habitual; coordinación puede ajustarla.
   - Marca **Requiere aprobación de diseño antes de producir** si corresponde.
   - **Fecha de compromiso** y **Prioridad** (Normal o Urgente).
4. **Materiales:** los insumos que hay que conseguir, si ya los conoces. Es opcional: **Omitir y revisar** pasa directo al último paso.
5. **Revisar:** todo lo ingresado, agrupado por paso. **Editar** te lleva al paso para corregirlo.

**Siguiente** revisa solo el paso en pantalla: si falta un dato, el campo se marca con el motivo ("Este dato es obligatorio.") y no avanza. En un campo de texto, **Enter** también avanza. **Atrás** conserva lo escrito.

Toca **Registrar orden** en el paso Revisar. Si el código ya existe, el formulario vuelve al paso 1 y lo marca.

**Borrador:** lo que escribes se guarda en este equipo mientras llenas el formulario. Si sales sin registrar, al volver aparece **«Tienes una orden sin terminar»** con **Continuar** o **Descartar**. El borrador se borra al registrar la orden y al cerrar sesión.

### 6.2 Importar órdenes desde la planilla

![Importar planilla](capturas/19_importar_planilla.png)

Para pasar a Kotoduo los trabajos que hoy están en la planilla Excel:

1. En **Nueva orden**, toca **Importar planilla** → **Descargar plantilla**. Ábrela en Excel: **una fila por producto**; las filas con el mismo código forman una orden. Columnas: código, cliente, descripción, fecha de compromiso (DD-MM-AAAA), tipo de trabajo, prioridad, producto, cantidad y especificaciones (`talla: S a XL | color: azul`).
2. Completa la plantilla (o renombra las columnas de tu planilla; se reconocen nombres habituales como "N° Orden" o "Fecha entrega") y guárdala como **CSV**.
3. Elige el archivo. Kotoduo lo **revisa sin guardar nada** y muestra las órdenes que importaría y los errores **fila por fila** (por ejemplo "fila 5: fecha «31-02-2027» no reconocida").
4. Corrige en Excel, vuelve a elegir el archivo y, sin errores, toca **Importar N órdenes**. Se importan todas o ninguna, cada una con la ruta de su tipo de trabajo.

### 6.3 Corregir una orden
Mientras la producción no comience, ventas puede **Editar datos** y corregir productos (**Editar producto**, **Quitar producto**). Cuando empieza la producción, los productos quedan fijos ("La producción ya comenzó: los productos quedan fijos.").

Ventas también anota los **materiales** que ya conoce al tomar el pedido (por ejemplo, que el cliente trae sus propias poleras). Quedan como "falta": coordinación confirma cuando llegan al taller. Una vez iniciada la producción, los materiales los ajusta coordinación.

### 6.4 Diseño y entrega
- Ventas puede **subir el diseño** con su imagen (sección 7.2), por ejemplo el que envió el cliente.
- Cuando la orden está lista te llega un aviso, y puedes **Registrar entrega** (sección 4.6).

---

## 7. Diseño

### 7.1 Mesa de diseño

![Mesa de diseño](capturas/06_diseno_bandeja.png)

Menú **Diseño**. Muestra las versiones **por revisar** y las órdenes **sin diseño o con corrección pendiente**. Cada tarjeta presenta la imagen en grande.

### 7.2 Subir un diseño
Hay tres formas de llegar al mismo diálogo, **Subir diseño**:

- En la mesa de diseño, el botón **Subir diseño** de arriba: primero eliges la **Orden** (aparecen las que no tienen diseño o tienen una corrección pendiente).
- En la tarjeta de una orden: **Subir diseño**, o **Subir nueva versión** si la anterior tiene una corrección pedida.
- **Arrastrando el archivo** desde el computador y soltándolo sobre la tarjeta de la orden.

En el diálogo:

1. **Imagen o PDF del diseño:** arrástralo a la zona punteada o tócala para elegirlo (PNG, JPEG, WebP o PDF, hasta 5 MB). Verás una vista previa antes de subirlo. Es lo que verá diseño al revisar y el operario al producir.
2. Escribe la **Descripción de la versión**, por ejemplo "Escudo institucional v2 (8 cm)".
3. Opcional: **Archivo fuente en la carpeta compartida**, por ejemplo `Drive / Diseños / Colegio San José / escudo-v3.ai`.
4. Toca **Subir**. La versión queda **por revisar**.

Si una versión por revisar necesita otra vista (la espalda de la polera, un detalle), toca **Agregar imagen** en su tarjeta o suelta el archivo sobre ella: una versión admite hasta 4 imágenes.

Se aceptan solo archivos reales de esos formatos: un archivo renombrado o un SVG se rechaza. Al subir una foto, Kotoduo **borra sus metadatos** (ubicación GPS, modelo del teléfono) y la endereza si se tomó en vertical. El taller ve una **copia de 1200 px**, suficiente para producir; el original en alta resolución queda para diseño, ventas, coordinación y administración.

### 7.3 Aprobar o pedir corrección
- **Aprobar:** la producción queda habilitada, la imagen aparece en la tarjeta del operario y le llega un aviso.
- **Pedir corrección:** escribe **¿Qué debe corregirse?**. La producción queda bloqueada hasta aprobar una versión nueva.

Solo cuenta la última versión. Una versión revisada ya no se modifica, y una vez iniciada la producción el diseño no cambia.

### 7.4 Ver el diseño en 3D

![Vista 3D de la polera con el escudo bordado](capturas/13_vista_3d.png)

En los trabajos de **bordado** (polera piqué), **sublimación** (camiseta), **letreros** y **grabado** (placa de acrílico), el botón **Ver en 3D** muestra el arte aplicado sobre el producto. Aparece en la tarjeta de **Mi trabajo**, en la mesa de diseño y en cada versión del detalle de la orden.

- **Arrastra** para girar y **pellizca** (o usa la rueda del mouse) para acercar. **Vista inicial** vuelve al encuadre original.
- **Arte aplicado:** si la versión tiene varias imágenes, elige cuál ver sobre el producto. Para el mejor resultado, sube además del diseño completo un **PNG del arte solo, con fondo transparente** y con un nombre que empiece por `arte` (por ejemplo `arte_escudo.png`): el visor lo usa por defecto.
- **Color de la tela** (poleras): prueba el arte sobre otros colores antes de producir.
- En el bordado, el arte se ubica en el **pecho izquierdo**; en la sublimación cubre **todo el frente**; en letreros y placas, **toda la cara**.

Si el equipo no puede mostrar 3D, se ve la imagen del diseño en grande.

---

## 8. Administración

![Administración](capturas/08_admin.png)

Menú **Administración** (cuentas, perfiles, áreas y tipos de trabajo).

| Tarea | Cómo |
|---|---|
| Crear una cuenta | Completa Usuario, Nombre, **Perfil**, **Área habitual** (operación) y **Contraseña inicial (mín. 10)** → **Crear cuenta**. Entrega la contraseña en persona y pide que la cambie en **Mi cuenta**. |
| Cambiar perfil o área | Elige el nuevo valor en la fila de la persona. Al cambiar el perfil se cierran sus sesiones y debe ingresar de nuevo. |
| Olvidó su contraseña | **Asignar contraseña** en su fila. Se cierran sus sesiones abiertas. |
| Persona que deja la empresa | **Desactivar**. La cuenta no se borra: su historial se conserva. Se puede volver a **Activar**. |
| Áreas | Crea un área con **Código del área** (por ejemplo `SER`) y **Nombre del área** (por ejemplo "Serigrafía"). Las áreas se desactivan, no se borran. |
| Tipos de trabajo y rutas modelo | Ver 8.1. |
| Bitácora de auditoría | Los últimos 30 eventos administrativos: ingresos, cuentas creadas, cambios de perfil, anulaciones, importaciones, exportaciones de datos… No se puede modificar. |
| Una persona pide sus datos | **Sus datos** en su fila descarga un archivo con todo lo que el sistema guarda de ella (cuenta, accesos, etapas, producción, notas, diseños). Entrégaselo solo a esa persona. La exportación queda en la bitácora. |
| Una persona pide corregir o eliminar sus datos | Corrige nombre, perfil o área en su fila. Para "eliminar", **Desactiva** la cuenta: no puede volver a ingresar; los registros de producción en que participó se conservan por trazabilidad (así lo explica el aviso de privacidad). |

### 8.1 Tipos de trabajo y rutas modelo

![Tipos de trabajo](capturas/20_tipos_trabajo.png)

Cada tipo de trabajo (Bordado industrial, Sublimación…) tiene una **ruta modelo**: las etapas que se copian a cada orden nueva de ese tipo.

- **Nuevo tipo:** código (mayúsculas, sin espacios, por ejemplo `SERIGRAFIA`), nombre, si **requiere diseño aprobado** y sus etapas: actividad, área y **Empieza** (cuando termina la anterior, en paralelo o con traspaso parcial). Ordénalas con las flechas y toca **Guardar**.
- **Editar ruta:** cambia nombre, diseño o etapas. Aplica a las órdenes **nuevas**; las ya creadas conservan su ruta.
- **Desactivar:** el tipo deja de ofrecerse al crear órdenes, sin afectar las existentes.

---

## 9. Preguntas frecuentes

| Problema | Qué hacer |
|---|---|
| **"Iniciar etapa" está gris** | Lee el texto bajo el botón: falta la aprobación de diseño, faltan materiales, hay etapas anteriores sin terminar o la anterior aún no entrega unidades. |
| **No veo un trabajo que me dijeron que era mío** | Pide a coordinación que revise el responsable de la etapa, o búscalo en **En mi área sin responsable** y tómalo. |
| **Me equivoqué al registrar producción** | Los registros no se borran, para mantener la trazabilidad. Avisa a coordinación y deja una nota en la orden. |
| **"Sin conexión con el servidor"** | Revisa que el teléfono esté conectado al Wi-Fi del taller. La app se actualiza sola cuando vuelve la red. Si sigue, avisa a administración. |
| **"Demasiados intentos fallidos"** | Espera el tiempo que indica el mensaje o pide a administración que te asigne una contraseña nueva. |
| **No me llegan notificaciones al teléfono** | Entra por la dirección `https://`, toca la campana → **Recibir avisos aunque la app esté cerrada** y permite las notificaciones. |
| **El teléfono dice "La conexión no es privada"** | Falta instalar el certificado del taller; pídeselo a administración. |
| **No puedo cambiar una orden entregada o anulada** | Es intencional: una orden cerrada no se modifica. Si fue un error, crea una orden nueva. |
| **La pantalla se ve oscura** | Kotoduo sigue el modo claro u oscuro de tu teléfono o computador. |
