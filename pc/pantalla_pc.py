# -*- coding: utf-8 -*-
"""
pantalla_pc.py - Compartir la pantalla del celular en la PC (estilo scrcpy pero integrado).

- Android por USB o Wi-Fi (ADB). Video en tiempo real + control con teclado y mouse.
- Sin el aviso de "Compartir pantalla" de Android: scrcpy captura por ADB, no por MediaProjection.
  (OJO: para eso SI se necesita "Depuracion USB" activa al menos una vez; Android no permite
  capturar/controlar sin ADB, root o ser app del sistema. No existe forma legal de saltarlo.)
- Ventana sin bordes de Windows (--window-borderless) para que no haya marcos grises.
- iPhone: Apple no permite espejo ni control desde apps de terceros; en la app se muestra la guia
  para verlo con AirPlay (solo ver, sin control).

Se usa scrcpy v5.1 (https://github.com/Genymobile/scrcpy, Apache 2.0). Si no esta instalado,
MACRA lo descarga solo la primera vez (~11 MB) a C:\\MACRA\\tools\\scrcpy o %LOCALAPPDATA%\\MACRA\\scrcpy.
"""
import os
import re
import sys
import json
import time
import shutil
import zipfile
import platform
import subprocess
import tempfile
import urllib.request
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_PROCS = []  # [(serial, Popen, args)]


# ------------------------------------------------------------------ rutas
def _home_macra():
    for p in (os.environ.get("MACRA_HOME"), r"C:\MACRA"):
        if p and Path(p).exists():
            return Path(p)
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MACRA"


def _candidatos_scrcpy():
    raiz = Path(__file__).resolve().parent
    yield _home_macra() / "tools" / "scrcpy"
    yield raiz / "tools" / "scrcpy"
    yield raiz / "scrcpy"
    yield Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MACRA" / "scrcpy"
    exe = shutil.which("scrcpy")
    if exe:
        yield Path(exe).resolve().parent


def dir_scrcpy():
    for d in _candidatos_scrcpy():
        if (d / "scrcpy.exe").exists():
            return d
    return _home_macra() / "tools" / "scrcpy"


def _destino_instalacion():
    d = _home_macra() / "tools" / "scrcpy"
    return d


def adb_exe():
    for p in (
        _home_macra() / "tools" / "android-sdk" / "platform-tools" / "adb.exe",
        dir_scrcpy() / "adb.exe",
    ):
        if p.exists():
            return str(p)
    return shutil.which("adb")


def scrcpy_exe():
    p = dir_scrcpy() / "scrcpy.exe"
    return str(p) if p.exists() else None


def _run(cmd, timeout=30, env=None, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                           timeout=timeout, env=env, cwd=cwd,
                           creationflags=CREATE_NO_WINDOW)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        return 124, "Tiempo de espera agotado"
    except Exception as e:
        return 1, str(e)


def _env_adb():
    env = dict(os.environ)
    adb = adb_exe()
    if adb:
        env["ADB"] = adb
    return env


# ------------------------------------------------------------------ scrcpy
def version_scrcpy():
    exe = scrcpy_exe()
    if not exe:
        return None
    rc, out = _run([exe, "--version"], timeout=20)
    for line in out.splitlines():
        if line.lower().startswith("scrcpy"):
            return line.strip()
    return "scrcpy" if rc == 0 else None


