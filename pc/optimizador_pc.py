# -*- coding: utf-8 -*-
"""
optimizador_pc.py - Modulo MACRA para PC (Windows y macOS)
- Lista apps instaladas con tamano, fecha y editor; desinstala las que ya no usas.
- Lista programas de inicio y permite desactivarlos (con respaldo para restaurar).
- Estado del sistema (CPU, RAM, disco, procesos que mas consumen).
- Limpieza segura: temporales viejos y papelera.
- Panel grafico (Tkinter) y modo consola.

Uso consola:
  python optimizador_pc.py estado
  python optimizador_pc.py apps [--grandes 20]
  python optimizador_pc.py candidatas
  python optimizador_pc.py inicio
  python optimizador_pc.py desinstalar "Nombre exacto o parte"
  python optimizador_pc.py limpiar [--dias 3] [--sin-papelera]
  python optimizador_pc.py panel
"""

import os
import re
import sys
import json
import time
import shutil
import ctypes
import platform
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pantalla_pc  # espejo/control del celular (scrcpy + ADB)

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BASE = Path(sys.executable).resolve().parent
elif os.name == "nt":
    BASE = Path("C:/MACRA")
else:
    BASE = Path.home() / "MACRA"
CARPETA_RESPALDOS = BASE / "respaldos_pc"
EXT_IMG_IGNORADAS = {".ico"}


def _log(msg):
    try:
        print(msg, flush=True)
    except Exception:
        try:
            print(msg.encode("ascii", "replace").decode("ascii"), flush=True)
        except Exception:
            pass


def _ahora():
    return datetime.now()


def _fmt_mb(mb):
    mb = float(mb or 0)
    if mb >= 1024:
        return f"{mb / 1024.0:.2f} GB"
    return f"{mb:.1f} MB"


# ==============================================================================
# WINDOWS: apps instaladas (registro Uninstall)
# ==============================================================================

def _leer_valor(key, nombre):
    try:
        import winreg
        with winreg.OpenKey(key, "", 0, winreg.KEY_READ) as k:
            v, t = winreg.QueryValueEx(k, nombre)
            if isinstance(v, bytes):
                # REG_SZ con bytes nulos
                try:
                    return v.decode("utf-8", "replace").strip("\x00 ")
                except Exception:
                    return ""
            return v
    except Exception:
        return None


def _listar_registro_uninstall():
    import winreg
    rutas = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    out = []
    for hive, ruta in rutas:
        try:
            with winreg.OpenKey(hive, ruta, 0, winreg.KEY_READ) as base:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(base, i)
                        i += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(base, sub, 0, winreg.KEY_READ) as k:
                            nombre = _leer_valor(k, "DisplayName")
                            if not nombre:
                                continue
                            if str(_leer_valor(k, "SystemComponent") or "0") == "1":
                                continue
                            if _leer_valor(k, "ParentKeyName"):
                                continue
                            if str(_leer_valor(k, "ReleaseType") or "").lower() in (
                                "update", "hotfix", "security update", "update rollup"
                            ):
                                continue
                            if str(_leer_valor(k, "NoRemove") or "0").lower() == "yes":
                                continue
                            kb = _leer_valor(k, "EstimatedSize") or 0
                            try:
                                mb = round(float(kb) / 1024.0, 1)
                            except Exception:
                                mb = 0.0
                            fecha = str(_leer_valor(k, "InstallDate") or "")
                            if re.match(r"^\d{8}$", fecha):
                                fecha_txt = f"{fecha[0:4]}-{fecha[4:6]}-{fecha[6:8]}"
                            else:
                                fecha_txt = ""
                            out.append({
                                "nombre": str(nombre).strip(),
                                "version": str(_leer_valor(k, "DisplayVersion") or "").strip(),
                                "editor": str(_leer_valor(k, "Publisher") or "").strip(),
                                "fecha": fecha_txt,
                                "tamano_mb": mb,
                                "ubicacion": str(_leer_valor(k, "InstallLocation") or "").strip(),
                                "uninstall": str(_leer_valor(k, "UninstallString") or "").strip(),
                                "quiet": str(_leer_valor(k, "QuietUninstallString") or "").strip(),
                                "origen": "registro",
                            })
                    except Exception:
                        continue
        except Exception:
            continue
    # quitar duplicados por nombre (preferir el que tenga uninstall)
    uniq = {}
    for p in out:
        k = p["nombre"].lower()
        if k not in uniq or (not uniq[k]["uninstall"] and p["uninstall"]):
            uniq[k] = p
    return list(uniq.values())


def listar_apps_windows():
    apps = _listar_registro_uninstall()
    apps.sort(key=lambda a: (-float(a.get("tamano_mb") or 0), a["nombre"].lower()))
    return apps


# ==============================================================================
# macOS: apps
# ==============================================================================

def listar_apps_mac():
    out = []
    dirs = [Path("/Applications"), Path.home() / "Applications"]
    for d in dirs:
        if not d.exists():
            continue
        for p in sorted(d.glob("*.app")):
            mb = 0.0
            try:
                du = subprocess.run(["du", "-sk", str(p)], capture_output=True, text=True, timeout=30)
                mb = round(float(du.stdout.split()[0]) / 1024.0, 1)
            except Exception:
                pass
            fecha = ""
            try:
                fecha = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
            except Exception:
                pass
            out.append({
                "nombre": p.stem, "version": "", "editor": "", "fecha": fecha,
                "tamano_mb": mb, "ubicacion": str(p), "uninstall": "", "quiet": "",
                "origen": "app",
            })
    out.sort(key=lambda a: (-float(a.get("tamano_mb") or 0), a["nombre"].lower()))
    return out


def listar_apps():
    if os.name == "nt":
        return listar_apps_windows()
    if sys.platform == "darwin":
        return listar_apps_mac()
    return []


def candidatas_a_quitar(umbral_dias=180, min_mb=100):
    """Apps candidatas a revisar: grandes o instaladas hace mucho. NO desinstala nada."""
    apps = listar_apps()
    hoy = _ahora()
    res = []
    for a in apps:
        mb = float(a.get("tamano_mb") or 0)
        viejo = False
        if a.get("fecha"):
            try:
                d = datetime.strptime(a["fecha"][:10], "%Y-%m-%d")
                viejo = (hoy - d).days >= umbral_dias
            except Exception:
                viejo = False
        if mb >= min_mb or viejo:
            a = dict(a)
            a["motivo"] = []
            if mb >= min_mb:
                a["motivo"].append(f"ocupa {_fmt_mb(mb)}")
            if viejo:
                a["motivo"].append(f"instalada hace +{umbral_dias} dias")
            a["motivo"] = ", ".join(a["motivo"])
            res.append(a)
    # ordenar: primero las mas grandes
    res.sort(key=lambda a: (-float(a.get("tamano_mb") or 0), a["nombre"].lower()))
    return res


# ==============================================================================
# Inicio (arranque automatico)
# ==============================================================================

def _fecha_ok_para_nombre():
    return time.strftime("%Y%m%d_%H%M%S")


