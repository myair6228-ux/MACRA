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

### Nuevo en v1.5.0 / v1.6.0
- **Pestaña Pro:** entrenamiento de 3 rondas (reacción/precisión, seguimiento y disparo con
  2 dedos) que mide tu toque y recomienda sensibilidad por juego (Free Fire/Max, PUBG/BGMI,
  COD Mobile, otro) y tamaño/lado del botón de disparo. Guarda hasta 30 sesiones; con 1–2
  sesiones el perfil se afina. No es aimbot ni hack: no lee toques dentro de juegos ni cambia
  sus ajustes; los valores se copian a mano en el juego.
- **Panel lateral estilo OPPO Reno 6 (Game Assistant):** activalo en Pro o desde Booster;
  pide el permiso "Aparecer sobre otras apps". Es una pestaña ⚡ pegada al borde de la
  pantalla (se arrastra por el borde y se puede pasar al lado izquierdo). Al tocarla entra un
  panel lateral con RAM, batería/temperatura, BOOST, acceso a Pro, entrenar encima del juego
  y punto de mira opcional.
- **Entrenamiento ENCIMA del juego (v1.6.0):** con el panel activo, abre Free Fire u otro
  juego, toca la pestaña ⚡ → "🎯 Entrenar ENCIMA del juego". MACRA dibuja las 3 rondas en
  una ventana transparente sobre el juego; durante la ronda los toques los recibe MACRA (el
  juego de abajo no se mueve) y al terminar o tocar SALIR vuelves al juego. La sesión se
  guarda en el mismo perfil Pro. Mejor en la sala de entrenamiento o antes de entrar a
  partida, no en partida activa.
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
