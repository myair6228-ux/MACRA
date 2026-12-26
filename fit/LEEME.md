# MACRA FIT v1.0.0 — Entrena en casa (Android + PC) 💪

App de **PGAMPLEYS (@pgampleys)** para entrenar en casa **sin equipo**, 3–4 días por semana de 20–30 min:
abdomen y core seguro, antebrazo, resistencia/velocidad/pateo para **fútbol**, movilidad/equilibrio/patadas de **taekwondo** y un día de **recuperación activa con cuidado de pelvis**.

## Archivos

- **`fit/MACRA_FIT.apk`** — app Android (Android 8.0+, sin permisos raros, sin internet; datos solo en el cel).
- **`fit/MACRA_FIT_PC.exe`** — app Windows (un solo archivo, sin instalar; datos en `%APPDATA%\MACRA_FIT\datos.json`).
- Código fuente: `fit/android/` (HTML/JS + MainActivity Java) y `fit/pc/macra_fit_pc.py`.

## Qué incluye

- **Inicio:** sugerencia del día, racha, sesiones y minutos, semana completa.
- **Plan:** elige 3 o 4 días/semana y modo **pelvis** (dolor o tensión): omite dead bug, sprints, saltos y patadas altas y prioriza respiración, relajación y fuerza suave. Sin modo pelvis, rutina completa.
- **Entrenar:** sesión guiada paso a paso con temporizador, descansos de 20 s, pausa/reanudar, hechos y lista de ejercicios.
- **Progreso:** historial, racha de días, total de minutos, metas realistas y borrar historial.
- **Guía honesta:** físico atlético tipo Levi/Goku (sin humo: meses de constancia, comida y sueño, nada de esteroides), fútbol, taekwondo, pelvis (relajación, sin Kegels fuertes sin indicación) y aviso médico claro.

## Aviso

MACRA FIT **no diagnostica ni cura** y no sustituye atención médica ni de fisioterapia. Si hay dolor fuerte o que aumenta, fiebre, sangrado, mareos o un problema de pelvis diagnosticado, consulta primero a un profesional. Detente si un ejercicio te duele.

## Probado

`test_fit.py` (Edge headless sobre la app Android): 0 fallos, 0 errores JS; APK compilado con `build_apk.py` y firmado; PC compilado con PyInstaller (`py_compile OK` → ejecutable onefile).
