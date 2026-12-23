# -*- coding: utf-8 -*-
"""
booster_pc.py - Modulo de BOOSTER para PC (Windows) de MACRA.
Incluye:
  - Boost de PC en un clic: plan de energia de alto rendimiento, Modo Juego,
    apagar Game DVR / captura en 2o plano, quitar transparencias, perfil multimedia
    (requiere administrador) y recorte de RAM de procesos no esenciales.
  - Respaldo y restauracion de todos los ajustes que toca.
  - Renderizado: forzar GPU de alto rendimiento por juego (UserGpuPreferences) y
    detectar juegos instalados (Steam / Epic).
  - Red: medir ping.
"""

import os
import re
import sys
import json
import time
import ctypes
from pathlib import Path
from datetime import datetime

try:
    import winreg
except ImportError:
    winreg = None

BASE = Path(sys.executable).resolve().parent if (getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")) else (Path("C:/MACRA") if os.name == "nt" else Path.home() / "MACRA")
CARPETA_RESPALDOS = BASE / "respaldos_pc"
SNAPSHOT = CARPETA_RESPALDOS / "boost_pc_snapshot.json"
PLAN_FILE = CARPETA_RESPALDOS / "plan_energia.txt"

if winreg is not None:
    HIVES = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
else:
    HIVES = {}

RUTA_GPU = r"Software\Microsoft\DirectX\UserGpuPreferences"

# (grupo, hive, ruta, nombre, valor_nuevo, tipo)  tipo: "dword" | "sz"
AJUSTES = [
    ("Modo juego", "HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, "dword"),
    ("Modo juego", "HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode", 1, "dword"),
    ("Game DVR", "HKCU", r"System\GameConfigStore", "GameDVR_Enabled", 0, "dword"),
    ("Game DVR", "HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 2, "dword"),
    ("Game DVR", "HKCU", r"System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode", 1, "dword"),
    ("Captura en 2º plano", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 0, "dword"),
    ("Captura en 2º plano", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "HistoricalCaptureEnabled", 0, "dword"),
    ("Transparencias", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "EnableTransparency", 0, "dword"),
    ("Perfil multimedia (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex", 0xFFFFFFFF, "dword"),
    ("Perfil multimedia (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "SystemResponsiveness", 0, "dword"),
    ("Mouse (sin aceleración)", "HKCU", r"Control Panel\Mouse", "MouseSpeed", "0", "sz"),
    ("Mouse (sin aceleración)", "HKCU", r"Control Panel\Mouse", "MouseThreshold1", "0", "sz"),
    ("Mouse (sin aceleración)", "HKCU", r"Control Panel\Mouse", "MouseThreshold2", "0", "sz"),
    ("Tarea Juegos (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games", "GPU Priority", 8, "dword"),
    ("Tarea Juegos (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games", "Priority", 6, "dword"),
    ("Tarea Juegos (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games", "Scheduling Category", "High", "sz"),
    ("Tarea Juegos (admin)", "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games", "SFIO Priority", "High", "sz"),
]

PROCESOS_PROTEGIDOS = {
    "system", "system idle process", "registry", "memory compression", "smss.exe", "csrss.exe",
    "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe", "fontdrvhost.exe",
    "dwm.exe", "explorer.exe", "spoolsv.exe", "audiodg.exe", "conhost.exe", "ctfmon.exe",
    "sihost.exe", "taskhostw.exe", "startmenuexperiencehost.exe", "searchhost.exe",
    "shellexperiencehost.exe", "textinputhost.exe", "applicationframehost.exe",
}


# ==============================================================================
# Utilidades
# ==============================================================================

def es_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _fecha():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _run(cmd, timeout=40):
    import subprocess
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)
        return r.returncode, (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    except Exception as e:
        return 1, str(e)


def _leer_reg(hive_nombre, ruta, nombre):
    if winreg is None:
        return None, None
    try:
        with winreg.OpenKey(HIVES[hive_nombre], ruta, 0, winreg.KEY_READ) as k:
            v, t = winreg.QueryValueEx(k, nombre)
            return v, t
    except Exception:
        return None, None


def _escribir_reg(hive_nombre, ruta, nombre, valor, tipo_dato=None):
    if winreg is None:
        return False
    try:
        with winreg.CreateKeyEx(HIVES[hive_nombre], ruta, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as k:
            if valor is None:
                try:
                    winreg.DeleteValue(k, nombre)
                except FileNotFoundError:
                    pass
            else:
                if tipo_dato is None:
                    tipo_dato = winreg.REG_SZ if isinstance(valor, str) else winreg.REG_DWORD
                winreg.SetValueEx(k, nombre, 0, tipo_dato, valor)
        return True
    except Exception:
        return False


# ==============================================================================
# Plan de energia
# ==============================================================================

def plan_energia_actual():
    rc, out = _run(["powercfg", "/getactivescheme"])
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", out or "")
    nombre = ""
    if "(" in out and ")" in out:
        try:
            nombre = out.split("(", 1)[1].rsplit(")", 1)[0].strip()
        except Exception:
            nombre = ""
    return {"guid": m.group(1) if m else None, "nombre": nombre}


def _activar_plan_alto():
    """Intenta plan Ultra rendimiento (si existe) o Alto rendimiento. Devuelve True si pudo."""
    rc, _ = _run(["powercfg", "/setactive", "SCHEME_MIN"])
    if rc == 0:
        return True
    # crear plan de rendimiento maximo y activarlo
    rc, out = _run(["powercfg", "-duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"])
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", out or "")
    if m:
        rc2, _ = _run(["powercfg", "/setactive", m.group(1)])
        return rc2 == 0
    return False


# Ajustes de energia en corriente alterna para que el CPU no se quede dormido (plan activo).
# (nombre, subgrupo, valor, dato) -> powercfg /setacvalueindex SCHEME_CURRENT <sub> <valor> <dato>
AJUSTES_ENERGIA = [
    ("Procesador: minimo 5% en corriente", "SUB_PROCESSOR", "PROCTHROTTLEMIN", 5),
    ("Procesador: maximo 100% en corriente", "SUB_PROCESSOR", "PROCTHROTTLEMAX", 100),
    ("Procesador: todos los nucleos activos en corriente", "SUB_PROCESSOR", "CPMINCORES", 100),
    ("Refrigeracion activa en corriente", "SUB_PROCESSOR", "SYSCOOLPOL", 0),
]


def aplicar_ajustes_energia():
    """Aplica AJUSTES_ENERGIA al plan activo. En Windows suele requerir administrador."""
    res = {"aplicados": [], "fallidos": [], "mensaje": ""}
    if os.name != "nt":
        res["mensaje"] = "Solo Windows."
        return res
    for nombre, sub, valor, dato in AJUSTES_ENERGIA:
        rc, out = _run(["powercfg", "/setacvalueindex", "SCHEME_CURRENT", sub, valor, str(dato)], timeout=15)
        if rc == 0:
            res["aplicados"].append(nombre)
        else:
            res["fallidos"].append(nombre)
    if res["aplicados"]:
        _run(["powercfg", "/setactive", "SCHEME_CURRENT"], timeout=15)
    res["mensaje"] = f"{len(res['aplicados'])} ajustes de energia aplicados" + (
        f"; {len(res['fallidos'])} requieren administrador" if res["fallidos"] else "")
    return res


def _contar_inicio():
    """Cuenta programas que arrancan solos con Windows (registro Run + carpetas Inicio)."""
    if os.name != "nt" or winreg is None:
        return 0, []
    detalle = []
    for etiqueta, hive in (("HKCU", winreg.HKEY_CURRENT_USER), ("HKLM", winreg.HKEY_LOCAL_MACHINE)):
        for ruta in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",):
            try:
                with winreg.OpenKey(hive, ruta, 0, winreg.KEY_READ) as k:
                    i = 0
                    while True:
                        try:
                            nombre, valor, _t = winreg.EnumValue(k, i)
                            i += 1
                            detalle.append(f"{etiqueta}: {nombre} -> {str(valor)[:70]}")
                        except OSError:
                            break
            except Exception:
                pass
    for etiqueta, carpeta in (("Inicio usuario", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")),
                              ("Inicio comun", os.path.join(os.environ.get("ProgramData", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"))):
        try:
            for f in os.listdir(carpeta):
                if f.lower() != "desktop.ini":
                    detalle.append(f"{etiqueta}: {f}")
        except Exception:
            pass
    return len(detalle), detalle


def estado_rendimiento():
    """Mide por que va lenta la PC (datos reales) y arma un diagnostico corto."""
    r = {"plan": None, "admin": es_admin(), "game_mode": None, "transparencia": None,
         "game_dvr": None, "inicio_activo": None, "inicio_detalle": [],
         "cpu_pct": None, "ram_pct": None, "ram_libre_gb": None, "ram_total_gb": None, "swap_pct": None,
         "disco_pct": None, "disco_libre_gb": None, "disco_total_gb": None, "uptime_h": None,
         "top_ram": [], "diagnostico": []}
    r["plan"] = plan_energia_actual().get("nombre")
    v, _ = _leer_reg("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled")
    r["game_mode"] = bool(v) if v is not None else None
    v, _ = _leer_reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "EnableTransparency")
    r["transparencia"] = (v == 1) if v is not None else None
    v, _ = _leer_reg("HKCU", r"System\GameConfigStore", "GameDVR_Enabled")
    r["game_dvr"] = bool(v) if v is not None else None
    try:
        r["inicio_activo"], r["inicio_detalle"] = _contar_inicio()
    except Exception:
        pass
    try:
        import psutil
        r["cpu_pct"] = round(psutil.cpu_percent(interval=0.5), 1)
        vm = psutil.virtual_memory()
        r["ram_pct"] = round(vm.percent, 1)
        r["ram_libre_gb"] = round(vm.available / 1073741824.0, 1)
        r["ram_total_gb"] = round(vm.total / 1073741824.0, 1)
        try:
            r["swap_pct"] = round(psutil.swap_memory().percent, 1)
        except Exception:
            pass
        du = psutil.disk_usage("C:\\" if os.name == "nt" else "/")
        r["disco_pct"] = round(du.percent, 1)
        r["disco_libre_gb"] = round(du.free / 1073741824.0, 1)
        r["disco_total_gb"] = round(du.total / 1073741824.0, 1)
        r["uptime_h"] = round((time.time() - psutil.boot_time()) / 3600.0, 1)
        por_nombre = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                nombre = p.info.get("name") or "?"
                mi = p.info.get("memory_info")
                if mi:
                    por_nombre[nombre] = por_nombre.get(nombre, 0) + mi.rss
            except Exception:
                continue
        r["top_ram"] = [{"nombre": n, "ram_mb": round(v / 1048576.0, 0)}
                        for n, v in sorted(por_nombre.items(), key=lambda x: -x[1])[:6]]
    except Exception:
        pass
    d = []
    if r["disco_pct"] is not None and r["disco_pct"] >= 85:
        d.append(f"Disco C: al {r['disco_pct']}% (solo {r['disco_libre_gb']} GB libres de {r['disco_total_gb']} GB). "
                 "Con menos de ~15% libre Windows se frena: es la causa mas probable del lag. Libera espacio (pestana Limpiar).")
    if r["ram_pct"] is not None and r["ram_pct"] >= 75:
        d.append(f"RAM al {r['ram_pct']}% ({r['ram_libre_gb']} GB libres). Cierra apps que no estes usando.")
    elif r["ram_pct"] is not None and r["ram_pct"] >= 60:
        d.append(f"RAM al {r['ram_pct']}% ({r['ram_libre_gb']} GB libres de {r['ram_total_gb']} GB): normal si tienes muchas apps abiertas.")
    if r["swap_pct"] is not None and r["swap_pct"] >= 30:
        d.append(f"Memoria virtual (swap) al {r['swap_pct']}%: Windows esta pasando memoria al disco; eso causa tirones.")
    if r["plan"] and "alto" not in (r["plan"] or "").lower():
        d.append(f"Plan de energia actual: {r['plan']}. Usa 'Alto rendimiento' en Boost PC.")
    if r["game_mode"] is False:
        d.append("Modo Juego apagado: activalo con Boost PC.")
    if r["top_ram"]:
        t = r["top_ram"][0]
        d.append(f"Lo que mas RAM usa ahora: {t['nombre']} ({int(t['ram_mb'])} MB).")
    if r["inicio_activo"]:
        d.append(f"Programas que arrancan solos con Windows: {r['inicio_activo']} (pestana Inicio).")
    if not r["admin"]:
        d.append("MACRA no corre como administrador: los ajustes que piden admin no se aplican.")
    r["diagnostico"] = d
    return r


def desactivar_hibernacion():
    """Apaga la hibernacion de Windows y borra hiberfil.sys (libera varios GB). Requiere administrador."""
    if os.name != "nt":
        return False, "Solo Windows."
    rc, out = _run(["powercfg", "/h", "off"], timeout=20)
    if rc == 0:
        return True, "Hibernacion desactivada: se libero el espacio de hiberfil.sys."
    return False, "No se pudo desactivar la hibernacion (requiere administrador)."


# ==============================================================================
# Respaldo / boost / restaurar
# ==============================================================================

def _leer_snapshot():
    try:
        if SNAPSHOT.exists():
            return json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _guardar_snapshot():
    CARPETA_RESPALDOS.mkdir(parents=True, exist_ok=True)
    datos = {"fecha": datetime.now().isoformat(), "ajustes": [], "plan": plan_energia_actual()}
    for grupo, hive, ruta, nombre, nuevo, tipo in AJUSTES:
        v, t = _leer_reg(hive, ruta, nombre)
        datos["ajustes"].append({"grupo": grupo, "hive": hive, "ruta": ruta, "nombre": nombre,
                                  "existia": v is not None, "valor": v if isinstance(v, (int, str)) else None, "tipo": t})
    SNAPSHOT.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    if datos["plan"].get("guid"):
        PLAN_FILE.write_text(datos["plan"]["guid"], encoding="utf-8")


def estado_boost_pc():
    est = {"admin": es_admin(), "plan": plan_energia_actual().get("nombre"), "plan_guid": plan_energia_actual().get("guid"),
           "valores": {}, "gpu_prefs": 0, "respaldo": SNAPSHOT.exists()}
    for grupo, hive, ruta, nombre, nuevo, tipo in AJUSTES:
        v, t = _leer_reg(hive, ruta, nombre)
        est["valores"][f"{hive}\\{ruta}\\{nombre}"] = {"actual": v, "nuevo": nuevo, "ok": (v == nuevo)}
    try:
        est["gpu_prefs"] = len(listar_gpu_prefs())
    except Exception:
        pass
    return est


def recortar_ram(min_mb=80):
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
                if not mi or mi.rss < min_mb * 1048576:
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
    return recortados


def boost_pc_completo():
    """Boost completo de PC. Aplica todo lo que se puede y reporta lo que fallo (admin)."""
    res = {"ok": False, "aplicados": [], "fallidos": [], "ya_estaba": [], "recortados": 0,
           "plan": "", "admin": es_admin(), "mensaje": ""}
    if os.name != "nt" or winreg is None:
        res["mensaje"] = "Solo disponible en Windows."
        return res
    try:
        import psutil
        res["ram_libre_antes_gb"] = round(psutil.virtual_memory().available / 1073741824.0, 2)
    except Exception:
        res["ram_libre_antes_gb"] = None
    try:
        CARPETA_RESPALDOS.mkdir(parents=True, exist_ok=True)
        if _leer_snapshot() is None:
            _guardar_snapshot()
            res["respaldo_creado"] = True
    except Exception as e:
        res["mensaje"] += f"No se pudo guardar respaldo: {e}. "

    # 1) Plan de energia
    plan_prev = plan_energia_actual()
    if plan_prev.get("guid"):
        (CARPETA_RESPALDOS / "plan_energia.txt").write_text(plan_prev["guid"], encoding="utf-8")
    if _activar_plan_alto():
        res["plan"] = plan_energia_actual().get("nombre") or "Alto rendimiento"
    else:
        res["fallidos"].append("Plan de energia (prueba como administrador)")

    # 1b) Ajustes de energia del procesador en la corriente alterna
    try:
        pe = aplicar_ajustes_energia()
        for n in pe.get("aplicados", []):
            res["aplicados"].append("Energia: " + n)
        if pe.get("fallidos"):
            res["fallidos"].append("Ajustes de energia del procesador (requiere administrador)")
        res["energia"] = pe
    except Exception:
        pass

    # 2) Ajustes de registro
    for grupo, hive, ruta, nombre, nuevo, tipo in AJUSTES:
        v, t = _leer_reg(hive, ruta, nombre)
        if v == nuevo:
            res["ya_estaba"].append(f"{grupo}: {nombre}")
            continue
        if _escribir_reg(hive, ruta, nombre, nuevo):
            res["aplicados"].append(f"{grupo}: {nombre}")
        else:
            res["fallidos"].append(f"{grupo}: {nombre} (requiere administrador)")

    # 3) Recortar RAM
    res["recortados"] = recortar_ram()
    try:
        import psutil
        res["ram_libre_despues_gb"] = round(psutil.virtual_memory().available / 1073741824.0, 2)
    except Exception:
        res["ram_libre_despues_gb"] = None

    res["ok"] = True
    partes = [f"Aplique {len(res['aplicados'])} ajustes ({len(res['ya_estaba'])} ya estaban)."]
    if res["plan"]:
        partes.append(f"Plan de energia: {res['plan']}.")
    partes.append(f"RAM recortada en {res['recortados']} procesos.")
    if res.get("ram_libre_antes_gb") is not None and res.get("ram_libre_despues_gb") is not None:
        partes.append(f"RAM libre: {res['ram_libre_antes_gb']} GB -> {res['ram_libre_despues_gb']} GB.")
    if res["fallidos"]:
        partes.append(f"Sin permiso ({len(res['fallidos'])}): {', '.join(res['fallidos'][:3])}{'...' if len(res['fallidos'])>3 else ''} Ejecuta como administrador para aplicarlos.")
    res["mensaje"] = " ".join(partes)
    return res


def restaurar_boost_pc():
    """Restaura los ajustes originales guardados antes del primer boost."""
    res = {"ok": False, "restaurados": 0, "mensaje": ""}
    snap = _leer_snapshot()
    if not snap:
        return {"ok": False, "restaurados": 0, "mensaje": "No hay respaldo de boost guardado."}
    for a in snap.get("ajustes", []):
        try:
            hive, ruta, nombre = a["hive"], a["ruta"], a["nombre"]
            if a.get("existia"):
                tipo = a.get("tipo") or (winreg.REG_SZ if isinstance(a.get("valor"), str) else winreg.REG_DWORD)
                ok = _escribir_reg(hive, ruta, nombre, a.get("valor"), tipo)
            else:
                ok = _escribir_reg(hive, ruta, nombre, None)
            if ok:
                res["restaurados"] += 1
        except Exception:
            continue
    # plan de energia
    plan = (snap.get("plan") or {}).get("guid") or (PLAN_FILE.read_text(encoding="utf-8").strip() if PLAN_FILE.exists() else None)
    if plan:
        _run(["powercfg", "/setactive", plan])
    try:
        SNAPSHOT.unlink()
    except Exception:
        pass
    res["ok"] = True
    res["mensaje"] = f"Restaure {res['restaurados']} ajustes y tu plan de energia anterior."
    return res


def boost_pc_simple():
    """Compatibilidad: boost rapido sin registro (plan + recortar RAM)."""
    r = {"ok": False, "plan_alto": False, "procesos_recortados": 0, "msg": ""}
    if os.name != "nt":
        r["msg"] = "Solo Windows."
        return r
    try:
        p = plan_energia_actual()
        if p.get("guid"):
            CARPETA_RESPALDOS.mkdir(parents=True, exist_ok=True)
            PLAN_FILE.write_text(p["guid"], encoding="utf-8")
    except Exception:
        pass
    r["plan_alto"] = _activar_plan_alto()
    r["procesos_recortados"] = recortar_ram()
    r["ok"] = r["plan_alto"]
    r["msg"] = f"Plan de energia: {'alto rendimiento activado' if r['plan_alto'] else 'no se pudo cambiar'}. Procesos con RAM recortada: {r['procesos_recortados']}."
    return r


# ==============================================================================
# Renderizado: GPU de alto rendimiento por juego
# ==============================================================================

def listar_gpu_prefs():
    out = []
    if winreg is None:
        return out
    try:
        with winreg.OpenKey(HIVES["HKCU"], RUTA_GPU, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    n, v, t = winreg.EnumValue(k, i)
                    i += 1
                    out.append({"exe": n, "valor": str(v)})
                except OSError:
                    break
    except Exception:
        pass
    return out


def aplicar_gpu_alta(rutas):
    """Fuerza GPU de alto rendimiento para cada .exe (GpuPreference=2 = alto rendimiento)."""
    res = {"ok": [], "error": []}
    for r in rutas:
        r = str(r)
        if not r:
            continue
        if _escribir_reg("HKCU", RUTA_GPU, r, "GpuPreference=2;"):
            res["ok"].append(r)
        else:
            res["error"].append(r)
    return res


def quitar_gpu_alta(rutas):
    res = {"ok": [], "error": []}
    for r in rutas:
        if _escribir_reg("HKCU", RUTA_GPU, str(r), None):
            res["ok"].append(r)
        else:
            res["error"].append(r)
    return res


def _mejor_exe(carpeta, max_profundidad=2, prof=0):
    best = None
    evit = ("unins", "redist", "vcredist", "dxsetup", "crashreport", "crashhandler", "easyanticheat", "eac_", "launcher_installer", "setup", "installer", "prereq")
    try:
        hijos = list(Path(carpeta).iterdir())
    except Exception:
        return None
    for h in hijos:
        try:
            if h.is_file() and h.suffix.lower() == ".exe":
                low = h.name.lower()
                if any(e in low for e in evit):
                    continue
                tam = h.stat().st_size
                if tam < 300 * 1024:
                    continue
                if best is None or tam > best[1]:
                    best = (str(h), tam)
            elif h.is_dir() and prof < max_profundidad:
                if h.name.lower() in ("redist", "redistributables", "directx", "support", "engine", "binaries", "win64", "win32", "x64", "_commonredist"):
                    # revisar tambien estas carpetas (ahi suelen estar los .exe de juegos UE)
                    sub = _mejor_exe(h, max_profundidad, prof + 1)
                elif prof + 1 <= max_profundidad:
                    sub = _mejor_exe(h, max_profundidad, prof + 1)
                else:
                    sub = None
                if sub and (best is None or sub[1] > best[1]):
                    best = sub
        except Exception:
            continue
    return best


def listar_juegos_pc():
    """Detecta juegos instalados en Steam y Epic (carpeta y mejor .exe candidato)."""
    juegos = []
    vistos = set()
    if os.name != "nt":
        return juegos

    def agregar(nombre, ruta_exe, origen):
        if not ruta_exe:
            return
        k = ruta_exe.lower()
        if k in vistos:
            return
        vistos.add(k)
        juegos.append({"nombre": nombre, "exe": ruta_exe, "origen": origen})

    # Steam
    bases_steam = []
    for pf in (os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files")):
        b = Path(pf) / "Steam"
        if b.exists():
            bases_steam.append(b)
    libs = []
    for b in bases_steam:
        libs.append(b)
        vdf = b / "steamapps" / "libraryfolders.vdf"
        try:
            if vdf.exists():
                txt = vdf.read_text(encoding="utf-8", errors="replace")
                for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
                    p = Path(m.group(1).replace("\\\\", "\\"))
                    if p.exists():
                        libs.append(p)
        except Exception:
            pass
    for lib in libs:
        common = lib / "steamapps" / "common"
        try:
            if not common.exists():
                continue
            for g in sorted(common.iterdir()):
                if not g.is_dir():
                    continue
                if g.name.lower() in ("steamworks shared", "steamvr", "steam linux runtime", "proton"):
                    continue
                mejor = _mejor_exe(g, 2)
                if mejor:
                    agregar(g.name, mejor[0], "Steam")
        except Exception:
            continue

    # Epic
    epic = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Epic Games"
    try:
        if epic.exists():
            for g in sorted(epic.iterdir()):
                if g.is_dir() and g.name.lower() != "launcher":
                    mejor = _mejor_exe(g, 2)
                    if mejor:
                        agregar(g.name, mejor[0], "Epic")
    except Exception:
        pass

    # Riot / juegos comunes en raiz
    for extra in (Path(r"C:\Riot Games"),):
        try:
            if extra.exists():
                for g in sorted(extra.iterdir()):
                    if g.is_dir():
                        mejor = _mejor_exe(g, 3)
                        if mejor:
                            agregar(g.name, mejor[0], "Riot")
        except Exception:
            pass

    juegos.sort(key=lambda j: j["nombre"].lower())
    return juegos


# ==============================================================================
# Red: ping
# ==============================================================================

def medir_ping(host="8.8.8.8", intentos=4):
    res = {"host": host, "promedio_ms": None, "min_ms": None, "max_ms": None, "perdida_pct": None, "ok": False}
    if os.name != "nt":
        return res
    rc, out = _run(["ping", "-n", str(intentos), "-w", "1500", host], timeout=25)
    out = out or ""
    tiempos = []
    for linea in out.splitlines():
        low = linea.lower()
        if "media =" in low or "average =" in low or "mínimo =" in low or "minimum =" in low:
            continue  # linea de resumen (no es un paquete)
        m = re.search(r"(?:tiempo|time)[=<]\s*(\d+)\s*ms", low)
        if m:
            tiempos.append(int(m.group(1)))
    if not tiempos:
        m = re.search(r"(?:media|average)\s*=\s*(\d+)\s*ms", out, re.I)
        if m:
            tiempos.append(int(m.group(1)))
    if tiempos:
        res["promedio_ms"] = round(sum(tiempos) / len(tiempos), 1)
        res["min_ms"] = min(tiempos)
        res["max_ms"] = max(tiempos)
        res["perdida_pct"] = round(100.0 * max(0, intentos - len(tiempos)) / intentos)
        res["ok"] = True
    return res


# ==============================================================================
# Lanzar juegos / administrador / red
# ==============================================================================

def abrir_juego(exe):
    """Abre un juego o app de escritorio con prioridad alta (menos tirones si la PC esta cargada)."""
    try:
        if os.name == "nt":
            import subprocess
            exe = str(exe)
            try:
                subprocess.Popen([exe], cwd=str(Path(exe).parent), creationflags=0x00000080)  # HIGH_PRIORITY_CLASS
                return True
            except Exception:
                os.startfile(exe)
                return True
        else:
            import subprocess as _sp
            _sp.Popen([exe], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
        return True
    except Exception:
        return False


def relanzar_como_admin():
    """Reabre la app elevada (UAC). Devuelve True si se lanzo."""
    if os.name != "nt":
        return False
    try:
        if getattr(sys, "frozen", False):
            exe, args = sys.executable, ""
        else:
            exe, args = sys.executable, '"' + os.path.abspath(sys.argv[0]) + '"'
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, None, 1)
        return int(rc) > 32
    except Exception:
        return False


def flush_dns():
    if os.name != "nt":
        return False
    rc, _ = _run(["ipconfig", "/flushdns"], timeout=20)
    return rc == 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cmd = (sys.argv[1] if len(sys.argv) > 1 else "estado").lower()
    if cmd == "estado":
        print(json.dumps(estado_boost_pc(), ensure_ascii=False, indent=1, default=str))
    elif cmd == "boost":
        print(json.dumps(boost_pc_completo(), ensure_ascii=False, indent=1))
    elif cmd == "restaurar":
        print(json.dumps(restaurar_boost_pc(), ensure_ascii=False, indent=1))
    elif cmd == "juegos":
        for j in listar_juegos_pc():
            print(f"[{j['origen']}] {j['nombre']}: {j['exe']}")
    elif cmd == "ping":
        print(json.dumps(medir_ping(sys.argv[2] if len(sys.argv) > 2 else "8.8.8.8"), ensure_ascii=False))
    elif cmd == "rendimiento":
        print(json.dumps(estado_rendimiento(), ensure_ascii=False, indent=1))
    elif cmd == "energia":
        print(json.dumps(aplicar_ajustes_energia(), ensure_ascii=False, indent=1))
    elif cmd == "hibernacion-off":
        ok, msg = desactivar_hibernacion()
        print(msg)
    else:
        print("Uso: booster_pc.py [estado|boost|restaurar|juegos|ping|rendimiento|energia|hibernacion-off]")
