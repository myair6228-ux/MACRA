# -*- coding: utf-8 -*-
"""
build_apk.py - Compila MACRA Mobile (APK) sin Android Studio, sin Gradle.
Usa: JDK 17 + commandline-tools (sdkmanager) + build-tools (aapt2, d8, zipalign, apksigner).

Uso:  python build_apk.py
Salida: C:/MACRA/mobile_app/MACRA_Mobile.apk
"""
import os
import re
import sys
import shutil
import zipfile
import subprocess
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace") if hasattr(sys.stdout, "reconfigure") else None

ROOT = Path(r"C:\MACRA\mobile_app")
PROY = ROOT / "android"
BUILD = ROOT / "build"
TOOLS = Path(r"C:\MACRA\tools")
SDK = TOOLS / "android-sdk"
KEYSTORE = ROOT / "macra_debug.keystore"
KS_PASS = "macra123456"
KS_ALIAS = "macra"
APK_SALIDA = ROOT / "MACRA_Mobile.apk"
PKG_PATH = "com/macra/mobile"


def log(m):
    print(m, flush=True)


def run(cmd, desc, check=True, env=None, shell=False):
    log(f"→ {desc}")
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", env=env, shell=shell)
    if r.stdout and r.stdout.strip():
        for l in r.stdout.strip().splitlines()[-8:]:
            log("   " + l)
    if r.stderr and r.stderr.strip():
        for l in r.stderr.strip().splitlines()[-12:]:
            log("   ! " + l)
    if check and r.returncode != 0:
        raise RuntimeError(f"Fallo: {desc} (codigo {r.returncode})")
    return r


def buscar_jdk():
    for base in (TOOLS / "jdk",):
        if base.exists():
            for d in sorted(base.iterdir()):
                if (d / "bin" / "javac.exe").exists():
                    return d
    raise RuntimeError("No encontre JDK 17 en C:/MACRA/tools/jdk")


def buscar_build_tools():
    bt = SDK / "build-tools"
    if bt.exists():
        vers = sorted([d for d in bt.iterdir() if d.is_dir()], reverse=True)
        for v in vers:
            if (v / "aapt2.exe").exists() and (v / "d8.bat").exists():
                return v
    raise RuntimeError("No encontre build-tools en el SDK")


def buscar_android_jar():
    pl = SDK / "platforms"
    if pl.exists():
        for v in sorted([d for d in pl.iterdir() if d.is_dir()], reverse=True):
            jar = v / "android.jar"
            if jar.exists():
                return jar
    raise RuntimeError("No encontre platforms/android-XX/android.jar")


def _env_jdk(jdk):
    env = dict(os.environ)
    env["JAVA_HOME"] = str(jdk)
    env["PATH"] = str(jdk / "bin") + os.pathsep + env.get("PATH", "")
    return env


def build():
    jdk = buscar_jdk()
    bt = buscar_build_tools()
    android_jar = buscar_android_jar()
    java_bin = jdk / "bin"
    env = _env_jdk(jdk)
    log(f"JDK: {jdk.name} | build-tools: {bt.name} | platform: {android_jar.parent.name}")

    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)
    classes = BUILD / "classes"
    dex = BUILD / "dex"
    classes.mkdir()
    dex.mkdir()

    # 1) aapt2 compile recursos
    res_zip = None
    res_dir = PROY / "res"
    if res_dir.exists() and any(res_dir.rglob("*")):
        res_zip = BUILD / "res.zip"
        run([str(bt / "aapt2.exe"), "compile", "--dir", str(res_dir), "-o", str(res_zip)], "Compilando recursos (aapt2 compile)")

    # 2) aapt2 link -> base apk
    base_apk = BUILD / "base.apk"
    cmd = [
        str(bt / "aapt2.exe"), "link",
        "-I", str(android_jar),
        "--manifest", str(PROY / "AndroidManifest.xml"),
        "-A", str(PROY / "assets"),
        "-o", str(base_apk),
        "--min-sdk-version", "26",
        "--target-sdk-version", "34",
        "--version-code", "11",
        "--version-name", "2.1.1",
    ]
    if res_zip:
        cmd.append(str(res_zip))
    run(cmd, "Enlazando recursos y manifiesto (aapt2 link)")

    # 3) javac
    java_srcs = [str(p) for p in (PROY / "java" / PKG_PATH).glob("*.java")]
    run([str(java_bin / "javac.exe"), "-encoding", "UTF-8", "-source", "8", "-target", "8",
         "-Xlint:-options", "-classpath", str(android_jar), "-d", str(classes)] + java_srcs,
        "Compilando Java (javac)")

    # 4) d8 -> classes.dex
    class_files = [str(p) for p in (classes / PKG_PATH).glob("*.class")]
    run([str(bt / "d8.bat"), "--release", "--lib", str(android_jar), "--min-api", "26",
         "--output", str(dex)] + class_files,
        "Convirtiendo a DEX (d8)", shell=True, env=env)
    dex_file = dex / "classes.dex"
    if not dex_file.exists():
        raise RuntimeError("d8 no genero classes.dex")

    # 5) empaquetar classes.dex dentro del APK
    unaligned = BUILD / "unaligned.apk"
    shutil.copyfile(base_apk, unaligned)
    with zipfile.ZipFile(unaligned, "a", zipfile.ZIP_DEFLATED) as z:
        z.write(dex_file, "classes.dex")
    log("→ Empaquetado classes.dex en el APK")

    # 6) zipalign
    aligned = BUILD / "aligned.apk"
    run([str(bt / "zipalign.exe"), "-f", "-p", "4", str(unaligned), str(aligned)], "Alineando APK (zipalign)")

    # 7) keystore (una sola vez)
    if not KEYSTORE.exists():
        run([str(java_bin / "keytool.exe"), "-genkeypair", "-keystore", str(KEYSTORE), "-alias", KS_ALIAS,
             "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
             "-storepass", KS_PASS, "-keypass", KS_PASS,
             "-dname", "CN=MACRA Mobile, O=MACRA, L=MX, C=MX"], "Creando keystore de firma", env=env)

    # 8) firmar
    if APK_SALIDA.exists():
        APK_SALIDA.unlink()
    run([str(bt / "apksigner.bat"), "sign", "--ks", str(KEYSTORE), "--ks-key-alias", KS_ALIAS,
         "--ks-pass", "pass:" + KS_PASS, "--key-pass", "pass:" + KS_PASS,
         "--out", str(APK_SALIDA), str(aligned)], "Firmando APK (apksigner)", shell=True, env=env)

    # 9) verificar
    run([str(bt / "apksigner.bat"), "verify", "--print-certs", str(APK_SALIDA)], "Verificando firma", shell=True, env=env)

    tam = APK_SALIDA.stat().st_size
    log(f"\n✅ APK LISTO: {APK_SALIDA} ({tam // 1024} KB)")
    return APK_SALIDA


if __name__ == "__main__":
    try:
        build()
    except Exception as e:
        log(f"\n[ERROR build_apk] {e}")
        sys.exit(1)