def _descargar(url, destino, progreso=None):
    req = urllib.request.Request(url, headers={"User-Agent": "MACRA-PC"})
    with urllib.request.urlopen(req, timeout=60) as r, open(destino, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        leido = 0
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            leido += len(chunk)
            if progreso and total:
                progreso(f"Descargando scrcpy... {leido * 100 // total}%")
    return destino


def instalar_scrcpy(progreso=None):
    """Descarga y descomprime scrcpy si falta. Devuelve (ok, mensaje)."""
    exe = scrcpy_exe()
    if exe:
        return True, "scrcpy ya esta instalado: " + (version_scrcpy() or exe)

    def avisar(t):
        if progreso:
            try:
                progreso(t)
            except Exception:
                pass

    avisar("Buscando la ultima version de scrcpy...")
    try:
        req = urllib.request.Request("https://api.github.com/repos/Genymobile/scrcpy/releases/latest",
                                     headers={"User-Agent": "MACRA-PC"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        tag = data.get("tag_name", "")
        maquina = platform.machine().lower()
        if "arm" in maquina:
            patron = "winarm64"
        elif "64" in maquina or "amd64" in maquina:
            patron = "win64"
        else:
            patron = "win32"
        url = None
        for a in data.get("assets", []):
            nombre = (a.get("name") or "").lower()
            if nombre.endswith(".zip") and patron in nombre:
                url = a.get("browser_download_url")
                break
        if not url:
            raise RuntimeError("No encontre el ZIP de Windows en la ultima version.")
    except Exception as e:
        return False, "No pude consultar GitHub para bajar scrcpy: " + str(e)

    destino = _destino_instalacion()
    try:
        destino.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        return False, "No pude crear la carpeta de scrcpy: " + str(e)

    tmp = Path(tempfile.mkdtemp(prefix="macra_scrcpy_"))
    zip_path = tmp / "scrcpy.zip"
    try:
        avisar("Descargando scrcpy " + tag + " (~11 MB)...")
        _descargar(url, zip_path, avisar)
        avisar("Descomprimiendo scrcpy...")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp / "x")
        # el zip trae una carpeta adentro; copiamos el contenido a destino
        raiz = tmp / "x"
        if not (raiz / "scrcpy.exe").exists():
            for p in raiz.rglob("scrcpy.exe"):
                raiz = p.parent
                break
        for item in raiz.iterdir():
            objetivo = destino / item.name
            if item.is_dir():
                if objetivo.exists():
                    shutil.rmtree(objetivo, ignore_errors=True)
                shutil.copytree(item, objetivo)
            else:
                shutil.copy2(item, objetivo)
    except Exception as e:
        return False, "No se pudo instalar scrcpy: " + str(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if scrcpy_exe():
        avisar("scrcpy listo.")
        return True, "scrcpy instalado: " + (version_scrcpy() or "")
    return False, "scrcpy no quedo instalado correctamente."


# ------------------------------------------------------------------ dispositivos / wifi
def dispositivos():
    adb = adb_exe()
    if not adb:
        return []
    rc, out = _run([adb, "devices", "-l"], timeout=20)
    lista = []
    for linea in out.splitlines():
        linea = linea.strip()
        if not linea or linea.lower().startswith("list of devices"):
            continue
        partes = linea.split()
        if len(partes) < 2:
            continue
        serial, estado = partes[0], partes[1]
        modelo = serial
        for p in partes[2:]:
            if p.startswith("model:"):
                modelo = p.split(":", 1)[1].replace("_", " ")
                break
        lista.append({"serial": serial, "estado": estado, "modelo": modelo,
                      "wifi": bool(re.match(r"^\d+\.\d+\.\d+\.\d+", serial))})
    return lista


def _primer_dispositivo(serial=None):
    ds = dispositivos()
    if serial:
        for d in ds:
            if d["serial"] == serial:
                return d
        return {"serial": serial, "estado": "device", "modelo": serial, "wifi": False}
    for d in ds:
        if d["estado"] == "device":
            return d
    return None


def ip_wifi(serial=None):
    d = _primer_dispositivo(serial)
    if not d:
        return None
    adb = adb_exe()
    if not adb:
        return None
    rc, out = _run([adb, "-s", d["serial"], "shell", "ip", "route"], timeout=15)
    m = re.search(r"src\s+(\d+\.\d+\.\d+\.\d+)", out)
    if m:
        return m.group(1)
    rc, out = _run([adb, "-s", d["serial"], "shell", "ip", "-f", "inet", "addr", "show", "wlan0"], timeout=15)
    m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", out)
    return m.group(1) if m else None


def activar_tcpip(serial=None, puerto=5555):
    """Activa ADB por Wi-Fi. Requiere el cel conectado por USB (una vez) con Depuracion USB."""
    d = _primer_dispositivo(serial)
    if not d or d["estado"] != "device":
        return {"ok": False, "error": "Conecta el celular por USB con Depuracion USB activada."}
    ip = ip_wifi(d["serial"])
    adb = adb_exe()
    if not adb:
        return {"ok": False, "error": "No encontre adb."}
    rc, out = _run([adb, "-s", d["serial"], "tcpip", str(puerto)], timeout=25)
    if rc != 0 and "restarting" not in out.lower():
        return {"ok": False, "error": out or "El telefono no acepto tcpip."}
    time.sleep(1.8)
    conectado = False
    msg = ""
    if ip:
        for intento in range(4):
            rc2, out2 = _run([adb, "connect", f"{ip}:{puerto}"], timeout=25)
            msg = out2
            if "connected" in out2.lower() or "already connected" in out2.lower():
                conectado = True
                break
            time.sleep(1.2)
    return {"ok": conectado, "ip": ip, "puerto": puerto, "mensaje": msg,
            "error": None if conectado else ("Conectado por USB, pero no pude entrar por Wi-Fi. Revisa que esten en la misma red. " + (msg or ""))}


def conectar_wifi(host, puerto=5555):
    adb = adb_exe()
    if not adb:
        return False, "No encontre adb."
    host = (host or "").strip()
    if not host:
        return False, "Escribe la IP del celular."
    if ":" not in host:
        host = f"{host}:{puerto}"
    rc, out = _run([adb, "connect", host], timeout=30)
    ok = rc == 0 and ("connected" in out.lower() or "already connected" in out.lower())
    return ok, out


def emparejar_wifi(host_puerto, codigo):
    """Android 11+: Depuracion inalambrica > Emparejar con codigo."""
    adb = adb_exe()
    if not adb:
        return False, "No encontre adb."
    hp = (host_puerto or "").strip()
    cod = (codigo or "").strip()
    if ":" not in hp or not cod:
        return False, "Escribe IP:puerto y el codigo de 6 digitos."
    rc, out = _run([adb, "pair", hp, cod], timeout=40)
    return ("successfully paired" in out.lower()), out


def desconectar_wifi(host_puerto):
    adb = adb_exe()
    if not adb:
        return False, "No encontre adb."
    rc, out = _run([adb, "disconnect", host_puerto], timeout=20)
    return rc == 0, out


# ------------------------------------------------------------------ espejo
def espejo_activo(serial=None):
    vivos = []
    for item in _PROCS:
        s, p, _ = item
        if p.poll() is None and (serial is None or s == serial):
            vivos.append(s)
    return vivos


def iniciar_espejo(serial=None, sin_bordes=True, control=True, audio=False,
                   max_size=0, stay_awake=True, apagar_pantalla=False,
                   siempre_arriba=False):
    """Abre la ventana de scrcpy. Devuelve (ok, mensaje)."""
    if not scrcpy_exe():
        ok, msg = instalar_scrcpy()
        if not ok:
            return False, msg
    d = _primer_dispositivo(serial)
    if not d:
        return False, "No hay ningun Android conectado. Usa USB con Depuracion USB, o conecta por Wi-Fi."
    if d["estado"] != "device":
        return False, f"El dispositivo {d['serial']} esta en estado '{d['estado']}'. Revisa el cable o vuelve a conectar."

    exe = scrcpy_exe()
    args = [exe, "-s", d["serial"],
            "--window-title=MACRA · " + d["modelo"],
            "--disable-screensaver"]
    if sin_bordes:
        args.append("--window-borderless")
    if not control:
        args.append("--no-control")
    if not audio:
        args.append("--no-audio")
    if stay_awake:
        args.append("--stay-awake")
    if apagar_pantalla:
        args.append("--turn-screen-off")
    if siempre_arriba:
        args.append("--always-on-top")
    try:
        n = int(max_size or 0)
        if n > 0:
            args.append(f"--max-size={n}")
    except Exception:
        pass

    try:
        log_path = Path(tempfile.gettempdir()) / "macra_scrcpy.log"
        log = open(log_path, "w", encoding="utf-8", errors="replace")
        p = subprocess.Popen(args, cwd=str(dir_scrcpy()), env=_env_adb(),
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                             creationflags=0x00000008)  # DETACHED_PROCESS: sobrevive al cerrar el panel/CLI
        _PROCS.append((d["serial"], p, args))
        return True, f"Espejo abierto: {d['modelo']} ({d['serial']}). Control con teclado/mouse: {'si' if control else 'no'}."
    except Exception as e:
        return False, "No pude abrir scrcpy: " + str(e)


def detener_espejo(serial=None):
    detenidos = 0
    quedan = []
    for s, p, args in _PROCS:
        if serial is not None and s != serial:
            quedan.append((s, p, args))
            continue
        if p.poll() is None:
            try:
                p.terminate()
                try:
                    p.wait(timeout=4)
                except Exception:
                    p.kill()
                detenidos += 1
            except Exception:
                try:
                    p.kill()
                    detenidos += 1
                except Exception:
                    pass
    _PROCS[:] = quedan
    return detenidos


def detener_todos():
    n = detener_espejo(None)
    # Las ventanas abiertas desde otra ejecucion (panel/CLI distintos) no estan en _PROCS:
    if n == 0:
        rc, out = _run(["taskkill", "/IM", "scrcpy.exe", "/F"], timeout=15)
        if rc == 0:
            n = out.count("SUCCESS") or out.lower().count("correctamente") or 1
    return n


# ------------------------------------------------------------------ modo propio (SIN scrcpy)
_STREAMS = []  # ventanas Tk abiertas


def _stream_frame_comando(serial):
    return [adb_exe(), "-s", serial, "exec-out", "screencap", "-p"]


def _stream_tap(serial, x, y):
    _run([adb_exe(), "-s", serial, "shell", "input", "tap", str(int(x)), str(int(y))], timeout=10)


def _stream_swipe(serial, x1, y1, x2, y2, ms=250):
    _run([adb_exe(), "-s", serial, "shell", "input", "swipe", str(int(x1)), str(int(y1)),
          str(int(x2)), str(int(y2)), str(int(ms))], timeout=10)


def _stream_key(serial, keycode):
    _run([adb_exe(), "-s", serial, "shell", "input", "keyevent", str(int(keycode))], timeout=10)


def iniciar_stream_propio(serial=None, sin_bordes=True, ancho=380):
    """Ventana Tk propia de MACRA que transmite por ADB (screencap en bucle) sin usar scrcpy.
    Mas lento que scrcpy (~3-5 fps) pero 100% MACRA: ver + tocar/deslizar/back/home.
    Devuelve (ok, mensaje)."""
    d = _primer_dispositivo(serial)
    if not d or d["estado"] != "device":
        return False, "No hay ningun Android listo por ADB (USB o Wi-Fi)."
    adb = adb_exe()
    if not adb:
        return False, "No encontre adb."
    try:
        import base64
        import threading
        import tkinter as tk
    except Exception as e:
        return False, "Tkinter no esta disponible: " + str(e)

    ser = d["serial"]
    raiz = tk.Tk() if not tk._default_root else tk.Toplevel()
    top = raiz
    try:
        top.title("MACRA Stream · " + d["modelo"])
        top.configure(bg="#050a24")
        if sin_bordes:
            top.overrideredirect(True)
        top.attributes("-topmost", True)
    except Exception:
        pass

    estado = {"w": 720, "h": 1600, "img": None, "vivo": True, "ultimo": None, "pres": None}

    lienzo = tk.Canvas(top, bg="#050a24", highlightthickness=0, bd=0)
    lienzo.pack(fill="both", expand=True)
    pie = tk.Label(top, text="MACRA Stream (modo propio, sin scrcpy) · clic = tocar · arrastrar = deslizar · clic derecho = atras · Esc = cerrar",
                   bg="#0a1850", fg="#8ff0ff", font=("Segoe UI", 8), pady=4)
    pie.pack(fill="x")
    etiqueta = lienzo.create_text(10, 10, anchor="nw", text="Conectando...", fill="#8ff0ff", font=("Segoe UI", 10, "bold"))
    imagen_id = [None]

    def cerrar(_e=None):
        estado["vivo"] = False
        _STREAMS[:] = [s for s in _STREAMS if s is not top]
        try:
            top.destroy()
        except Exception:
            pass

    top.bind("<Escape>", cerrar)
    top.protocol("WM_DELETE_WINDOW", cerrar)

    def a_telefono(ev):
        return ev.x * estado["w"] / max(1, estado.get("dw") or 1), ev.y * estado["h"] / max(1, estado.get("dh") or 1)

    def presionar(ev):
        if ev.num == 3:  # clic derecho = atras
            _stream_key(ser, 4)
            return
        tx, ty = a_telefono(ev)
        estado["pres"] = (ev.x, ev.y, tx, ty)

    def soltar(ev):
        p = estado["pres"]
        estado["pres"] = None
        if not p:
            return
        dx = abs(ev.x - p[0]); dy = abs(ev.y - p[1])
        if dx < 6 and dy < 6:
            _stream_tap(ser, p[2], p[3])
        else:
            x2, y2 = a_telefono(ev)
            _stream_swipe(ser, p[2], p[3], x2, y2)

    lienzo.bind("<ButtonPress-1>", presionar)
    lienzo.bind("<ButtonRelease-1>", soltar)
    lienzo.bind("<ButtonPress-3>", lambda e: _stream_key(ser, 4))

    def capturar():
        rc, out = 1, ""
        try:
            r = subprocess.run(_stream_frame_comando(ser), capture_output=True, timeout=12,
                               creationflags=CREATE_NO_WINDOW)
            if r.returncode == 0 and r.stdout[:8] == b"\x89PNG\r\n\x1a\n":
                return r.stdout
            # adb antiguo en Windows a veces traduce \n: reintento con shell + base64
            r2 = subprocess.run([adb, "-s", ser, "exec-out", "screencap", "-p"], capture_output=True, timeout=12,
                                creationflags=CREATE_NO_WINDOW)
            if r2.stdout[:8] == b"\x89PNG\r\n\x1a\n":
                return r2.stdout
        except Exception:
            pass
        return None

    def loop():
        if not estado["vivo"]:
            return
        try:
            png = capturar()
            if png:
                img = tk.PhotoImage(data=base64.b64encode(png))
                cw = max(1, lienzo.winfo_width())
                f = max(1, int(round(img.width() / cw)))
                if f > 1:
                    img = img.subsample(f)
                estado["w"], estado["h"] = img.width() * (1 if f == 1 else 1), img.height()
                # dimensiones reales del telefono (la imagen ya reducida se muestra tal cual)
                if estado.get("escala") != f:
                    estado["escala"] = f
                estado["dw"], estado["dh"] = img.width(), img.height()
                estado["w"] = img.width() * f
                estado["h"] = img.height() * f
                if imagen_id[0] is None:
                    imagen_id[0] = lienzo.create_image(0, 0, anchor="nw", image=img)
                else:
                    lienzo.itemconfigure(imagen_id[0], image=img)
                estado["img"] = img
                geo = (img.width(), img.height())
                if estado.get("geo") != geo:
                    estado["geo"] = geo
                    try:
                        top.geometry(f"{img.width()}x{img.height() + 26}")
                        lienzo.configure(width=img.width(), height=img.height())
                    except Exception:
                        pass
                lienzo.configure(scrollregion=(0, 0, max(cw, img.width()), img.height()))
                lienzo.itemconfigure(etiqueta, state="hidden")
                if not estado["vivo"]:
                    return
        except Exception as e:
            try:
                lienzo.itemconfigure(etiqueta, text="Error: " + str(e)[:60])
            except Exception:
                pass
        top.after(15, loop)

    try:
        top.geometry(f"{ancho}x{int(ancho * 2.1)}+120+60")
    except Exception:
        pass
    _STREAMS.append(top)
    top.after(50, loop)
    try:
        top.mainloop()
    except Exception:
        pass
    return True, "Transmision MACRA (sin scrcpy) cerrada."


def estado_pantalla():
    return {
        "scrcpy": {"instalado": bool(scrcpy_exe()), "version": version_scrcpy(), "ruta": scrcpy_exe()},
        "adb": adb_exe(),
        "dispositivos": dispositivos(),
        "espejo_activo": espejo_activo(),
        "iphone": {
            "compatible": "solo ver",
            "nota": "Apple no permite espejo ni control desde apps de terceros. En Windows usa un receptor AirPlay (5KPlayer, AirServer, etc.) o QuickTime en Mac; no hay control de teclado/mouse.",
        },
    }


# ------------------------------------------------------------------ CLI
def _cli(argv):
    sub = (argv[1] if len(argv) > 1 else "estado").lower()
    if sub == "estado":
        print(json.dumps(estado_pantalla(), ensure_ascii=False, indent=1))
        return 0
    if sub == "instalar":
        ok, msg = instalar_scrcpy(lambda t: print(t))
        print(msg)
        return 0 if ok else 1
    if sub == "abrir":
        serial = argv[2] if len(argv) > 2 else None
        ok, msg = iniciar_espejo(serial, sin_bordes=("--con-bordes" not in argv),
                                 control=("--sin-control" not in argv),
                                 audio=("--audio" in argv))
        print(msg)
        return 0 if ok else 1
    if sub == "stream":
        serial = argv[2] if len(argv) > 2 else None
        ok, msg = iniciar_stream_propio(serial)
        print(msg)
        return 0 if ok else 1
    if sub == "detener":
        print("Ventanas cerradas:", detener_todos())
        return 0
    if sub == "tcpip":
        puerto = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 5555
        print(json.dumps(activar_tcpip(None, puerto), ensure_ascii=False, indent=1))
        return 0
    if sub == "wifi":
        if len(argv) < 3:
            print("Uso: pantalla_pc.py wifi <ip[:puerto]>")
            return 2
        ok, msg = conectar_wifi(argv[2])
        print(msg)
        return 0 if ok else 1
    if sub == "pair":
        if len(argv) < 4:
            print("Uso: pantalla_pc.py pair <ip:puerto> <codigo>")
            return 2
        ok, msg = emparejar_wifi(argv[2], argv[3])
        print(msg)
        return 0 if ok else 1
    print("Uso: pantalla_pc.py [estado|instalar|abrir [serial]|detener|tcpip [puerto]|wifi <ip[:puerto]>|pair <ip:puerto> <codigo>]")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(_cli(sys.argv))
