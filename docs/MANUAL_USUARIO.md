# Manual de usuario · Kotoduo

Guía para las personas que usan Kotoduo en el taller, ordenada por perfil. Cada sección dice **qué ve**, **qué puede hacer** y **cómo hacerlo**, con los nombres exactos de los botones.

> ¿Necesita instalar, encender o respaldar el sistema? Eso está en el [Manual de uso del sistema](MANUAL_USO.md).

---

## 1. Conceptos básicos

| Término | Qué significa |
|---|---|
| **Orden de trabajo (OT)** | Un trabajo pedido por un cliente, por ejemplo "OT-2026-0101 · Poleras con escudo bordado". |
| **Producto** | Lo que se fabrica dentro de la orden, con su cantidad y especificaciones (color, medidas, tallas…). |
| **Ruta de etapas** | Los pasos que sigue la orden, en orden: preparar matriz → bordar → revisar calidad → embalar. Cada etapa tiene un **área** y un **responsable**. |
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

## 2. Ingresar, cuenta y salir

![Pantalla de ingreso](capturas/01_acceso_movil.png)

1. Abra en el navegador la dirección que le dio administración, por ejemplo `http://192.168.1.10:8000`. En el teléfono puede **agregarla a la pantalla de inicio** para abrirla como una app.
2. Escriba su **Usuario** y **Contraseña** y toque **Ingresar**.
3. Verá automáticamente la pantalla principal de su perfil.

- **Si se equivoca 5 veces** con la contraseña, la cuenta se bloquea 15 minutos. Espere o pida ayuda a administración.
- **Su sesión dura un turno** (10 horas). Si ve "Su sesión terminó. Ingrese nuevamente.", vuelva a ingresar.
- **Cambiar su contraseña:** toque su nombre (abajo a la izquierda en el computador, o el círculo con sus iniciales arriba a la derecha en el teléfono) → **Mi cuenta** → **Cambiar contraseña**. La nueva debe tener al menos 10 caracteres. Al cambiarla se cierran sus otras sesiones abiertas.
- **Salir:** en **Mi cuenta** → **Cerrar sesión**. Hágalo siempre en equipos compartidos.
- **Sus datos personales:** el enlace **Aviso de privacidad** (bajo el botón Ingresar, o en **Mi cuenta**) explica qué datos guarda el sistema, para qué, por cuánto tiempo y cómo pedir una copia o su corrección. En **Mi cuenta** también se ve la versión instalada.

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

Su pantalla es **Mi trabajo**: lo que le toca, en qué etapa está y qué sigue.

![Mi trabajo en el computador](capturas/12_operario_mi_trabajo_escritorio.png)

### 3.1 Lo que ve
- **Saludo y resumen:** "Tiene 1 trabajo para hacer ahora".
- **Tarjeta del trabajo actual:**
  - la **imagen del diseño aprobado**, para que sepa exactamente qué producir, con el botón **Ver en 3D** (ver 7.4);
  - el código, el cliente y la actividad;
  - el avance de producción ("35 de 60 buenas", y la merma);
  - el recuadro **Después de esta etapa**, con la actividad y el área a la que pasa el trabajo cuando usted termine;
  - la fecha de compromiso y la cantidad de notas;
  - las etiquetas **Urgente**, **En proceso** o **Detenida**.
- **Próximas:** etapas suyas que esperan que terminen las anteriores.
- **En mi área sin responsable:** trabajos de su área que nadie ha tomado.

<p>
<img src="capturas/02_operario_mi_trabajo_movil.png" alt="Mi trabajo en el teléfono" width="260">
<img src="capturas/03_operario_detenida_movil.png" alt="Trabajo detenido" width="260">
</p>

### 3.2 Iniciar una etapa
Toque **Iniciar etapa**. El botón aparece **deshabilitado, con la explicación**, cuando:
- "El diseño de esta orden aún no está aprobado; no se puede iniciar.";
- faltan materiales (se indica cuáles);
- todavía hay etapas anteriores sin terminar.

### 3.3 Registrar producción (unidades buenas y merma)

![Registrar producción](capturas/10_registrar_produccion_movil.png)

1. Toque **Registrar producción**.
2. En **Unidades buenas** use los botones **+1**, **+10** y **−1**, o escriba el número.
3. Si hubo pérdidas, anótelas en **Merma (unidades perdidas)** y escriba la **Explicación de la merma**. Es obligatoria cuando hay merma.
4. Toque **Registrar**.

Puede registrar varias veces durante el turno; se van sumando. El sistema no deja superar la cantidad total de la orden.

### 3.4 Completar la etapa
Cuando termine, toque **Completar etapa**. Kotoduo le confirma la actividad y el área siguientes, y el trabajo pasa a la persona responsable de esa etapa.

