# -*- coding: utf-8 -*-
"""
iphone_panel.py - Panel MACRA para tu celular (Android por Chrome o iPhone por Safari).

Convierte tu celular en un panel de control de tu PC (estilo PhoneBox, adaptado a cualquier celular):
- Se sirve una app web (PWA) desde la PC; la abres en Chrome (Android) o Safari (iPhone) en la misma
  Wi-Fi y la agregas a la pantalla de inicio.
- Muestra en el celular: temperatura de la PC (sensor ACPI / LibreHardwareMonitor), CPU, RAM, disco, bateria,
  y los datos del iPhone conectado por USB/iTunes (nombre, modelo, iOS, bateria) si estan disponibles (opcional).
- Botones para "dar clic mas rapido" (autoclick 1-25 clics/s), 1 clic, boost PC, limpiar sistema, multimedia,
  volumen, atajos de teclado y abrir apps de la PC.

Limites reales (honestidad):
- Ninguna web/app puede leer la temperatura interna del celular ni espejar la pantalla del celular en Windows
  sin apps de terceros: el panel corre en el navegador del celular y se comunica por Wi-Fi con la PC
  (necesita MACRA PC abierto).
- El iPhone conectado por USB SOLO se lee (no se modifica nada en el iPhone). Se usa pymobiledevice3 si esta
  instalado o el protocolo usbmux/lockdown propio; si no esta disponible, se muestra si Windows lo detecta.

Uso:  python iphone_panel.py servir [puerto]   |   python iphone_panel.py info
"""
import os
import sys
import json
import time
import socket
import struct
import plistlib
import secrets
import threading
import subprocess
import webbrowser
import ctypes
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

VERSION = "1.4.0"
PUERTO_DEFECTO = 8791  # 8765 lo usa DeskDock en esta PC; evitamos choque de puertos
_ES_WINDOWS = (os.name == "nt")


class _PanelServer(ThreadingHTTPServer):
    # En Windows SO_REUSEADDR deja que dos programas escuchen el mismo puerto y las conexiones se pierdan.
    allow_reuse_address = not _ES_WINDOWS
    daemon_threads = True

try:
    import iphone_panel_ui as _ui
    import iphone_panel_icon as _icon
except Exception as _e:  # pragma: no cover
    _ui = None
    _icon = None

# ------------------------------------------------------------------ estado global
_srv = None
_hilo = None
_puerto = None
_token = None
_parar = threading.Event()
_ultimas = []
_lock = threading.RLock()
_cache = {}
_click = {"estado": None}


def _ahora():
    return datetime.now().strftime("%H:%M:%S")


def _registrar(texto, ok=True):
    try:
        with _lock:
            _ultimas.append({"hora": _ahora(), "texto": str(texto)[:120], "ok": bool(ok)})
            del _ultimas[:-10]
    except Exception:
        pass


_cache_refrescando = set()


def _cacheado_async(clave, ttl, fn, inicial=None):
    """Devuelve el ultimo valor cacheado SIN bloquear; si esta vencido o falta, lo refresca en 2o plano.
    Asi una peticion del panel nunca se queda esperando a PowerShell/los sensores."""
    ahora = time.time()
    with _lock:
        item = _cache.get(clave)
    if item and (ahora - item[0]) < ttl:
        return item[1]
    with _lock:
        if clave not in _cache_refrescando:
            _cache_refrescando.add(clave)

            def _t():
                try:
                    val = fn()
                except Exception:
                    val = None
                with _lock:
                    _cache[clave] = (time.time(), val)
                    _cache_refrescando.discard(clave)

            threading.Thread(target=_t, daemon=True, name="macra-panel-ref-" + clave).start()
    if item:
        return item[1]
    return inicial


def _cacheado(clave, ttl, fn, forzar=False):
    """Devuelve el valor de cache si tiene menos de ttl segundos; si no, lo recalcula."""
    ahora = time.time()
    with _lock:
        item = _cache.get(clave)
    if item and not forzar and (ahora - item[0]) < ttl:
        return item[1]
    try:
        val = fn()
    except Exception:
        val = None
    with _lock:
        _cache[clave] = (ahora, val)
    return val


def _ps(script, timeout=20):
    if not _ES_WINDOWS:
        return ""
    try:
        kw = {}
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _base():
    for p in (os.environ.get("MACRA_HOME"), r"C:\MACRA"):
        if p and os.path.isdir(p):
            return p
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MACRA")


