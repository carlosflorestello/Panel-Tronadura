# Panel de supervisión · Tronadura (propuesta v0)

Panel web de **solo lectura** con los indicadores del avance de pozos. Lee los mismos datos que la app (Supabase) y no escribe nada.

## Qué muestra
1. **Cifras generales**: planos vigentes, pozos, metros planificados, % de Perforación, Geología (muestreados) y Tronadura (con avance).
2. **Resumen por plano y por banco**, con barras de avance y descarga en CSV.
3. **Mapa** de cada plano por capa (Perforación, Geología o Tronadura) con los colores de la app y el halo de 20 m en Tronadura.
4. **Alertas**: (a) Tronadura con avance sin Geología resuelta, (b) pozo largo (≥30 m) sin perforar, (c) pozo que ya no viene en el plano.
5. **Actividad por día** y última marca de cada área.
6. Pestaña "Cómo se calcula" con las definiciones (`DEFINICIONES.md`).

## Qué NO hace (a propósito)
No pinta, no carga planos, no borra, no cambia claves. Entra con un área nueva, `supervision`, que la base solo deja leer (probado: todas las funciones de escritura la rechazan).

## Archivos
| Archivo | Para qué |
|---|---|
| `panel.py` | Pantalla (Streamlit) |
| `datos.py` | Lectura de Supabase y cálculo de indicadores |
| `supervision_parche.sql` | Crea el área de solo lectura (se pega una vez en Supabase) |
| `DEFINICIONES.md` | Cómo se calcula cada número |
| `requirements.txt` | Librerías |
| `.streamlit/secrets.toml.example` | Plantilla de la configuración (URL y clave) |
| `pruebas/test_datos.py` | Pruebas de los cálculos |

## Puesta en marcha (cuando retomes)
1. **Supabase → SQL Editor**: abre `supervision_parche.sql`, cambia `CAMBIA_ESTA_CLAVE` por una clave de 8 o más caracteres y ejecútalo.
2. **GitHub**: crea un repositorio nuevo (por ejemplo `panel-tronadura`) y sube estos archivos. El panel necesita su propio repositorio, separado de la app. **No subas** `secrets.toml` con valores reales.
3. **Streamlit Community Cloud** (share.streamlit.io): inicia sesión con GitHub, "New app", elige el repositorio, rama `main`, archivo `panel.py`.
4. En **Settings → Secrets** pega:
   ```
   SUPABASE_URL = "https://eynjgkufojbzeefiwase.supabase.co"
   SUPABASE_KEY = "sb_publishable_..."
   ```
5. Abre la dirección que te dé Streamlit y entra con la clave de supervisión.

Para probarlo en tu computador antes: `pip install -r requirements.txt` y `streamlit run panel.py` (con `.streamlit/secrets.toml` creado desde el ejemplo).

## Seguridad
- La clave del panel es distinta de las de la app, y solo lee. Se bloquea 10 minutos tras 5 intentos fallidos.
- La dirección del panel en Streamlit es pública si alguien la conoce; lo que protege los datos es la clave. Usa una clave larga y no la compartas.
- Los datos viajan de Supabase a Streamlit Cloud: **consultar con Informática** si la empresa lo permite (misma consulta pendiente que para Supabase y GitHub). Alternativa: correr el panel en un computador de la empresa con `streamlit run panel.py`.

## Estado de las pruebas (honesto)
- Probado: los cálculos (16 de 16 pruebas, con un plano real y marcas inventadas), la lectura con los datos reales de la base de prueba y que el área `supervision` no puede escribir nada.
- **No probado**: la pantalla `panel.py`, porque en este entorno no se puede instalar Streamlit. Solo se revisó que el código no tenga errores de sintaxis. Es probable que haya que ajustar detalles visuales en la primera ejecución.

## Ideas para la siguiente vuelta (tú decides qué entra)
- Meta diaria por área y semáforo (verde/amarillo/rojo).
- Avance por **fase** (hoy el CSV no trae la fase; se podría agregar a la app como dato del plano).
- Rendimiento: pozos por día y proyección de cuándo termina cada plano.
- Historial real de marcas (hoy se guarda solo la última de cada pozo y área).
- Quién marcó cada pozo (la base ya guarda el área que lo hizo).
- Planos tronados: tiempos entre carga de plano y tronadura.
- Exportar a Excel y resumen automático por correo.
- Perforación por diámetro, cuando estén definidos.