### 3.5 Reportar un problema (detener la etapa)
Si algo le impide continuar:
1. Toque **Reportar problema**.
2. Elija el tipo: **Falta de insumos**, **Falla de máquina**, **Duda o error de diseño**, **Falta de personal**, **Problema de calidad** u **Otro**.
3. Escriba **¿Qué impide continuar?**, por ejemplo "falta tinta negra; se pidió al proveedor".
4. Toque **Detener etapa**.

Coordinación lo verá de inmediato en el tablero, con el motivo y desde cuándo está detenida. Cuando se resuelva, toque **Reanudar etapa**.

### 3.6 Tomar un trabajo libre
En **En mi área sin responsable** aparecen etapas de su área que nadie tiene asignadas. Si puede hacerlo, toque **Tomar este trabajo**: queda a su nombre. Si otra persona lo tomó un segundo antes, el sistema se lo avisa.

### 3.7 Ver el detalle y dejar notas
Toque el código de la orden para ver su detalle (sección 5). En la pestaña **Notas** puede dejar avisos para otras áreas, por ejemplo "Cambié la aguja 3; la bordadora quedó funcionando bien."

---

## 4. Coordinación (encargada de producción)

### 4.1 Tablero de producción

![Tablero de producción](capturas/04_coordinacion_tablero.png)

- **Indicadores:** En proceso · Detenidas · Por iniciar · Diseño por resolver · Atrasadas · Urgentes · Listas para entregar. **Al tocar un indicador, el tablero se filtra** para mostrar exactamente esas órdenes.
- **Hoy y mañana:** franja con lo que vence hoy o mañana, y lo ya vencido.
- **Filtros:** **Buscar** (código, cliente o descripción), **Estado**, **Área actual** y **Diseño**.
- **Vista Lista:** una fila por orden, con la etapa actual → siguiente, el responsable (iniciales), el diseño, el compromiso y el avance. Toque el título de una columna para ordenar por ella. Se muestran 25 órdenes por página. Las urgentes van primero, con una franja roja.
- **Vista Por área (Kanban):** una columna por área productiva, con cuántas órdenes tiene y cuántas están detenidas. Sirve para ver dónde se acumula el trabajo.

![Vista por área](capturas/11_tablero_por_area.png)

### 4.2 Planificar la ruta y asignar responsables
1. Abra la orden y, en la pestaña **Ruta y diseño**, toque **Editar ruta**.
2. Para cada etapa puede:
   - elegir el **Responsable** (personas de operación o coordinación);
   - **Subir** o **Bajar** la etapa para cambiar el orden;
   - **Editar etapa** (actividad y área);
   - **Quitar etapa**.
3. Para agregar un paso, use **Agregar etapa al final**.
4. Toque **Listo** para salir del modo edición.

Una etapa ya iniciada no se puede quitar, mover ni cambiar de área.

### 4.3 Materiales e insumos
En la pestaña **Materiales y productos**:
- **Agregar material:** escriba el material, la cantidad (por ejemplo "2 conos") y, si quiere, **Se necesita para**: la etapa que lo requiere.
- Marque la casilla cuando el material esté **disponible**. Mientras falte, **la etapa que lo necesita no se puede iniciar** y la orden muestra "N faltan".

### 4.4 Atender detenciones
Toque el indicador **Detenidas**. Cada orden muestra el tipo, el motivo y desde cuándo está detenida. Resuelva el problema y avise al operario, o reanude usted la etapa desde el detalle de la orden.

### 4.5 Entregar o anular una orden
- **Entregar:** cuando todas las etapas están completadas, la orden aparece en **Listas para entregar**. Abra la orden y toque **Registrar entrega**.
- **Anular:** en el detalle, toque **⋯** (Más acciones de la orden) → **Anular orden**, escriba **¿Por qué se anula?** y confirme.

En ambos casos la orden sale del tablero y de "Mi trabajo". **No se puede deshacer:** la orden queda guardada para consulta, pero ya no admite cambios.

### 4.6 Mi trabajo
Coordinación también puede ejecutar etapas y registrar producción desde **Mi trabajo**, igual que operación.

### 4.7 Indicadores del taller

![Indicadores](capturas/14_indicadores.png)

Menú **Indicadores** (coordinación y administración). Se calculan solos con lo que el taller registra al trabajar; elija el período arriba a la derecha (**30 días**, **90 días** o **12 meses**).

