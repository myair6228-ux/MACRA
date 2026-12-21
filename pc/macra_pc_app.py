# -*- coding: utf-8 -*-
"""
macra_pc_app.py - Punto de entrada del .exe de MACRA PC (PyInstaller).
Abre el panel grafico: Limpiar apps / Inicio / Rendimiento / Boost (PC + Android USB) / Limpiar.
"""
import os
import sys
import traceback


def _base():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return getattr(sys, "_MEIPASS")
    return os.path.dirname(os.path.abspath(__file__))


def main():
    base = _base()
    if base not in sys.path:
        sys.path.insert(0, base)
    try:
        import optimizador_pc
    except Exception:
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("MACRA PC", "No se pudo cargar el modulo MACRA:\n\n" + traceback.format_exc())
            r.destroy()
        except Exception:
            pass
        return 1
    try:
        optimizador_pc.panel_pc()
    except Exception:
        try:
            from tkinter import messagebox
            messagebox.showerror("MACRA PC", traceback.format_exc())
        except Exception:
            pass
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
