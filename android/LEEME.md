# MACRA Mobile + MACRA PC (limpieza y rendimiento)

## 1) PC (Windows) — ya funciona
Desde el HUD de MACRA (`Abrir_MACRA.bat`) botón **🧹 Limpiar PC / Apps**, o por consola:

```
cd C:\MACRA
.\venv\Scripts\python optimizador_pc.py panel        (ventana gráfica)
.\venv\Scripts\python optimizador_pc.py estado       (CPU, RAM, disco, procesos pesados)
.\venv\Scripts\python optimizador_pc.py apps         (todas las apps instaladas por tamaño)
.\venv\Scripts\python optimizador_pc.py candidatas   (grandes o viejas, para revisar)
.\venv\Scripts\python optimizador_pc.py inicio       (programas que arrancan con Windows)
.\venv\Scripts\python optimizador_pc.py desinstalar "BlueStacks"
.\venv\Scripts\python optimizador_pc.py limpiar --dias 3
```

También funciona escribiéndole al chat de MACRA: "limpiar pc", "apps instaladas",
"desinstalar <app>", "rendimiento", "liberar espacio", "programas de inicio".

- Desinstalar: lanza el desinstalador oficial de cada app (algunas abren su propio asistente).
- Quitar del arranque: guarda respaldo en `C:\MACRA\respaldos_pc` y se puede restaurar desde el panel.
- Limpiar: solo temporales con +3 días y papelera. No toca documentos personales.
- Los .bat de `C:\MACRA\tools\downloads` (JDK y Android tools) se pueden borrar después de compilar el APK para recuperar ~330 MB.

## 2) Android — APK: `MACRA_Mobile.apk`
Instalar en el Android:
1. Pasar `MACRA_Mobile.apk` al celular (USB, WhatsApp a ti mismo, Drive, etc.).
2. Abrirlo y permitir "Instalar apps desconocidas" para la app con la que lo abras.
3. Al abrir MACRA Mobile: "Permiso de uso" -> activar **MACRA Mobile** en Ajustes de acceso al uso.
4. Pestaña **Apps** -> "Sin usar +30 días" o "Grandes" -> Desinstalar (Android pide confirmar).
5. Pestaña **Inicio**: RAM, almacenamiento, batería, "Liberar memoria", accesos a ajustes.

Qué hace de verdad: lee apps instaladas y su tamaño, muestra última vez de uso, abre el
desinstalador del sistema, lee RAM/almacenamiento/batería y pide a Android liberar apps en
segundo plano. No usa "mods" ni permisos raros (sin accesibilidad, sin root).

### Nuevo en v1.5.0 / v1.6.0 / v1.7.0 / v1.8.0 / v1.9.0
- **Sensi y botón de disparo según tu dispositivo (v1.9.0):** MACRA lee las pulgadas, Hz y
  ancho real de tu pantalla (más modelo, SoC y RAM) y genera con eso la sensibilidad de cada
  juego (la base se multiplica por un factor de pantalla/refresco y luego por lo que entrenas)
  y el tamaño recomendado del botón de disparo (52% a 393 dp; en el A07 salió 59%). Puedes
  deslizar el tamaño a mano o volver al automático; se ve en la pestaña Pro y en la ventana
  flotante. Sin Francotirador ni Mira libre/cámara, escala 0–200%.
- **Booster más fino (v1.9.0):** ahora protege tu juego/app visible, el lanzador y el teclado
  (solo pide cerrar apps de usuario que de verdad están en 2º plano), guarda tus animaciones
  antes de apagarlas para que “Restaurar animaciones” las deje como estaban, limpia la caché
  de MACRA y mide tiempo, RAM liberada y RAM Plus (swap) antes/después.
- **Pestaña Entreno (v1.7.0):** entrenamiento de 3 rondas dentro de MACRA
  (reacción/precisión, seguimiento con Hz táctil y disparo con 2 dedos) y tarjeta
  **“🔥 Entrenamiento EN VIVO dentro de la ventana flotante”** con botón **“Preparar
  entrenamiento EN VIVO”** que enciende el panel lateral (o pide el permiso de overlay si
  falta). Guarda hasta 30 sesiones; con 1–2 sesiones el perfil se afina.
- **Sensibilidad perfecta (v1.7.0):** escala **0–200%** (mínimo 20%, máximo 200%), **sin
  Francotirador ni Mira libre/cámara**: solo las miras que se usan al disparar (Free
  Fire/Max: General, Punto rojo, Mira 2x, Mira 4x; PUBG/BGMI: Punto rojo, 2x, 3x, 4x, 6x;
  COD Mobile: Estándar, Punto rojo, 2x, 3x, 4x; Otro juego: General, Mira, Mira 2x). Los
  valores base (100–190%) se ajustan con tu precisión, seguimiento y multitouch según tus
  sesiones. Se copian a mano en el juego: MACRA no cambia los ajustes del juego ni es aimbot.
- **Panel lateral estilo OPPO Reno 6 (Game Assistant):** activalo en Entreno, Pro o Booster;
  pide el permiso "Aparecer sobre otras apps". Es una pestaña ⚡ pegada al borde de la
  pantalla (se arrastra por el borde y se puede pasar al lado izquierdo). Al tocarla entra un
  panel lateral con RAM, batería/temperatura, BOOST, **Ver mi sensibilidad (0–200%)** y
  **Entrenar EN VIVO aquí mismo**.
- **Entrenamiento EN VIVO DENTRO de la ventana flotante (v1.8.0):** con el panel activo, abre
  Free Fire u otro juego, toca la pestaña ⚡ → "🎯 Entrenar EN VIVO aquí mismo". Las 3 rondas
  se dibujan **en la misma ventana flotante del panel** (se agranda un poco, no se vuelve
  pantalla completa, no se cierra el panel y no se abre la app de MACRA). El juego sigue
  debajo sin pausarse; durante la ronda los toques dentro de la ventanita los recibe MACRA
  (fuera de ella el juego sigue recibiendo toques) y hay botón **SALIR** arriba. Al terminar:
  **“GUARDAR Y VER SENSIBILIDAD”** guarda la sesión y muestra la tabla de sensibilidad (con
  chips Free Fire / PUBG / COD / Otro) ahí mismo, sin salir del juego. El botón “🎚️ Ver mi
  sensibilidad (0–200%)” del panel también la muestra dentro de la ventana (ya no abre la app
  desde el juego). Mejor en la sala de entrenamiento o antes de entrar a partida, no en
  partida activa.
- **Booster:** la app, el Vigilante y el panel comparten la misma lógica y ahora miden el
  tiempo del boost.
- Tras actualizar, si quieres el panel: conecta el cel a la PC por USB, instala
  `mobile_app/MACRA_Mobile.apk` (`adb install -r`) y concede "Aparecer sobre otras apps"
  cuando lo pida (o en Ajustes → Apps → MACRA Mobile → Aparecer sobre otras apps).

Para recompilar tras cambios: doble clic a `C:\MACRA\mobile_app\compilar_apk.bat`
(usa JDK 17 + Android build-tools en `C:\MACRA\tools`, sin Android Studio ni Gradle).

## 3) iPhone (iOS)
Apple no permite que una app liste o desinstale otras apps. En iPhone se usa como guía
(Ajustes -> General -> Almacenamiento del iPhone). Una app nativa iOS requiere macOS + Xcode.

## 4) macOS
`optimizador_pc.py` incluye versión Mac (lista /Applications, mueve apps a la Papelera,
lista elementos de inicio, limpia Caches/Logs viejos y la Papelera). No se pudo probar aquí
porque esta PC es Windows.