| Qué muestra | Para qué sirve |
|---|---|
| **Entregas a tiempo** (%), **Del ingreso a la entrega** (días), **Merma** (%) y **Detenciones** | Ver de un vistazo si se cumple al cliente y cuánto se pierde. |
| Aviso **"… es donde más se demora un trabajo"** | El área que más tiempo suma por etapa: el primer lugar donde mirar. |
| **Dónde se demora el trabajo** | Por área: **Espera** (desde que la etapa queda disponible hasta que alguien la inicia), **Trabajo** y **Detenida**. Mucha espera indica falta de personas o de prioridad en esa área. |
| **Entregas por semana** | Órdenes entregadas a tiempo y atrasadas cada semana. |
| **Merma por área** | Porcentaje de unidades perdidas y cuántas. |
| **Por qué se detiene el trabajo** | Horas detenidas y veces, según la causa que informó el operario. |

Pase el mouse (o el foco del teclado) sobre una barra para ver el detalle. **Ver tabla de datos**, bajo cada gráfico, muestra las mismas cifras en una tabla.

---

## 5. Detalle de una orden (todos los perfiles)

![Detalle de una orden](capturas/05_detalle_orden.png)

- **Encabezado:** código, cliente, prioridad, estado y fecha de compromiso. Debajo, los recuadros **Ahora** y **Después**, con la barra de avance ("1 de 4 etapas").
- **Botones superiores (según el perfil):** **Editar datos** y **⋯** (anular).
- **Pestañas:**

| Pestaña | Contenido |
|---|---|
| **Ruta y diseño** | Etapas con su estado y responsable; acciones de la etapa en curso; versiones del diseño con su imagen y observaciones. |
| **Materiales y productos** | Materiales (disponibles o faltantes) y productos con sus especificaciones y tallas. |
| **Notas** | Avisos entre áreas. Escriba en **Nueva nota** y toque **Publicar nota**. Las notas no se pueden borrar. |
| **Historial** | **Historial de avance**: quién hizo cada cambio, cuándo y por qué. **Tiempo por etapa**: barras con el tiempo trabajado (azul) y detenido (ámbar). Coordinación ve además la bitácora de la orden. |

---

## 6. Ventas

### 6.1 Registrar una orden nueva

![Nueva orden](capturas/07_ventas_nueva_orden.png)

Menú **Nueva orden**. El formulario tiene cuatro pasos numerados. A la derecha, el **Resumen de la orden** marca en verde cada paso completo.

1. **Trabajo:**
   - **Código de orden**, por ejemplo `OT-2026-0107`. Se convierte a mayúsculas automáticamente.
   - **Cliente:** el nombre de la organización. **No registre teléfonos, correos ni montos**: quedan fuera del sistema.
   - **Descripción del trabajo**, **Fecha de compromiso** y **Prioridad** (Normal o Urgente).
2. **Productos:**
   - Para cada uno, el **Producto** (por ejemplo "Polera piqué azul"), la **Cantidad** y las especificaciones (color, medidas, ubicación del logo…).
   - Toque **Tabla de tallas** para usar la tabla **XS · S · M · L · XL · XXL**: la cantidad total se suma sola.
   - Use **Agregar producto** para añadir más.
3. **Proceso:**
   - El **tipo de trabajo** (Bordado industrial, Sublimación, Letreros…) carga la ruta de etapas habitual; coordinación puede ajustarla.
   - Marque **Requiere aprobación de diseño antes de producir** si corresponde.
4. **Materiales:** los insumos que hay que conseguir, si ya los conoce.

Toque **Registrar orden**. Si falta un dato, el campo se marca con el motivo ("Este dato es obligatorio.").

### 6.2 Corregir una orden
Mientras la producción no comience, ventas puede **Editar datos** y corregir productos (**Editar producto**, **Quitar producto**). Cuando empieza la producción, los productos quedan fijos ("La producción ya comenzó: los productos quedan fijos.").

### 6.3 Diseño y entrega
- Ventas puede **registrar una versión de diseño** con su imagen (sección 7.2), por ejemplo la que envió el cliente.
- Cuando la orden está lista, ventas puede **Registrar entrega** (sección 4.5).

---

## 7. Diseño

### 7.1 Mesa de diseño

![Mesa de diseño](capturas/06_diseno_bandeja.png)

Menú **Diseño**. Muestra las versiones **por revisar** y las órdenes **sin diseño o con corrección pendiente**. Cada tarjeta presenta la imagen en grande.

### 7.2 Registrar una versión con su imagen
1. En la orden o en la mesa de diseño, toque **Registrar diseño** (o **Registrar nueva versión** si ya hay una). Se abre **Registrar versión de diseño**.
2. Escriba la **Descripción de la versión**, por ejemplo "Escudo institucional v2 (8 cm)".
3. Opcional: **Archivo fuente en la carpeta compartida**, por ejemplo `Drive / Diseños / Colegio San José / escudo-v3.ai`.
4. **Imagen o PDF del diseño (hasta 5 MB):** PNG, JPEG, WebP o PDF. Es lo que verán diseño al revisar y el operario al producir.
5. Toque **Registrar**.

