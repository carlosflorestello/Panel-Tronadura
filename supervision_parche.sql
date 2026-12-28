-- =====================================================================
--  PARCHE: acceso de SOLO LECTURA para el panel de supervisión
--  Supabase > SQL Editor > New query > pegar > Run.
--  1) Cambia 'CAMBIA_ESTA_CLAVE' por una clave propia de 8 o más caracteres.
--  2) Es seguro repetirlo: si el área ya existe, no la pisa.
--  Esta área NO puede pintar, cargar planos, borrar ni cambiar claves:
--  todas esas funciones ya exigen otra área. Solo puede leer con bajar_todo.
--  Para cambiar la clave más adelante, ver el final del archivo.
-- =====================================================================
set search_path = public, extensions;

insert into areas(id, nombre, orden, pin_hash)
values ('supervision', 'Supervisión (panel)', 6, crypt('CAMBIA_ESTA_CLAVE', gen_salt('bf')))
on conflict (id) do nothing;

-- Para cambiar la clave después (ejecutar solo esta línea con la clave nueva):
-- update areas set pin_hash = crypt('NUEVA_CLAVE', gen_salt('bf')), intentos = 0, bloqueado_hasta = null where id = 'supervision';
