# -*- coding: utf-8 -*-
"""MACRA FIT PC - Entrenamiento en casa (Windows, tkinter). Mismo plan que la app Android.
Datos guardados en %APPDATA%\\MACRA_FIT\\datos.json
"""
import json, os, time, tkinter as tk
from datetime import date, timedelta
from pathlib import Path

APP = "MACRA FIT"
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "MACRA_FIT"
DATA_FILE = DATA_DIR / "datos.json"

BG = "#080c16"; CARD = "#111a2e"; CARD2 = "#16223a"; TXT = "#eaf2ff"; DIM = "#9db2d4"
CYAN = "#00e5ff"; PINK = "#ff2d78"; GREEN = "#36e08a"; AMBER = "#ffc857"

EJ = {
 "abdomen": {"emoji":"🔥","nombre":"Abdomen y core seguro","min":22,"enfoque":"Abdomen definido, zona media fuerte y espalda protegida","lista":[
   {"n":"Respiración diafragmática","seg":60,"d":"Inhala por la nariz 4 s y exhala suave 6 s. Relaja la pelvis."},
   {"n":"Marcha suave en el lugar","seg":60,"d":"Camina en el sitio sin brincar, brazos relajados."},
   {"n":"Dead bug (bicho muerto)","reps":"10 por lado","evitar":True,"d":"Espalda baja pegada al piso. Baja brazo y pierna contraria; alterna."},
   {"n":"Plancha frontal con rodillas","seg":25,"d":"Antebrazos y rodillas, cuerpo en línea, abdomen apretado. 3 rondas."},
   {"n":"Plancha lateral con rodillas","seg":20,"d":"De lado, cadera levantada. 2 rondas por lado."},
   {"n":"Elevaciones de rodillas acostado","reps":"12","d":"Sube las rodillas al pecho y baja lento."},
   {"n":"Bird dog","reps":"8 por lado","d":"Extiende brazo y pierna contrarios sin arquear la espalda."},
   {"n":"Puente de glúteo suave","reps":"12","d":"Sube la cadera apretando glúteos, baja sin forzar."},
   {"n":"Antebrazo: exprimir toalla","seg":30,"d":"Sostén una toalla enrollada 10 s y afloja. 2 rondas."},
   {"n":"Respiración y relajación","seg":90,"d":"Exhala largo, suelta hombros y pelvis."},
 ]},
 "futbol": {"emoji":"⚽","nombre":"Fútbol: resistencia, velocidad y pateo","min":27,"enfoque":"Aguante, arranque corto y patada con ambas piernas","lista":[
   {"n":"Calentamiento: marcha y tobillos","seg":90,"d":"Camina y gira tobillos, rodillas y cadera."},
   {"n":"Rodillas altas en el lugar","seg":20,"d":"Ritmo medio. 3 rondas."},
   {"n":"Talones a los glúteos","seg":20,"d":"Rápido y sin inclinarte. 3 rondas."},
   {"n":"Sprint en el lugar","seg":12,"evitar":True,"d":"Carrera rápida con brazos fuertes. 4 rondas."},
   {"n":"Saltos laterales suaves","seg":20,"evitar":True,"d":"Poca altura, caída suave. 2 rondas."},
   {"n":"Sentadilla con silla","reps":"12","d":"Toca la silla y sube apretando piernas. 3 rondas."},
   {"n":"Zancada alterna","reps":"8 por pierna","d":"Baja la rodilla de atrás y regresa."},
   {"n":"Pases contra la pared","reps":"12 por pierna","d":"Golpea con el interior del pie, cambia de pierna. 2 rondas."},
   {"n":"Pateo controlado (empeine)","reps":"10 por pierna","evitar":True,"d":"Golpe seco con el empeine, sin balanceo exagerado."},
   {"n":"Enfriamiento: caminar y estirar","seg":90,"d":"Estira cuádriceps, gemelos y aductores sin rebotes."},
 ]},
 "taekwondo": {"emoji":"🥋","nombre":"Taekwondo: movilidad, equilibrio y patadas","min":25,"enfoque":"Cadera flexible, equilibrio y patada técnica","lista":[
   {"n":"Movilidad de cadera 90/90","seg":45,"d":"Alterna piernas y gira el torso suave."},
   {"n":"Balanceo de piernas","reps":"10 por lado","d":"Con apoyo en la pared, adelante y atrás cómodo."},
   {"n":"Equilibrio en un pie","seg":30,"d":"30 s por pierna, core firme."},
   {"n":"Patada frontal lenta","reps":"8 por pierna","evitar":True,"d":"Sube la rodilla y extiende controlado."},
   {"n":"Patada lateral sostenida","seg":15,"evitar":True,"d":"Eleva la pierna al lado y sostén 15 s. 2 rondas."},
   {"n":"Patada circular lenta","reps":"6 por pierna","evitar":True,"d":"Gira la cadera con técnica, no con impulso."},
   {"n":"Plancha lateral con rodillas","seg":20,"d":"2 rondas por lado."},
   {"n":"Giros de tronco de pie","reps":"12 por lado","d":"Rodillas suaves, sin tirones."},
   {"n":"Respiración y relajación","seg":90,"d":"Inhala 4 s, exhala 6 s."},
 ]},
 "recuperacion": {"emoji":"🧘","nombre":"Recuperación activa y pelvis","min":18,"enfoque":"Relajar la tensión de la pelvis, respirar y soltar el cuerpo","lista":[
   {"n":"Respiración diafragmática","seg":180,"d":"Inhala 4 s sintiendo el abdomen, exhala 6 s. Sin hacer fuerza en el perineo."},
   {"n":"Postura del niño suave","seg":60,"d":"Rodillas separadas, siéntate en los talones, brazos al frente."},
   {"n":"Happy baby suave","seg":60,"evitar":True,"d":"Boca arriba, sujeta los pies y balancea muy despacio."},
   {"n":"Inclinación de pelvis","reps":"10","d":"Aprieta suave la parte baja del abdomen para aplanar la espalda y suelta."},
   {"n":"Puente de glúteo isométrico","reps":"8","d":"Sube un poco y sostén 5 s, sin forzar."},
   {"n":"Movilidad torácica sentado","reps":"10 por lado","d":"Manos detrás de la cabeza, gira muy suave."},
   {"n":"Caminata tranquila","seg":300,"d":"Camina 5 min a paso cómodo."},
 ]},
}
TODOS = ["abdomen","futbol","taekwondo","recuperacion"]
DEF = {"perfil":{"dias":4,"pelvis":True},"historial":[],"racha":0,"ultimaFecha":None,"totalMin":0}