Se aceptan solo archivos reales de esos formatos: un archivo renombrado o un SVG se rechaza.

### 7.3 Aprobar o pedir corrección
- **Aprobar:** la producción queda habilitada y la imagen aparece en la tarjeta del operario.
- **Pedir corrección:** escriba **¿Qué debe corregirse?**. La producción queda bloqueada hasta aprobar una versión nueva.

Solo cuenta la última versión. Una versión revisada ya no se modifica, y una vez iniciada la producción el diseño no cambia.

### 7.4 Ver el diseño en 3D

![Vista 3D de la polera con el escudo bordado](capturas/13_vista_3d.png)

En los trabajos de **bordado** (polera piqué), **sublimación** (camiseta), **letreros** y **grabado** (placa de acrílico), el botón **Ver en 3D** muestra el arte aplicado sobre el producto. Aparece en la tarjeta de **Mi trabajo**, en la mesa de diseño y en cada versión del detalle de la orden.

- **Arrastre** para girar y **pellizque** (o use la rueda del mouse) para acercar. **Vista inicial** vuelve al encuadre original.
- **Arte aplicado:** si la versión tiene varias imágenes, elija cuál ver sobre el producto. Para el mejor resultado, suba además del diseño completo un **PNG del arte solo, con fondo transparente** y con un nombre que empiece por `arte` (por ejemplo `arte_escudo.png`): el visor lo usa por defecto.
- **Color de la tela** (poleras): pruebe el arte sobre otros colores antes de producir.
- En el bordado, el arte se ubica en el **pecho izquierdo**; en la sublimación cubre **todo el frente**; en letreros y placas, **toda la cara**.

Si el equipo no puede mostrar 3D, se ve la imagen del diseño en grande.

---

## 8. Administración

![Administración](capturas/08_admin.png)

Menú **Administración** (cuentas, perfiles y áreas).

| Tarea | Cómo |
|---|---|
| Crear una cuenta | Complete Usuario, Nombre, **Perfil**, **Área habitual** (operación) y **Contraseña inicial (mín. 10)** → **Crear cuenta**. Entregue la contraseña en persona y pida que la cambie en **Mi cuenta**. |
| Cambiar perfil o área | Elija el nuevo valor en la fila de la persona. Al cambiar el perfil se cierran sus sesiones y debe ingresar de nuevo. |
| Olvidó su contraseña | **Asignar contraseña** en su fila. Se cierran sus sesiones abiertas. |
| Persona que deja la empresa | **Desactivar**. La cuenta no se borra: su historial se conserva. Se puede volver a **Activar**. |
| Áreas | Cree un área con **Código del área** (por ejemplo `SER`) y **Nombre del área** (por ejemplo "Serigrafía"). Las áreas se desactivan, no se borran. |
| Bitácora de auditoría | Los últimos 30 eventos administrativos: ingresos, cuentas creadas, cambios de perfil, anulaciones, exportaciones de datos… No se puede modificar. |
| Una persona pide sus datos | **Sus datos** en su fila descarga un archivo con todo lo que el sistema guarda de ella (cuenta, accesos, etapas, producción, notas, diseños). Entrégueselo solo a esa persona. La exportación queda en la bitácora. |
| Una persona pide corregir o eliminar sus datos | Corrija nombre, perfil o área en su fila. Para "eliminar", **Desactive** la cuenta: no puede volver a ingresar; los registros de producción en que participó se conservan por trazabilidad (así lo explica el aviso de privacidad). |

---

## 9. Preguntas frecuentes

| Problema | Qué hacer |
|---|---|
| **"Iniciar etapa" está gris** | Lea el texto bajo el botón: falta la aprobación de diseño, faltan materiales o hay etapas anteriores sin terminar. |
| **No veo un trabajo que me dijeron que era mío** | Pida a coordinación que revise el responsable de la etapa, o búsquelo en **En mi área sin responsable** y tómelo. |
| **Me equivoqué al registrar producción** | Los registros no se borran, para mantener la trazabilidad. Avise a coordinación y deje una nota en la orden. |
| **"Sin conexión con el servidor"** | Revise que el teléfono esté conectado al Wi-Fi del taller y toque **Actualizar**. Si sigue, avise a administración. |
| **Cuenta bloqueada** | Espere 15 minutos o pida a administración que le asigne una contraseña nueva. |
| **No puedo cambiar una orden entregada o anulada** | Es intencional: una orden cerrada no se modifica. Si fue un error, cree una orden nueva. |
| **La pantalla se ve oscura** | Kotoduo sigue el modo claro u oscuro de su teléfono o computador. |
