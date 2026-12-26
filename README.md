# MACRA — Optimizador y Booster para Android + PC 🚀

MACRA es una app (Android) + programa de escritorio (Windows) para **limpiar apps que no usas, liberar espacio y boostear el rendimiento antes de jugar** en cualquier juego.

> Hecho con cariño para Yosef Martinez. Sin mods raros, sin root, sin "boosters milagro".
>
> **Creador:** PGAMPLEYS — sígueme como **@pgampleys** en [TikTok](https://www.tiktok.com/@pgampleys), [Instagram](https://www.instagram.com/pgampleys) y [YouTube](https://www.youtube.com/@pgampleys).

![Booster Android](docs/screenshots/android_booster.png)

## ✨ Qué hace

### 📱 MACRA Mobile (Android 8.0+)
- **🏠 Inicio:** RAM, almacenamiento, batería/temperatura, apps instaladas y accesos rápidos.
- **📦 Apps:** lista de apps con tamaño y última vez que las usaste; filtros **Grandes (+100 MB)**, **Sin usar +30 días**, **De usuario**, **Todas**. Desinstala con la ventana de confirmación de Android. Las apps de sistema no se tocan.
- **🚀 Booster (para juegos):**
  - **Diseño tipo GearUP:** azul profundo con brillos cian, botón circular **⚡ BOOST** con anillo animado y filas de juegos con botón azul “⚡ Boost”.
  - **Vigilante en 2º plano:** boost automático cada 30 s (le pide a Android cerrar apps de usuario en segundo plano, limpia la caché de MACRA y mantiene las animaciones en 0), con notificación fija para apagarlo y reactivación al reiniciar el celular. Ligero: sin root, sin accesibilidad y sin bucles despiertos. Con todos los permisos concedidos no muestra avisos cuando está activo.
  - Lista tus **juegos instalados** con botón **“Boost + Jugar”**: aplica el boost y abre el juego.
  - **⚡ HYPER BOOST (v2.0.0, estilo Hyper Mode / X-Boost):** con el permiso de uso detecta qué app/juego está **en primer plano** y no lo toca; solo le pide cerrarse a las apps de usuario que **de verdad están en 2º plano** (usadas en los últimos 30 min y que ya no están al frente, o procesos en segundo plano; protege también MACRA, el lanzador, el teclado y lo visible). Guarda tus animaciones actuales y las pone en 0 (para que **Restaurar animaciones** las deje como estaban); limpia la caché de MACRA, suelta memoria de su proceso y mide tiempo real, RAM liberada y **RAM Plus (swap/ZRAM)** antes/después. El resultado dice qué app protegió y cómo la detectó.
  - **🎯 Foco antes de jugar (v2.0.0):** el “bloqueo de notificaciones” de Hypra/X-Boost hecho con la API de Android: activa **No molestar – solo prioridad** (pide acceso a “No molestar” en Ajustes) y al quitarlo **deja el filtro como estaba**. No bloquea llamadas por sí solo ni enciende ahorro de batería.
  - **Cerrar** apps usadas en las últimas horas que ya no tienes abiertas.
  - **Restaurar animaciones** a como estaban antes del boost cuando quieras.
  - Resultado del boost: RAM liberada, apps en 2º plano a las que pidió cerrar, apps protegidas (tu juego/app visible), animaciones, RAM Plus y tiempo. El mismo boost lo comparten el botón de la app, el **Panel flotante** y el **Vigilante**.
- **🎯 Entreno (v1.7.0, ventana flotante v1.8.0) y Pro: sensibilidad perfecta (hasta 200%) y botón de disparo.**
  - **Pestaña Entreno propia:** entrenamiento dentro de MACRA (3 rondas) y el entrenamiento **EN VIVO** con botón **“🔥 Preparar entrenamiento EN VIVO”** (si el panel lateral está apagado, lo enciende; si falta el permiso de overlay, lo pide).
  - **Entrenamiento táctil (3 rondas):** mide tu reacción y precisión tocando 6 blancos, el seguimiento de un blanco móvil (y la frecuencia de muestra táctil del cel) y el disparo con 2 dedos. Al completarlo se guarda una sesión; con **1–2 sesiones** el perfil se afina para tu pantalla, refresco y muestra táctil.
  - **Entrenamiento EN VIVO DENTRO de la ventana flotante (v1.8.0):** desde el panel lateral ⚡ → **“🎯 Entrenar EN VIVO aquí mismo”**, las 3 rondas se dibujan **en la misma ventana flotante del panel** (ya no se abre una ventana a pantalla completa, no se cierra el panel ni se abre la app). El juego sigue debajo y no se pausa; mientras dura la ronda los toques **dentro de la ventanita** los recibe MACRA, hay botón **SALIR** arriba y fuera de la ventana el juego sigue recibiendo toques. Al terminar se guarda la sesión y la **sensibilidad se muestra ahí mismo** (botón “🎚️ Ver mi sensibilidad (0–200%)” del panel). Pensado para la sala de entrenamiento o lobby, no en partida activa.
  - **Sensibilidad perfecta (escala 0–200%) generada para TU DISPOSITIVO (v1.9.0; antes v1.7.0), SIN Francotirador ni Mira libre/cámara:** Free Fire / Max (“Lobo”: General, Punto rojo, Mira 2x, Mira 4x), PUBG/BGMI (“BR”: Punto rojo, Mira 2x/3x/4x/6x), COD Mobile y “Otro juego”. MACRA lee las **pulgadas de tu pantalla, su refresco (Hz) y el ancho real en dp** (más modelo, SoC, núcleos y RAM, que se muestran en la tarjeta “📱 Generado para tu dispositivo”): la base de cada juego se multiplica por un factor de dispositivo (pantalla más chica = un poco más de sensi; más grande = un poco menos; 90 Hz = +2%, 120 Hz = +3%) y luego por tu ajuste de entrenamiento. El **botón de disparo** parte automáticamente de un tamaño según el ancho real de tu pantalla (52% a 393 dp; en el A07 59%) y se afina con tus sesiones; puedes deslizarlo a mano o volver al automático (“Volver al tamaño automático de mi dispositivo”). Todo se limita a 200% (mínimo 20%). Se ve en la ventana flotante (con chips para cambiar de juego) y en la pestaña Pro; los valores son para copiar a mano en el juego (MACRA no cambia los ajustes del juego ni el DPI del celular).
  - **🎲 Sensi y botón aleatorios (v2.0.0) + receta del TikTok @jonaxx.tiii:** en Pro, **“🎲 Generar sensi y botón aleatorios”** crea una variante al azar para **cualquier dispositivo** (usa sus pulgadas, Hz y ancho real): sensibilidad de cada juego ±5% alrededor de su base (clamp 20–200%) y botón de disparo a ±2 puntos del recomendado por pantalla (clamp 42–68%). En Free Fire parte de la receta de la nueva actualización del TikTok de **@jonaxx.tiii**: **General 170 · Mira de Punto Rojo 80 · Mira 2x 191 · Mira 4x 179** (Mira Francotirador y Botón de Cámara 360° en 0), multiplicada por el factor de tu pantalla. Cada tirada cambia todos los juegos; se ve en Pro y en la ventana flotante, el botón aleatorio se usa en el entrenamiento y “Volver a la base de mi dispositivo” / “Quitar aleatorio” regresan al cálculo normal. Incluye botón **“Abrir ajustes de pantalla”** (tip del video: sube la tasa de refresco si tu cel lo permite).
  - **Botón de disparo:** tamaño, opacidad, lado (diestro/zurdo) y modo de 2/3/4 dedos, con vista previa y práctica de disparo usando ese botón.
  - **Panel lateral estilo Game Assistant (OPPO Reno 6 Lite), SIEMPRE a la derecha (v2.1.0):** pestaña **⚡** vertical fija al borde **derecho** (solo se desliza en vertical; ya no salta al lado izquierdo). Al tocarla entra un panel desde la derecha con RAM, RAM Plus, Hz, batería/temperatura, si el **ahorro de batería** está activo, **BOOST**, **ver tu sensibilidad (0–200%)**, **entrenar EN VIVO aquí mismo** y **mira flotante** (aro, punto o cruz; HUD no tocable). Pide el permiso “Aparecer sobre otras apps”; opcionalmente se enciende solo al usar “Boost + Jugar”.
  - **Real y límites:** no es aimbot ni hack: Android no permite que otra app lea tus toques dentro de un juego ni que meta disparos. El entrenamiento EN VIVO usa una ventana propia de MACRA encima (durante la ronda solo los toques dentro de esa ventanita van a MACRA) y solo mide lo que tocas en ella. No usa accesibilidad, root ni mods.
- **🎮 Guía:** qué sí funciona para FPS, ping y calor; advertencias sobre mods/GFX/boosters de TikTok. En v2.0.0 agrega **“Los videos nuevos (Hypra, X-Boost, Shizuku, AxManager): qué sí tomó MACRA”**, con lo que se copió (Hyper Boost, Foco, panel flotante, sensi aleatoria, guía de refresco) y lo que no se puede sin root/Shizuku/ADB (bajar resolución, motor Vulkan/OpenGL, Hz/DPI por app, filtro de texturas, “acelerar la red”, macros de toques o sound boosting).
- **🎮 Gamer v2.2.0 (estilo Hyper Mode de Hypra – For Gamers), con 3 secciones:** **Centro** (Cockpit, ahorro de batería, panel lateral derecho, entreno y comparativa), **Mira** (6 formas, 6 colores, tamaño 60–160 % y opacidad 30–100 %, con vista previa en vivo, Restablecer y ventana flotante que se actualiza sola) y **Warm-up** (prueba de reflejos de 6 rondas con récord local, manos/muñeca 2 min y respiración 4-6). Hero con anillos de batería, RAM y ahorro. Lo demás de v2.1.0 sigue: pestaña propia con **Cockpit** (elige tu juego → un toque: Hyper Boost + Foco/No molestar si lo marcas + panel lateral derecho si lo marcas + abre el juego), **ahorro de batería** (lee la clave de sistema `low_power` y, con confirmación y WRITE_SECURE_SETTINGS, lo desactiva para jugar y lo puede volver a activar; comprobado en el A07: `mSettingBatterySaverEnabled` cambia al instante), **mira flotante** Crosshair Studio MACRA (aro con marcas, punto o cruz; centrada y no tocable; enciende el panel si hace falta), panel lateral derecho y tarjeta honesta **Hypra vs MACRA**. Analizamos el XAPK público de Hypra v2.1.2 (12.4 MB, base 12.2 MB, Kotlin/Compose/Firebase/billing): MACRA no copia lo que depende de root/sistema ni lo finge (EQ de audio del sistema, señales de sonido, filtros de color de pantalla, grabación/replay, ping del juego).

### 🖥️ MACRA PC (Windows, `.exe`)
- **Apps instaladas:** 140+ apps con tamaño, fecha de instalación y editor; desinstala con confirmación (usa el desinstalador oficial).
- **Arranque / Inicio:** programas que arrancan con Windows; quítalos del arranque **con respaldo** y restáuralos después.
- **Rendimiento:** CPU, RAM, disco, uptime y procesos que más RAM consumen; puedes cerrar procesos (protegidos los del sistema).
- **⚡ Boost PC (todo):** un clic aplica todo lo que sí sirve para quitar lag y acelerar renderizado/juegos, **con respaldo para restaurar**:
  - Plan de energía **Alto rendimiento** (guarda tu plan anterior).
  - **Modo Juego** activado y **Game DVR / captura en segundo plano apagados** (menos overhead al renderizar).
  - **Transparencias** de Windows apagadas (menos carga de GPU/CPU en el escritorio).
  - **Aceleración del mouse desactivada** (apuntado más preciso en shooters).
  - **Perfil multimedia para juegos**: `NetworkThrottlingIndex`, `SystemResponsiveness`, prioridad GPU/CPU y categoría High/SFIO (estos piden admin; botón **“Ejecutar como administrador”**).
  - **Recorte de RAM** de procesos no esenciales (EmptyWorkingSet).
  - **Nuevo en v1.4.0:** ajusta la energía del **procesador en corriente** (mínimo 5 %, máximo 100 %, todos los núcleos activos y enfriamiento activo; en el plan activo se aplicaron sin admin en la PC de prueba), mide la **RAM libre antes/después** (solo lo que de verdad cambió) y muestra **“Por qué va lenta”** con datos medidos: disco lleno, RAM, proceso que más consume y programas que arrancan solos. **Boost + Jugar** abre el juego con **prioridad alta** (menos tirones si la PC está cargada).
  - Botón **Restaurar boost PC** deja todo como estaba.
- **🧹 Basura del sistema y ¿qué ocupa mi disco? (v1.4.0, pestaña Limpiar):**
  - **Basura segura del sistema:** mide temporales del usuario/Windows, CrashDumps, caché de DirectX/Internet, shaders AMD/NVIDIA, caché de Windows Update y Optimización de entrega. El botón **“Limpiar basura del sistema (segura)”** borra solo lo viejo (más de 1–2 días) de esas carpetas; **no toca documentos, fotos, descargas ni la papelera**. En la PC de prueba liberó **128 MB** sin admin; la caché de Windows Update (**604 MB**) y `hiberfil.sys` (**6.14 GB**) requieren administrador.
  - **Desactivar hibernación** (pide admin): apaga la hibernación y libera `hiberfil.sys` (se pierde Hibernar y el Inicio rápido).
  - **Analizar qué ocupa espacio:** mide las carpetas más pesadas de Program Files, Program Files (x86), ProgramData, AppData (Local/Roaming), Windows, Documentos, Videos, Descargas, Escritorio y las apps instaladas más grandes. **Solo lee, no borra ni desinstala nada**; si se acaba el tiempo de escaneo lo marca como “incompleto”.
- **📱 Panel Celular (v1.4.0, nuevo):** convierte tu celular (Android con **Chrome** o iPhone con **Safari**) en un panel para controlar la PC, estilo PhoneBox:
  - En MACRA PC → pestaña **Panel Celular** → **Iniciar panel**: muestra el **enlace con clave** y un **QR**. Lo abres en el navegador del celular (misma Wi-Fi) y lo agregas a la pantalla de inicio (Chrome: menú ⋮ → *Añadir a pantalla de inicio* → *Instalar*; iPhone: Compartir → *Añadir a pantalla de inicio*).
  - En el celular ves: **temperatura de la PC** (sensor ACPI de Windows; 81–94 °C medidos en la PC de prueba con el CPU cargado; si instalas LibreHardwareMonitor también lo lee), CPU, RAM, disco, batería/estado de carga y **Click rápido** (1–25 clics/s durante 5/10/30/120 s, o 1 clic; tope de seguridad 120 s) para “dar clic más rápido” en la PC. También: **Boost PC**, limpiar sistema (sin papelera), bloquear PC, multimedia, volumen, atajos de teclado y abrir apps (Explorador, Calculadora, Notas, Navegador, Configuración, Spotify, WhatsApp, iTunes…).
  - **Real y límites:** ninguna web puede leer la temperatura interna del celular ni espejar su pantalla en Windows sin apps de terceros; la temperatura del panel es la de la **PC**. El celular y la PC deben estar en la misma Wi-Fi y **MACRA PC debe quedar abierto**. Si el celular no abre el enlace casi siempre es el **Firewall de Windows**: la pestaña muestra si tu Wi-Fi está como Pública y trae el botón **“Abrir puerto en Firewall (pide admin)”** (o acepta el aviso del Firewall al iniciar marcando *Redes públicas*). El **iPhone por USB** (con iTunes y *Confiar*) es opcional: solo se lee nombre, modelo, iOS y batería si el protocolo responde; en el EXE va sin `pymobiledevice3` (se usa el protocolo propio). El servidor es local, con clave en la URL y en la cabecera; la página sin clave no permite ejecutar acciones.
- **Renderizado por juego:** detecta juegos/apps de **Steam, Epic y Riot** (y puedes **Agregar .exe...** de cualquier juego). Botón **🚀 Boost + Jugar**: aplica el boost, **fuerza la GPU de alto rendimiento** para ese `.exe` (`UserGpuPreferences → GpuPreference=2`) y lo abre. También **Forzar GPU alta** / **Quitar GPU alta** por separado.
- **Red / ping:** botón **Medir ping** (Google 8.8.8.8 y Cloudflare 1.1.1.1: promedio, mín, máx y pérdida) y **Vaciar DNS** (admin). Para ping bajo de verdad: cable o Wi-Fi 5 GHz, cerrar descargas, y si usas ExitLag/GearUp que sea solo con ruta probada; ningún programa “mágico” baja la latencia de tu ISP.
- **Boost Android por USB/Wi-Fi (ADB):** pestaña aparte, con el cel conectado y Depuración USB activada: muestra RAM/almacenamiento/batería y las apps de usuario con proceso vivo; **cierra apps en segundo plano con `force-stop` real** (nunca la app que estás viendo ni el juego abierto), cierra bloat seguro (Facebook system, DTI), mata procesos en caché (`am kill-all`), apaga animaciones y limpia cachés del sistema (`pm trim-caches`). También puedes cerrar apps seleccionadas. Incluye `adb` dentro del `.exe`.
- **Instalar APK por USB deja todos los permisos puestos:** tras instalar/actualizar `MACRA_Mobile.apk` por ADB, MACRA PC concede notificaciones, `WRITE_SECURE_SETTINGS`, acceso al uso y exención de batería (`deviceidle whitelist`). Con eso la app no muestra avisos de permisos cuando el vigilante está activo.
- **⚡ Turbo de juego (v1.3):** con un juego abierto (Free Fire Max, Pokémon Unite, etc.), **“Boost Android + turbo juego”** le pide al GameManager/Game Booster de Samsung bajar la **resolución interna del juego** (`--downscale 0.65`) y **forzar 60 FPS** (`--fps 60`). Nunca cierra el juego que estás viendo. Se revierte con **“Restaurar juego (turbo off)”** (`cmd game reset`). **Medición real en un Galaxy A07 (SM-A075M) con Free Fire Max, hecha con el cel espejado a la PC por Wi-Fi (el espejo consume CPU, no se midió sin espejo):** 3 muestras de ~1–2 s con `SurfaceFlinger --latency` (jank = frame que pasa de 1.6× el refresco): sin turbo **25–38 FPS, 82–98% jank, frame mediano 22–44 ms**; turbo 0.7x **38–43 FPS, 39–50% jank, 16.7 ms**; turbo 0.65x en entrenamiento **59–60 FPS, 0–1.6% jank, 16.6 ms**. Son pocas muestras y de un solo celular: sirve como referencia, no es garantía.
- **Instalar APK por USB (sin Play Store):** botón en la pestaña Boost Android; instala o actualiza el `.apk` directo por ADB, sin pasar por el aviso de “orígenes desconocidos”.
- **Quitar aviso de Play Store (ADB):** apaga por ADB la verificación de Play Protect (`package_verifier_enable=0`, `verifier_verify_adb_installs=0`, `package_verifier_user_consent=0`) y permite instalar apps a Chrome/MyFiles. Equivale a desactivar *“Analizar apps con Play Protect”* en el teléfono. Se puede volver a prender cuando quieras.
- **Pantalla (espejo + control, tipo scrcpy):** nueva pestaña para ver el celular en la PC y controlarlo con **teclado y mouse**.
  - **Android por USB o Wi-Fi.** Por USB con Depuración USB activa; por Wi-Fi con el botón **“Activar Wi-Fi por USB”** (deja `adb tcpip 5555` y se conecta solo) o emparejando **Depuración inalámbrica** de Android 11+ con su código.
  - **Sin el aviso de “Compartir pantalla”:** scrcpy captura por ADB, no por MediaProjection, así que Android no pide permiso cada vez. Solo hace falta activar Depuración USB **una vez**; no existe forma de que una app lo active sola (Android lo bloquea por seguridad), y MACRA no promete lo imposible.
  - **Control con teclado/mouse** activable/desactivable con una casilla (si lo apagas, solo espejo). También puedes elegir **audio del cel**, **calidad máxima**, mantener la pantalla encendida y **ventana sin bordes de Windows** (sin marcos grises).
  - Descarga **scrcpy 5.1** automáticamente la primera vez (~11 MB) si no está; también hay botón para instalarlo/actualizarlo.
  - **Modo MACRA propio (sin scrcpy):** botón **“📡 Transmitir SIN scrcpy (MACRA propio)”**. Usa solo ADB (`screencap` en bucle) y una ventana propia de MACRA: ver pantalla, tocar, deslizar y “atrás” con el mouse. Más lento (~3–5 fps) pero 100% MACRA y sin descargar scrcpy. *Estado real: probado transmitiendo la pantalla; el clic/arrastre está implementado sobre la misma ventana pero no se probó a fondo.*
  - **iPhone:** Apple no permite espejo ni control por apps de terceros. Incluye guía para *verlo* con AirPlay (5KPlayer/AirServer en Windows o QuickTime en Mac), **sin control**.

> **¿Te sale el aviso nuevo de Google de que la app “debe ser de Play Store”?** Es el filtro de apps desconocidas / verificación de desarrollador de Android 17 + Play Protect, no algo que la APK pueda saltarse desde dentro (va firmada y lista, pero Google exige registro de desarrollador para instalar desde el celular). La forma de saltarlo en tu Galaxy A07 es: conecta el cel a la PC por USB y usa **“Instalar APK por USB (sin Play Store)”** o **“Quitar aviso de Play Store (ADB)”** en MACRA PC. A mano sería:
> ```bat
> adb shell settings put global package_verifier_enable 0
> adb shell settings put global verifier_verify_adb_installs 0
> adb shell settings put global package_verifier_user_consent 0
> adb install -r MACRA_Mobile.apk
> ```
> También en el cel: *Ajustes → Seguridad y privacidad → Play Protect → desactivar “Analizar apps con Play Protect”* y *Ajustes → Aplicaciones → Acceso especial → Instalar apps desconocidas → Chrome/Archivos → Permitir*. Con eso ya no salta el aviso; se puede reactivar después.
- **Limpiar:** borra temporales de más de 3 días y vacía la papelera. No toca documentos personales. (La basura del sistema y el desglose de disco están en MACRA PC, pestaña Limpiar: ver arriba.)

### 🍎 iPhone
Apple no permite que una app liste ni desinstale otras apps. La app incluye una guía para limpiar desde *Ajustes → General → Almacenamiento del iPhone*. Tampoco permite espejo ni control de pantalla desde apps de terceros: en la pestaña **Pantalla** de MACRA PC hay una guía para verlo con AirPlay (solo ver, sin teclado/mouse).

## ⬇️ Descargas

Ve a la pestaña **[Releases](../../releases/latest)**:

| Archivo | Para qué |
|---|---|
| `MACRA_PC.exe` | Programa de escritorio Windows (doble clic, no requiere instalar nada) |
| `MACRA_Mobile.apk` | App Android (activar "instalar apps desconocidas") |

## 📲 Instalación Android

1. Pasa `MACRA_Mobile.apk` al celular e instálalo.
2. Al abrirlo, concede **Acceso al uso** (Ajustes → Acceso especial → Acceso al uso → MACRA Mobile).
3. *(Opcional, recomendado)* Conecta el cel a la PC por USB con **Depuración USB** activada y corre una vez:
   ```bat
   adb shell pm grant com.macra.mobile android.permission.WRITE_SECURE_SETTINGS
   adb shell appops set com.macra.mobile GET_USAGE_STATS allow
   ```
   Sin eso, el boost en el cel sí cierra apps en 2º plano y limpia caché, pero no puede apagar animaciones. El **Boost Android del `.exe`** hace el `force-stop` real y no necesita ese permiso.

## 🔧 Compilar desde código

### APK
Requisitos: JDK 17, Android SDK build-tools 35 + platform android-35 (en `C:\MACRA\tools\android-sdk` por defecto) y Python 3.

```bat
python android\build_apk.py
```
Salida: `mobile_app\MACRA_Mobile.apk` (firmada con `macra_debug.keystore`; sirve para uso personal).

### EXE
```bat
pip install -r pc\requirements.txt
python -m PyInstaller --onefile --windowed --name MACRA_PC --icon assets\macra.ico --hidden-import booster_pc --hidden-import pantalla_pc --hidden-import iphone_panel --hidden-import iphone_panel_ui --hidden-import iphone_panel_icon --hidden-import qrcode --exclude-module pymobiledevice3 --exclude-module PIL --collect-submodules psutil --add-binary "adb.exe;." --add-binary "AdbWinApi.dll;." --add-binary "AdbWinUsbApi.dll;." pc\macra_pc_app.py
```

### CLI de MACRA PC
```bat
python pc\optimizador_pc.py panel
python pc\optimizador_pc.py estado
python pc\optimizador_pc.py apps --grandes 20
python pc\optimizador_pc.py candidatas
python pc\optimizador_pc.py inicio
python pc\optimizador_pc.py boost
python pc\optimizador_pc.py restaurar-boost
python pc\optimizador_pc.py rendimiento
python pc\optimizador_pc.py espacio basura
python pc\optimizador_pc.py espacio limpiar
python pc\optimizador_pc.py espacio apps
python pc\optimizador_pc.py espacio analizar
python pc\optimizador_pc.py panel-celular iniciar
python pc\optimizador_pc.py panel-celular estado
python pc\optimizador_pc.py juegos
python pc\optimizador_pc.py ping 8.8.8.8
python pc\optimizador_pc.py android estado
python pc\optimizador_pc.py android procesos
python pc\optimizador_pc.py android boost
python pc\optimizador_pc.py android sin-playstore
python pc\optimizador_pc.py android instalar C:\ruta\MACRA_Mobile.apk
python pc\optimizador_pc.py pantalla estado
python pc\optimizador_pc.py pantalla abrir
python pc\optimizador_pc.py pantalla stream
python pc\optimizador_pc.py pantalla tcpip 5555
python pc\optimizador_pc.py pantalla wifi 192.168.1.50
python pc\optimizador_pc.py pantalla detener
python pc\optimizador_pc.py limpiar --dias 3
```

## 🔒 Seguridad y límites reales

- **Nada se desinstala ni se cierra sin confirmación** (ventana de MACRA o confirmación del propio Android).
- No pide root, ni accesibilidad, ni permisos de administrador de dispositivos.
- **Foco (No molestar, v2.0.0):** declara `ACCESS_NOTIFICATION_POLICY`, pero solo cambia el filtro cuando tocas **Activar**; guarda el filtro anterior y lo devuelve al tocar **Quitar**. No modifica llamadas entrantes por su cuenta ni otros ajustes.
- **App en primer plano (v2.0.0):** la detección usa el permiso de uso (`PACKAGE_USAGE_STATS`) que MACRA ya necesita para la lista de apps; el boost nunca cierra la app/juego que estás viendo. Sin ese permiso, protege por procesos visibles, lanzador y teclado.
- En Android sin root/ADB una app **no puede forzar** a otra a cerrarse por completo; el boost local solo *pide* al sistema cerrar procesos en segundo plano. El cierre forzado real (`am force-stop`) se hace con **MACRA PC por USB (ADB)**.
- Los “boosters/GFX/mod” de TikTok no dan FPS mágicos; lo que sí ayuda: menos apps en 2º plano, animaciones apagadas, plan de energía alto rendimiento, Game DVR apagado, GPU de alto rendimiento para el juego, espacio libre, buen Wi-Fi/cable y temperaturas bajas.
- **Ajustes anti-lag que suelen recomendarse (y lo que sí se comprobó en el cel):** gráficos en Estándar/Suave, quitar sombras y efectos, FPS en Alto/60, “No molestar” al jugar, no cargar el cel mientras juegas y quitar la funda, **RAM Plus en Desactivado** (Cuidado del dispositivo → Memoria; en el A07 de prueba había 2.88 GB de swap/ZRAM en uso), liberar almacenamiento (estaba al 95%) y **turbo de juego por ADB** (`cmd game set --downscale 0.65 --fps 60 <paquete>`). *Honestidad: lo único medido en el cel fue el turbo (FPS/jank), la RAM libre antes/después del boost, el swap en uso, el almacenamiento al 95% y la temperatura; gráficos, “No molestar”, RAM Plus y liberar espacio son recomendaciones generales que no se midieron aquí. Tampoco se pudo abrir TikTok para buscar videos (pide cuenta).*
- En PC los ajustes de `HKCU` se aplican sin admin; los de `HKLM` (perfil multimedia y prioridades de juegos) y la caché de Windows Update / apagar hibernación requieren el botón **“Ejecutar como administrador”**. Todo se guarda en `respaldos_pc/boost_pc_snapshot.json` y se revierte con **Restaurar boost PC**.
- **Panel Celular:** el token se guarda en `datos/panel_iphone_token.txt`; sin la clave, `/api/estado` y `/api/accion` responden 403. Las acciones son lista blanca (no hay apagar equipo ni borrar archivos). El autoclicker hace clic izquierdo en la posición actual del cursor de la PC (no mueve el mouse ni escribe texto): no lo uses en juegos con anti-cheat. Limpiar desde el celular no vacía la papelera.
- **Limpieza de basura del sistema:** solo borra archivos con más de 1–2 días dentro de temporales y cachés que Windows regenera; lo que está en uso o protegido se cuenta como error y no se fuerza. No sé qué apps usas: las apps grandes solo se **listan**; desinstalar es decisión tuya desde la pestaña Apps instaladas.
- `macra_debug.keystore` es una firma de depuración para uso personal; para publicar en Play Store habría que firmar con una keystore propia.
- `powershell`/ADB: la primera vez el cel muestra “¿Permitir depuración USB?” — hay que aceptar.

## 📸 Capturas

| Inicio | Booster |
|---|---|
| ![Inicio](docs/screenshots/android_inicio.png) | ![Booster](docs/screenshots/android_booster.png) |

| Resultado boost | PC (Boost Android USB) |
|---|---|
| ![Resultado](docs/screenshots/android_booster_resultado.png) | ![PC](docs/screenshots/pc_boost.png) |

![Boost PC](docs/screenshots/pc_boost_pc.png)

## 📄 Licencia

MIT © 2026 Yosef Martinez

## 💪 MACRA FIT (v1.0.0) — app aparte de entrenamiento en casa (Android + PC)
Rutinas para hacer en casa sin equipo, 3–4 días de 20–30 min: abdomen y core seguro (con antebrazo), fútbol (resistencia, velocidad y pateo), taekwondo (movilidad, equilibrio y patadas) y recuperación activa con cuidado de pelvis (modo pelvis suave si hay dolor/tensión: omite dead bug, sprints, saltos y patadas altas). Incluye temporizador, progreso local y guía honesta (sin promesas mágicas ni sustituir al médico). Archivos: it/MACRA_FIT.apk y it/MACRA_FIT_PC.exe · release it-v1.0.0. Código fuente en it/android/ y it/android/pc_macra_fit_pc.py.
