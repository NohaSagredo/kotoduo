# Las reglas del taller y las capacidades por rol se deciden en PostgreSQL

Qué puede hacer cada **Rol** y qué se puede hacer con cada **Etapa** (sus acciones y su **Bloqueo**, con el
mensaje para la persona) se decide en una sola fuente: funciones y tablas de PostgreSQL, junto a
`cambiar_estado_etapa`, que ya hacía cumplir las transiciones. Python consulta esa fuente para autorizar y el
front solo muestra lo que recibe. Antes la misma regla estaba copiada en `app.js`, en las tuplas de los
routers y en listas `v_rol` del SQL, sin ninguna prueba que comprobara que coincidían.

## Considered Options

- **Mapa de capacidades en Python** (routers y sesión), con el SQL conservando sus propias listas y una prueba
  que compare ambos: menos cambios, pero dos fuentes de la misma regla. Se descartó porque la base es la que
  hace cumplir la regla aunque alguien llame a una función sin pasar por Python.

## Consequences

- Los permisos de un rol cambian **solo con una migración** en el repositorio (pasa por CI y queda en git); no hay
  pantalla para editarlos. `test_02` mantiene la matriz rol × capacidad escrita a mano, a propósito: un cambio
  de permisos es una migración más una línea de la prueba.
- Cambiar los permisos **no cierra sesiones**: el servidor siempre rechaza lo que no corresponde y, ante un 403,
  el front vuelve a leer sus capacidades y se redibuja.