def cargar():
    try:
        d = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        o = json.loads(json.dumps(DEF)); o.update(d); o["perfil"] = {**DEF["perfil"], **d.get("perfil", {})}
        return o
    except Exception:
        return json.loads(json.dumps(DEF))

def guardar(d):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass

def fmt(s):
    s = max(0, int(round(s))); return f"{s//60}:{s%60:02d}"

class App:
    def __init__(self, root):
        self.root = root; self.data = cargar()
        root.title("MACRA FIT · Entrena en casa"); root.geometry("760x640"); root.minsize(680, 560)
        root.configure(bg=BG)
        self.ses = None; self.timer_id = None; self.last_tick = None
        self.after_id = None
        self.build_ui(); self.show("inicio")

    def dias(self): return TODOS if self.data["perfil"]["dias"] >= 4 else TODOS[:3]
    def filtrar(self, wk):
        return [e for e in wk["lista"] if not (self.data["perfil"]["pelvis"] and e.get("evitar"))]
    def duracion(self, wk):
        ex = self.filtrar(wk); s = sum((e.get("seg") or 25) + 6 for e in ex) + 20 * max(0, len(ex)-1)
        return max(1, round(s / 60))
    def pasos(self, wk):
        ex = self.filtrar(wk); arr = []
        for i, e in enumerate(ex):
            arr.append({"tipo":"ej", **e})
            if i < len(ex) - 1: arr.append({"tipo":"desc","n":"Descanso","seg":20,"d":"Respira profundo y prepárate para el siguiente ejercicio."})
        return arr

    def build_ui(self):
        bar = tk.Frame(self.root, bg=BG); bar.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(bar, text="MACRA FIT", fg=CYAN, bg=BG, font=("Segoe UI", 13, "bold")).pack(side="left")
        tk.Label(bar, text="  ENTRENA EN CASA · v1.0.0", fg=DIM, bg=BG, font=("Segoe UI", 9)).pack(side="left")
        nav = tk.Frame(self.root, bg=BG); nav.pack(fill="x", padx=10, pady=(2, 6))
        self.navbtns = {}
        for key, txt in [("inicio","🏠 Inicio"),("plan","📅 Plan"),("entrenar","🏋️ Entrenar"),("progreso","📈 Progreso"),("guia","📖 Guía")]:
            b = tk.Button(nav, text=txt, command=lambda k=key: self.show(k), bg=CARD, fg=TXT, activebackground=CARD2,
                          activeforeground=CYAN, relief="flat", font=("Segoe UI", 10, "bold"), padx=10, pady=7, cursor="hand2")
            b.pack(side="left", padx=3, fill="x", expand=True); self.navbtns[key] = b
        self.body = tk.Frame(self.root, bg=BG); self.body.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        self.toast = tk.Label(self.root, text="", fg=CYAN, bg=BG, font=("Segoe UI", 10, "bold")); self.toast.pack(fill="x", pady=(0, 6))

    def say(self, msg):
        self.toast.config(text=msg)
        if self.after_id: self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(3500, lambda: self.toast.config(text=""))

    def clear(self):
        for w in self.body.winfo_children(): w.destroy()

    def card(self, pady=(8, 0)):
        f = tk.Frame(self.body, bg=CARD, highlightbackground="#22345a", highlightthickness=1); f.pack(fill="x", pady=pady); return f

    def show(self, tab):
        if self.ses and self.ses.get("corriendo") and tab != "entrenar": self.ses["corriendo"] = False
        for k, b in self.navbtns.items():
            b.config(bg=CYAN if k == tab else CARD, fg="#04121b" if k == tab else TXT)
        self.clear()
        getattr(self, "vista_" + tab)()

    def vista_inicio(self):
        d = self.data; hist = d["historial"]
        c = self.card((0, 0))
        tk.Label(c, text="💪 MACRA FIT · ENTRENA EN CASA", fg=CYAN, bg=CARD, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(c, text="Tu plan para un físico atlético real", fg=TXT, bg=CARD, font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=14)
        tk.Label(c, text=("Abdomen y músculo, antebrazo fuerte, resistencia y velocidad para fútbol, patadas de taekwondo\n"
                          "y cuidado de la pelvis. En casa, sin equipo, %d días por semana de 20–30 min." % d["perfil"]["dias"]),
                 fg=DIM, bg=CARD, justify="left", font=("Segoe UI", 10)).pack(anchor="w", padx=14, pady=(4, 10))
        st = tk.Frame(c, bg=CARD); st.pack(fill="x", padx=14, pady=(0, 12))
        for i, (v, l) in enumerate([(str(len(hist)), "sesiones completadas"), ("🔥 %d" % d["racha"], "racha de días"),
                                    ("%d min" % d.get("totalMin", 0), "tiempo total"), ("%d días" % d["perfil"]["dias"], "por semana · " + ("cuidado de pelvis" if d["perfil"]["pelvis"] else "rutina completa"))]):
            b = tk.Frame(st, bg=CARD2); b.grid(row=i // 2, column=i % 2, sticky="ew", padx=4, pady=4); st.columnconfigure(i % 2, weight=1)
            tk.Label(b, text=v, fg=CYAN, bg=CARD2, font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
            tk.Label(b, text=l, fg=DIM, bg=CARD2, font=("Segoe UI", 8)).pack(anchor="w", padx=10, pady=(0, 6))
        ids = self.dias(); sug = EJ[ids[len(hist) % len(ids)]]
        c = self.card(); tk.Label(c, text="%s Entrenamiento sugerido para hoy" % sug["emoji"], fg=TXT, bg=CARD, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(c, text="%s · %d min reales · %s" % (sug["nombre"], self.duracion(sug), sug["enfoque"]), fg=DIM, bg=CARD, font=("Segoe UI", 10)).pack(anchor="w", padx=14)
        tk.Button(c, text="▶️  Entrenar ahora (%d min)" % self.duracion(sug), command=lambda: self.empezar(sug["id"]), bg=CYAN, fg="#04121b",
                  font=("Segoe UI", 11, "bold"), relief="flat", padx=14, pady=9, cursor="hand2").pack(anchor="w", padx=14, pady=10)
        c = self.card(); tk.Label(c, text="📅 Tu semana (%d días activos)" % len(ids), fg=TXT, bg=CARD, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
        for i, idw in enumerate(ids):
            w = EJ[idw]; row = tk.Frame(c, bg=CARD2); row.pack(fill="x", padx=14, pady=3)
            tk.Label(row, text="%s  Día %d · %s" % (w["emoji"], i + 1, w["nombre"]), fg=TXT, bg=CARD2, font=("Segoe UI", 10, "bold")).pack(side="left", padx=10, pady=6)
            tk.Button(row, text="Empezar ›", command=lambda k=idw: self.empezar(k), bg=CARD2, fg=CYAN, relief="flat", font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="right", padx=8)
        tk.Label(c, text="", bg=CARD).pack(pady=2)
        w = tk.Label(self.body, wraplength=720, justify="left", fg="#ffe2a1", bg="#2a2413", font=("Segoe UI", 9),
                     text="⚠️ Antes de empezar: si tienes dolor fuerte o que aumenta, fiebre, sangrado, mareos o un problema de pelvis diagnosticado, consulta primero a un médico o fisioterapeuta. MACRA FIT no diagnostica ni cura. Detente si un ejercicio te duele.")
        w.pack(fill="x", pady=(10, 0), ipadx=8, ipady=6)

    def vista_plan(self):
        p = self.data["perfil"]
        c = self.card((0, 0)); tk.Label(c, text="📅 TU PLAN · 3–4 días para fútbol, abdomen y taekwondo", fg=CYAN, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
        row = tk.Frame(c, bg=CARD); row.pack(anchor="w", padx=14, pady=4)
        for n in (3, 4):
            tk.Button(row, text="%d días / semana" % n, command=lambda x=n: self.set_dias(x), bg=CYAN if p["dias"] == n else CARD2,
                      fg="#04121b" if p["dias"] == n else DIM, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=6, cursor="hand2").pack(side="left", padx=3)
        row = tk.Frame(c, bg=CARD); row.pack(anchor="w", padx=14, pady=4)
        tk.Button(row, text="🛡️ Dolor/tensión pelvis: SÍ (versión suave)", command=lambda: self.set_pelvis(True), bg=CYAN if p["pelvis"] else CARD2,
                  fg="#04121b" if p["pelvis"] else DIM, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=6, cursor="hand2").pack(side="left", padx=3)
        tk.Button(row, text="Sin molestia: rutina completa", command=lambda: self.set_pelvis(False), bg=CYAN if not p["pelvis"] else CARD2,
                  fg="#04121b" if not p["pelvis"] else DIM, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=6, cursor="hand2").pack(side="left", padx=3)
        tk.Label(c, text="Modo cuidado activo: se omiten dead bug, sprints, saltos y patadas altas." if p["pelvis"] else "Rutina completa activada.", fg=DIM, bg=CARD, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(2, 10))
        # canvas scroll para días
        cv = tk.Canvas(self.body, bg=BG, highlightthickness=0); sb = tk.Scrollbar(self.body, orient="vertical", command=cv.yview); cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); cv.pack(side="left", fill="both", expand=True, pady=(8, 0))
        inner = tk.Frame(cv, bg=BG); win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfig(win, width=e.width))
        for i, idw in enumerate(TODOS):
            w = EJ[idw]; ex = self.filtrar(w)
            cc = tk.Frame(inner, bg=CARD, highlightbackground="#22345a", highlightthickness=1); cc.pack(fill="x", pady=5)
            tk.Label(cc, text="%s %s%s · %d min reales%s" % (w["emoji"], ("Día %d · " % (i + 1)) if i < len(self.dias()) else "", w["nombre"], self.duracion(w), " · modo pelvis suave" if len(ex) != len(w["lista"]) else ""),
                     fg=TXT, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
            tk.Label(cc, text=w["enfoque"], fg=DIM, bg=CARD, font=("Segoe UI", 9)).pack(anchor="w", padx=12)
            tk.Button(cc, text="▶️ Empezar", command=lambda k=idw: self.empezar(k), bg=CARD2, fg=CYAN, relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=4, cursor="hand2").pack(anchor="w", padx=12, pady=5)
            for e in ex:
                meta = fmt(e["seg"]) if e.get("seg") else e.get("reps", "")
                tk.Label(cc, text="• %s  (%s) — %s" % (e["n"], meta, e["d"]), fg=DIM, bg=CARD, wraplength=650, justify="left", font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=1)
            tk.Label(cc, text="", bg=CARD).pack(pady=2)

    def vista_entrenar(self):
        s = self.ses
        if not s:
            ids = self.dias(); sug = EJ[ids[len(self.data["historial"]) % len(ids)]]
            c = self.card((0, 0)); tk.Label(c, text="🏋️ ENTRENAR · elige tu sesión de hoy", fg=CYAN, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
            tk.Label(c, text="Cada sesión te guía paso a paso con temporizador y descansos. Sin equipo.", fg=DIM, bg=CARD, font=("Segoe UI", 10)).pack(anchor="w", padx=14)
            c = self.card(); tk.Label(c, text="%s Recomendado hoy: %s" % (sug["emoji"], sug["nombre"]), fg=TXT, bg=CARD, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
            tk.Label(c, text="%d min · %s" % (self.duracion(sug), sug["enfoque"]), fg=DIM, bg=CARD, font=("Segoe UI", 10)).pack(anchor="w", padx=14)
            tk.Button(c, text="▶️  Empezar %s" % sug["nombre"], command=lambda: self.empezar(sug["id"]), bg=CYAN, fg="#04121b", font=("Segoe UI", 11, "bold"), relief="flat", padx=14, pady=8, cursor="hand2").pack(anchor="w", padx=14, pady=10)
            c = self.card()
            for idw in TODOS:
                w = EJ[idw]; row = tk.Frame(c, bg=CARD2); row.pack(fill="x", padx=14, pady=3)
                tk.Label(row, text="%s  %s  ·  %d min · %d ejercicios" % (w["emoji"], w["nombre"], self.duracion(w), len(self.filtrar(w))), fg=TXT, bg=CARD2, font=("Segoe UI", 10, "bold")).pack(side="left", padx=10, pady=6)
                tk.Button(row, text="▶️", command=lambda k=idw: self.empezar(k), bg=CARD2, fg=CYAN, relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2").pack(side="right", padx=8)
            return
        st = s["steps"][s["idx"]]; total = len(s["steps"]); restante = max(0, st["seg"] - s["trans"]) if st.get("seg") else 0
        c = self.card((0, 0))
        tk.Label(c, text=("⏸ DESCANSO" if st["tipo"] == "desc" else "EJERCICIO %d DE %d" % (s["idx"] + 1, total)) + "  ·  " + s["wk"]["nombre"], fg=CYAN, bg=CARD, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        reloj = fmt(restante) if st.get("seg") else fmt(s["lap"])
        self.reloj_lbl = tk.Label(c, text=reloj, fg=CYAN if st.get("seg") else TXT, bg=CARD, font=("Consolas", 44, "bold")); self.reloj_lbl.pack(pady=(2, 0))
        tk.Label(c, text=("Respira y descansa" if st["tipo"] == "desc" else st["n"]), fg=TXT, bg=CARD, font=("Segoe UI", 15, "bold")).pack()
        tk.Label(c, text=st["d"], fg=DIM, bg=CARD, wraplength=640, justify="center", font=("Segoe UI", 10)).pack(padx=14, pady=(4, 4))
        if st["tipo"] != "desc":
            meta = fmt(st["seg"]) if st.get("seg") else st.get("reps", "")
            tk.Label(c, text="Meta: %s%s" % (meta, " · modo pelvis suave activo" if s["pelvis"] else ""), fg=GREEN, bg=CARD, font=("Segoe UI", 10, "bold")).pack()
        bar = tk.Frame(c, bg=CARD); bar.pack(pady=10)
        tk.Button(bar, text="⏸ Pausar" if s["corriendo"] else "▶️ Reanudar", command=self.pausa, bg=CARD2, fg=TXT, relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=8, cursor="hand2").pack(side="left", padx=4)
        nxt = "✅ Terminar sesión" if s["idx"] >= total - 1 else ("Saltar descanso ›" if st["tipo"] == "desc" else "Hecho ✓ / Siguiente")
        tk.Button(bar, text=nxt, command=self.siguiente, bg=CYAN, fg="#04121b", relief="flat", font=("Segoe UI", 10, "bold"), padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)
        tk.Button(bar, text="Salir sin guardar", command=self.salir, bg=CARD2, fg=DIM, relief="flat", font=("Segoe UI", 9), padx=10, pady=8, cursor="hand2").pack(side="left", padx=4)
        c = self.card()
        for i, x in enumerate(s["steps"]):
            col = GREEN if i < s["idx"] else (CYAN if i == s["idx"] else DIM)
            meta = fmt(x["seg"]) if x.get("seg") else x.get("reps", "")
            tk.Label(c, text=("✓ " if i < s["idx"] else "") + "%s (%s)" % (x["n"], meta), fg=col, bg=CARD, font=("Segoe UI", 9, "bold" if i == s["idx"] else "normal")).pack(anchor="w", padx=14, pady=1)

    def vista_progreso(self):
        d = self.data; h = list(reversed(d["historial"]))
        c = self.card((0, 0)); tk.Label(c, text="📈 TU PROGRESO · la constancia se ve", fg=CYAN, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(c, text="%d sesiones · racha 🔥 %d días · %d min en total · datos guardados en %s" % (len(h), d["racha"], d.get("totalMin", 0), str(DATA_FILE)), fg=DIM, bg=CARD, wraplength=700, justify="left", font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 10))
        c = self.card(); tk.Label(c, text="Historial reciente", fg=TXT, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
        if not h: tk.Label(c, text="Todavía no hay sesiones guardadas. Ve a Entrenar y completa la primera.", fg=DIM, bg=CARD, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 8))
        for x in h[:20]:
            tk.Label(c, text="%s  ·  %s %s  ·  %d min" % (x["nombre"], x["fecha"], x.get("hora", ""), x["min"]), fg=TXT, bg=CARD, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=1)
        tk.Label(c, text="", bg=CARD).pack(pady=3)
        c = self.card(); tk.Label(c, text="Metas realistas", fg=TXT, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
        for t in ["Abdomen y core: menos fatiga y zona media más firme en 4–8 semanas", "Antebrazo: más fuerza al agarrar y cargar", "Fútbol: aguantas más minutos y pateas con ambas piernas", "Taekwondo: mejor equilibrio y patadas más controladas", "Pelvis: menos tensión con respiración y relajación; si el dolor sigue, ve al médico"]:
            tk.Label(c, text="• " + t, fg=DIM, bg=CARD, font=("Segoe UI", 9), wraplength=700, justify="left").pack(anchor="w", padx=14, pady=1)
        tk.Label(c, text="", bg=CARD).pack(pady=3)
        tk.Button(self.body, text="🧹 Borrar mi historial", command=self.borrar, bg=CARD2, fg=PINK, relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=7, cursor="hand2").pack(anchor="w", pady=(10, 0))

    def vista_guia(self):
        cv = tk.Canvas(self.body, bg=BG, highlightthickness=0); sb = tk.Scrollbar(self.body, orient="vertical", command=cv.yview); cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); cv.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(cv, bg=BG); win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfig(win, width=e.width))
        secs = [
         ("📖 GUÍA HONESTA · lo que sí funciona y lo que no", "Nada de fórmulas mágicas: entrenar en casa de forma constante, comer suficiente proteína, dormir bien y cuidar tu pelvis es lo que de verdad cambia tu físico."),
         ("🧬 ¿Y el físico tipo Levi o Goku?", "Son personajes de anime: su cuerpo es un dibujo estilizado, no una meta médica exacta. Lo que sí puedes lograr de forma natural es un cuerpo atlético, delgado y fuerte: abdomen visible cuando hay poca grasa, hombros y brazos firmes, antebrazos fuertes, buena postura y resistencia. Eso pide semanas y meses, no días. Los esteroides o atajos así dañan el hígado, el corazón y las hormonas.\nPlan realista: 3–4 sesiones por semana de 20–30 min, caminar o jugar fútbol los otros días, 7–9 h de sueño y proteína en cada comida (huevo, pollo, atún, frijoles, leche, queso). En 8–12 semanas notarás más fuerza, mejor patada y abdomen más firme. La grasa abdominal se reduce con constancia y alimentación, no con 500 abdominales."),
         ("⚽ Fútbol: resistencia, velocidad y pateo", "El día de fútbol combina arranques cortos (rodillas altas, talones, sprint en el sitio), fuerza de piernas (sentadillas, zancadas) y pateo con ambas piernas contra la pared. Poco a poco suma saltos laterales y sprints en cancha. Técnica: apoyo firme, mirada al balón, golpe seco."),
         ("🥋 Taekwondo: patadas más altas y controladas", "La altura y velocidad salen de movilidad de cadera + equilibrio + core, no de estirar con rebotes. Primero patada lenta y controlada; luego aumenta velocidad o altura. Si duele la cadera o pelvis, reduce altura y activa el modo cuidado."),
         ("🛡️ Pelvis: dolor o tensión", "Con dolor o tensión en la pelvis conviene relajar antes que forzar: respiración diafragmática (inhala 4 s, exhala 6 s), postura del niño suave, inclinación de pelvis muy suave y caminata tranquila. No hagas Kegels fuertes ni contengas la respiración sin indicación de un fisioterapeuta de piso pélvico. El modo cuidado omite dead bug, sprints, saltos y patadas altas.\nSi el dolor es fuerte, empeora, hay fiebre, sangrado o problemas para orinar/defecar, acude al médico. Esta app no sustituye una valoración médica ni de fisioterapia."),
         ("💪 Antebrazo y abdomen", "Antebrazo: exprimir una toalla 10 s y aflojar (2–3 rondas), curls de muñeca lentos con botella de agua y empujar la pared. Abdomen: calidad sobre cantidad; planchas y dead bug con abdomen apretado y espalda baja protegida."),
         ("⏱️ Cómo usar MACRA FIT", "1) En Plan elige días y modo pelvis. 2) En Entrenar sigue el temporizador: en ejercicios con tiempo espera el aviso, en los de repeticiones pulsa «Hecho ✓ / Siguiente». 3) Al terminar se guarda la sesión, la racha y los minutos en Progreso. Los datos viven solo en esta PC; sin cuentas ni internet."),
        ]
        for i, (t, b) in enumerate(secs):
            c = tk.Frame(inner, bg=CARD, highlightbackground="#22345a", highlightthickness=1); c.pack(fill="x", pady=(0 if i == 0 else 8, 0))
            tk.Label(c, text=t, fg=CYAN if i == 0 else TXT, bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
            tk.Label(c, text=b, fg=DIM, bg=CARD, font=("Segoe UI", 9), wraplength=680, justify="left").pack(anchor="w", padx=14, pady=(0, 10))

    # ---- acciones
    def set_dias(self, n): self.data["perfil"]["dias"] = 3 if n == 3 else 4; guardar(self.data); self.say("Días por semana: %d" % self.data["perfil"]["dias"]); self.show("plan")
    def set_pelvis(self, v): self.data["perfil"]["pelvis"] = bool(v); guardar(self.data); self.say("🛡️ Modo cuidado de pelvis activado" if v else "Rutina completa activada"); self.show("plan")
    def empezar(self, idw):
        if self.ses and self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None
        st = self.pasos(EJ[idw])
        if not st: return
        self.ses = {"wk": EJ[idw], "steps": st, "idx": 0, "trans": 0, "lap": 0, "corriendo": True, "last": time.time(), "t0": time.time(), "pelvis": bool(self.data["perfil"]["pelvis"])}
        self.show("entrenar"); self.tic()
    def pausa(self):
        if not self.ses: return
        self.ses["corriendo"] = not self.ses["corriendo"]; self.ses["last"] = time.time(); self.show("entrenar"); self.tic()
    def siguiente(self):
        s = self.ses
        if not s: return
        if s["idx"] >= len(s["steps"]) - 1: self.terminar(); return
        s["idx"] += 1; s["trans"] = 0; s["lap"] = 0; s["last"] = time.time(); self.show("entrenar")
    def salir(self):
        from tkinter import messagebox
        if not self.ses: return
        if not messagebox.askyesno("MACRA FIT", "¿Salir de la sesión sin guardar el avance?"): return
        if self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None
        self.ses = None; self.show("inicio")
    def tic(self):
        s = self.ses
        if not s or not s["corriendo"]: return
        now = time.time(); dt = min(1.0, now - s["last"]); s["last"] = now
        st = s["steps"][s["idx"]]
        if st.get("seg"):
            s["trans"] += dt
            if s["trans"] >= st["seg"]:
                if s["idx"] >= len(s["steps"]) - 1: self.terminar(); return
                s["idx"] += 1; s["trans"] = 0; s["lap"] = 0; self.show("entrenar")
            else:
                try: self.reloj_lbl.config(text=fmt(st["seg"] - s["trans"]))
                except Exception: pass
        else:
            s["lap"] += dt
            try: self.reloj_lbl.config(text=fmt(s["lap"]))
            except Exception: pass
        self.timer_id = self.root.after(200, self.tic)
    def terminar(self):
        s = self.ses
        if self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None
        d = self.data; hoy = date.today(); hs = hoy.isoformat()
        ayer = (hoy - timedelta(days=1)).isoformat()
        minu = max(1, int(round((time.time() - s["t0"]) / 60)))
        if d.get("ultimaFecha") != hs:
            d["racha"] = (d.get("racha", 0) + 1) if d.get("ultimaFecha") == ayer else 1; d["ultimaFecha"] = hs
        d["historial"].append({"fecha": hs, "hora": time.strftime("%H:%M"), "nombre": s["wk"]["nombre"], "id": s["wk"]["id"] if "id" in s["wk"] else "", "min": minu})
        d["totalMin"] = d.get("totalMin", 0) + minu; guardar(d)
        nombre = s["wk"]["nombre"]; self.ses = None
        self.show("progreso"); self.say("🎉 Sesión completada: %s (%d min)" % (nombre, minu))
    def borrar(self):
        from tkinter import messagebox
        if not messagebox.askyesno("MACRA FIT", "¿Borrar TODO tu historial y ajustes de MACRA FIT? No se puede deshacer."): return
        if self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None
        self.ses = None; self.data = json.loads(json.dumps(DEF)); guardar(self.data); self.say("Historial borrado"); self.show("progreso")

if __name__ == "__main__":
    root = tk.Tk(); App(root); root.mainloop()