def listar_inicio_windows():
    import winreg
    out = []
    claves = [
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKCU Run"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU RunOnce"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "HKLM Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM RunOnce"),
    ]
    for hive, ruta, etiqueta in claves:
        try:
            with winreg.OpenKey(hive, ruta, 0, winreg.KEY_READ) as k:
                i = 0
                while True:
                    try:
                        nombre, valor, _t = winreg.EnumValue(k, i)
                        i += 1
                    except OSError:
                        break
                    out.append({
                        "nombre": nombre, "comando": str(valor),
                        "origen": etiqueta,
                        "hive": "HKCU" if hive == winreg.HKEY_CURRENT_USER else "HKLM",
                        "ruta": ruta, "tipo": "registro",
                    })
        except Exception:
            continue
    # carpetas de inicio
    carpetas = [
        (Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup", "Inicio usuario"),
        (Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs\Startup", "Inicio todos"),
    ]
    for c, etiqueta in carpetas:
        try:
            if c.exists():
                for p in sorted(c.iterdir()):
                    if p.is_file() and p.suffix.lower() in (".lnk", ".exe", ".bat", ".cmd", ".vbs", ".url"):
                        out.append({
                            "nombre": p.stem, "comando": str(p), "origen": etiqueta,
                            "hive": "CARPETA", "ruta": str(c), "tipo": "carpeta", "archivo": str(p),
                        })
        except Exception:
            continue
    return out


def listar_inicio():
    if os.name == "nt":
        return listar_inicio_windows()
    if sys.platform == "darwin":
        # macOS: elementos de inicio via osascript
        try:
            r = subprocess.run(
                ["osascript", "-e", 'tell application "System Events" to get the name of every login item'],
                capture_output=True, text=True, timeout=20,
            )
            txt = (r.stdout or "").strip()
            return [{"nombre": n.strip(), "comando": "(elemento de inicio de macOS)",
                     "origen": "Login Items", "hive": "MAC", "ruta": "", "tipo": "mac"} for n in txt.split(",") if n.strip()]
        except Exception:
            return []
    return []


def desactivar_inicio_windows(item):
    """Guarda respaldo del valor y lo quita del arranque. Devuelve (ok, msg)."""
    import winreg
    CARPETA_RESPALDOS.mkdir(parents=True, exist_ok=True)
    respaldo = CARPETA_RESPALDOS / f"inicio_{_fecha_ok_para_nombre()}.json"
    datos = {"item": item, "fecha": _ahora().isoformat()}
    if item.get("tipo") == "registro":
        hive = winreg.HKEY_CURRENT_USER if item.get("hive") == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        try:
            with winreg.OpenKey(hive, item["ruta"], 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as k:
                valor, tipo = winreg.QueryValueEx(k, item["nombre"])
                datos["valor"] = valor
                datos["tipo_valor"] = tipo
                json.dump(datos, open(respaldo, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                winreg.DeleteValue(k, item["nombre"])
            return True, f"Inicio desactivado: {item['nombre']} (respaldo en {respaldo.name})"
        except PermissionError:
            return False, f"Sin permisos para desactivar '{item['nombre']}' (requiere ejecutar como administrador)"
        except Exception as e:
            return False, f"No se pudo desactivar '{item['nombre']}': {e}"
    elif item.get("tipo") == "carpeta":
        try:
            origen = Path(item["archivo"])
            respaldo_dir = CARPETA_RESPALDOS / "inicio_carpetas"
            respaldo_dir.mkdir(parents=True, exist_ok=True)
            json.dump(datos, open(respaldo, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            shutil.move(str(origen), str(respaldo_dir / origen.name))
            return True, f"Inicio desactivado: {item['nombre']} (movido a respaldo)"
        except Exception as e:
            return False, f"No se pudo desactivar '{item['nombre']}': {e}"
    return False, "Tipo de inicio no soportado para desactivar automaticamente."


def restaurar_inicio_windows():
    """Restaura todos los respaldos de inicio guardados por MACRA."""
    import winreg
    restaurados = []
    if not CARPETA_RESPALDOS.exists():
        return restaurados
    for respaldo in sorted(CARPETA_RESPALDOS.glob("inicio_*.json")):
        try:
            datos = json.load(open(respaldo, encoding="utf-8"))
            item = datos.get("item", {})
            if item.get("tipo") == "registro" and "valor" in datos:
                hive = winreg.HKEY_CURRENT_USER if item.get("hive") == "HKCU" else winreg.HKEY_LOCAL_MACHINE
                with winreg.OpenKey(hive, item["ruta"], 0, winreg.KEY_SET_VALUE) as k:
                    winreg.SetValueEx(k, item["nombre"], 0, datos.get("tipo_valor", 1), datos["valor"])
                restaurados.append(item["nombre"])
                respaldo.unlink(missing_ok=True)
            elif item.get("tipo") == "carpeta":
                origen = CARPETA_RESPALDOS / "inicio_carpetas" / Path(item["archivo"]).name
                if origen.exists():
                    shutil.move(str(origen), str(item["archivo"]))
                    restaurados.append(item["nombre"])
                    respaldo.unlink(missing_ok=True)
        except Exception:
            continue
    return restaurados


# ==============================================================================
# Estado del sistema y procesos
# ==============================================================================

PROCESOS_PROTEGIDOS = {
    "system", "system idle process", "registry", "memory compression", "smss.exe", "csrss.exe",
    "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe", "fontdrvhost.exe",
    "dwm.exe", "explorer.exe", "spoolsv.exe", "audiodg.exe", "conhost.exe", "ctfmon.exe",
    "sihost.exe", "taskhostw.exe", "startmenuexperiencehost.exe", "searchhost.exe",
    "shellexperiencehost.exe", "textinputhost.exe", "applicationframehost.exe",
}


def estado_sistema():
    est = {"cpu_pct": None, "ram_total_gb": None, "ram_usada_gb": None, "ram_pct": None,
           "disco_total_gb": None, "disco_libre_gb": None, "disco_usado_pct": None,
           "uptime_h": None, "num_procesos": None}
    try:
        import psutil
        est["cpu_pct"] = psutil.cpu_percent(interval=0.4)
        vm = psutil.virtual_memory()
        est["ram_total_gb"] = round(vm.total / 1073741824.0, 1)
        est["ram_usada_gb"] = round(vm.used / 1073741824.0, 1)
        est["ram_pct"] = vm.percent
        est["num_procesos"] = len(psutil.pids())
        est["uptime_h"] = round((time.time() - psutil.boot_time()) / 3600.0, 1)
    except Exception:
        pass
    try:
        raiz = "C:\\" if os.name == "nt" else "/"
        du = shutil.disk_usage(raiz)
        est["disco_total_gb"] = round(du.total / 1073741824.0, 1)
        est["disco_libre_gb"] = round(du.free / 1073741824.0, 1)
        est["disco_usado_pct"] = round(100.0 * du.used / max(1, du.total), 1)
    except Exception:
        pass
    return est


def procesos_pesados(limite=15):
    out = []
    try:
        import psutil
        for p in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent", "username"]):
            try:
                mi = p.info
                if not mi.get("name"):
                    continue
                mb = round((mi["memory_info"].rss if mi.get("memory_info") else 0) / 1048576.0, 1)
                out.append({"pid": mi["pid"], "nombre": mi["name"], "ram_mb": mb,
                            "cpu_pct": mi.get("cpu_percent") or 0.0})
            except Exception:
                continue
        out.sort(key=lambda x: -x["ram_mb"])
    except Exception:
        pass
    return out[:limite]


def cerrar_proceso(pid, forzar=False):
    nombre = ""
    try:
        import psutil
        p = psutil.Process(int(pid))
        nombre = p.name()
        if nombre.lower() in PROCESOS_PROTEGIDOS:
            return False, f"'{nombre}' es un proceso del sistema protegido; no lo cierro."
        if forzar:
            p.kill()
        else:
            p.terminate()
        try:
            p.wait(timeout=3)
        except Exception:
            pass
        return True, f"Proceso cerrado: {nombre} (PID {pid})"
    except Exception as e:
        return False, f"No se pudo cerrar el proceso {pid}: {e}"


# ==============================================================================
# BOOSTER: PC + Android por USB (ADB)
# ==============================================================================

def _run_silencioso(cmd, timeout=40):
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, **kw)
        return r.returncode, (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    except Exception as e:
        return 1, str(e)


def _plan_energia_actual():
    rc, out = _run_silencioso(["powercfg", "/getactivescheme"])
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", out or "")
    return m.group(1) if m else None


def boost_pc():
    """Boost de PC: plan de energia de alto rendimiento + recortar RAM de procesos no esenciales."""
    res = {"ok": False, "plan_anterior": None, "plan_alto": False, "procesos_recortados": 0, "msg": ""}
    if os.name != "nt":
        res["msg"] = "El boost de PC solo esta disponible en Windows."
        return res
    try:
        CARPETA_RESPALDOS.mkdir(parents=True, exist_ok=True)
        prev = _plan_energia_actual()
        res["plan_anterior"] = prev
        if prev:
            (CARPETA_RESPALDOS / "plan_energia.txt").write_text(prev, encoding="utf-8")
        rc, out = _run_silencioso(["powercfg", "/setactive", "SCHEME_MIN"])
        res["plan_alto"] = (rc == 0)
    except Exception as e:
        res["msg"] += f" plan: {e}"
    recortados = 0
    try:
        import psutil
        PROCESS_QUERY_INFORMATION = 0x0400
        PROCESS_SET_QUOTA = 0x0100
        k32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                nom = (p.info.get("name") or "").lower()
                if nom in PROCESOS_PROTEGIDOS:
                    continue
                mi = p.info.get("memory_info")
                if not mi or mi.rss < 80 * 1048576:
                    continue
                h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA, False, int(p.info["pid"]))
                if h:
                    try:
                        if psapi.EmptyWorkingSet(h):
                            recortados += 1
                    finally:
                        k32.CloseHandle(h)
            except Exception:
                continue
    except Exception:
        pass
    res["procesos_recortados"] = recortados
    res["ok"] = bool(res["plan_alto"])
    res["msg"] = ("Plan de energia: alto rendimiento activado." if res["plan_alto"] else
                  "No se pudo cambiar el plan de energia (prueba como administrador).") + \
                 f" Procesos con RAM recortada: {recortados}."
    return res


def restaurar_plan_energia_pc():
    if os.name != "nt":
        return False, "Solo Windows."
    f = CARPETA_RESPALDOS / "plan_energia.txt"
    if not f.exists():
        return False, "No hay plan de energia guardado."
    guid = f.read_text(encoding="utf-8").strip()
    rc, out = _run_silencioso(["powercfg", "/setactive", guid])
    if rc == 0:
        return True, "Plan de energia restaurado."
    return False, "No se pudo restaurar: " + (out or "")[:150]


def _adb_exe():
    cands = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cands.append(os.path.join(meipass, "adb.exe" if os.name == "nt" else "adb"))
    w = shutil.which("adb")
    if w:
        cands.append(w)
    for base in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")):
        if base:
            cands.append(os.path.join(base, "platform-tools", "adb.exe" if os.name == "nt" else "adb"))
    cands.append(r"C:\MACRA\tools\android-sdk\platform-tools\adb.exe")
    cands.append(str(Path.home() / "AppData/Local/Android/Sdk/platform-tools/adb.exe"))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def adb_dispositivos():
    adb = _adb_exe()
    if not adb:
        return []
    rc, out = _run_silencioso([adb, "devices", "-l"])
    devs = []
    for linea in out.splitlines()[1:]:
        partes = linea.strip().split()
        if len(partes) < 2:
            continue
        serial, estado = partes[0], partes[1]
        if estado != "device":
            continue
        modelo = ""
        for p in partes[2:]:
            if p.startswith("model:"):
                modelo = p.split(":", 1)[1]
        devs.append({"serial": serial, "modelo": modelo})
    return devs


def _serial_o_primero(serial=None):
    if serial:
        return serial
    d = adb_dispositivos()
    return d[0]["serial"] if d else None


def _adb_shell(serial, *args, timeout=40):
    adb = _adb_exe()
    if not adb:
        return 1, "No encontre adb.exe"
    return _run_silencioso([adb, "-s", serial, "shell"] + list(args), timeout=timeout)


def android_estado(serial=None):
    s = _serial_o_primero(serial)
    if not s:
        return None
    est = {"serial": s, "modelo": "", "ram_total_mb": None, "ram_libre_mb": None, "ram_pct": None,
           "bateria_pct": None, "temp_c": None, "cargando": None, "disco_libre_gb": None, "disco_pct": None}
    try:
        rc, out = _adb_shell(s, "cat", "/proc/meminfo")
        m = {k: int(v) for k, v in re.findall(r"^(\w+):\s+(\d+) kB", out, re.M)}
        tot, avail = m.get("MemTotal", 0), m.get("MemAvailable", 0)
        if tot:
            est["ram_total_mb"] = round(tot / 1024.0)
            est["ram_libre_mb"] = round(avail / 1024.0)
            est["ram_pct"] = round(100.0 * (tot - avail) / tot)
    except Exception:
        pass
    try:
        rc, out = _adb_shell(s, "dumpsys", "battery")
        lv = re.search(r"level:\s*(\d+)", out)
        tm = re.search(r"temperature:\s*(\d+)", out)
        st = re.search(r"status:\s*(\d+)", out)
        if lv:
            est["bateria_pct"] = int(lv.group(1))
        if tm:
            est["temp_c"] = int(tm.group(1)) / 10.0
        if st:
            est["cargando"] = int(st.group(1)) in (2, 5)
    except Exception:
        pass
    try:
        rc, out = _adb_shell(s, "df", "-k", "/data")
        for l in out.splitlines():
            if "/data" in l or l.startswith("/dev"):
                cols = l.split()
                nums = [c for c in cols if c.isdigit()]
                if len(nums) >= 3:
                    total, avail = int(nums[0]), int(nums[2])
                    if total > 0:
                        est["disco_libre_gb"] = round(avail / 1048576.0, 1)
                        est["disco_pct"] = round(100.0 * (total - avail) / total)
                break
    except Exception:
        pass
    try:
        rc, out = _adb_shell(s, "getprop", "ro.product.model")
        est["modelo"] = (out.strip().splitlines() or [""])[0]
    except Exception:
        pass
    return est


def android_procesos(serial=None):
    """Apps de usuario con proceso vivo en el telefono (via ADB)."""
    s = _serial_o_primero(serial)
    if not s:
        return []
    rc, out = _adb_shell(s, "pm", "list", "packages", "-3")
    paquetes = set(l.split(":")[-1].strip() for l in out.splitlines() if l.startswith("package:"))
    rc, out = _adb_shell(s, "ps", "-A", "-o", "PID,RSS,NAME")
    procs = {}
    for l in out.splitlines():
        partes = l.split()
        if len(partes) < 3 or not partes[0].isdigit() or not partes[1].isdigit():
            continue
        pid, rss, nombre = int(partes[0]), int(partes[1]), partes[2]
        pkg = nombre.split(":")[0]
        if pkg not in paquetes:
            continue
        d = procs.setdefault(pkg, {"paquete": pkg, "pids": [], "rss_mb": 0.0})
        d["pids"].append(pid)
        d["rss_mb"] = round(d["rss_mb"] + rss / 1024.0, 1)
    return sorted(procs.values(), key=lambda x: -x["rss_mb"])


# Apps del sistema que solo estorban (bloat) y se pueden cerrar sin romper nada.
BLOAT_SEGURO = ("com.facebook.system", "com.facebook.appmanager", "com.facebook.services", "com.dti.samsung")

# Juegos populares para poder restaurar su modo de juego de una vez.
JUEGOS_CONOCIDOS = (
    "com.dts.freefiremax", "com.dts.freefireth", "jp.pokemon.pokemonunite", "com.mojang.minecraftpe",
    "com.roblox.client", "com.activision.callofduty.shooter", "com.garena.game.codm", "com.tencent.ig",
    "com.pubg.imobile", "com.pubg.krmobile", "com.mobile.legends", "com.supercell.clashofclans",
    "com.supercell.clashroyale", "com.supercell.brawlstars", "com.innersloth.spacemafia",
    "com.ea.gp.fifamobile", "com.gameloft.android.ANMP.GloftA9HM", "com.king.candycrushsaga",
    "com.epicgames.fortnite", "com.pixel.gun3d", "com.dreamgames.royalmatch", "com.miHoYo.GenshinImpact",
)


def android_foco(serial=None):
    """Paquete de la ventana que tiene el foco ahora mismo (lo que se ve en pantalla)."""
    s = _serial_o_primero(serial)
    if not s:
        return None
    rc, out = _adb_shell(s, "dumpsys", "window", "windows")
    m = re.search(r"mCurrentFocus=Window\{\S+\s+\S+\s+([A-Za-z0-9_.]+)/", out)
    if not m:
        rc, out = _adb_shell(s, "dumpsys", "window")
        m = re.search(r"mCurrentFocus=Window\{\S+\s+\S+\s+([A-Za-z0-9_.]+)/", out)
    return m.group(1) if m else None


# Apps de usuario que NO son juegos (para no confundirlas con un juego al detectar el foco).
NO_JUEGOS = (
    "com.instagram.android", "com.zhiliaoapp.musically", "com.ss.android.ugc.trill", "com.whatsapp",
    "com.whatsapp.w4b", "com.facebook.katana", "com.facebook.orca", "com.facebook.lite", "com.snapchat.android",
    "com.twitter.android", "com.spotify.music", "com.google.android.youtube", "com.google.android.apps.youtube.music",
    "com.netflix.mediaclient", "com.android.chrome", "com.android.vending", "org.telegram.messenger",
    "com.discord", "com.reddit.frontpage", "com.mercadolibre", "com.mercadopago", "com.ubercab", "com.rappi",
    "com.paypal.android.p2pmobile", "com.amazon.mShop.android.shopping", "com.android.settings", "com.samsung.android.app.settings",
    "com.sec.android.app.launcher", "com.samsung.android.dialer", "com.samsung.android.messaging",
    "com.sec.android.gallery3d", "com.samsung.android.forest", "com.jamworks.dynamicspot",
    "com.zhiliaoapp.musically", "com.snaptube.premium", "com.google.android.apps.photos", "com.android.camera",
    "com.sec.android.app.camera", "com.google.android.gm", "com.google.android.apps.maps", "com.google.android.calendar",
)


def android_es_juego(serial, paquete):
    """True si lo que esta en pantalla parece un juego: esta en la lista conocida, se declara
    con categoria GAME o es una app instalada que no es de redes/chat/video."""
    if not paquete or paquete == "com.macra.mobile":
        return False
    if paquete in JUEGOS_CONOCIDOS:
        return True
    if paquete in NO_JUEGOS:
        return False
    rc, out = _adb_shell(serial, "dumpsys", "package", paquete)
    if "android.intent.category.GAME" in out:
        return True
    rc, out3 = _adb_shell(serial, "pm", "list", "packages", "-3")
    instalados = set(l.split(":")[-1].strip() for l in out3.splitlines() if l.startswith("package:"))
    return paquete in instalados


def android_game_set(serial=None, paquete=None, downscale=0.65, fps=60):
    """Pide al GameManager de Android (Game Booster de Samsung) bajar la resolucion interna
    del juego (downscale 0.3-0.9) y forzar su FPS. Reversible con cmd game reset.
    Medido en Galaxy A07 con Free Fire Max: FPS 25-38 -> 38-43 y jank 90% -> ~45%."""
    s = _serial_o_primero(serial)
    res = {"ok": False, "paquete": paquete, "downscale": downscale, "fps": fps, "mensaje": "", "error": None}
    if not s or not paquete:
        res["error"] = "Falta el telefono o el paquete del juego."
        return res
    try:
        downscale = max(0.3, min(0.9, round(float(downscale), 2)))
    except Exception:
        downscale = 0.65
    try:
        fps = int(fps)
    except Exception:
        fps = 60
    rc, out = _adb_shell(s, "cmd", "game", "set", "--downscale", str(downscale), "--fps", str(fps), paquete)
    txt = (out or "").strip()
    res["mensaje"] = txt[:300]
    if "Set custom mode" in txt:
        res["ok"] = True
        res["modo"] = "custom"
    else:
        res["error"] = txt[:300] or "El telefono no acepto el ajuste de juego (GameManager no disponible o juego sin soporte)."
    return res


def android_game_reset(serial=None, paquetes=None):
    """Devuelve uno o varios juegos a su modo de juego normal (cmd game reset)."""
    s = _serial_o_primero(serial)
    res = {"ok": False, "reset": [], "error": None}
    if not s:
        res["error"] = "No hay ningun Android conectado."
        return res
    if paquetes is None:
        rc, out = _adb_shell(s, "pm", "list", "packages", "-3")
        instalados = set(l.split(":")[-1].strip() for l in out.splitlines() if l.startswith("package:"))
        paquetes = [p for p in JUEGOS_CONOCIDOS if p in instalados]
    for pkg in paquetes:
        rc, out = _adb_shell(s, "cmd", "game", "reset", pkg)
        if rc == 0:
            res["reset"].append(pkg)
    res["ok"] = bool(res["reset"])
    return res


def android_boost(serial=None, aplicar_animaciones=True, cerrar=None, juego=None, downscale=0.65, fps=60, turbo=True):
    """Boost por ADB:
    1) force-stop real a las apps de usuario en segundo plano (+ bloat seguro: Facebook system, DTI...)
    2) am kill-all para procesos en cache
    3) animaciones del sistema en 0
    4) pm trim-caches (limpia cache de apps)
    5) si hay un juego abierto (o se pasa 'juego'), lo pone en modo GameManager:
       resolucion interna reducida (0.65) + 60 FPS forzados.
    Devuelve un dict con lo que hizo y cuanto libero.
    """
    s = _serial_o_primero(serial)
    res = {"ok": False, "serial": s, "antes_pct": None, "despues_pct": None, "liberado_mb": 0,
           "cerradas": [], "bloat": [], "animaciones": False, "juego": None, "error": None}
    if not s:
        res["error"] = "No hay ningun Android conectado por USB con depuracion activada."
        return res
    antes = android_estado(s) or {}
    procs = android_procesos(s)
    foco = android_foco(s)
    pkg_juego = juego
    if turbo and not pkg_juego and foco and foco != "com.macra.mobile" and android_es_juego(s, foco):
        pkg_juego = foco
    # Nunca cerrar lo que estas viendo ni el juego que se esta optimizando.
    proteger = set(x for x in (foco, pkg_juego, "com.macra.mobile") if x)
    lista = cerrar if cerrar is not None else [p["paquete"] for p in procs if p["paquete"] not in proteger]
    for pkg in lista:
        if pkg in proteger and cerrar is None:
            continue
        rc, _ = _adb_shell(s, "am", "force-stop", pkg)
        if rc == 0:
            res["cerradas"].append(pkg)
    if turbo and cerrar is None:
        for pkg in BLOAT_SEGURO:
            rc, _ = _adb_shell(s, "am", "force-stop", pkg)
            if rc == 0:
                res["bloat"].append(pkg)
    if aplicar_animaciones:
        ok = True
        for clave in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            rc, _ = _adb_shell(s, "settings", "put", "global", clave, "0.0")
            ok = ok and rc == 0
        res["animaciones"] = ok
    if turbo:
        _adb_shell(s, "am", "kill-all")
    try:
        _adb_shell(s, "pm", "trim-caches", "999G")
    except Exception:
        pass
    if turbo:
        if pkg_juego:
            res["juego"] = android_game_set(s, pkg_juego, downscale=downscale, fps=fps)
    time.sleep(0.8)
    desp = android_estado(s) or {}
    res["antes_pct"], res["despues_pct"] = antes.get("ram_pct"), desp.get("ram_pct")
    if antes.get("ram_libre_mb") is not None and desp.get("ram_libre_mb") is not None:
        res["liberado_mb"] = max(0, int(desp["ram_libre_mb"]) - int(antes["ram_libre_mb"]))
    res["ok"] = True
    return res


def android_restaurar_animaciones(serial=None):
    s = _serial_o_primero(serial)
    if not s:
        return False
    ok = True
    for clave in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        rc, _ = _adb_shell(s, "settings", "put", "global", clave, "1.0")
        ok = ok and rc == 0
    return ok


def android_abrir_app(serial, paquete):
    s = _serial_o_primero(serial)
    if not s or not paquete:
        return False
    rc, out = _adb_shell(s, "monkey", "-p", paquete, "-c", "android.intent.category.LAUNCHER", "1")
    return rc == 0


def android_quitar_aviso_playstore(serial=None):
    """Apaga la verificacion de Play Protect y deja instalar APKs fuera de Play Store por ADB.
    Equivale a desactivar 'Analizar apps con Play Protect' en el telefono."""
    s = _serial_o_primero(serial)
    res = {"ok": False, "cambios": [], "error": None}
    if not s:
        res["error"] = "No hay ningun Android conectado por USB."
        return res
    pares = [
        ("package_verifier_enable", "0"),
        ("verifier_verify_adb_installs", "0"),
        ("package_verifier_user_consent", "0"),
    ]
    for clave, valor in pares:
        rc, _ = _adb_shell(s, "settings", "put", "global", clave, valor)
        if rc == 0:
            res["cambios"].append(f"{clave}={valor}")
    for pkg in ("com.android.chrome", "com.sec.android.app.myfiles", "com.google.android.packageinstaller", "com.google.android.gms"):
        rc, _ = _adb_shell(s, "appops", "set", pkg, "REQUEST_INSTALL_PACKAGES", "allow")
        if rc == 0:
            res["cambios"].append(f"{pkg}: instalar apps permitido")
    res["ok"] = len(res["cambios"]) > 0
    if not res["ok"]:
        res["error"] = "El telefono no dejo cambiar los ajustes por ADB."
    return res


def android_instalar_apk(ruta_apk, serial=None, actualizar=True):
    """Instala un APK en el telefono por ADB (no pasa por Play Store ni por 'origenes desconocidos')."""
    adb = _adb_exe()
    s = _serial_o_primero(serial)
    if not adb or not s:
        return False, "No hay Android conectado por USB (o falta adb)."
    if not ruta_apk or not os.path.exists(ruta_apk):
        return False, "No encontre el archivo APK."
    android_quitar_aviso_playstore(s)
    cmd = [adb, "-s", s, "install"] + (["-r"] if actualizar else []) + [ruta_apk]
    rc, out = _run_silencioso(cmd, timeout=180)
    ok = (rc == 0) and ("Success" in out)
    if ok:
        # Deja a MACRA con todos sus permisos al instalarla por USB (sin que el usuario busque nada).
        try:
            for perm in ("android.permission.POST_NOTIFICATIONS", "android.permission.WRITE_SECURE_SETTINGS"):
                _adb_shell(s, "pm", "grant", "com.macra.mobile", perm)
            _adb_shell(s, "cmd", "appops", "set", "com.macra.mobile", "GET_USAGE_STATS", "allow")
            _adb_shell(s, "cmd", "deviceidle", "whitelist", "+com.macra.mobile")
        except Exception:
            pass
    msg = "APK instalada en el telefono (sin Play Store) con todos los permisos." if ok else ("No se pudo instalar: " + (out or "").strip()[-200:])
    return ok, msg


# ==============================================================================
# Limpieza segura
# ==============================================================================

def _tamano_ruta(p):
    try:
        if os.path.isfile(p) or os.path.islink(p):
            return os.path.getsize(p)
        total = 0
        for raiz, _dirs, archivos in os.walk(p):
            for a in archivos:
                try:
                    total += os.path.getsize(os.path.join(raiz, a))
                except Exception:
                    pass
        return total
    except Exception:
        return 0


def _limpiar_carpeta_vieja(carpeta, dias=3, max_edad_horas=None):
    """Borra archivos dentro de 'carpeta' con antiguedad mayor a 'dias' (o max_edad_horas).
    No sigue enlaces simbolicos. Devuelve (bytes_liberados, archivos_borrados, errores)."""
    liberados = 0
    borrados = 0
    errores = 0
    carpeta = Path(carpeta)
    if not carpeta.exists():
        return 0, 0, 0
    limite = time.time() - (max_edad_horas * 3600 if max_edad_horas else dias * 86400)
    try:
        elementos = list(os.scandir(carpeta))
    except Exception:
        return 0, 0, 1
    for e in elementos:
        try:
            if e.is_symlink():
                continue
            st = e.stat(follow_symlinks=False)
            if st.st_mtime > limite:
                continue
            if e.is_file(follow_symlinks=False):
                tam = st.st_size
                try:
                    os.remove(e.path)
                    liberados += tam
                    borrados += 1
                except Exception:
                    errores += 1
            elif e.is_dir(follow_symlinks=False):
                try:
                    tam = _tamano_ruta(e.path)
                    shutil.rmtree(e.path, ignore_errors=False)
                    liberados += tam
                    borrados += 1
                except Exception:
                    # intentar archivo por archivo
                    try:
                        for r, _d, fs in os.walk(e.path):
                            for f in fs:
                                fp = os.path.join(r, f)
                                try:
                                    s2 = os.path.getsize(fp)
                                    os.remove(fp)
                                    liberados += s2
                                    borrados += 1
                                except Exception:
                                    errores += 1
                        shutil.rmtree(e.path, ignore_errors=True)
                    except Exception:
                        errores += 1
        except Exception:
            errores += 1
    return liberados, borrados, errores


def vaciar_papelera_windows():
    try:
        shell32 = ctypes.windll.shell32
        # SHERB_NOCONFIRMATION (1) | SHERB_NOPROGRESSUI (2) | SHERB_NOSOUND (4)
        res = shell32.SHEmptyRecycleBinW(None, None, 7)
        return res in (0, 0x8000FFFF, 0x80004005)  # S_OK o ya vacia
    except Exception:
        return False


def _papelera_mac():
    basura = Path.home() / ".Trash"
    libre = 0
    cnt = 0
    err = 0
    if basura.exists():
        for e in basura.iterdir():
            try:
                tam = _tamano_ruta(e)
                if e.is_dir() and not e.is_symlink():
                    shutil.rmtree(e)
                else:
                    os.remove(e)
                libre += tam
                cnt += 1
            except Exception:
                err += 1
    return libre, cnt, err


def limpiar_temporales(dias=3, incluir_papelera=True):
    """Limpieza segura: temporales del usuario/Windows con mas de 'dias' dias y papelera."""
    res = {"liberado_mb": 0.0, "archivos": 0, "errores": 0, "papelera": False, "detalle": {}}
    total = 0
    cnt = 0
    err = 0
    if os.name == "nt":
        carpetas = {
            "temp_usuario": os.environ.get("TEMP") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp"),
            "temp_windows": os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Temp"),
            "crash_dumps": os.path.join(os.environ.get("LOCALAPPDATA", ""), "CrashDumps"),
        }
    elif sys.platform == "darwin":
        carpetas = {
            "caches_usuario": str(Path.home() / "Library" / "Caches"),
            "logs_usuario": str(Path.home() / "Library" / "Logs"),
        }
    else:
        carpetas = {"temp_usuario": "/tmp"}
    for nombre, c in carpetas.items():
        # En macOS no borrar caches activos de apps abiertas: solo archivos > dias
        libre, n, e = _limpiar_carpeta_vieja(c, dias=dias)
        res["detalle"][nombre] = {"liberado_mb": round(libre / 1048576.0, 2), "archivos": n, "errores": e}
        total += libre
        cnt += n
        err += e
    if incluir_papelera:
        if os.name == "nt":
            res["papelera"] = vaciar_papelera_windows()
        elif sys.platform == "darwin":
            libre, n, e = _papelera_mac()
            total += libre
            cnt += n
            err += e
            res["papelera"] = True
    res["liberado_mb"] = round(total / 1048576.0, 2)
    res["archivos"] = cnt
    res["errores"] = err
    return res


def tamano_temporales_estimado(dias=3):
    res = {}
    if os.name == "nt":
        carpetas = {
            "temp_usuario": os.environ.get("TEMP") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp"),
            "temp_windows": os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Temp"),
        }
    elif sys.platform == "darwin":
        carpetas = {
            "caches_usuario": str(Path.home() / "Library" / "Caches"),
            "logs_usuario": str(Path.home() / "Library" / "Logs"),
        }
    else:
        carpetas = {}
    limite = time.time() - dias * 86400
    total = 0
    for nombre, c in carpetas.items():
        s = 0
        try:
            cp = Path(c)
            if cp.exists():
                for e in os.scandir(cp):
                    try:
                        if e.is_symlink():
                            continue
                        st = e.stat(follow_symlinks=False)
                        if st.st_mtime > limite:
                            continue
                        s += st.st_size if e.is_file(follow_symlinks=False) else _tamano_ruta(e.path)
                    except Exception:
                        pass
        except Exception:
            pass
        res[nombre] = round(s / 1048576.0, 1)
        total += s
    res["total_mb"] = round(total / 1048576.0, 1)
    return res


# ==============================================================================
# Basura del sistema (lo que ocupa espacio sin que sea tuyo) + desglose de disco
# ==============================================================================

def _es_admin_win():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin()) if os.name == "nt" else False
    except Exception:
        return False


def _carpetas_basura_sistema():
    """(clave, etiqueta, ruta, horas_minimas, suele_pedir_admin). Solo Windows."""
    if os.name != "nt":
        return []
    local = os.environ.get("LOCALAPPDATA", "")
    win = os.environ.get("WINDIR", r"C:\Windows")
    prog = os.environ.get("ProgramData", r"C:\ProgramData")
    return [
        ("temp_usuario", "Temporales del usuario", os.environ.get("TEMP") or os.path.join(local, "Temp"), 24, False),
        ("temp_windows", "Temporales de Windows", os.path.join(win, "Temp"), 24, True),
        ("crash_dumps", "Reportes de fallos (CrashDumps)", os.path.join(local, "CrashDumps"), 24, False),
        ("d3d_cache", "Cache de graficos DirectX", os.path.join(local, "D3DSCache"), 48, False),
        ("inet_cache", "Cache de Internet", os.path.join(local, r"Microsoft\Windows\INetCache"), 48, False),
        ("update_cache", "Cache de Windows Update", os.path.join(win, r"SoftwareDistribution\Download"), 48, True),
        ("delivery_opt", "Optimizacion de entrega", os.path.join(win, r"ServiceProfiles\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization\Cache"), 48, True),
        ("wupdate_logs", "Registros de Windows Update", os.path.join(win, r"Logs\WindowsUpdate"), 48, True),
        ("nvidia_dxcache", "Cache de shaders NVIDIA", os.path.join(prog, r"NVIDIA Corporation\NV_Cache"), 48, False),
        ("amd_dxcache", "Cache de shaders AMD", os.path.join(local, r"AMD\DxCache"), 48, False),
    ]


def _tamano_limpiable(carpeta, horas=24):
    """Bytes que se liberarian al borrar las entradas de nivel superior con mas de 'horas'."""
    total = 0
    try:
        cp = Path(carpeta)
        if not cp.is_dir():
            return 0
        limite = time.time() - float(horas) * 3600.0
        for e in os.scandir(cp):
            try:
                if e.is_symlink():
                    continue
                st = e.stat(follow_symlinks=False)
                if st.st_mtime > limite:
                    continue
                total += st.st_size if e.is_file(follow_symlinks=False) else _tamano_ruta(e.path)
            except Exception:
                pass
    except Exception:
        pass
    return total


def _papelera_info_windows():
    """(bytes, elementos) que hay en la Papelera de reciclaje."""
    try:
        class SHQUERYRBINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]
        info = SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(SHQUERYRBINFO)
        r = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if r == 0:
            return int(info.i64Size), int(info.i64NumItems)
    except Exception:
        pass
    return 0, 0


def _hiberfil_info():
    if os.name != "nt":
        return 0, False
    try:
        p = Path(os.environ.get("SystemDrive", "C:") + "\\") / "hiberfil.sys"
        if p.exists():
            return p.stat().st_size, True
    except Exception:
        pass
    return 0, False


def basura_sistema_estimado():
    """Cuanto se puede liberar con limpieza segura (sin tocar archivos personales)."""
    res = {"items": {}, "total_mb": 0.0, "papelera_mb": 0.0, "papelera_items": 0,
           "hiberfil_mb": 0.0, "hiberfil_activo": False, "admin": _es_admin_win()}
    vistos = set()
    for clave, etiqueta, ruta, horas, admin in _carpetas_basura_sistema():
        real = os.path.normcase(os.path.abspath(ruta))
        if real in vistos:
            continue
        vistos.add(real)
        b = _tamano_limpiable(ruta, horas)
        res["items"][clave] = {"etiqueta": etiqueta, "mb": round(b / 1048576.0, 1), "ruta": ruta,
                               "requiere_admin": bool(admin), "horas": horas}
        res["total_mb"] += b / 1048576.0
    if os.name == "nt":
        b, n = _papelera_info_windows()
        res["papelera_mb"] = round(b / 1048576.0, 1)
        res["papelera_items"] = n
        hb, act = _hiberfil_info()
        res["hiberfil_mb"] = round(hb / 1048576.0, 1)
        res["hiberfil_activo"] = act
    res["total_mb"] = round(res["total_mb"], 1)
    return res


def limpiar_sistema_pc(incluir_papelera=False, elevar=False):
    """Limpia basura segura del sistema: temporales viejos, caches que Windows regenera,
    cache de Windows Update (si hay admin) y, si se pide, la Papelera. No toca documentos."""
    res = {"liberado_mb": 0.0, "archivos": 0, "errores": 0, "papelera": False, "papelera_mb": 0.0,
           "detalle": {}, "necesita_admin": [], "admin": _es_admin_win(), "hiberfil_mb": 0.0,
           "hiberfil_activo": False, "mensaje": ""}
    total_bytes = 0
    vistos = set()
    for clave, etiqueta, ruta, horas, admin in _carpetas_basura_sistema():
        real = os.path.normcase(os.path.abspath(ruta))
        if real in vistos:
            continue
        vistos.add(real)
        try:
            if not os.path.isdir(ruta):
                continue
        except Exception:
            continue
        libre, n, e = _limpiar_carpeta_vieja(ruta, max_edad_horas=horas)
        item = {"etiqueta": etiqueta, "liberado_mb": round(libre / 1048576.0, 2), "archivos": n,
                "errores": e, "requiere_admin": bool(admin), "bloqueado_por_permisos": bool(admin and libre == 0 and e > 0)}
        res["detalle"][clave] = item
        total_bytes += libre
        res["archivos"] += n
        res["errores"] += e
        if item["bloqueado_por_permisos"] and not res["admin"]:
            res["necesita_admin"].append(etiqueta)
    if incluir_papelera and os.name == "nt":
        b, _n = _papelera_info_windows()
        if vaciar_papelera_windows():
            res["papelera"] = True
            res["papelera_mb"] = round(b / 1048576.0, 1)
            total_bytes += b
    hb, hact = _hiberfil_info()
    res["hiberfil_mb"] = round(hb / 1048576.0, 1)
    res["hiberfil_activo"] = hact
    res["liberado_mb"] = round(total_bytes / 1048576.0, 2)
    partes = [f"Libere {res['liberado_mb']} MB ({res['archivos']} archivos/carpetas)."]
    if res["papelera"]:
        partes.append(f"Papelera vaciada ({res['papelera_mb']} MB).")
    if res["necesita_admin"]:
        partes.append("Requiere administrador: " + ", ".join(res["necesita_admin"][:4]) + ".")
    if res["errores"]:
        partes.append(f"{res['errores']} archivos estaban en uso o protegidos.")
    if hact:
        partes.append(f"hiberfil.sys ocupa {round(hb / 1073741824.0, 2)} GB: se puede liberar desactivando la hibernacion (requiere admin).")
    res["mensaje"] = " ".join(partes)
    return res


def desactivar_hibernacion_pc():
    """Atajo a booster_pc.desactivar_hibernacion (powercfg /h off)."""
    try:
        import booster_pc as _bp
        return _bp.desactivar_hibernacion()
    except Exception as e:
        return False, f"No se pudo desactivar la hibernacion: {e}"


def _tamano_carpeta_limitado(ruta, limite_tiempo):
    """Suma tamanos dentro de una carpeta sin seguir enlaces/reparse points. Devuelve (bytes, cortado)."""
    total = 0
    for raiz, dirs, archivos in os.walk(ruta, topdown=True, onerror=lambda e: None, followlinks=False):
        sanos = []
        for d in dirs:
            try:
                st = os.lstat(os.path.join(raiz, d))
                if (getattr(st, "st_file_attributes", 0) & 0x400) or os.path.islink(os.path.join(raiz, d)):
                    continue
                sanos.append(d)
            except Exception:
                pass
        dirs[:] = sanos
        for f in archivos:
            try:
                total += os.lstat(os.path.join(raiz, f)).st_size
            except Exception:
                pass
        if time.time() > limite_tiempo:
            return total, True
    return total, False


def desglose_espacio(top=8, presupuesto=12):
    """Mide que ocupa espacio en las carpetas grandes de Windows. presupuesto = segundos por carpeta."""
    res = {}
    if os.name != "nt":
        return res
    local = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")
    win = os.environ.get("WINDIR", r"C:\Windows")
    home = os.path.expanduser("~")
    bases = [
        ("Program Files", os.environ.get("ProgramFiles", r"C:\Program Files")),
        ("Program Files (x86)", os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
        ("ProgramData", os.environ.get("ProgramData", r"C:\ProgramData")),
        ("AppData\\Local", local),
        ("AppData\\Roaming", appdata),
        ("Windows", win),
        ("Documentos", os.path.join(home, "Documents")),
        ("Videos", os.path.join(home, "Videos")),
        ("Descargas", os.path.join(home, "Downloads")),
        ("Escritorio", os.path.join(home, "Desktop")),
    ]
    bases.append(("C:\\ (extras)", os.environ.get("SystemDrive", "C:") + "\\"))
    cubiertos = {"windows", "users", "program files", "program files (x86)", "programdata", "program data",
                 "$recycle.bin", "config.msi", "system volume information", "recovery", "perflogs", "documents and settings", "msocache"}
    for etiqueta, base in bases:
        if not os.path.isdir(base):
            continue
        limite = time.time() + float(presupuesto)
        items = []
        parcial = False
        try:
            entradas = list(os.scandir(base))
        except Exception:
            continue
        for e in entradas:
            try:
                if etiqueta.startswith("C:\\ (") and e.name.lower() in cubiertos:
                    continue
                st = e.stat(follow_symlinks=False)
                attrs = getattr(st, "st_file_attributes", 0)
                if e.is_symlink() or (attrs & 0x400):
                    continue
                if e.is_dir(follow_symlinks=False):
                    tam, cortado = _tamano_carpeta_limitado(e.path, limite)
                    parcial = parcial or cortado
                else:
                    tam = st.st_size
                items.append({"nombre": e.name, "gb": round(tam / 1073741824.0, 2)})
            except Exception:
                continue
            if time.time() > limite:
                parcial = True
                break
        items.sort(key=lambda x: -x["gb"])
        res[etiqueta] = {"ruta": base, "items": items[:top], "parcial": parcial}
    return res


def apps_grandes(min_mb=400, max_items=25):
    """Apps instaladas que mas ocupan (segun el registro de Windows). No desinstala nada."""
    salida = []
    hoy = _ahora()
    for a in listar_apps():
        mb = float(a.get("tamano_mb") or 0)
        if mb < min_mb:
            continue
        dias = None
        try:
            if a.get("fecha"):
                dias = (hoy - datetime.strptime(a["fecha"][:10], "%Y-%m-%d")).days
        except Exception:
            dias = None
        salida.append({"nombre": a["nombre"], "editor": a.get("editor") or "", "tamano_mb": mb,
                       "fecha": a.get("fecha") or "", "dias_desde_instalacion": dias,
                       "ubicacion": a.get("ubicacion") or ""})
        if len(salida) >= max_items:
            break
    return salida


# ==============================================================================
# Desinstalar
# ==============================================================================

def buscar_app(consulta):
    q = (consulta or "").strip().lower()
    if not q:
        return None
    apps = listar_apps()
    for a in apps:
        if a["nombre"].lower() == q:
            return a
    for a in apps:
        if q in a["nombre"].lower():
            return a
    return None


def _limpiar_comando_uninstall(cmd):
    """Normaliza UninstallString: muchas apps usan 'MsiExec.exe /I{GUID}' o comillas raras."""
    c = str(cmd or "").strip()
    return c


def desinstalar_app(nombre_o_app, silencioso=True, esperar=False):
    """Lanza el desinstalador de la app. En Windows usa QuietUninstallString si existe.
    Devuelve (ok, mensaje)."""
    app = nombre_o_app if isinstance(nombre_o_app, dict) else buscar_app(nombre_o_app)
    if not app:
        return False, f"No encontre ninguna app que se llame '{nombre_o_app}'."
    if os.name == "nt":
        cmd = (app.get("quiet") if silencioso else "") or app.get("uninstall") or app.get("quiet") or ""
        if not cmd:
            return False, f"'{app['nombre']}' no tiene desinstalador de registro. Puedes quitarla desde Configuracion > Aplicaciones."
        try:
            # MsiExec con /I -> agregar /qn y /norestart para silencioso
            cmd = _limpiar_comando_uninstall(cmd)
            if silencioso and re.search(r"msiexec(\.exe)?", cmd, re.I) and "/i" in cmd.lower() and "/q" not in cmd.lower():
                cmd += " /qn /norestart"
            subprocess.Popen(cmd, shell=True)
            return True, f"Desinstalador lanzado: {app['nombre']}"
        except Exception as e:
            return False, f"No se pudo lanzar el desinstalador de '{app['nombre']}': {e}"
    if sys.platform == "darwin":
        ruta = Path(app.get("ubicacion", ""))
        if not ruta.exists():
            return False, "No encontre la app en /Applications."
        try:
            basura = Path.home() / ".Trash"
            basura.mkdir(exist_ok=True)
            destino = basura / ruta.name
            if destino.exists():
                destino = basura / f"{ruta.stem}_{int(time.time())}{ruta.suffix}"
            shutil.move(str(ruta), str(destino))
            return True, f"App movida a la Papelera: {app['nombre']} (vacia la papelera para recuperar espacio)"
        except Exception as e:
            return False, f"No se pudo mover '{app['nombre']}' a la Papelera: {e}"
    return False, "Desinstalar apps automaticamente solo esta disponible en Windows y macOS."


def desinstalar_varias(nombres, silencioso=True, progreso=None):
    res = []
    for n in nombres:
        ok, msg = desinstalar_app(n, silencioso=silencioso)
        res.append({"nombre": n, "ok": ok, "msg": msg})
        if progreso:
            try:
                progreso(msg)
            except Exception:
                pass
    return res


# ==============================================================================
# PANEL GRAFICO (Tkinter)
# ==============================================================================

def panel_pc(parent=None, progreso_fn=None):
    import threading
    import tkinter as tk
    from tkinter import ttk, messagebox

    BG = "#11131a"
    BG2 = "#191c26"
    FG = "#e0e6ed"
    ACC = "#00e5ff"

    if parent is not None:
        try:
            win = tk.Toplevel(parent)
        except Exception:
            win = tk.Tk()
    else:
        win = tk.Tk()
    win.title("MACRA LIMPIEZA Y RENDIMIENTO - PC")
    try:
        win.configure(bg=BG)
    except Exception:
        pass
    win.geometry("1040x680")
    win.minsize(820, 520)

    lbl_estado = tk.Label(win, text="Listo. Selecciona una pestana.", bg=BG, fg="#80cbc4", anchor="w", font=("Segoe UI", 9, "bold"))
    lbl_estado.pack(fill="x", padx=10, pady=(8, 2))

    nb = ttk.Notebook(win)
    nb.pack(fill="both", expand=True, padx=10, pady=4)

    def estado(txt):
        def _do():
            lbl_estado.config(text=txt[:160])
            if progreso_fn:
                try:
                    progreso_fn(txt)
                except Exception:
                    pass
        try:
            win.after(0, _do)
        except Exception:
            pass

    style = ttk.Style(win)
    try:
        style.theme_use("clam")
        style.configure("Treeview", background="#0b0d12", fieldbackground="#0b0d12",
                        foreground=FG, rowheight=24, bordercolor="#222636")
        style.configure("Treeview.Heading", background="#1e2230", foreground=ACC, font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#1d4ed8")], foreground=[("selected", "white")])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background="#1e2230", foreground=FG, padding=(10, 4))
        style.map("TNotebook.Tab", background=[("selected", "#0277bd")], foreground=[("selected", "white")])
    except Exception:
        pass

    def boton(frame, texto, color, cmd):
        b = tk.Button(frame, text=texto, bg=color, fg="white", font=("Segoe UI", 9, "bold"),
                      relief="flat", padx=10, pady=4, cursor="hand2", command=cmd)
        return b

    def hilo(fn):
        threading.Thread(target=fn, daemon=True).start()

    # --------------------- Pestana 1: Apps instaladas ---------------------
    tab_apps = tk.Frame(nb, bg=BG)
    nb.add(tab_apps, text="  Apps instaladas  ")
    bar = tk.Frame(tab_apps, bg=BG)
    bar.pack(fill="x", pady=4)
    lbl_apps = tk.Label(bar, text="Cargando apps...", bg=BG, fg=FG, font=("Segoe UI", 9))
    lbl_apps.pack(side="left", padx=4)
    cols = ("nombre", "tamano", "fecha", "editor")
    tree_apps = ttk.Treeview(tab_apps, columns=cols, show="headings", selectmode="extended")
    for c, t, w in zip(cols, ("Aplicacion", "Tamano", "Instalada", "Editor"), (360, 90, 100, 300)):
        tree_apps.heading(c, text=t, command=lambda cc=c: ordenar_apps(cc))
        tree_apps.column(c, width=w, anchor="w" if c in ("nombre", "editor") else "center")
    sb = ttk.Scrollbar(tab_apps, orient="vertical", command=tree_apps.yview)
    tree_apps.configure(yscrollcommand=sb.set)
    tree_apps.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    apps_cache = []
    orden_apps = {"col": "tamano", "rev": True}

    def pintar_apps(lista):
        tree_apps.delete(*tree_apps.get_children())
        for i, a in enumerate(lista):
            tree_apps.insert("", "end", iid=str(a.get("_id", i)),
                             values=(a["nombre"], _fmt_mb(a.get("tamano_mb")), a.get("fecha") or "-", a.get("editor") or "-"))

    def ordenar_apps(col):
        if orden_apps["col"] == col:
            orden_apps["rev"] = not orden_apps["rev"]
        else:
            orden_apps["col"], orden_apps["rev"] = col, False
        rev = orden_apps["rev"]
        def clave(a):
            if col == "tamano":
                return float(a.get("tamano_mb") or 0)
            if col == "nombre":
                return a["nombre"].lower()
            if col == "fecha":
                return a.get("fecha") or ""
            return (a.get("editor") or "").lower()
        apps_cache.sort(key=clave, reverse=rev)
        pintar_apps(apps_cache)

    def cargar_apps(solo_candidatas=False):
        estado("Leyendo aplicaciones instaladas...")
        lista = candidatas_a_quitar() if solo_candidatas else listar_apps()
        for i, a in enumerate(lista):
            a["_id"] = i
        def _do():
            apps_cache.clear()
            apps_cache.extend(lista)
            pintar_apps(apps_cache)
            tot = sum(float(a.get("tamano_mb") or 0) for a in lista)
            txt = f"{len(lista)} apps | {_fmt_mb(tot)} en total" + (" | solo candidatas (grandes o viejas)" if solo_candidatas else "")
            lbl_apps.config(text=txt)
            estado("Apps cargadas: " + txt)
        win.after(0, _do)

    def desinstalar_seleccionadas():
        sel = tree_apps.selection()
        if not sel:
            messagebox.showinfo("MACRA", "Selecciona primero una o varias apps de la lista.", parent=win)
            return
        elegidas = []
        for iid in sel:
            try:
                elegidas.append(apps_cache[int(iid)])
            except Exception:
                pass
        nombres = "\n".join(f"- {a['nombre']} ({_fmt_mb(a.get('tamano_mb'))})" for a in elegidas)
        if not messagebox.askyesno("Confirmar desinstalacion",
                                   f"Voy a lanzar el desinstalador de:\n\n{nombres}\n\nAlgunas apps abriran su propio asistente. ?Continuar?", parent=win):
            return
        def _t():
            estado("Lanzando desinstaladores...")
            for a in elegidas:
                ok, msg = desinstalar_app(a, silencioso=True)
                estado(msg)
            estado("Desinstaladores lanzados. Refresca en unos segundos para ver cambios.")
        hilo(_t)

    boton(bar, "Actualizar", "#0277bd", lambda: hilo(lambda: cargar_apps(False))).pack(side="right", padx=3)
    boton(bar, "Solo grandes / viejas", "#6a1b9a", lambda: hilo(lambda: cargar_apps(True))).pack(side="right", padx=3)
    boton(bar, "Desinstalar seleccionadas", "#b71c1c", desinstalar_seleccionadas).pack(side="right", padx=3)

    # --------------------- Pestana 2: Inicio ---------------------
    tab_ini = tk.Frame(nb, bg=BG)
    nb.add(tab_ini, text="  Arranque / Inicio  ")
    bar2 = tk.Frame(tab_ini, bg=BG)
    bar2.pack(fill="x", pady=4)
    lbl_ini = tk.Label(bar2, text="Programas que arrancan con Windows.", bg=BG, fg=FG, font=("Segoe UI", 9))
    lbl_ini.pack(side="left", padx=4)
    tree_ini = ttk.Treeview(tab_ini, columns=("nombre", "origen", "comando"), show="headings", selectmode="extended")
    for c, t, w in (("nombre", "Programa", 220), ("origen", "Origen", 150), ("comando", "Comando", 500)):
        tree_ini.heading(c, text=t)
        tree_ini.column(c, width=w, anchor="w")
    sb2 = ttk.Scrollbar(tab_ini, orient="vertical", command=tree_ini.yview)
    tree_ini.configure(yscrollcommand=sb2.set)
    tree_ini.pack(side="left", fill="both", expand=True)
    sb2.pack(side="right", fill="y")
    ini_cache = []

    def cargar_inicio():
        estado("Leyendo programas de inicio...")
        lista = listar_inicio()
        for i, a in enumerate(lista):
            a["_id"] = i
        def _do():
            ini_cache.clear()
            ini_cache.extend(lista)
            tree_ini.delete(*tree_ini.get_children())
            for i, a in enumerate(lista):
                tree_ini.insert("", "end", iid=str(i), values=(a["nombre"], a["origen"], a["comando"][:200]))
            lbl_ini.config(text=f"{len(lista)} programas de inicio (los de HKLM necesitan administrador)")
            estado(f"Programas de inicio: {len(lista)}")
        win.after(0, _do)

    def desactivar_ini():
        sel = tree_ini.selection()
        if not sel:
            messagebox.showinfo("MACRA", "Selecciona que programas quieres quitar del arranque.", parent=win)
            return
        if not messagebox.askyesno("Confirmar", "?Quitar del arranque los programas seleccionados? Se guarda respaldo para poder restaurarlos.", parent=win):
            return
        def _t():
            for iid in sel:
                try:
                    item = ini_cache[int(iid)]
                except Exception:
                    continue
                ok, msg = desactivar_inicio_windows(item) if os.name == "nt" else (False, "Solo Windows en esta version.")
                estado(msg)
            hilo(cargar_inicio)
        hilo(_t)

    def restaurar_ini():
        res = restaurar_inicio_windows() if os.name == "nt" else []
        initialState = "Restaurados: " + (", ".join(res) if res else "(no habia respaldos)")
        estado(initialState)
        hilo(cargar_inicio)

    boton(bar2, "Actualizar", "#0277bd", lambda: hilo(cargar_inicio)).pack(side="right", padx=3)
    boton(bar2, "Quitar del arranque", "#b71c1c", desactivar_ini).pack(side="right", padx=3)
    boton(bar2, "Restaurar respaldos", "#2e7d32", restaurar_ini).pack(side="right", padx=3)

    # --------------------- Pestana 3: Rendimiento ---------------------
    tab_rend = tk.Frame(nb, bg=BG)
    nb.add(tab_rend, text="  Rendimiento  ")
    bar3 = tk.Frame(tab_rend, bg=BG)
    bar3.pack(fill="x", pady=4)
    lbl_rend = tk.Label(bar3, text="Estado del sistema", bg=BG, fg=FG, font=("Segoe UI", 10, "bold"))
    lbl_rend.pack(side="left", padx=4)
    tree_proc = ttk.Treeview(tab_rend, columns=("pid", "nombre", "ram", "cpu"), show="headings")
    for c, t, w in (("pid", "PID", 70), ("nombre", "Proceso", 320), ("ram", "RAM (MB)", 110), ("cpu", "CPU %", 90)):
        tree_proc.heading(c, text=t)
        tree_proc.column(c, width=w, anchor="w" if c == "nombre" else "center")
    sb3 = ttk.Scrollbar(tab_rend, orient="vertical", command=tree_proc.yview)
    tree_proc.configure(yscrollcommand=sb3.set)
    tree_proc.pack(side="left", fill="both", expand=True)
    sb3.pack(side="right", fill="y")

    def cargar_rend():
        estado("Midiendo rendimiento...")
        est = estado_sistema()
        procs = procesos_pesados(18)
        def _do():
            txt = (f"CPU {est.get('cpu_pct')}%  |  RAM {est.get('ram_usada_gb')}/{est.get('ram_total_gb')} GB ({est.get('ram_pct')}%)  |  "
                   f"Disco C: libre {est.get('disco_libre_gb')} GB de {est.get('disco_total_gb')} GB  |  Encendido hace {est.get('uptime_h')} h")
            lbl_rend.config(text=txt)
            tree_proc.delete(*tree_proc.get_children())
            for p in procs:
                tree_proc.insert("", "end", iid=str(p["pid"]), values=(p["pid"], p["nombre"], p["ram_mb"], round(p["cpu_pct"], 1)))
            estado("Rendimiento actualizado")
        win.after(0, _do)

    def cerrar_sel():
        sel = tree_proc.selection()
        if not sel:
            messagebox.showinfo("MACRA", "Selecciona un proceso de la lista.", parent=win)
            return
        pid = int(sel[0])
        nom = ""
        for iid in tree_proc.get_children():
            if iid == sel[0]:
                nom = tree_proc.item(iid, "values")[1]
        if not messagebox.askyesno("Cerrar proceso", f"?Cerrar '{nom}' (PID {pid})? Si es de un juego/app abierta perdera lo no guardado.", parent=win):
            return
        ok, msg = cerrar_proceso(pid)
        estado(msg)
        hilo(cargar_rend)

    boton(bar3, "Actualizar", "#0277bd", lambda: hilo(cargar_rend)).pack(side="right", padx=3)
    boton(bar3, "Cerrar proceso", "#b45309", cerrar_sel).pack(side="right", padx=3)

    # --------------------- Pestana 4: Boost PC (rendimiento, renderizado, lag) ---------------------
    tab_boost = tk.Frame(nb, bg=BG)
    nb.add(tab_boost, text="  Boost PC  ")
    try:
        import booster_pc as _bp
    except Exception:
        _bp = None

    lbl_pcboost = tk.Label(tab_boost, text="Boost de PC: cargando estado...", bg=BG, fg=FG, font=("Segoe UI", 10), anchor="w", justify="left")
    lbl_pcboost.pack(fill="x", padx=10, pady=(10, 2))
    lbl_pcboost2 = tk.Label(tab_boost, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 9), anchor="w", justify="left")
    lbl_pcboost2.pack(fill="x", padx=10, pady=1)
    lbl_lag = tk.Label(tab_boost, text="", bg=BG, fg="#ffcc80", font=("Segoe UI", 9), anchor="w", justify="left", wraplength=980)
    lbl_lag.pack(fill="x", padx=10, pady=1)
    bar_b1 = tk.Frame(tab_boost, bg=BG)
    bar_b1.pack(fill="x", padx=10, pady=4)

    def cargar_boost_pc():
        if _bp is None:
            win.after(0, lambda: lbl_pcboost.config(text="PC: no encontre booster_pc.py"))
            return
        est = _bp.estado_boost_pc()
        sis = estado_sistema()
        juegos = _bp.listar_juegos_pc()
        plan = _bp.plan_energia_actual()
        aplicados = sum(1 for v in est["valores"].values() if v["ok"])
        total = len(est["valores"])
        try:
            rend = _bp.estado_rendimiento()
            diag = "  ·  ".join((rend.get("diagnostico") or [])[:3]) or "Sin frenos medidos ahora mismo."
        except Exception:
            diag = ""
        def _do():
            pc_cache.clear()
            pc_cache.extend(juegos)
            tree_pcj.delete(*tree_pcj.get_children())
            for i, j in enumerate(juegos):
                tree_pcj.insert("", "end", iid=str(i), values=(j["nombre"], j["origen"], j["exe"]))
            admin = "ADMIN" if est.get("admin") else "sin admin (algunos ajustes piden admin)"
            lbl_pcboost.config(text=f"PC: RAM {sis.get('ram_pct')}% ({sis.get('ram_usada_gb')}/{sis.get('ram_total_gb')} GB)  |  CPU {sis.get('cpu_pct')}%  |  Disco {sis.get('disco_usado_pct')}%  |  Plan: {plan.get('nombre') or '?'}  |  {admin}")
            lbl_pcboost2.config(text=f"Ajustes de boost activos: {aplicados}/{total}  |  Juegos/apps detectados: {len(juegos)}  |  Respaldo: {'si' if est.get('respaldo') else 'no'}")
            lbl_lag.config(text=("Por qué va lenta: " + diag) if diag else "")
            estado("Boost PC listo.")
        win.after(0, _do)

    def hacer_boost_pc():
        if _bp is None:
            messagebox.showerror("MACRA", "Falta booster_pc.py", parent=win)
            return
        if not messagebox.askyesno("Boost PC", "¿Aplicar el boost COMPLETO de PC?\n\n• Plan de energía de alto rendimiento\n• Energía del procesador en corriente: mínimo 5 %, máximo 100 %, todos los núcleos activos y enfriamiento activo\n• Modo Juego y Game DVR/captura en 2º plano apagados\n• Transparencias apagadas\n• Aceleración del mouse desactivada (más preciso para shooters)\n• Perfil multimedia para juegos (pide admin)\n• Recortar RAM de procesos no esenciales\n\nSe guarda un respaldo para restaurar todo después.", parent=win):
            return
        def _t():
            estado("Aplicando boost completo de PC...")
            r = _bp.boost_pc_completo()
            estado(r["mensaje"])
            def _do():
                lbl_pcboost2.config(text="Boost PC: " + r["mensaje"])
            win.after(0, _do)
            cargar_boost_pc()
            hilo(cargar_rend)
        hilo(_t)

    def restaurar_pc():
        if _bp is None:
            return
        if not messagebox.askyesno("Restaurar boost PC", "¿Restaurar todos los ajustes originales de Windows guardados antes del boost?", parent=win):
            return
        def _t():
            r = _bp.restaurar_boost_pc()
            estado(r["mensaje"])
            def _do():
                lbl_pcboost2.config(text="Restaurar: " + r["mensaje"])
            win.after(0, _do)
            cargar_boost_pc()
            hilo(cargar_rend)
        hilo(_t)

    def pedir_admin():
        if _bp is None:
            return
        if _bp.es_admin():
            messagebox.showinfo("MACRA", "MACRA PC ya se está ejecutando como administrador.", parent=win)
            return
        if _bp.relanzar_como_admin():
            estado("Reabriendo MACRA PC como administrador...")
            try:
                win.destroy()
            except Exception:
                pass
        else:
            messagebox.showwarning("MACRA", "No se pudo pedir permiso de administrador.", parent=win)

    boton(bar_b1, "⚡ BOOST PC (todo)", "#2e7d32", hacer_boost_pc).pack(side="left")
    boton(bar_b1, "Restaurar boost PC", "#455a64", restaurar_pc).pack(side="left", padx=6)
    boton(bar_b1, "Ejecutar como administrador", "#6a1b9a", pedir_admin).pack(side="left")
    boton(bar_b1, "Actualizar", "#0277bd", lambda: hilo(cargar_boost_pc)).pack(side="right")

    lbl_rend = tk.Label(tab_boost, text="Renderizado: juegos/apps detectados (Steam, Epic, Riot). 'Boost + Jugar' aplica el boost, fuerza la GPU de alto rendimiento y abre el juego.", bg=BG, fg="#80cbc4", font=("Segoe UI", 9, "bold"), anchor="w", justify="left")
    lbl_rend.pack(fill="x", padx=10, pady=(8, 1))

    marco_juegos = tk.Frame(tab_boost, bg=BG)
    marco_juegos.pack(fill="both", expand=True, padx=10, pady=2)
    tree_pcj = ttk.Treeview(marco_juegos, columns=("nombre", "origen", "exe"), show="headings", selectmode="browse", height=7)
    for c, t, w in (("nombre", "Juego / App", 190), ("origen", "Origen", 70), ("exe", "Ejecutable", 640)):
        tree_pcj.heading(c, text=t)
        tree_pcj.column(c, width=w, anchor="w" if c != "origen" else "center")
    sc_pcj = ttk.Scrollbar(marco_juegos, orient="vertical", command=tree_pcj.yview)
    tree_pcj.configure(yscrollcommand=sc_pcj.set)
    tree_pcj.pack(side="left", fill="both", expand=True)
    sc_pcj.pack(side="right", fill="y")
    pc_cache = []

    def _juego_sel():
        sel = tree_pcj.selection()
        if not sel:
            return None
        try:
            return pc_cache[int(sel[0])]
        except Exception:
            return None

    def _boost_y_jugar():
        j = _juego_sel()
        if not j:
            messagebox.showinfo("MACRA", "Selecciona un juego de la lista.", parent=win)
            return
        if not messagebox.askyesno("Boost + Jugar", f"¿Aplicar boost de PC, forzar GPU de alto rendimiento y abrir '{j['nombre']}'?\n\n{j['exe']}", parent=win):
            return
        def _t():
            estado(f"Boost + Jugar: {j['nombre']}...")
            if _bp is not None:
                _bp.aplicar_gpu_alta([j["exe"]])
                r = _bp.boost_pc_completo()
                _bp.abrir_juego(j["exe"])
                estado(r["mensaje"])
                win.after(0, lambda: lbl_pcboost2.config(text="Renderizado: " + r["mensaje"]))
            cargar_boost_pc()
            hilo(cargar_rend)
        hilo(_t)

    def _gpu_alta():
        j = _juego_sel()
        if not j:
            messagebox.showinfo("MACRA", "Selecciona un juego de la lista.", parent=win)
            return
        if _bp is not None:
            r = _bp.aplicar_gpu_alta([j["exe"]])
            msg = f"GPU de alto rendimiento forzada para: {j['nombre']}" if r["ok"] else "No se pudo forzar la GPU."
            estado(msg)
            lbl_pcboost2.config(text=msg + "  (Ajustes > Sistema > Pantalla > Gráficos)")

    def _quitar_gpu():
        j = _juego_sel()
        if not j:
            messagebox.showinfo("MACRA", "Selecciona un juego de la lista.", parent=win)
            return
        if _bp is not None:
            _bp.quitar_gpu_alta([j["exe"]])
            estado("Preferencia de GPU quitada: " + j["nombre"])

    def _agregar_exe():
        from tkinter import filedialog
        ruta = filedialog.askopenfilename(title="Elige el .exe del juego", parent=win, filetypes=[("Ejecutable", "*.exe")])
        if not ruta or _bp is None:
            return
        _bp.aplicar_gpu_alta([ruta])
        estado("GPU de alto rendimiento forzada para: " + os.path.basename(ruta))
        lbl_pcboost2.config(text="Agregado a renderizado: " + ruta)

    bar_j = tk.Frame(tab_boost, bg=BG)
    bar_j.pack(fill="x", padx=10, pady=3)
    boton(bar_j, "🚀 Boost + Jugar", "#2e7d32", _boost_y_jugar).pack(side="left")
    boton(bar_j, "Forzar GPU alta", "#0277bd", _gpu_alta).pack(side="left", padx=6)
    boton(bar_j, "Quitar GPU alta", "#455a64", _quitar_gpu).pack(side="left")
    boton(bar_j, "Agregar .exe...", "#00695c", _agregar_exe).pack(side="left", padx=6)

    bar_red = tk.Frame(tab_boost, bg=BG)
    bar_red.pack(fill="x", padx=10, pady=(2, 6))
    lbl_ping = tk.Label(bar_red, text="Red: mide tu ping (menos ms = menos lag).", bg=BG, fg=FG, font=("Segoe UI", 9), anchor="w")
    lbl_ping.pack(side="left")

    def _ping():
        if _bp is None:
            return
        def _t():
            estado("Midiendo ping...")
            r1 = _bp.medir_ping("8.8.8.8")
            r2 = _bp.medir_ping("1.1.1.1")
            if r1["ok"]:
                txt = f"Ping: Google 8.8.8.8 = {r1['promedio_ms']} ms (min {r1['min_ms']} / max {r1['max_ms']}, pérdida {r1['perdida_pct']}%)"
                if r2["ok"]:
                    txt += f"  |  Cloudflare 1.1.1.1 = {r2['promedio_ms']} ms"
            else:
                txt = "Ping: sin respuesta del servidor."
            estado(txt)
            win.after(0, lambda: lbl_ping.config(text=txt))
        hilo(_t)

    def _flushdns():
        if _bp is None:
            return
        ok = _bp.flush_dns()
        lbl_red2.config(text="Caché DNS vaciada." if ok else "Vaciar la caché DNS requiere ejecutar como administrador (botón morado de arriba).")

    boton(bar_red, "Medir ping", "#0277bd", _ping).pack(side="right", padx=3)
    boton(bar_red, "Vaciar DNS", "#455a64", _flushdns).pack(side="right", padx=3)
    lbl_red2 = tk.Label(tab_boost, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 9), anchor="w")
    lbl_red2.pack(fill="x", padx=10, pady=(0, 4))

    # --------------------- Pestana 5: Boost Android (USB / ADB) ---------------------
    tab_and = tk.Frame(nb, bg=BG)
    nb.add(tab_and, text="  Boost Android  ")
    lbl_and = tk.Label(tab_and, text="Android por USB: buscando telefono...", bg=BG, fg=FG, font=("Segoe UI", 10), anchor="w", justify="left")
    lbl_and.pack(fill="x", padx=10, pady=(12, 2))
    lbl_and2 = tk.Label(tab_and, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 9), anchor="w", justify="left")
    lbl_and2.pack(fill="x", padx=10, pady=2)

    tree_and = ttk.Treeview(tab_and, columns=("paquete", "rss", "pids"), show="headings", selectmode="extended", height=8)
    for c, t, w in (("paquete", "App (paquete)", 420), ("rss", "RAM (MB)", 100), ("pids", "PIDs", 220)):
        tree_and.heading(c, text=t)
        tree_and.column(c, width=w, anchor="w" if c == "paquete" else "center")
    tree_and.pack(fill="both", expand=True, padx=10, pady=4)
    and_cache = []

    def cargar_and():
        estado("Buscando Android por USB...")
        devs = adb_dispositivos()
        if not devs:
            def _do0():
                lbl_and.config(text="Android por USB: no detectado. Conecta el cel con Depuracion USB activada.")
                lbl_and2.config(text="")
                tree_and.delete(*tree_and.get_children())
            win.after(0, _do0)
            return
        serial = devs[0]["serial"]
        e = android_estado(serial) or {}
        procs = android_procesos(serial)
        def _do():
            and_cache.clear()
            and_cache.extend(procs)
            lbl_and.config(text=f"Android conectado: {e.get('modelo') or '?'} ({serial})  |  RAM {e.get('ram_pct')}% ({e.get('ram_libre_mb')} MB libres)  |  Disco {e.get('disco_pct')}% ({e.get('disco_libre_gb')} GB libres)  |  Bateria {e.get('bateria_pct')}% {e.get('temp_c')} C")
            lbl_and2.config(text=f"{len(procs)} apps de usuario con proceso vivo. El boost las cierra con force-stop real via ADB.")
            tree_and.delete(*tree_and.get_children())
            for i, p in enumerate(procs):
                tree_and.insert("", "end", iid=str(i), values=(p["paquete"], p["rss_mb"], ",".join(str(x) for x in p["pids"][:6])))
            estado(f"Android listo: {len(procs)} apps con proceso vivo.")
        win.after(0, _do)

    def boost_android():
        if not adb_dispositivos():
            messagebox.showinfo("MACRA", "No detecto ningun Android por USB. Conecta el telefono con Depuracion USB activada.", parent=win)
            return
        if not messagebox.askyesno("Boost Android", "¿Cerrar de golpe las apps de usuario en segundo plano, apagar animaciones, matar procesos en caché y poner el juego abierto en modo turbo (resolución interna reducida + 60 FPS forzados)?\n\nSe pierde lo no guardado en apps abiertas en segundo plano. El modo turbo del juego se puede quitar con 'Restaurar juego'.", parent=win):
            return
        def _t():
            estado("Aplicando boost Android...")
            r = android_boost()
            j = r.get("juego") or {}
            extra = ""
            if j:
                if j.get("ok"):
                    extra = f" | JUEGO TURBO: {j['paquete']} res x{j['downscale']} + {j['fps']} FPS"
                else:
                    extra = f" | juego sin turbo: {j.get('error','sin soporte')[:60]}"
            bl = len(r.get("bloat") or [])
            msg = r.get("error") or (f"Boost Android: cerre {len(r['cerradas'])} apps (+{bl} bloat) | RAM {r['antes_pct']}% -> {r['despues_pct']}% (liberado {r['liberado_mb']} MB) | animaciones {'apagadas' if r['animaciones'] else 'sin cambio'}{extra}")
            estado(msg)
            def _do():
                lbl_and2.config(text=msg)
            win.after(0, _do)
            hilo(cargar_and)
        hilo(_t)

    def cerrar_and_sel():
        sel = tree_and.selection()
        if not sel:
            messagebox.showinfo("MACRA", "Selecciona una o varias apps de la lista.", parent=win)
            return
        pkgs = []
        for iid in sel:
            try:
                pkgs.append(and_cache[int(iid)]["paquete"])
            except Exception:
                pass
        if not pkgs:
            return
        if not messagebox.askyesno("Cerrar apps en el celular", "?Cerrar de golpe en el telefono estas apps?\n\n" + "\n".join("- " + p for p in pkgs[:12]), parent=win):
            return
        def _t():
            estado("Cerrando apps en el telefono...")
            r = android_boost(aplicar_animaciones=False, cerrar=pkgs)
            estado(f"Cerradas {len(r['cerradas'])} apps en el telefono. RAM libre: {r['liberado_mb']} MB mas.")
            hilo(cargar_and)
        hilo(_t)

    def restaurar_anim_and():
        ok = android_restaurar_animaciones()
        estado("Animaciones del telefono restauradas a 1.0" if ok else "No se pudieron restaurar las animaciones del telefono.")
        def _do():
            lbl_and2.config(text="Animaciones del telefono restauradas." if ok else "No se pudieron restaurar las animaciones.")
        win.after(0, _do)

    def restaurar_juego_and():
        def _t():
            estado("Quitando modo turbo de juegos...")
            r = android_game_reset()
            msg = ("Modo turbo quitado en: " + ", ".join(r["reset"])) if r["ok"] else (r.get("error") or "No habia juegos con turbo o el telefono no lo permite.")
            estado(msg)
            win.after(0, lambda: lbl_and2.config(text=msg))
        hilo(_t)

    def instalar_apk_usb():
        from tkinter import filedialog
        if not adb_dispositivos():
            messagebox.showinfo("MACRA", "Conecta el telefono por USB con Depuracion USB activada para instalar sin Play Store.", parent=win)
            return
        inicial = str(Path(__file__).resolve().parent)
        ruta = filedialog.askopenfilename(title="Elige el APK de MACRA a instalar", parent=win, initialdir=inicial,
                                          filetypes=[("APK de Android", "*.apk")])
        if not ruta:
            return
        if not messagebox.askyesno("Instalar APK por USB", "¿Instalar/actualizar esta APK en el telefono por USB (ADB)?\n\n" + ruta + "\n\nNo pasa por Play Store ni por el aviso de 'origenes desconocidos'.", parent=win):
            return
        def _t():
            estado("Instalando APK en el telefono...")
            ok, msg = android_instalar_apk(ruta)
            estado(msg)
            win.after(0, lambda: lbl_and2.config(text=msg))
            hilo(cargar_and)
        hilo(_t)

    def quitar_aviso_playstore_btn():
        if not adb_dispositivos():
            messagebox.showinfo("MACRA", "Conecta el telefono por USB con Depuracion USB activada.", parent=win)
            return
        if not messagebox.askyesno("Quitar aviso de Play Store", "¿Apagar la verificacion de Play Protect por ADB en el telefono para que deje instalar APKs fuera de Play Store?\n\nSe puede volver a prender cuando quieras en Play Store > Play Protect.", parent=win):
            return
        def _t():
            estado("Ajustando telefono...")
            r = android_quitar_aviso_playstore()
            msg = ("Telefono listo: ya no bloquea APKs fuera de Play Store. " + ", ".join(r["cambios"][:6])) if r["ok"] else (r.get("error") or "No se pudo.")
            estado(msg)
            win.after(0, lambda: lbl_and2.config(text=msg))
        hilo(_t)

    bar_b2 = tk.Frame(tab_and, bg=BG)
    bar_b2.pack(fill="x", padx=10, pady=6)
    boton(bar_b2, "Actualizar", "#0277bd", lambda: hilo(cargar_and)).pack(side="right", padx=3)
    boton(bar_b2, "Restaurar juego (turbo off)", "#455a64", restaurar_juego_and).pack(side="right", padx=3)
    boton(bar_b2, "Restaurar animaciones", "#455a64", restaurar_anim_and).pack(side="right", padx=3)
    boton(bar_b2, "Cerrar seleccionadas", "#b45309", cerrar_and_sel).pack(side="right", padx=3)
    boton(bar_b2, "⚡ Boost Android + turbo juego", "#b71c1c", boost_android).pack(side="left")
    bar_b3 = tk.Frame(tab_and, bg=BG)
    bar_b3.pack(fill="x", padx=10, pady=(0, 2))
    tk.Label(bar_b3, text="Turbo juego = el juego abierto (o el primero de la lista) corre con resolución interna reducida y 60 FPS forzados en el Game Booster de Samsung. Se quita con 'Restaurar juego'.",
             bg=BG, fg="#80cbc4", font=("Segoe UI", 8), anchor="w", justify="left", wraplength=980).pack(fill="x", pady=(0, 4))
    bar_b3 = tk.Frame(tab_and, bg=BG)
    bar_b3.pack(fill="x", padx=10, pady=(0, 6))
    boton(bar_b3, "Instalar APK por USB (sin Play Store)", "#2e7d32", instalar_apk_usb).pack(side="left")
    boton(bar_b3, "Quitar aviso de Play Store (ADB)", "#6a1b9a", quitar_aviso_playstore_btn).pack(side="left", padx=6)

    # --------------------- Pestana 6: Pantalla (espejo del celular) ---------------------
    tab_pant = tk.Frame(nb, bg=BG)
    nb.add(tab_pant, text="  Pantalla  ")
    tk.Label(tab_pant, text="Espejo del celular en la PC + control con teclado y mouse  |  Android por USB o Wi-Fi  |  iPhone: solo ver",
             bg=BG, fg=FG, font=("Segoe UI", 10, "bold"), anchor="w", justify="left").pack(fill="x", padx=10, pady=(10, 2))
    tk.Label(tab_pant,
             text="No sale el aviso de 'Compartir pantalla' de Android: la captura va por ADB (como scrcpy). "
                  "Solo necesitas activar Depuracion USB una vez; Android no permite que una app lo salte sola. "
                  "Ventana sin bordes de Windows para que no haya marcos grises.",
             bg=BG, fg="#80cbc4", font=("Segoe UI", 9), anchor="w", justify="left", wraplength=980).pack(fill="x", padx=10, pady=(0, 6))

    pant_devs = []

    fila_dev = tk.Frame(tab_pant, bg=BG)
    fila_dev.pack(fill="x", padx=10, pady=2)
    tk.Label(fila_dev, text="Celular:", bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(side="left")
    combo_pant = ttk.Combobox(fila_dev, values=[], state="readonly", width=48)
    combo_pant.pack(side="left", padx=6)
    lbl_pant_dev = tk.Label(fila_dev, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 9))
    lbl_pant_dev.pack(side="left", padx=6)

    fila_opt = tk.Frame(tab_pant, bg=BG)
    fila_opt.pack(fill="x", padx=10, pady=4)
    var_bordes = tk.BooleanVar(value=True)
    var_control = tk.BooleanVar(value=True)
    var_audio = tk.BooleanVar(value=False)
    var_awake = tk.BooleanVar(value=True)
    var_max = tk.StringVar(value="0")
    for txt, var in (("Sin bordes grises (borderless)", var_bordes),
                     ("Permitir control (teclado/mouse)", var_control),
                     ("Audio del cel", var_audio),
                     ("Mantener pantalla encendida", var_awake)):
        tk.Checkbutton(fila_opt, text=txt, variable=var, bg=BG, fg=FG, selectcolor="#1e2230",
                       activebackground=BG, activeforeground=FG, font=("Segoe UI", 9)).pack(side="left", padx=4)
    tk.Label(fila_opt, text=" |  Calidad max:", bg=BG, fg=FG, font=("Segoe UI", 9)).pack(side="left", padx=(8, 2))
    ttk.Combobox(fila_opt, textvariable=var_max, values=["0", "1920", "1280", "1024", "800"],
                 width=7, state="readonly").pack(side="left")
    tk.Label(fila_opt, text="px (0 = nativa)", bg=BG, fg="#80cbc4", font=("Segoe UI", 8)).pack(side="left", padx=3)

    fila_acc = tk.Frame(tab_pant, bg=BG)
    fila_acc.pack(fill="x", padx=10, pady=6)

    marco_wifi = tk.LabelFrame(tab_pant, text=" Wi-Fi (ADB inalambrico) ", bg=BG, fg="#80cbc4",
                               font=("Segoe UI", 9, "bold"), bd=1, relief="groove")
    marco_wifi.pack(fill="x", padx=10, pady=6)

    fila_w1 = tk.Frame(marco_wifi, bg=BG)
    fila_w1.pack(fill="x", padx=6, pady=3)
    tk.Label(fila_w1, text="IP del celular:", bg=BG, fg=FG, font=("Segoe UI", 9)).pack(side="left")
    ent_ip = tk.Entry(fila_w1, width=18, bg="#0b0d12", fg=FG, insertbackground=FG, relief="flat")
    ent_ip.pack(side="left", padx=4)
    tk.Label(fila_w1, text="Puerto:", bg=BG, fg=FG, font=("Segoe UI", 9)).pack(side="left", padx=(6, 0))
    ent_puerto = tk.Entry(fila_w1, width=6, bg="#0b0d12", fg=FG, insertbackground=FG, relief="flat")
    ent_puerto.insert(0, "5555")
    ent_puerto.pack(side="left", padx=4)

    fila_w2 = tk.Frame(marco_wifi, bg=BG)
    fila_w2.pack(fill="x", padx=6, pady=3)
    tk.Label(fila_w2, text="Emparejar Android 11+ (IP:puerto):", bg=BG, fg=FG, font=("Segoe UI", 9)).pack(side="left")
    ent_pair = tk.Entry(fila_w2, width=18, bg="#0b0d12", fg=FG, insertbackground=FG, relief="flat")
    ent_pair.pack(side="left", padx=4)
    tk.Label(fila_w2, text="Codigo:", bg=BG, fg=FG, font=("Segoe UI", 9)).pack(side="left", padx=(6, 0))
    ent_code = tk.Entry(fila_w2, width=8, bg="#0b0d12", fg=FG, insertbackground=FG, relief="flat")
    ent_code.pack(side="left", padx=4)

    tk.Label(marco_wifi,
             text="Por USB una vez: 'Activar Wi-Fi por USB' deja el cel escuchando en el puerto 5555 y MACRA se conecta solo. "
                  "Si tu Android 11+ usa 'Depuracion inalambrica', empareja con el codigo y luego conecta con la IP:puerto que muestra el cel.",
             bg=BG, fg="#80cbc4", font=("Segoe UI", 8), anchor="w", justify="left", wraplength=960).pack(fill="x", padx=6, pady=(2, 4))

    def _serial_pant():
        try:
            i = combo_pant.current()
            if 0 <= i < len(pant_devs):
                return pant_devs[i]["serial"]
        except Exception:
            pass
        return None

    def cargar_pant():
        estado("Buscando celulares conectados...")
        e = pantalla_pc.estado_pantalla()
        ds = e.get("dispositivos", [])
        def _do():
            pant_devs[:] = ds
            combo_pant["values"] = [f"{d['modelo']}  |  {d['serial']}  |  {'Wi-Fi' if d['wifi'] else d['estado']}" for d in ds]
            if ds:
                combo_pant.current(0)
            listos = len([d for d in ds if d.get("estado") == "device"])
            s = e.get("scrcpy", {})
            txt = f"{listos} celular(es) listo(s)  |  scrcpy: " + ("OK" if s.get("instalado") else "falta instalar") + "  |  espejo: " + ("abierto" if e.get("espejo_activo") else "cerrado")
            lbl_pant_dev.config(text=txt)
            estado(txt)
        win.after(0, _do)

    def _poner_ip(ip):
        try:
            ent_ip.delete(0, "end")
            ent_ip.insert(0, ip or "")
        except Exception:
            pass

    def abrir_pant():
        serial = _serial_pant()
        try:
            maxs = int(var_max.get() or 0)
        except Exception:
            maxs = 0
        def _t():
            estado("Abriendo espejo del celular...")
            ok, msg = pantalla_pc.iniciar_espejo(
                serial, sin_bordes=var_bordes.get(), control=var_control.get(),
                audio=var_audio.get(), max_size=maxs, stay_awake=var_awake.get())
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
            if not ok:
                win.after(0, lambda: messagebox.showinfo("Pantalla", msg, parent=win))
        hilo(_t)

    def abrir_stream():
        serial = _serial_pant()
        def _do():
            ok, msg = pantalla_pc.iniciar_stream_propio(serial, sin_bordes=var_bordes.get())
            if not ok:
                messagebox.showinfo("Transmitir (MACRA)", msg, parent=win)
            estado("Transmision MACRA (sin scrcpy) cerrada." if ok else msg)
            lbl_pant_dev.config(text="Transmision MACRA (sin scrcpy) cerrada." if ok else msg)
        win.after(0, _do)

    def detener_pant():
        def _t():
            n = pantalla_pc.detener_todos()
            msg = f"Espejo cerrado ({n} ventana(s))." if n else "No habia espejo abierto."
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
        hilo(_t)

    def instalar_scrcpy_btn():
        def _t():
            estado("Revisando scrcpy...")
            ok, msg = pantalla_pc.instalar_scrcpy(lambda t: estado(t))
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
            if not ok:
                win.after(0, lambda: messagebox.showinfo("Pantalla", msg, parent=win))
        hilo(_t)

    def guia_adb():
        messagebox.showinfo(
            "Activar Depuracion USB (una sola vez)",
            "Android no permite que una app active la depuracion sola: es proteccion del sistema.\n\n"
            "1) Ajustes > Informacion del telefono > Toca 7 veces 'Numero de compilacion'.\n"
            "2) Ajustes > Opciones de desarrollador > activa 'Depuracion USB'.\n"
            "3) Conecta el cable USB y acepta 'Permitir depuracion USB' en el celular.\n"
            "4) Vuelve a MACRA > Pantalla > Actualizar.\n\n"
            "Ya con eso, MACRA puede abrir el espejo sin el aviso de 'Compartir pantalla' y controlar con teclado/mouse. "
            "Para Wi-Fi basta hacerlo una vez; despues puedes desconectar el cable.", parent=win)

    def guia_iphone():
        messagebox.showinfo(
            "iPhone (solo ver, sin control)",
            "Apple NO permite que apps de terceros espejen ni controlen la pantalla del iPhone "
            "(solo lo puede hacer Apple con AirPlay/QuickTime y sin control).\n\n"
            "Para VERLO en la PC:\n"
            "- Windows: instala un receptor AirPlay (5KPlayer, AirServer, LonelyScreen) y en el iPhone usa "
            "Centro de control > Duplicar pantalla.\n"
            "- Mac: conector USB + QuickTime > Archivo > Nueva grabacion de pelicula > elige el iPhone.\n\n"
            "Control con teclado/mouse en iPhone: no existe sin jailbreak. MACRA no promete lo imposible.", parent=win)

    def activar_wifi_pant():
        serial = _serial_pant()
        if not serial:
            messagebox.showinfo("Pantalla", "Primero conecta el celular por USB con Depuracion USB activada.", parent=win)
            return
        try:
            puerto = int(ent_puerto.get() or 5555)
        except Exception:
            puerto = 5555
        def _t():
            estado("Activando ADB por Wi-Fi...")
            r = pantalla_pc.activar_tcpip(serial, puerto)
            if r.get("ip"):
                win.after(0, lambda: _poner_ip(r.get("ip")))
            msg = (f"Wi-Fi listo: {r.get('ip')}:{r.get('puerto')}. Ya puedes desconectar el cable." if r.get("ok")
                   else (r.get("error") or "No se pudo activar Wi-Fi."))
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
            hilo(cargar_pant)
        hilo(_t)

    def conectar_wifi_pant():
        try:
            puerto = int(ent_puerto.get() or 5555)
        except Exception:
            puerto = 5555
        def _t():
            estado("Conectando por Wi-Fi...")
            ok, msg = pantalla_pc.conectar_wifi(ent_ip.get(), puerto)
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
            hilo(cargar_pant)
        hilo(_t)

    def emparejar_wifi_pant():
        def _t():
            estado("Emparejando por Wi-Fi...")
            ok, msg = pantalla_pc.emparejar_wifi(ent_pair.get(), ent_code.get())
            msg = ("Emparejado. Ahora escribe la IP:puerto de 'Depuracion inalambrica' y toca Conectar." if ok else msg)
            estado(msg)
            win.after(0, lambda: lbl_pant_dev.config(text=msg))
        hilo(_t)

    boton(fila_acc, "▶ Transmitir con scrcpy (rápido)", "#2e7d32", abrir_pant).pack(side="left")
    boton(fila_acc, "📡 Transmitir SIN scrcpy (MACRA propio)", "#0277bd", abrir_stream).pack(side="left", padx=6)
    boton(fila_acc, "Detener espejo", "#b71c1c", detener_pant).pack(side="left", padx=6)
    boton(fila_acc, "Instalar / actualizar scrcpy", "#455a64", instalar_scrcpy_btn).pack(side="left", padx=6)
    boton(fila_acc, "¿Como activar Depuracion USB?", "#6a1b9a", guia_adb).pack(side="left", padx=6)
    boton(fila_acc, "iPhone (solo ver)", "#37474f", guia_iphone).pack(side="left", padx=6)

    boton(fila_w1, "Activar Wi-Fi por USB", "#2e7d32", activar_wifi_pant).pack(side="left", padx=8)
    boton(fila_w1, "Conectar por IP", "#0277bd", conectar_wifi_pant).pack(side="left", padx=4)
    boton(fila_w1, "Actualizar lista", "#0277bd", lambda: hilo(cargar_pant)).pack(side="right", padx=4)
    boton(fila_w2, "Emparejar", "#6a1b9a", emparejar_wifi_pant).pack(side="left", padx=8)

    # --------------------- Pestana 7: Limpieza ---------------------

    tab_limp = tk.Frame(nb, bg=BG)
    nb.add(tab_limp, text="  Limpiar  ")
    lbl_limp = tk.Label(tab_limp, text="Calculando temporales...", bg=BG, fg=FG, font=("Segoe UI", 10), justify="left", anchor="w")
    lbl_limp.pack(fill="x", padx=10, pady=(16, 4))
    lbl_limp2 = tk.Label(tab_limp, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 9), justify="left", anchor="w")
    lbl_limp2.pack(fill="x", padx=10, pady=2)

    def cargar_limp():
        estado("Calculando espacio limpiable...")
        est = tamano_temporales_estimado(3)
        partes = "  |  ".join(f"{k}: {v} MB" for k, v in est.items() if k != "total_mb")
        def _do():
            lbl_limp.config(text=f"Se pueden liberar ~{est.get('total_mb', 0)} MB en archivos temporales de mas de 3 dias\n{partes}")
        win.after(0, _do)

    def limpiar():
        if not messagebox.askyesno("Limpiar PC", "?Borrar temporales de mas de 3 dias y vaciar la papelera? Esto no toca tus archivos personales.", parent=win):
            return
        def _t():
            estado("Limpiando temporales...")
            r = limpiar_temporales(dias=3, incluir_papelera=True)
            estado(f"Liberados {r['liberado_mb']} MB ({r['archivos']} archivos).")
            def _do():
                lbl_limp2.config(text=f"Listo: liberaste {r['liberado_mb']} MB ({r['archivos']} archivos). Papelera {'vaciada' if r['papelera'] else 'no vaciada'}. Errores: {r['errores']}")
            win.after(0, _do)
            cargar_limp()
        hilo(_t)

    bar4 = tk.Frame(tab_limp, bg=BG)
    bar4.pack(fill="x", padx=10, pady=6)
    boton(bar4, "Limpiar temporales + papelera", "#2e7d32", limpiar).pack(side="left")
    boton(bar4, "Recalcular", "#0277bd", lambda: hilo(cargar_limp)).pack(side="left", padx=6)

    # --- Basura del sistema (temporales, caches, Windows Update) y desglose de espacio ---
    lbl_basura = tk.Label(tab_limp, text="Basura segura del sistema: calculando...", bg=BG, fg=FG, font=("Segoe UI", 9, "bold"), justify="left", anchor="w")
    lbl_basura.pack(fill="x", padx=10, pady=(8, 1))
    lbl_basura2 = tk.Label(tab_limp, text="", bg=BG, fg="#80cbc4", font=("Segoe UI", 8), justify="left", anchor="w")
    lbl_basura2.pack(fill="x", padx=10, pady=1)
    bar_b = tk.Frame(tab_limp, bg=BG)
    bar_b.pack(fill="x", padx=10, pady=4)
    lbl_esp = tk.Label(tab_limp, text="¿Qué ocupa tu disco? Pulsa «Analizar qué ocupa espacio» (solo lee, no borra nada; tarda 1-2 min).", bg=BG, fg=FG, font=("Segoe UI", 9), justify="left", anchor="w")
    lbl_esp.pack(fill="x", padx=10, pady=(2, 2))
    marco_esp = tk.Frame(tab_limp, bg=BG)
    marco_esp.pack(fill="both", expand=True, padx=10, pady=(0, 8))
    txt_esp = tk.Text(marco_esp, height=8, bg="#0b0d12", fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 9), wrap="none")
    sb_esp = ttk.Scrollbar(marco_esp, orient="vertical", command=txt_esp.yview)
    txt_esp.configure(yscrollcommand=sb_esp.set)
    txt_esp.pack(side="left", fill="both", expand=True)
    sb_esp.pack(side="right", fill="y")
    txt_esp.insert("end", "Aquí aparecerá el desglose: carpetas más pesadas de Program Files, ProgramData, AppData, Windows, Documentos, Videos, Descargas, Escritorio, y las apps instaladas más grandes.\n")
    txt_esp.config(state="disabled")

    def cargar_basura():
        estado("Calculando basura segura del sistema...")
        est = basura_sistema_estimado()
        partes = [f"{v['etiqueta']}: {v['mb']} MB" for v in (est.get("items") or {}).values() if v.get("mb", 0) >= 0.5]
        extra = []
        if est.get("hiberfil_activo"):
            extra.append(f"hiberfil.sys: {round(est.get('hiberfil_mb', 0) / 1024.0, 2)} GB (opcional)")
        def _do():
            lbl_basura.config(text=f"Basura segura del sistema: ~{est.get('total_mb', 0)} MB en temporales/caches  |  Papelera: {est.get('papelera_mb', 0)} MB")
            lbl_basura2.config(text=("  |  ".join(partes + extra))[:900] if (partes or extra) else "No se encontró basura vieja que limpiar.")
            try:
                btn_hiber.config(state=("normal" if est.get("hiberfil_activo") else "disabled"),
                                  text=(f"Desactivar hibernación (libera {round(est.get('hiberfil_mb', 0) / 1024.0, 2)} GB, pide admin)" if est.get("hiberfil_activo") else "Hibernación ya desactivada"))
            except Exception:
                pass
        win.after(0, _do)

    def limpiar_basura_sistema():
        txt = ("¿Limpiar la basura segura del sistema?\n\n"
               "• Temporales del usuario y de Windows con más de 1 día\n"
               "• Reportes de fallos, caché de DirectX, caché de Internet y de shaders (se regeneran solos)\n"
               "• Caché de Windows Update y Optimización de entrega con más de 2 días (si Windows lo permite)\n\n"
               "No borra documentos, fotos, descargas ni la papelera. Tampoco desinstala apps.")
        if not messagebox.askyesno("Limpiar basura del sistema", txt, parent=win):
            return
        def _t():
            estado("Limpiando basura segura del sistema...")
            r = limpiar_sistema_pc(incluir_papelera=False)
            estado(r.get("mensaje", "Limpieza terminada."))
            def _do():
                lbl_basura2.config(text=r.get("mensaje", "")[:900])
            win.after(0, _do)
            cargar_basura()
            hilo(cargar_limp)
        hilo(_t)

    def quitar_hibernacion():
        if not messagebox.askyesno("Desactivar hibernación",
                                   "¿Desactivar la hibernación de Windows?\n\nLibera el archivo hiberfil.sys (varios GB). Dejarás de tener 'Hibernar' y el Inicio rápido. Pide administrador.", parent=win):
            return
        def _t():
            estado("Desactivando hibernación...")
            ok, msg = desactivar_hibernacion_pc()
            estado(msg)
            win.after(0, lambda: (lbl_basura2.config(text=msg), messagebox.showinfo("Hibernación", msg, parent=win) if not ok else None))
            cargar_basura()
        hilo(_t)

    def analizar_espacio():
        estado("Analizando qué ocupa espacio... (puede tardar 1-2 min)")
        lbl_esp.config(text="Analizando... esto puede tardar 1-2 minutos. No borra nada.")
        def _t():
            d = desglose_espacio(top=6, presupuesto=12)
            apps = apps_grandes(400, 15)
            lineas = ["QUÉ OCUPA ESPACIO EN TU PC (medido ahora; solo lectura)", ""]
            for etq, v in d.items():
                lineas.append(f"== {etq}  ({v['ruta']})" + ("   [incompleto: se acabó el tiempo]" if v.get("parcial") else ""))
                if not v["items"]:
                    lineas.append("   (sin datos)")
                for it in v["items"]:
                    lineas.append(f"   {it['gb']:8.2f} GB   {it['nombre']}")
                lineas.append("")
            lineas.append("APPS INSTALADAS QUE MÁS OCUPAN (según el registro de Windows; no desinstalo nada solo)")
            for a in apps:
                dias = a.get("dias_desde_instalacion")
                cuando = f"instalada hace {dias} días" if dias is not None else "fecha desconocida"
                lineas.append(f"   {a['tamano_mb']:7.0f} MB   {a['nombre'][:52]:52}  {(a['editor'] or '')[:22]:22}  {cuando}")
            lineas += ["", "Para liberar: «Limpiar basura del sistema» (seguro). Las apps grandes se desinstalan desde la pestaña Apps instaladas, solo si tú confirmas."]
            texto = "\n".join(lineas)
            def _do():
                txt_esp.config(state="normal")
                txt_esp.delete("1.0", "end")
                txt_esp.insert("end", texto)
                txt_esp.config(state="disabled")
                lbl_esp.config(text="Listo. Lo más pesado está arriba de cada lista. Nada se borró.")
                estado("Análisis de espacio listo.")
            win.after(0, _do)
        hilo(_t)

    boton(bar_b, "Limpiar basura del sistema (segura)", "#00695c", limpiar_basura_sistema).pack(side="left")
    btn_hiber = boton(bar_b, "Desactivar hibernación", "#6a1b9a", quitar_hibernacion)
    btn_hiber.pack(side="left", padx=6)
    boton(bar_b, "Analizar qué ocupa espacio", "#0277bd", analizar_espacio).pack(side="left")
    boton(bar_b, "Recalcular", "#455a64", lambda: hilo(cargar_basura)).pack(side="right")

    # --------------------- Pestana 8: Panel Celular (Android / iPhone por Wi-Fi) ---------------------
    tab_ip = tk.Frame(nb, bg=BG)
    nb.add(tab_ip, text="  Panel Celular  ")
    try:
        import iphone_panel as _ip
    except Exception:
        _ip = None
    lbl_ip = tk.Label(tab_ip, text="Panel para tu celular: ábrelo en Chrome (Android) o Safari (iPhone) y controla la PC desde ahí.", bg=BG, fg=FG, font=("Segoe UI", 10, "bold"), anchor="w", justify="left")
    lbl_ip.pack(fill="x", padx=10, pady=(10, 2))

    marco_ip = tk.Frame(tab_ip, bg=BG)
    marco_ip.pack(fill="x", padx=10, pady=4)
    col_izq = tk.Frame(marco_ip, bg=BG)
    col_izq.pack(side="left", fill="both", expand=True)
    col_der = tk.Frame(marco_ip, bg=BG)
    col_der.pack(side="left", padx=(12, 0))

    lbl_ip_estado = tk.Label(col_izq, text="Panel apagado.", bg=BG, fg=FG, font=("Segoe UI", 10), anchor="w", justify="left")
    lbl_ip_estado.pack(fill="x", pady=(0, 4))
    fila_url = tk.Frame(col_izq, bg=BG)
    fila_url.pack(fill="x", pady=2)
    var_url = tk.StringVar(value="")
    ent_url = tk.Entry(fila_url, textvariable=var_url, bg="#0b0d12", fg=ACC, insertbackground=ACC, relief="flat", font=("Consolas", 10), readonlybackground="#0b0d12", state="readonly")
    ent_url.pack(side="left", fill="x", expand=True, ipady=4)

    def copiar_url():
        u = var_url.get().strip()
        if u:
            win.clipboard_clear()
            win.clipboard_append(u)
            estado("Enlace copiado. Pégalo en Chrome del celular (misma Wi-Fi que esta PC).")

    boton(fila_url, "Copiar enlace", "#0277bd", copiar_url).pack(side="left", padx=(6, 0))
    lbl_ip_pasos = tk.Label(col_izq, justify="left", anchor="w", bg=BG, fg="#80cbc4", font=("Segoe UI", 9),
                            text=("1) Conecta tu celular (Android o iPhone) a la misma Wi-Fi que esta PC.\n"
                                  "2) Toca «Iniciar panel». Si Windows pregunta por el firewall, permite redes privadas.\n"
                                  "3) En tu celular: abre Chrome y escribe el enlace de arriba (o escanea el QR).\n"
                                  "4) Chrome: menú ⋮ → «Añadir a pantalla de inicio» → «Instalar» y queda como app.\n"
                                  "5) MACRA PC debe quedar abierto: si lo cierras, el panel deja de responder."))
    lbl_ip_pasos.pack(fill="x", pady=(6, 4))
    lbl_ip_red = tk.Label(col_izq, justify="left", anchor="w", bg=BG, fg="#ffcc80", font=("Segoe UI", 8), wraplength=560,
                          text="Revisando red Wi-Fi y Firewall de Windows...")
    lbl_ip_red.pack(fill="x", pady=(0, 3))
    lbl_ip_datos = tk.Label(col_izq, text="Click rápido: inactivo", bg=BG, fg=FG, font=("Segoe UI", 9), anchor="w", justify="left")
    lbl_ip_datos.pack(fill="x", pady=2)
    lbl_ip_nota = tk.Label(col_izq, justify="left", anchor="w", bg=BG, fg="#8ea2c4", font=("Segoe UI", 8), wraplength=560,
                           text=("Real: ninguna web puede leer la temperatura interna del celular ni espejar la pantalla del celular en Windows sin apps de terceros. "
                                 "La temperatura del panel es la de la PC (sensor ACPI; si instalas LibreHardwareMonitor, la lee también). "
                                 "El iPhone conectado por USB con iTunes solo se lee (nombre, modelo, iOS, batería) y es opcional."))
    lbl_ip_nota.pack(fill="x", pady=(4, 2))

    lienzo_qr = tk.Canvas(col_der, width=252, height=252, bg="#ffffff", highlightthickness=0)
    lienzo_qr.pack()
    lbl_qr = tk.Label(col_der, text="El QR aparece al iniciar", bg=BG, fg="#8ea2c4", font=("Segoe UI", 8))
    lbl_qr.pack(pady=(3, 0))

    bar_ip = tk.Frame(tab_ip, bg=BG)
    bar_ip.pack(fill="x", padx=10, pady=4)
    ip_poll = {"thread": False, "qr_para": None}

    def dibujar_qr(texto):
        lienzo_qr.delete("all")
        if _ip is None:
            return
        m = _ip.qr_matriz(texto) if texto else None
        if not m:
            lbl_qr.config(text="QR no disponible (falta la librería qrcode). Usa el enlace de arriba.")
            return
        n = len(m)
        borde = 2
        celda = max(1.0, 252.0 / (n + 2 * borde))
        for y, fila in enumerate(m):
            for x, on in enumerate(fila):
                if on:
                    x0 = (x + borde) * celda
                    y0 = (y + borde) * celda
                    lienzo_qr.create_rectangle(x0, y0, x0 + celda + 0.6, y0 + celda + 0.6, fill="#05070f", outline="")
        lbl_qr.config(text="Escanea con la cámara del celular")

    def refrescar_ip():
        if _ip is None:
            lbl_ip_estado.config(text="No encontré iphone_panel.py")
            return
        srv = _ip.estado_servidor()
        if srv.get("activo"):
            url = srv.get("url") or ""
            var_url.set(url)
            lbl_ip_estado.config(text=f"Panel ENCENDIDO en el puerto {srv.get('puerto')}  ·  {srv.get('ip')}  (el celular debe estar en la misma Wi-Fi)")
            if ip_poll.get("qr_para") != url:
                dibujar_qr(url)
                ip_poll["qr_para"] = url
            btn_ip_ini.config(state="disabled")
            btn_ip_fin.config(state="normal")
            if not ip_poll["thread"]:
                ip_poll["thread"] = True
                def _leer_estado():
                    try:
                        est = _ip.estado_panel()
                    except Exception:
                        est = {}
                    def _ui():
                        ip = (est or {}).get("iphone") or {}
                        cl = (est or {}).get("click") or {}
                        if ip.get("conectado"):
                            partes = [ip.get("nombre") or "iPhone"]
                            if ip.get("modelo"):
                                partes.append(str(ip.get("modelo")))
                            if ip.get("ios"):
                                partes.append("iOS " + str(ip.get("ios")))
                            if ip.get("bateria_pct") is not None:
                                partes.append(f"batería {ip.get('bateria_pct')}%")
                            txt_ip = "iPhone por USB: " + " · ".join(partes)
                        else:
                            txt_ip = "iPhone: no detectado por USB (opcional)"
                        if cl.get("activo"):
                            txt_cl = f"Click rápido ACTIVO: {cl.get('cps')} c/s, quedan {int(round(cl.get('restante') or 0))} s"
                        else:
                            txt_cl = "Click rápido: inactivo"
                        lbl_ip_datos.config(text=f"{txt_cl}   |   {txt_ip}"[:280])
                    try:
                        win.after(0, _ui)
                    except Exception:
                        pass
                    finally:
                        ip_poll["thread"] = False
                threading.Thread(target=_leer_estado, daemon=True, name="macra-panel-ui-estado").start()
        else:
            var_url.set("")
            lbl_ip_estado.config(text="Panel apagado. Toca «Iniciar panel».")
            if ip_poll.get("qr_para"):
                dibujar_qr("")
                ip_poll["qr_para"] = None
            btn_ip_ini.config(state="normal")
            btn_ip_fin.config(state="disabled")
            lbl_ip_datos.config(text="Click rápido: inactivo")

    def iniciar_ip():
        if _ip is None:
            messagebox.showerror("Panel Celular", "Falta iphone_panel.py", parent=win)
            return
        estado("Iniciando Panel Celular...")
        r = _ip.iniciar()
        if not r.get("ok"):
            messagebox.showerror("Panel Celular", r.get("error") or "No se pudo iniciar.", parent=win)
            estado("Panel Celular: no se pudo iniciar.")
        else:
            estado("Panel Celular encendido. Abre el enlace en Chrome del celular.")
            try:
                _ip._registrar("Panel abierto desde MACRA PC")
            except Exception:
                pass
        refrescar_ip()

    def detener_ip():
        if _ip is None:
            return
        ok, msg = _ip.detener()
        estado(msg)
        refrescar_ip()

    def _cargar_red_ip():
        if _ip is None:
            return
        def _t():
            try:
                info = _ip.red_local_info()
            except Exception:
                info = {}
            red = info.get("red") or "?"
            cat = (info.get("categoria") or "").lower()
            es_pub = cat == "public"
            regla = info.get("regla_macra")
            if es_pub and regla == 0:
                txt = (f"Red Wi-Fi «{red}» está como Pública y el Firewall no tiene regla para MACRA PC. "
                       "Si el celular no abre el enlace: toca «Abrir puerto en Firewall» (pide admin) o, al pulsar «Iniciar panel», "
                       "acepta el aviso del Firewall marcando Redes públicas.")
            elif es_pub:
                txt = f"Red Wi-Fi «{red}» está como Pública; el Firewall ya tiene una regla. Si aun así no carga, revisa que el celular esté en la misma Wi-Fi."
            elif cat:
                txt = f"Red Wi-Fi «{red}» ({'Privada' if cat == 'private' else cat}). Si el celular no abre el enlace, usa «Abrir puerto en Firewall»."
            else:
                txt = "No pude leer la categoría de la red Wi-Fi. Si el celular no abre el enlace, usa «Abrir puerto en Firewall»."
            try:
                win.after(0, lambda: lbl_ip_red.config(text=txt))
            except Exception:
                pass
        threading.Thread(target=_t, daemon=True, name="macra-panel-red").start()

    def abrir_firewall_ip():
        if _ip is None:
            return
        if not messagebox.askyesno("Firewall de Windows",
                                   "¿Permitir que tu celular se conecte al panel?\n\nSe pedirá permiso de administrador (UAC) para abrir el puerto 8791 (TCP) en el Firewall de Windows, para redes privadas y públicas. El puerto solo escucha mientras el panel esté encendido.",
                                   parent=win):
            return
        ok, msg = _ip.permitir_firewall()
        estado(msg)
        messagebox.showinfo("Firewall de Windows", msg, parent=win)
        _cargar_red_ip()

    btn_ip_ini = boton(bar_ip, "▶ Iniciar panel", "#2e7d32", iniciar_ip)
    btn_ip_ini.pack(side="left")
    btn_ip_fin = boton(bar_ip, "⏹ Detener panel", "#b71c1c", detener_ip)
    btn_ip_fin.pack(side="left", padx=6)
    boton(bar_ip, "Actualizar estado", "#0277bd", refrescar_ip).pack(side="left")
    boton(bar_ip, "Abrir puerto en Firewall (pide admin)", "#6a1b9a", abrir_firewall_ip).pack(side="left", padx=6)

    def _loop_ip():
        try:
            refrescar_ip()
        except Exception:
            pass
        try:
            win.after(3000, _loop_ip)
        except Exception:
            pass

    win.after(1200, _loop_ip)

    # carga inicial diferida
    win.after(300, lambda: hilo(lambda: cargar_apps(False)))
    win.after(400, lambda: hilo(cargar_inicio))
    win.after(500, lambda: hilo(cargar_rend))
    win.after(600, lambda: hilo(cargar_limp))
    win.after(650, lambda: hilo(cargar_basura))
    win.after(700, lambda: hilo(cargar_and))
    win.after(800, lambda: hilo(cargar_boost_pc))
    win.after(900, lambda: hilo(cargar_pant))
    win.after(1000, refrescar_ip)
    win.after(1200, _cargar_red_ip)

    def _cerrar_macra():
        try:
            pantalla_pc.detener_todos()
        except Exception:
            pass
        try:
            if _ip is not None and _ip.estado_servidor().get("activo"):
                _ip.detener()
        except Exception:
            pass
        try:
            win.destroy()
        except Exception:
            pass

    try:
        win.protocol("WM_DELETE_WINDOW", _cerrar_macra)
    except Exception:
        pass
    try:
        win.mainloop()
    except Exception:
        pass


def abrir_panel_en_hilo():
    import threading
    h = threading.Thread(target=panel_pc, daemon=True)
    h.start()
    return h


# ==============================================================================
# CLI
# ==============================================================================

def _cli(argv):
    cmd = (argv[1] if len(argv) > 1 else "panel").lower()
    if cmd == "panel":
        panel_pc()
        return 0
    if cmd == "estado":
        print(json.dumps(estado_sistema(), ensure_ascii=False, indent=1))
        print("Top procesos:")
        for p in procesos_pesados(10):
            print(f"  {p['ram_mb']:>8} MB  CPU {p['cpu_pct']:>5}%  {p['nombre']} (PID {p['pid']})")
        return 0
    if cmd == "apps":
        top = 0
        if "--grandes" in argv:
            try:
                top = int(argv[argv.index("--grandes") + 1])
            except Exception:
                top = 25
        apps = listar_apps()
        if top:
            apps = apps[:top]
        for a in apps:
            print(f"{a['tamano_mb']:>9.1f} MB | {a['fecha'] or '----------':10} | {a['nombre'][:55]:55} | {a.get('editor','')[:30]}")
        print(f"Total: {len(apps)} apps")
        return 0
    if cmd == "candidatas":
        for a in candidatas_a_quitar():
            print(f"{a['tamano_mb']:>9.1f} MB | {a['fecha'] or '----------':10} | {a['nombre'][:55]:55} | {a['motivo']}")
        return 0
    if cmd == "inicio":
        for a in listar_inicio():
            print(f"[{a['origen']}] {a['nombre']}: {a['comando'][:120]}")
        return 0
    if cmd == "limpiar":
        dias = 3
        if "--dias" in argv:
            try:
                dias = int(argv[argv.index("--dias") + 1])
            except Exception:
                dias = 3
        r = limpiar_temporales(dias=dias, incluir_papelera=("--sin-papelera" not in argv))
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    if cmd == "desinstalar":
        if len(argv) < 3:
            print("Uso: optimizador_pc.py desinstalar \"Nombre de la app\"")
            return 2
        ok, msg = desinstalar_app(" ".join(argv[2:]))
        print(msg)
        return 0 if ok else 1
    if cmd == "boost":
        try:
            import booster_pc as _bp
            print(json.dumps(_bp.boost_pc_completo(), ensure_ascii=False, indent=1))
        except Exception:
            print(json.dumps(boost_pc(), ensure_ascii=False, indent=1))
        return 0
    if cmd == "restaurar-boost":
        try:
            import booster_pc as _bp
            print(json.dumps(_bp.restaurar_boost_pc(), ensure_ascii=False, indent=1))
        except Exception as e:
            print("Error:", e)
        return 0
    if cmd == "juegos":
        try:
            import booster_pc as _bp
            for j in _bp.listar_juegos_pc():
                print(f"[{j['origen']}] {j['nombre']}: {j['exe']}")
        except Exception as e:
            print("Error:", e)
        return 0
    if cmd == "ping":
        try:
            import booster_pc as _bp
            print(json.dumps(_bp.medir_ping(argv[2] if len(argv) > 2 else "8.8.8.8"), ensure_ascii=False))
        except Exception as e:
            print("Error:", e)
        return 0
    if cmd == "rendimiento":
        try:
            import booster_pc as _bp
            print(json.dumps(_bp.estado_rendimiento(), ensure_ascii=False, indent=1))
        except Exception as e:
            print("Error:", e)
        return 0
    if cmd == "espacio":
        sub = (argv[2] if len(argv) > 2 else "basura").lower()
        if sub == "basura":
            print(json.dumps(basura_sistema_estimado(), ensure_ascii=False, indent=1))
        elif sub == "limpiar":
            r = limpiar_sistema_pc(incluir_papelera=("--papelera" in argv))
            print(json.dumps(r, ensure_ascii=False, indent=1))
        elif sub == "apps":
            for a in apps_grandes(400, 30):
                print(f"{a['tamano_mb']:>9.0f} MB | {a['fecha'] or '----------':10} | {a['nombre'][:55]:55} | {(a['editor'] or '')[:28]}")
        elif sub == "analizar":
            d = desglose_espacio(top=8, presupuesto=12)
            for etq, v in d.items():
                print(f"[{etq}] {v['ruta']}{'  (PARCIAL)' if v.get('parcial') else ''}")
                for it in v["items"]:
                    print(f"   {it['gb']:8.2f} GB  {it['nombre']}")
        else:
            print("Uso: espacio [basura|limpiar [--papelera]|apps|analizar]")
        return 0
    if cmd in ("panel-iphone", "panel-celular"):
        try:
            import iphone_panel as _ip
        except Exception as e:
            print("Error:", e)
            return 1
        sub = (argv[2] if len(argv) > 2 else "estado").lower()
        if sub in ("iniciar", "servir"):
            r = _ip.iniciar()
            if not r.get("ok"):
                print(r.get("error"))
                return 1
            print("Panel del celular activo. Abre en Chrome (Android) o Safari (iPhone), misma Wi-Fi:")
            print(r["url"])
            print("Ctrl+C para detener (o cierra esta ventana).")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                _ip.detener()
            return 0
        if sub == "detener":
            ok, msg = _ip.detener()
            print(msg)
            return 0 if ok else 1
        if sub == "probar":
            return _ip._cli(["iphone_panel.py", "probar"])
        print(json.dumps({"servidor": _ip.estado_servidor(), "estado": _ip.estado_panel()}, ensure_ascii=False, indent=1))
        return 0
    if cmd == "pantalla":
        try:
            return pantalla_pc._cli(["pantalla_pc.py"] + argv[2:])
        except Exception as e:
            print("Error:", e)
            return 1
    if cmd == "android":
        sub = (argv[2] if len(argv) > 2 else "estado").lower()
        if sub == "estado":
            print(json.dumps(android_estado(), ensure_ascii=False, indent=1))
            return 0
        if sub == "procesos":
            for p in android_procesos():
                print(f"{p['rss_mb']:>8.1f} MB  {p['paquete']}  (PIDs {','.join(str(x) for x in p['pids'][:5])})")
            return 0
        if sub == "boost":
            juego = argv[3] if len(argv) > 3 else None
            print(json.dumps(android_boost(juego=juego), ensure_ascii=False, indent=1))
            return 0
        if sub == "game" and len(argv) > 3:
            # android game <paquete> [downscale 0.3-0.9] [fps]
            try:
                ds = float(argv[4]) if len(argv) > 4 else 0.65
                fp = int(argv[5]) if len(argv) > 5 else 60
            except Exception:
                ds, fp = 0.65, 60
            r = android_game_set(None, argv[3], downscale=ds, fps=fp)
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0 if r["ok"] else 1
        if sub == "game-reset":
            r = android_game_reset(None, argv[3:] or None)
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0 if r["ok"] else 1
        if sub == "foco":
            print(android_foco())
            return 0
        if sub == "restaurar":
            ok = android_restaurar_animaciones()
            rj = android_game_reset()
            print("Animaciones restauradas" if ok else "No se pudo")
            print("Juegos restaurados:", ", ".join(rj["reset"]) or "ninguno")
            return 0
        if sub == "instalar" and len(argv) > 3:
            ok, msg = android_instalar_apk(argv[3])
            print(msg)
            return 0 if ok else 1
        if sub == "sin-playstore":
            r = android_quitar_aviso_playstore()
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0 if r["ok"] else 1
        if sub == "abrir" and len(argv) > 3:
            print("Abriendo..." if android_abrir_app(None, argv[3]) else "No se pudo abrir")
            return 0
        print("Uso: android [estado|procesos|foco|boost [juego]|game <paquete> [downscale] [fps]|game-reset [paquete...]|restaurar|abrir <paquete>|instalar <apk>|sin-playstore]")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(_cli(sys.argv))
