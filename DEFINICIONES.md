**Cómo se calcula cada número**

- **Pozos**: los que vienen en la última versión de cada plano vigente. Los que "ya no vienen" no se cuentan.
- **Avance de un área**: pozo con una marca distinta de la opción base del área (la primera de su lista: *Sin perforar*, *No muestreado*, *Sin avance*). Un pozo sin marca cuenta como base.
- **Muestreados %**: pozos de Geología con estado *Muestreado*. **Geología %** cuenta cualquier estado resuelto (por ejemplo *Sin recuperación*, *Pozo aplastado*).
- **Tronadura %**: pozos con estado *Con avance*.
- **Pozos largos**: largo igual o mayor a 30 m.
- **Alertas**: (1) Tronadura con avance sin Geología resuelta, (2) pozo largo sin perforar, (3) pozo que ya no viene en el plano.
- Los porcentajes salen de los datos de la app; el panel no escribe nada.

**Turnos y grupos (Geología)**
- Turno **día** 08:00-20:00 y **noche** 20:00-08:00, hora de Chile. La noche cuenta en la fecha en que partió (una marca a las 03:00 del 28 es del turno noche del 27).
- **Pozos resueltos por turno**: se cuenta la primera vez que cada pozo quedó con un estado de Geología distinto de "No muestreado". Repintar un pozo no lo cuenta otra vez.
- **Pendientes al cierre**: pozos que Perforación ya marcó y Geología aún no resuelve, al terminar el turno.
- **Grupo programado**: viene del calendario 7x7 cargado en la base. "Coincide" compara con el grupo que el muestrero eligió en la app.
- Las marcas hechas antes de la versión 5 de la app no tienen grupo.