def ip_local():
    """IP de la PC en la red local (la que vera el iPhone)."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
            return ip
    except Exception:
        pass
    finally:
        try:
            if s:
                s.close()
        except Exception:
            pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


# ------------------------------------------------------------------ sensores de la PC
_TEMP_PS = r"""
$r = @()
foreach ($ns in @('root/LibreHardwareMonitor','root/OpenHardwareMonitor')) {
  try {
    $ss = Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction Stop | Where-Object { $_.SensorType -eq 'Temperature' -and $_.Value -gt 0 }
    foreach ($s in $ss) { $r += [pscustomobject]@{ o = ($ns -replace 'root/',''); n = [string]$s.Name; v = [double]$s.Value; u = 'C' } }
  } catch {}
}
try {
  $zs = Get-CimInstance -ClassName Win32_PerfFormattedData_Counters_ThermalZoneInformation -ErrorAction Stop
  foreach ($z in $zs) { $r += [pscustomobject]@{ o = 'ACPI'; n = [string]$z.Name; v = [double]$z.Temperature; u = 'K' } }
} catch {}
if ($r.Count -eq 0) { '[]' } else { $r | ConvertTo-Json -Compress }
"""


def _leer_temperaturas():
    """Lista de {nombre, c, fuente}. En Windows usa LibreHardwareMonitor si corre y el sensor ACPI de Windows."""
    temps = []
    if not _ES_WINDOWS:
        try:
            import psutil
            for chip, lst in (psutil.sensors_temperatures() or {}).items():
                for s in lst[:3]:
                    if s.current and 0 < s.current < 130:
                        temps.append({"nombre": f"{chip}: {s.label or 'temp'}", "c": round(float(s.current), 1), "fuente": chip})
        except Exception:
            pass
        return temps
    raw = _ps(_TEMP_PS, timeout=18)
    if not raw:
        return temps
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
    except Exception:
        return temps
    vistos = set()
    for d in data or []:
        try:
            v = float(d.get("v") or 0)
            u = d.get("u") or "C"
            if u == "K":
                v = v - 273.15
            if not (0 < v < 130):
                continue
            o = str(d.get("o") or "")
            n = str(d.get("n") or "").strip()
            nombre = f"{o}: {n}" if o in ("LibreHardwareMonitor", "OpenHardwareMonitor") else f"Sensor ACPI ({n})"
            if nombre in vistos:
                continue
            vistos.add(nombre)
            temps.append({"nombre": nombre, "c": round(v, 1), "fuente": o})
        except Exception:
            continue
    orden = {"LibreHardwareMonitor": 0, "OpenHardwareMonitor": 1, "ACPI": 2}
    temps.sort(key=lambda t: orden.get(t["fuente"], 9))
    return temps[:8]


def _bateria_pc():
    """Bateria de la PC por la API de Windows (porcentaje, conectada, cargando)."""
    out = {"pct": None, "conectado": None, "cargando": None}
    if not _ES_WINDOWS:
        try:
            import psutil
            b = psutil.sensors_battery()
            if b:
                out = {"pct": int(round(b.percent)), "conectado": bool(b.power_plugged), "cargando": bool(b.power_plugged) and b.percent < 100}
        except Exception:
            pass
        return out
    try:
        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
        st = SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            if st.BatteryLifePercent == 255 or (st.BatteryFlag & 128 and st.BatteryFlag != 255):
                out = {"pct": None, "conectado": st.ACLineStatus == 1, "cargando": False}
            else:
                out = {"pct": int(st.BatteryLifePercent), "conectado": st.ACLineStatus == 1,
                       "cargando": bool(st.BatteryFlag & 8)}
    except Exception:
        pass
    return out


# ------------------------------------------------------------------ iPhone (USB / iTunes)
def _pnp_apple():
    """Dispositivos Apple presentes en USB (segun Windows)."""
    if not _ES_WINDOWS:
        return []
    raw = _ps("Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\\VID_05AC*' } | Select-Object FriendlyName,Class,Status | ConvertTo-Json -Compress", timeout=15)
    if not raw:
        return []
    try:
        d = json.loads(raw)
        if isinstance(d, dict):
            d = [d]
        return [{"nombre": str(x.get("FriendlyName") or ""), "clase": str(x.get("Class") or "")} for x in d if isinstance(x, dict)]
    except Exception:
        return []


def _usbmux_peticion(sock, msg):
    body = plistlib.dumps(msg)
    sock.sendall(struct.pack("<IIII", 16 + len(body), 1, 8, 1) + body)
    cab = b""
    while len(cab) < 16:
        c = sock.recv(16 - len(cab))
        if not c:
            raise IOError("usbmux cerro")
        cab += c
    tam = struct.unpack("<IIII", cab)[0]
    datos = b""
    while len(datos) < tam - 16:
        c = sock.recv(tam - 16 - len(datos))
        if not c:
            break
        datos += c
    return plistlib.loads(datos)


def _iphone_puro():
    """Fallback sin dependencias: habla usbmux/lockdown en 127.0.0.1:27015 (lo abre iTunes/AMDS)."""
    try:
        s = socket.create_connection(("127.0.0.1", 27015), timeout=2)
    except Exception:
        return None
    try:
        r = _usbmux_peticion(s, {"MessageType": "ListDevices", "ClientVersionString": "macra-panel", "ProgName": "MACRA_Panel", "kLibUSBMuxVersion": 3})
    except Exception:
        s.close()
        return None
    finally:
        try:
            s.close()
        except Exception:
            pass
    devs = r.get("DeviceList") or []
    for d in devs:
        pr = d.get("Properties") or {}
        if not pr.get("SerialNumber"):
            continue
        info = {"serial": pr.get("SerialNumber"), "conexion": pr.get("ConnectionType")}
        try:
            s = socket.create_connection(("127.0.0.1", 27015), timeout=2)
            rc = _usbmux_peticion(s, {"MessageType": "Connect", "DeviceID": d.get("DeviceID"), "PortNumber": socket.htons(62078),
                                      "ProgName": "MACRA_Panel", "kLibUSBMuxVersion": 3})
            if rc.get("Number", 1) != 0:
                s.close()
                return info

            def enviar(obj):
                b = plistlib.dumps(obj)
                s.sendall(struct.pack(">I", len(b)) + b)

            def recibir():
                h = b""
                while len(h) < 4:
                    c = s.recv(4 - len(h))
                    if not c:
                        raise IOError("lockdown cerro")
                    h += c
                n = struct.unpack(">I", h)[0]
                buf = b""
                while len(buf) < n:
                    c = s.recv(n - len(buf))
                    if not c:
                        break
                    buf += c
                return plistlib.loads(buf)

            def valor(key=None, domain=None):
                req = {"Label": "MACRA_Panel", "Request": "GetValue"}
                if key:
                    req["Key"] = key
                if domain:
                    req["Domain"] = domain
                enviar(req)
                resp = recibir()
                if resp.get("Error") not in (None, "Success"):
                    return None
                return resp.get("Value")

            for k, campo in (("DeviceName", "DeviceName"), ("ProductType", "ProductType"), ("ProductVersion", "ProductVersion"), ("DeviceClass", "DeviceClass")):
                v = valor(key=k)
                if isinstance(v, str):
                    info[campo] = v
            b = valor(domain="com.apple.mobile.battery")
            if isinstance(b, dict):
                info["battery"] = b.get("BatteryCurrentCapacity")
                if b.get("BatteryIsCharging") is not None:
                    info["charging"] = bool(b.get("BatteryIsCharging"))
                if b.get("ExternalConnected") is not None:
                    info["external"] = bool(b.get("ExternalConnected"))
            try:
                s.close()
            except Exception:
                pass
        except Exception as e:
            info["error"] = f"{type(e).__name__}: {str(e)[:90]}"
        return info
    return None


def _iphone_pmd():
    """Lee el iPhone con pymobiledevice3 si esta instalado; si no, usa el protocolo propio."""
    try:
        import asyncio
        from pymobiledevice3.usbmux import list_devices
        from pymobiledevice3.lockdown import create_using_usbmux
    except Exception:
        return _iphone_puro()
    try:
        devs = asyncio.run(list_devices())
    except Exception:
        return _iphone_puro()
    if not devs:
        return None
    for d in devs:
        serial = getattr(d, "serial", None)
        tipo = getattr(d, "connection_type", None)
        info = {"serial": serial, "conexion": tipo}
        try:
            ld = create_using_usbmux(serial=serial, autopair=False, connection_type=tipo)
            try:
                for key in ("DeviceName", "ProductType", "ProductVersion", "DeviceClass", "BuildVersion"):
                    try:
                        v = ld.get_value(key=key)
                        if isinstance(v, str):
                            info[key] = v
                    except Exception:
                        pass
                try:
                    b = ld.get_value(domain="com.apple.mobile.battery")
                    if isinstance(b, dict):
                        info["battery"] = b.get("BatteryCurrentCapacity")
                        if b.get("BatteryIsCharging") is not None:
                            info["charging"] = bool(b.get("BatteryIsCharging"))
                        if b.get("ExternalConnected") is not None:
                            info["external"] = bool(b.get("ExternalConnected"))
                except Exception:
                    pass
            finally:
                try:
                    ld.close()
                except Exception:
                    pass
        except Exception as e:
            info["error"] = f"{type(e).__name__}: {str(e)[:90]}"
        return info
    return None


def _estado_iphone():
    info = {"conectado": False, "nombre": None, "modelo": None, "ios": None,
            "bateria_pct": None, "cargando": None, "externo": None, "serial": None,
            "fuente": "USB / iTunes", "nota": None}
    pnp = _cacheado("pnp", 6, _pnp_apple) or []
    det = _cacheado("iphone", 9, _iphone_pmd) or None
    if det and det.get("serial"):
        info["conectado"] = True
        info["serial"] = det.get("serial")
        info["nombre"] = det.get("DeviceName") or "iPhone"
        info["modelo"] = det.get("ProductType")
        info["ios"] = det.get("ProductVersion")
        info["bateria_pct"] = det.get("battery")
        info["cargando"] = det.get("charging")
        info["externo"] = det.get("external")
        info["fuente"] = "USB / iTunes (datos del iPhone)"
        if det.get("error"):
            info["nota"] = "Datos parciales: " + det["error"]
    elif pnp:
        apple = [d for d in pnp if d.get("nombre")]
        iphone = next((d["nombre"] for d in apple if "iphone" in d["nombre"].lower() or "ipad" in d["nombre"].lower()), None)
        # Solo cuenta como iPhone si Windows ve un iPhone/iPad o un dispositivo movil Apple; un teclado/mouse Apple no.
        if iphone or any("apple mobile device" in d["nombre"].lower() for d in apple):
            info["conectado"] = True
            info["nombre"] = iphone or "iPhone (USB)"
            info["fuente"] = "USB (detectado por Windows)"
            info["nota"] = "El iPhone esta conectado. Para leer nombre, modelo, iOS y bateria: abre iTunes, desbloquea el iPhone y acepta 'Confiar'."
    return info


# ------------------------------------------------------------------ acciones de PC
VK_MODS = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B}
VK_TECLAS = {
    "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23,
    "pgup": 0x21, "pgdn": 0x22, "print": 0x2C,
}
VK_TECLAS.update({f"f{i}": 0x6F + i for i in range(1, 13)})
VK_EXTENDIDAS = {0x2E, 0x26, 0x28, 0x25, 0x27, 0x24, 0x23, 0x21, 0x22, 0x5B, 0x2C, 0x90}


def _vk_de(nombre):
    n = (nombre or "").strip().lower()
    if n in VK_MODS:
        return VK_MODS[n], False
    if n in VK_TECLAS:
        vk = VK_TECLAS[n]
        return vk, (vk in VK_EXTENDIDAS)
    if len(n) == 1 and (n.isalpha() or n.isdigit()):
        vk = ord(n.upper())
        return vk, False
    return None, False


def _combo_valido(combo):
    if not isinstance(combo, str) or len(combo) > 40:
        return False
    partes = [p.strip().lower() for p in combo.split("+") if p.strip()]
    if not partes:
        return False
    mods = [p for p in partes if p in VK_MODS]
    teclas = [p for p in partes if p not in VK_MODS]
    if len(teclas) != 1 or len(mods) != len(set(mods)):
        return False
    return _vk_de(teclas[0])[0] is not None


def _user32():
    return ctypes.windll.user32


def _pulsar_vk(vk, ext=False):
    user32 = _user32()
    ban = 0x0001 if ext else 0
    user32.keybd_event(vk, 0, ban, 0)
    time.sleep(0.015)
    user32.keybd_event(vk, 0, ban | 0x0002, 0)


def _enviar_combo(combo):
    if not _ES_WINDOWS or not _combo_valido(combo):
        return False, "Atajo no permitido."
    partes = [p.strip().lower() for p in combo.split("+") if p.strip()]
    mods = [p for p in partes if p in VK_MODS]
    tecla = [p for p in partes if p not in VK_MODS][0]
    vk, ext = _vk_de(tecla)
    user32 = _user32()
    bajados = []
    try:
        for m in mods:
            mv = VK_MODS[m]
            user32.keybd_event(mv, 0, 0, 0)
            bajados.append(mv)
        time.sleep(0.03)
        ban = 0x0001 if ext else 0
        user32.keybd_event(vk, 0, ban, 0)
        time.sleep(0.025)
        user32.keybd_event(vk, 0, ban | 0x0002, 0)
    finally:
        for mv in reversed(bajados):
            user32.keybd_event(mv, 0, 0x0002, 0)
    return True, "Atajo enviado: " + combo


def _tecla_media(vk):
    if not _ES_WINDOWS:
        return False
    try:
        _user32().keybd_event(vk, 0, 0, 0)
        time.sleep(0.02)
        _user32().keybd_event(vk, 0, 0x0002, 0)
        return True
    except Exception:
        return False


def _protocolo_existe(proto):
    if not _ES_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, proto):
            return True
    except Exception:
        return False


def _itunes_instalado():
    if not _ES_WINDOWS:
        return False
    if os.path.exists(r"C:\Program Files\WindowsApps"):
        try:
            if any(n.startswith("AppleInc.iTunes") for n in os.listdir(r"C:\Program Files\WindowsApps")):
                return True
        except Exception:
            pass
    return os.path.exists(r"C:\Program Files\iTunes\iTunes.exe")


def _apps_disponibles():
    disp = ["explorador", "calculadora", "notas", "navegador", "configuracion"]
    try:
        if os.path.exists(os.path.join(os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe")):
            disp.append("spotify")
    except Exception:
        pass
    if _protocolo_existe("whatsapp"):
        disp.append("whatsapp")
    if _itunes_instalado():
        disp.append("itunes")
    return disp


def _abrir_app(app):
    if not _ES_WINDOWS:
        return False, "Solo Windows."
    try:
        if app == "explorador":
            subprocess.Popen(["explorer.exe"])
        elif app == "calculadora":
            subprocess.Popen(["calc.exe"])
        elif app == "notas":
            subprocess.Popen(["notepad.exe"])
        elif app == "configuracion":
            os.startfile("ms-settings:")
        elif app == "navegador":
            os.startfile("https://www.google.com")
        elif app == "spotify":
            os.startfile("spotify:")
        elif app == "whatsapp":
            os.startfile("whatsapp:")
        elif app == "itunes":
            subprocess.Popen(["explorer.exe", r"shell:AppsFolder\AppleInc.iTunes_nzyj5cx40ttqa!iTunes"])
        else:
            return False, "App no permitida."
        return True, "Abriendo en la PC: " + app
    except Exception as e:
        return False, f"No se pudo abrir {app}: {e}"


def _click_parar():
    est = _click.get("estado")
    if est:
        est["stop"].set()
    _click["estado"] = None


def _click_uno():
    if not _ES_WINDOWS:
        return False, "Solo Windows."
    try:
        user32 = _user32()
        user32.mouse_event(0x0002, 0, 0, 0, 0)  # boton izquierdo abajo
        time.sleep(0.012)
        user32.mouse_event(0x0004, 0, 0, 0, 0)  # boton izquierdo arriba
        return True, "1 clic enviado a la PC"
    except Exception as e:
        return False, f"No se pudo hacer clic: {e}"


def _click_inicio(cps=10, segundos=10):
    if not _ES_WINDOWS:
        return False, "Solo Windows."
    try:
        cps = int(cps)
    except Exception:
        cps = 10
    try:
        segundos = int(segundos)
    except Exception:
        segundos = 10
    cps = max(1, min(25, cps))
    segundos = max(1, min(120, segundos))
    _click_parar()
    est = {"activo": True, "cps": cps, "hasta": time.time() + segundos, "hechos": 0, "stop": threading.Event()}
    _click["estado"] = est

    def _bucle():
        user32 = _user32()
        intervalo = 1.0 / cps
        sig = time.time()
        while not est["stop"].is_set() and time.time() < est["hasta"]:
            user32.mouse_event(0x0002, 0, 0, 0, 0)
            user32.mouse_event(0x0004, 0, 0, 0, 0)
            est["hechos"] += 1
            sig += intervalo
            d = sig - time.time()
            if d > 0:
                est["stop"].wait(d)
            else:
                sig = time.time()
        est["activo"] = False
        if _click.get("estado") is est:
            _click["estado"] = None
        _registrar(f"Click rapido terminado ({est['hechos']} clics a {cps}/s)")

    threading.Thread(target=_bucle, daemon=True, name="macra-autoclick").start()
    _registrar(f"Click rapido iniciado: {cps} clics/s por {segundos} s")
    return True, f"Click rapido: {cps} clics/s durante {segundos} s"


def _click_estado():
    est = _click.get("estado")
    if est and est.get("activo") and est["hasta"] > time.time():
        return {"activo": True, "cps": est["cps"], "restante": round(est["hasta"] - time.time(), 1), "hechos": est["hechos"]}
    return {"activo": False, "cps": 0, "restante": 0, "hechos": est["hechos"] if est else 0}


def _boost_pc_bg():
    try:
        import booster_pc as bp
        r = bp.boost_pc_completo()
        ok = bool(r.get("ok", True)) if isinstance(r, dict) else True
        resumen = "Boost PC aplicado" if ok else "Boost PC con avisos"
        _registrar(resumen)
    except Exception as e:
        _registrar("Boost PC fallo: " + str(e)[:80], ok=False)


def _limpiar_sistema_bg():
    try:
        import optimizador_pc as op
        r = op.limpiar_sistema_pc(elevar=False)
        mb = r.get("liberado_mb", 0) if isinstance(r, dict) else 0
        _registrar(f"Limpieza del sistema: {mb} MB liberados (lo que necesita admin se hace desde MACRA PC)")
    except Exception as e:
        _registrar("Limpieza del sistema fallo: " + str(e)[:80], ok=False)


def _bloquear_pc():
    if not _ES_WINDOWS:
        return False, "Solo Windows."
    try:
        _user32().LockWorkStation()
        return True, "PC bloqueada"
    except Exception as e:
        return False, f"No se pudo bloquear: {e}"


def ejecutar_accion(datos):
    """Ejecuta una accion pedida por el panel (solo acciones de la lista blanca)."""
    if not isinstance(datos, dict):
        return False, "Datos invalidos."
    acc = str(datos.get("accion") or "").strip().lower()
    if acc == "ping":
        return True, "pong"
    if acc == "media":
        v = str(datos.get("v") or "")
        vk = {"prev": 0xB1, "play_pause": 0xB3, "next": 0xB0, "stop": 0xB2}.get(v)
        if not vk:
            return False, "Multimedia no valida."
        ok = _tecla_media(vk)
        _registrar("Multimedia: " + v, ok)
        return (ok, "Multimedia: " + v) if ok else (False, "No se pudo enviar multimedia.")
    if acc == "vol":
        v = str(datos.get("v") or "")
        vk = {"mute": 0xAD, "down": 0xAE, "up": 0xAF}.get(v)
        if not vk:
            return False, "Volumen no valido."
        ok = _tecla_media(vk)
        _registrar("Volumen: " + v, ok)
        return (ok, "Volumen: " + v) if ok else (False, "No se pudo cambiar el volumen.")
    if acc == "hotkey":
        ok, msg = _enviar_combo(str(datos.get("combo") or ""))
        _registrar(msg, ok)
        return ok, msg
    if acc == "abrir":
        app = str(datos.get("app") or "").strip().lower()
        if app not in _cacheado("disp", 60, _apps_disponibles):
            return False, "Esa app no esta disponible."
        ok, msg = _abrir_app(app)
        _registrar(msg, ok)
        return ok, msg
    if acc == "click_uno":
        ok, msg = _click_uno()
        if ok:
            _registrar("1 clic")
        return ok, msg
    if acc == "click_inicio":
        ok, msg = _click_inicio(datos.get("cps", 10), datos.get("segundos", 10))
        return ok, msg
    if acc == "click_parar":
        activo = _click_estado().get("activo")
        _click_parar()
        if activo:
            _registrar("Click rapido detenido")
            return True, "Click rapido detenido"
        return True, "No habia clics activos"
    if acc == "boost_pc":
        threading.Thread(target=_boost_pc_bg, daemon=True).start()
        return True, "Aplicando Boost PC en la PC…"
    if acc == "limpiar_sistema":
        threading.Thread(target=_limpiar_sistema_bg, daemon=True).start()
        return True, "Limpiando temporales y basura segura del sistema…"
    if acc == "bloquear":
        ok, msg = _bloquear_pc()
        _registrar(msg, ok)
        return ok, msg
    return False, "Accion no permitida."


# ------------------------------------------------------------------ estado que consume la app
def estado_panel():
    est = {"ok": True, "pc": {"nombre": socket.gethostname(), "hora": datetime.now().strftime("%H:%M")},
           "cpu": {}, "ram": {}, "disco": {}, "bateria": {}, "temperaturas": [], "iphone": {},
           "click": _click_estado(), "abrir_disponibles": [], "acciones": [], "servidor": {"version": VERSION, "puerto": _puerto}}
    try:
        import psutil
        est["cpu"] = {"pct": round(psutil.cpu_percent(interval=None), 1), "nucleos": psutil.cpu_count(logical=True)}
        vm = psutil.virtual_memory()
        est["ram"] = {"pct": round(vm.percent, 1), "usada_gb": round(vm.used / 1073741824.0, 2),
                      "total_gb": round(vm.total / 1073741824.0, 2), "libre_gb": round(vm.available / 1073741824.0, 2)}
        du = psutil.disk_usage("C:\\" if _ES_WINDOWS else "/")
        est["disco"] = {"pct": round(du.percent, 1), "libre_gb": round(du.free / 1073741824.0, 1), "total_gb": round(du.total / 1073741824.0, 1)}
        try:
            est["uptime_h"] = round((time.time() - psutil.boot_time()) / 3600.0, 1)
        except Exception:
            pass
    except Exception:
        pass
    est["bateria"] = _bateria_pc()
    est["temperaturas"] = _cacheado_async("temps", 5, _leer_temperaturas, []) or []
    est["iphone"] = _cacheado_async("iphone_estado", 5, _estado_iphone, {"conectado": False}) or {"conectado": False}
    est["abrir_disponibles"] = _cacheado_async("disp", 60, _apps_disponibles, []) or []
    est["servidor"]["calentando"] = not any(k in _cache for k in ("temps", "iphone_estado"))
    with _lock:
        est["acciones"] = list(_ultimas)[-6:]
    return est


# ------------------------------------------------------------------ servidor HTTP
def _token_archivo():
    try:
        carpeta = os.path.join(_base(), "datos")
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, "panel_iphone_token.txt")
        if os.path.exists(ruta):
            with open(ruta, "r", encoding="utf-8") as f:
                t = f.read().strip()
            if len(t) >= 4:
                return t
        t = secrets.token_hex(3)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(t)
        return t
    except Exception:
        return secrets.token_hex(3)


class _Handler(BaseHTTPRequestHandler):
    server_version = "MACRAPanel/" + VERSION

    def log_message(self, fmt, *args):
        pass

    def _auth(self, qs):
        try:
            k = self.headers.get("X-MACRA-Key") or (qs.get("k") or [""])[0]
            return bool(k) and bool(_token) and secrets.compare_digest(str(k), str(_token))
        except Exception:
            return False

    def _enviar(self, code, cuerpo, ctype):
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(cuerpo)
        except Exception:
            pass

    def _json(self, code, obj):
        self._enviar(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        try:
            u = urlparse(self.path)
            ruta = u.path
            qs = parse_qs(u.query)
            if ruta in ("/", "/index.html"):
                if _ui is None:
                    self._enviar(500, "Falta iphone_panel_ui.py", "text/plain; charset=utf-8")
                    return
                self._enviar(200, _ui.HTML, "text/html; charset=utf-8")
                return
            if ruta == "/manifest.webmanifest":
                if _ui is None:
                    self._enviar(404, "{}", "application/manifest+json")
                    return
                m = dict(_ui.MANIFEST)
                m["start_url"] = "/?k=" + str(_token or "")
                m["scope"] = "/"
                self._enviar(200, json.dumps(m, ensure_ascii=False), "application/manifest+json; charset=utf-8")
                return
            if ruta == "/icon.png":
                if _icon is None:
                    self._enviar(404, "", "image/png")
                    return
                import base64
                try:
                    s = int((qs.get("s") or ["180"])[0])
                except Exception:
                    s = 180
                b64 = _icon.ICONO_512 if s >= 256 else (_icon.ICONO_192 if s >= 190 else _icon.ICONO_180)
                self._enviar(200, base64.b64decode(b64), "image/png")
                return
            if ruta == "/favicon.ico":
                self._enviar(204, b"", "image/x-icon")
                return
            if ruta == "/api/estado":
                if not self._auth(qs):
                    self._json(403, {"ok": False, "msg": "Clave incorrecta. Abre el enlace o el QR que muestra MACRA PC."})
                    return
                self._json(200, estado_panel())
                return
            self._json(404, {"ok": False, "msg": "No encontrado"})
        except Exception as e:
            try:
                self._json(500, {"ok": False, "msg": str(e)[:120]})
            except Exception:
                pass

    def do_POST(self):
        try:
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            if u.path != "/api/accion":
                self._json(404, {"ok": False, "msg": "No encontrado"})
                return
            if not self._auth(qs):
                self._json(403, {"ok": False, "msg": "Clave incorrecta. Vuelve a abrir el enlace de MACRA PC."})
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except Exception:
                n = 0
            if n <= 0 or n > 8192:
                self._json(400, {"ok": False, "msg": "Solicitud invalida"})
                return
            try:
                datos = json.loads(self.rfile.read(n).decode("utf-8", "replace"))
            except Exception:
                self._json(400, {"ok": False, "msg": "JSON invalido"})
                return
            ok, msg = ejecutar_accion(datos)
            self._json(200, {"ok": bool(ok), "msg": msg})
        except Exception as e:
            try:
                self._json(500, {"ok": False, "msg": str(e)[:120]})
            except Exception:
                pass


def _calentar_cache():
    """Pre-calcula sensores e iPhone en segundo plano para que /api/estado responda al instante."""
    try:
        import psutil
        psutil.cpu_percent(interval=None)
    except Exception:
        pass
    while not _parar.is_set():
        for clave, ttl, fn in (("temps", 5, _leer_temperaturas), ("pnp", 6, _pnp_apple),
                               ("iphone", 9, _iphone_pmd), ("disp", 60, _apps_disponibles),
                               ("iphone_estado", 5, _estado_iphone)):
            if _parar.is_set():
                break
            try:
                _cacheado(clave, ttl, fn)
            except Exception:
                pass
        _parar.wait(1.5)


def iniciar(puerto=None):
    """Arranca el servidor del panel. Devuelve {ok, url, ip, puerto, token, error}."""
    global _srv, _hilo, _puerto, _token
    with _lock:
        if _srv is not None:
            return {"ok": True, "url": f"http://{ip_local()}:{_puerto}/?k={_token}", "ip": ip_local(), "puerto": _puerto, "token": _token, "error": None}
        try:
            _puerto = int(puerto or PUERTO_DEFECTO)
        except Exception:
            _puerto = PUERTO_DEFECTO
        _token = _token_archivo()
        try:
            _parar.clear()
            _srv = _PanelServer(("0.0.0.0", _puerto), _Handler)
        except Exception as e:
            _srv = None
            return {"ok": False, "url": None, "ip": ip_local(), "puerto": _puerto, "token": _token,
                    "error": f"No se pudo abrir el puerto {_puerto}: {e}. Cierra otro programa que lo use o prueba otro puerto."}
        _hilo = threading.Thread(target=_srv.serve_forever, kwargs={"poll_interval": 0.4}, daemon=True, name="macra-iphone-panel")
        _hilo.start()
        threading.Thread(target=_calentar_cache, daemon=True, name="macra-panel-sensores").start()
        _registrar("Panel del celular iniciado")
    ip = ip_local()
    return {"ok": True, "url": f"http://{ip}:{_puerto}/?k={_token}", "ip": ip, "puerto": _puerto, "token": _token, "error": None}


def detener():
    global _srv, _hilo
    _click_parar()
    _parar.set()
    with _lock:
        srv, hilo = _srv, _hilo
        _srv = None
        _hilo = None
    if srv is None:
        return False, "El panel iPhone no estaba encendido."
    try:
        srv.shutdown()
        srv.server_close()
    except Exception:
        pass
    try:
        if hilo and hilo.is_alive():
            hilo.join(timeout=2)
    except Exception:
        pass
    _registrar("Panel del celular detenido")
    return True, "Panel del celular detenido."


def estado_servidor():
    ip = ip_local()
    activo = _srv is not None
    return {"activo": activo, "ip": ip, "puerto": _puerto if activo else None, "token": _token if activo else None,
            "url": f"http://{ip}:{_puerto}/?k={_token}" if activo else None}


def red_local_info():
    """Red Wi-Fi actual (nombre y categoria) y si hay regla de Firewall con 'MACRA' en el nombre. Solo lectura."""
    info = {"red": None, "categoria": None, "regla_macra": None}
    if not _ES_WINDOWS:
        return info
    raw = _ps(
        "$n = Get-NetConnectionProfile -ErrorAction SilentlyContinue | Select-Object -First 1 Name,NetworkCategory; "
        "$f = @(Get-NetFirewallRule -Direction Inbound -Enabled True -ErrorAction SilentlyContinue | "
        "Where-Object { $_.DisplayName -like '*MACRA*' }).Count; "
        "$o = [pscustomobject]@{ red = [string]$n.Name; cat = [string]$n.NetworkCategory; regla = [int]$f }; "
        "$o | ConvertTo-Json -Compress", timeout=15)
    try:
        d = json.loads(raw) if raw else {}
        info["red"] = d.get("red") or None
        info["categoria"] = d.get("cat") or None
        info["regla_macra"] = d.get("regla")
    except Exception:
        pass
    return info


def permitir_firewall(puerto=None):
    """Pide permiso de administrador (UAC) y crea una regla de entrada TCP para el panel."""
    if not _ES_WINDOWS:
        return False, "Solo Windows."
    try:
        p = int(puerto or _puerto or PUERTO_DEFECTO)
    except Exception:
        p = PUERTO_DEFECTO
    ps = (f"New-NetFirewallRule -DisplayName 'MACRA Panel {p}' -Direction Inbound -Action Allow "
          f"-Protocol TCP -LocalPort {p} -Profile Private,Public | Out-Null")
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe",
                                               f'-NoProfile -WindowStyle Hidden -Command "{ps}"', None, 0)
        if int(r) > 32:
            return True, (f"Se pidio permiso de administrador para abrir el puerto {p} en el Firewall de Windows "
                          f"(regla 'MACRA Panel {p}'). Si aceptas el aviso, el celular ya podra conectarse.")
        return False, "No se acepto el permiso de administrador; el Firewall sigue igual."
    except Exception as e:
        return False, f"No se pudo pedir permiso para el Firewall: {e}"


def qr_matriz(texto):
    """Matriz booleana del QR (lista de filas) o None si qrcode no esta instalado."""
    try:
        import qrcode
        q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=0)
        q.add_data(texto)
        q.make(fit=True)
        return q.get_matrix()
    except Exception:
        return None


def _cli(argv):
    cmd = (argv[1] if len(argv) > 1 else "info").lower()
    if cmd in ("servir", "run"):
        p = None
        if len(argv) > 2:
            try:
                p = int(argv[2])
            except Exception:
                p = None
        r = iniciar(p)
        if not r["ok"]:
            print(r["error"])
            return 1
        print("Panel del celular activo. Abre en Chrome (Android) o Safari (iPhone), misma Wi-Fi:")
        print(r["url"])
        print("Ctrl+C para detener.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            detener()
        return 0
    if cmd == "info":
        print(json.dumps({"servidor": estado_servidor(), "estado": estado_panel()}, ensure_ascii=False, indent=1))
        return 0
    if cmd == "probar":
        # Autoprueba: levanta el servidor, consulta estado y verifica que sin clave responda 403.
        import urllib.request
        import urllib.error
        r = iniciar()
        if not r["ok"]:
            print("ERROR:", r["error"])
            return 1
        try:
            base = f"http://127.0.0.1:{r['puerto']}"
            with urllib.request.urlopen(base + "/", timeout=5) as resp:
                html = resp.read().decode("utf-8", "replace")
            req = urllib.request.Request(base + "/api/estado", headers={"X-MACRA-Key": r["token"]})
            with urllib.request.urlopen(req, timeout=8) as resp:
                est = json.loads(resp.read().decode("utf-8"))
            try:
                urllib.request.urlopen(base + "/api/estado", timeout=5)
                sin_clave = "200 (MAL)"
            except urllib.error.HTTPError as e:
                sin_clave = str(e.code)
            print("HTML bytes:", len(html), "| 'MACRA' en HTML:", "MACRA" in html)
            print("estado ok:", est.get("ok"), "| cpu:", est.get("cpu"), "| ram %:", (est.get("ram") or {}).get("pct"))
            print("disco:", est.get("disco"), "| bateria:", est.get("bateria"))
            print("temperaturas:", est.get("temperaturas"))
            print("iphone:", est.get("iphone"))
            print("disponibles:", est.get("abrir_disponibles"), "| sin clave ->", sin_clave)
        finally:
            detener()
        return 0
    print("Uso: iphone_panel.py servir [puerto] | info | probar")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(_cli(sys.argv))
    except KeyboardInterrupt:
        detener()
