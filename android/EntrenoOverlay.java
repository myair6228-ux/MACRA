package com.macra.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Entrenamiento Pro EN VIVO dentro de la ventana flotante (panel lateral).
 *
 * Ya NO abre una ventana a pantalla completa ni cierra el panel: la vista se incrusta en la
 * misma ventana flotante que esta encima del juego, asi el juego sigue abajo (no se sale del
 * juego ni se abre la app de MACRA). Mientras dura la ronda, los toques dentro de la ventana
 * los recibe MACRA (mide reaccion, precision, seguimiento, Hz tactil y disparo multitouch con
 * el tamano/lado configurados). No lee los toques del juego ni inyecta disparos.
 * Al terminar las 3 rondas guarda la sesion en macra_pro (mismo perfil que la pestana Pro) y
 * avisa al listener para mostrar la sensibilidad en la misma ventana flotante.
 * El boton SALIR vuelve al panel en cualquier momento sin guardar.
 */
public class EntrenoOverlay {

    public interface Listener {
        /** resumen == null si se salio con SALIR antes de terminar. */
        void alCerrarEntreno(String resumen, boolean guardada);
    }

    private final Context ctx;
    private final Listener listener;
    private Lienzo vista;
    private boolean cerrado = false;

    public EntrenoOverlay(Context ctx, Listener listener) {
        this.ctx = ctx;
        this.listener = listener;
    }

    /** Crea la vista compacta para incrustarla en la ventana flotante del panel. */
    public View crearVista() {
        vista = new Lienzo(ctx);
        return vista;
    }

    /** Detiene el entrenamiento sin avisar al listener (apagado del panel, giro de pantalla). */
    public void cerrarSilencioso() {
        cerrado = true;
        if (vista != null) {
            try { vista.detener(); } catch (Throwable ignored) { }
            vista = null;
        }
    }

    private void cerrar(String resumen, boolean guardada) {
        if (cerrado) return;
        cerrado = true;
        if (vista != null) {
            try { vista.detener(); } catch (Throwable ignored) { }
            vista = null;
        }
        if (listener != null) listener.alCerrarEntreno(resumen, guardada);
    }

    // ================================================================ vista compacta

    private class Lienzo extends View {

        private static final int LISTO = 0, AIM = 1, TRACK = 2, FIRE = 3, RESULTADO = 4;

        private final Handler h = new Handler(Looper.getMainLooper());
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint pt = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Typeface bold = Typeface.DEFAULT_BOLD;

        private final float den;
        private int modo = LISTO;
        private int idx = 0; // 0 aim, 1 track, 2 fire
        private boolean validaActual = true;
        private String resumenActual = "";
        private String avisoActual = "";
        private final RectF rectBoton = new RectF();
        private final RectF rectSalir = new RectF();
        private float cyBoton;

        // config
        private boolean disparoDerecha = true;
        private float tamDisparoDp = 54f;
        private float opacidad = 0.85f;
        private String dedos = "2";
        private final JSONObject cfgJson = new JSONObject();

        // aim
        private static final int AIM_N = 6;
        private int aimHits = 0, aimFallos = 0;
        private float aimTx = 0, aimTy = 0;
        private long aimT0 = 0;
        private boolean aimActivo = false;
        private final List<Float> aimReac = new ArrayList<Float>();
        private final List<Float> aimErr = new ArrayList<Float>();
        private final Runnable spawnAim = new Runnable() {
            @Override public void run() {
                if (modo != AIM) return;
                nuevoBlanco();
            }
        };

        // track
        private static final long DUR_TRACK = 8000;
        private long tTrack0 = 0, lastTick = 0;
        private int trackPid = -1;
        private float tPx = 0, tPy = 0;
        private boolean tTocando = false;
        private double tSumErr = 0, tSumDt = 0, tTouchMs = 0;
        private int tMuestras = 0;

        // fire
        private static final long DUR_FIRE = 9000;
        private long tFire0 = 0;
        private int disparos = 0, maxPtr = 0;
        private double joyMs = 0;
        private final Set<Integer> joyPtrs = new HashSet<Integer>();

        // resultados
        private JSONObject rAim, rTrack, rFire;

        private final Runnable tickTrack = new Runnable() {
            @Override public void run() {
                if (modo != TRACK) return;
                long now = SystemClock.uptimeMillis();
                long dt = Math.max(0, now - lastTick);
                lastTick = now;
                float tx = trackX(now), ty = trackY(now);
                if (tTocando) {
                    double d = Math.hypot(tPx - tx, tPy - ty);
                    tSumErr += d * dt;
                    tSumDt += dt;
                    tTouchMs += dt;
                } else {
                    tSumErr += (70.0 * den) * dt;
                    tSumDt += dt;
                }
                if (now - tTrack0 >= DUR_TRACK) {
                    terminarTrack();
                    return;
                }
                invalidate();
                h.postDelayed(this, 16);
            }
        };

        private final Runnable tickFire = new Runnable() {
            @Override public void run() {
                if (modo != FIRE) return;
                long now = SystemClock.uptimeMillis();
                long dt = Math.max(0, now - lastTick);
                lastTick = now;
                if (!joyPtrs.isEmpty()) joyMs += dt;
                if (now - tFire0 >= DUR_FIRE) {
                    terminarFire();
                    return;
                }
                invalidate();
                h.postDelayed(this, 16);
            }
        };

        Lienzo(Context c) {
            super(c);
            den = c.getResources().getDisplayMetrics().density;
            cargarCfg();
            setBackgroundColor(Color.TRANSPARENT);
            pt.setTextAlign(Paint.Align.CENTER);
        }

        void detener() {
            h.removeCallbacksAndMessages(null);
        }

        private void cargarCfg() {
            try {
                SharedPreferences sp = ctx.getSharedPreferences("macra_pro", Context.MODE_PRIVATE);
                String raw = sp.getString("cfg", "{}");
                JSONObject c = new JSONObject(raw);
                cfgJson.put("juego", c.optString("juego", "freefire"));
                cfgJson.put("dedos", c.optString("dedos", "2"));
                cfgJson.put("disparo", c.optString("disparo", "derecha"));
                cfgJson.put("tamano", c.optInt("tamano", 52));
                cfgJson.put("tamanoAuto", c.optBoolean("tamanoAuto", true));
                cfgJson.put("opacidad", c.optInt("opacidad", 85));
            } catch (Throwable ignored) { }
            try {
                dedos = cfgJson.optString("dedos", "2");
                disparoDerecha = !"izquierda".equals(cfgJson.optString("disparo", "derecha"));
                int tam = cfgJson.optInt("tamano", 52);
                // mismo tamEfectivo/tamPreview que la pestana Pro: si es automatico, segun el dispositivo
                if (cfgJson.optBoolean("tamanoAuto", true)) {
                    JSONObject disp = SensiCalc.dispositivo(ctx);
                    tam = SensiCalc.tamDisp(disp);
                }
                int op = cfgJson.optInt("opacidad", 85);
                tamDisparoDp = Math.max(42, Math.min(72, Math.round(52 + (tam - 50))));
                opacidad = Math.max(0.35f, Math.min(1f, op / 100f));
            } catch (Throwable ignored) { }
        }

        private float dp(float v) {
            return v * den;
        }

        /** Recorrido del blanco movil dentro de la ventana (sin salirse ni tapar la barra). */
        private float trackX(long now) {
            float w = getWidth();
            double tt = (now - tTrack0) / 1000.0;
            float amp = Math.max(dp(20), (w / 2f - dp(46)) * 0.86f);
            return w / 2f + amp * (float) Math.sin(tt * 1.6);
        }

        private float trackY(long now) {
            float hgt = getHeight();
            float top = dp(98), bot = Math.max(top + dp(80), hgt - dp(38));
            double tt = (now - tTrack0) / 1000.0;
            float amp = Math.max(dp(16), ((bot - top) / 2f - dp(30)) * 0.9f);
            return (top + bot) / 2f + amp * (float) Math.sin(tt * 2.25 + 0.8);
        }

        private float[] centroFuego(float w, float hgt) {
            float r = dp(tamDisparoDp) / 2f;
            float fy = hgt - dp(96);
            float fx = disparoDerecha ? w - dp(24) - r : dp(24) + r;
            return new float[]{fx, fy, r};
        }

        private float[] centroMover(float w, float hgt) {
            float jy = hgt - dp(96);
            float jx = disparoDerecha ? dp(24) + dp(44) : w - dp(24) - dp(44);
            return new float[]{jx, jy, dp(44)};
        }

        private void textos(Canvas c, String s, float x, float y, float sp, int color, boolean negrita) {
            pt.setTextAlign(Paint.Align.CENTER);
            pt.setTypeface(negrita ? bold : Typeface.DEFAULT);
            pt.setTextSize(sp * den);
            pt.setColor(color);
            c.drawText(s, x, y, pt);
        }

        /** Texto centrado con ajuste de linea; devuelve la Y de la siguiente linea libre. */
        private float parrafo(Canvas c, String s, float cx, float y, float maxW, float sp, int color, boolean negrita, float lineH) {
            if (s == null) return y;
            pt.setTextAlign(Paint.Align.CENTER);
            pt.setTypeface(negrita ? bold : Typeface.DEFAULT);
            pt.setTextSize(sp * den);
            pt.setColor(color);
            String[] palabras = s.split(" ");
            StringBuilder linea = new StringBuilder();
            float curY = y;
            for (String pal : palabras) {
                if (pal.length() == 0) continue;
                String prueba = linea.length() == 0 ? pal : linea + " " + pal;
                if (pt.measureText(prueba) > maxW && linea.length() > 0) {
                    c.drawText(linea.toString(), cx, curY, pt);
                    curY += lineH;
                    linea.setLength(0);
                    linea.append(pal);
                } else {
                    linea.setLength(0);
                    linea.append(prueba);
                }
            }
            if (linea.length() > 0) {
                c.drawText(linea.toString(), cx, curY, pt);
                curY += lineH;
            }
            return curY;
        }

        /** Igual que parrafo pero anclado por abajo: la ultima linea queda en bottomY.
         *  Devuelve la Y libre (con un renglon de espacio) arriba del bloque. */
        private float parrafoAbajo(Canvas c, String s, float cx, float bottomY, float maxW, float sp, int color, boolean negrita, float lineH) {
            if (s == null || s.length() == 0) return bottomY - lineH;
            pt.setTextAlign(Paint.Align.CENTER);
            pt.setTypeface(negrita ? bold : Typeface.DEFAULT);
            pt.setTextSize(sp * den);
            pt.setColor(color);
            List<String> lines = new ArrayList<String>();
            String[] palabras = s.split(" ");
            StringBuilder linea = new StringBuilder();
            for (String pal : palabras) {
                if (pal.length() == 0) continue;
                String prueba = linea.length() == 0 ? pal : linea + " " + pal;
                if (pt.measureText(prueba) > maxW && linea.length() > 0) {
                    lines.add(linea.toString());
                    linea.setLength(0);
                    linea.append(pal);
                } else {
                    linea.setLength(0);
                    linea.append(prueba);
                }
            }
            if (linea.length() > 0) lines.add(linea.toString());
            if (lines.isEmpty()) return bottomY - lineH;
            float startY = bottomY - (lines.size() - 1) * lineH;
            for (int i = 0; i < lines.size(); i++) {
                c.drawText(lines.get(i), cx, startY + i * lineH, pt);
            }
            return startY - lineH;
        }

        private void barra(Canvas c, String s) {
            float w = getWidth();
            float left = dp(8), right = Math.max(left + dp(80), w - dp(92));
            float top = dp(8), bottom = dp(40);
            p.setStyle(Paint.Style.FILL);
            p.setColor(0xCC060E2A);
            c.drawRoundRect(new RectF(left, top, right, bottom), dp(12), dp(12), p);
            pt.setTextAlign(Paint.Align.LEFT);
            pt.setTypeface(bold);
            float sp = 12.5f;
            pt.setTextSize(sp * den);
            float avail = Math.max(dp(20), right - left - dp(16));
            while (pt.measureText(s) > avail && sp > 9f) {
                sp -= 0.5f;
                pt.setTextSize(sp * den);
            }
            pt.setColor(0xFFEAF4FF);
            c.drawText(s, left + dp(10), (top + bottom) / 2f + dp(4.2f), pt);
            pt.setTextAlign(Paint.Align.CENTER);
        }

        private void dibujarSalir(Canvas c) {
            float w = getWidth();
            rectSalir.set(w - dp(84), dp(8), w - dp(8), dp(40));
            p.setStyle(Paint.Style.FILL);
            p.setColor(0xE63A1230);
            c.drawRoundRect(rectSalir, dp(12), dp(12), p);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(dp(1.5f));
            p.setColor(0xFFFF7A9A);
            c.drawRoundRect(rectSalir, dp(12), dp(12), p);
            p.setStyle(Paint.Style.FILL);
            textos(c, "SALIR", rectSalir.centerX(), rectSalir.centerY() + dp(4.2f), 12, 0xFFFFD5DE, true);
        }

        private void dibujarBoton(Canvas c, String texto) {
            float w = getWidth(), hgt = getHeight();
            float ancho = Math.min(dp(280), w - dp(24));
            float alto = dp(48);
            float cx = w / 2f;
            cyBoton = hgt - dp(36);
            rectBoton.set(cx - ancho / 2f, cyBoton - alto / 2f, cx + ancho / 2f, cyBoton + alto / 2f);
            p.setStyle(Paint.Style.FILL);
            p.setShader(new LinearGradient(rectBoton.left, rectBoton.top, rectBoton.right, rectBoton.bottom,
                    new int[]{0xFF2FD8FF, 0xFF2F6BFF, 0xFF6D5BFF}, null, Shader.TileMode.CLAMP));
            c.drawRoundRect(rectBoton, dp(16), dp(16), p);
            p.setShader(null);
            pt.setTextAlign(Paint.Align.CENTER);
            pt.setTypeface(bold);
            float sp = 14.5f;
            pt.setTextSize(sp * den);
            while (pt.measureText(texto) > ancho - dp(16) && sp > 10f) {
                sp -= 0.5f;
                pt.setTextSize(sp * den);
            }
            pt.setColor(0xFF04102E);
            c.drawText(texto, cx, cyBoton + dp(5f), pt);
        }

        @Override
        protected void onDraw(Canvas c) {
            super.onDraw(c);
            float w = getWidth(), hgt = getHeight();
            if (w <= 0 || hgt <= 0) return;
            float cx = w / 2f;
            pt.setTextAlign(Paint.Align.CENTER);
            switch (modo) {
                case LISTO: {
                    textos(c, "ENTRENO EN VIVO", cx, dp(68), 19, 0xFF7FE9FF, true);
                    parrafo(c, "Ronda " + (idx + 1) + "/3 · " + nombreFase(idx), cx, dp(92), w - dp(20), 12.5f, 0xFFFFE08A, true, dp(16));
                    parrafo(c, instruccionUnida(idx), cx, dp(126), w - dp(24), 12.5f, 0xFFFFFFFF, false, dp(18));
                    float btnTop = hgt - dp(60);
                    float libre = parrafoAbajo(c, "Úsalo en la sala de entrenamiento o lobby, no en partida activa.",
                            cx, btnTop - dp(10), w - dp(24), 10.5f, 0xFFFFC7A1, true, dp(14));
                    parrafoAbajo(c, "Los toques los recibe MACRA durante la ronda y el juego de abajo sigue ahí: no cierres el juego.",
                            cx, libre - dp(2), w - dp(24), 10.5f, 0xFF9FC3FF, false, dp(14));
                    dibujarBoton(c, "EMPEZAR RONDA");
                    dibujarSalir(c);
                    break;
                }
                case AIM: {
                    barra(c, "Ronda 1/3 · REACCIÓN");
                    textos(c, aimHits + "/" + AIM_N + " · fallos " + aimFallos + " · toca el círculo rápido", cx, dp(60), 11.5f, 0xFFFFE08A, true);
                    if (aimActivo) {
                        float r = dp(34);
                        p.setStyle(Paint.Style.FILL);
                        p.setColor(0x332FD8FF);
                        c.drawCircle(aimTx, aimTy, r * 1.55f, p);
                        p.setColor(0xE62FD8FF);
                        c.drawCircle(aimTx, aimTy, r, p);
                        p.setColor(0xCC2F6BFF);
                        c.drawCircle(aimTx, aimTy, r * 0.55f, p);
                        p.setStyle(Paint.Style.STROKE);
                        p.setStrokeWidth(dp(2.5f));
                        p.setColor(0xFFFFFFFF);
                        c.drawCircle(aimTx, aimTy, r, p);
                        p.setStyle(Paint.Style.FILL);
                    }
                    dibujarSalir(c);
                    break;
                }
                case TRACK: {
                    long now = SystemClock.uptimeMillis();
                    long resta = Math.max(0, DUR_TRACK - (now - tTrack0));
                    barra(c, "Ronda 2/3 · SEGUIMIENTO");
                    textos(c, "Dedo pegado al círculo · " + (resta / 1000.0) + " s", cx, dp(60), 11.5f, 0xFFFFE08A, true);
                    float tx = trackX(now), ty = trackY(now), r = dp(28);
                    p.setStyle(Paint.Style.FILL);
                    p.setColor(0x332FD8FF);
                    c.drawCircle(tx, ty, r * 1.7f, p);
                    p.setColor(0xE62F6BFF);
                    c.drawCircle(tx, ty, r, p);
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(dp(2.5f));
                    p.setColor(0xFFFFFFFF);
                    c.drawCircle(tx, ty, r, p);
                    p.setStyle(Paint.Style.FILL);
                    if (!tTocando && (now - tTrack0) < 3500) {
                        parrafoAbajo(c, "Pon el dedo en el círculo y síguelo sin levantarlo", cx, hgt - dp(12), w - dp(20), 10.5f, 0xFFFFE08A, true, dp(14));
                    }
                    dibujarSalir(c);
                    break;
                }
                case FIRE: {
                    long now = SystemClock.uptimeMillis();
                    long resta = Math.max(0, DUR_FIRE - (now - tFire0));
                    barra(c, "Ronda 3/3 · DISPARO");
                    textos(c, (resta / 1000.0) + " s · " + disparos + " disparos", cx, dp(60), 11.5f, 0xFFFFE08A, true);
                    float[] j = centroMover(w, hgt);
                    float[] f = centroFuego(w, hgt);
                    // joystick MOVER
                    p.setStyle(Paint.Style.FILL);
                    p.setColor(joyPtrs.isEmpty() ? 0x6612235A : 0xAA1F4F9E);
                    c.drawCircle(j[0], j[1], j[2], p);
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(dp(2.5f));
                    p.setColor(joyPtrs.isEmpty() ? 0xCC2FD8FF : 0xFFFFFFFF);
                    c.drawCircle(j[0], j[1], j[2], p);
                    p.setStyle(Paint.Style.FILL);
                    textos(c, "MOVER", j[0], j[1] + dp(5), 12, 0xFFEAF4FF, true);
                    // boton DISPARO con tamano/opacidad configurados
                    int alfa = (int) (opacidad * 255f);
                    p.setStyle(Paint.Style.FILL);
                    p.setColor((alfa << 24) | 0x2F6BFF);
                    c.drawCircle(f[0], f[1], f[2], p);
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(dp(2.5f));
                    p.setColor(0xE6FFFFFF);
                    c.drawCircle(f[0], f[1], f[2], p);
                    p.setStyle(Paint.Style.FILL);
                    float fs = Math.max(8f, Math.min(15f, f[2] / den * 0.22f));
                    textos(c, "DISPARO", f[0], f[1] + dp(4.5f), fs, 0xFFFFFFFF, true);
                    if (disparos == 0) {
                        parrafo(c, "Un dedo en MOVER y el otro toca DISPARO", cx, dp(82), w - dp(24), 11f, 0xFFFFE08A, true, dp(15));
                    }
                    dibujarSalir(c);
                    break;
                }
                case RESULTADO: {
                    textos(c, validaActual ? "RONDA COMPLETADA" : "RONDA NO VÁLIDA", cx, dp(70), 18,
                            validaActual ? 0xFF7FFFD4 : 0xFFFFB4C8, true);
                    textos(c, "Ronda " + (idx + 1) + "/3 · " + nombreFase(idx), cx, dp(92), 11.5f, 0xFF9FC3FF, false);
                    parrafo(c, resumenActual, cx, dp(126), w - dp(24), 13.5f, 0xFFFFFFFF, true, dp(19));
                    float btnTop = hgt - dp(60);
                    if (avisoActual != null && avisoActual.length() > 0) {
                        parrafoAbajo(c, avisoActual, cx, btnTop - dp(12), w - dp(24), 11f, 0xFFFFE08A, false, dp(15));
                    }
                    String b;
                    if (!validaActual) b = "REPETIR RONDA";
                    else if (idx < 2) b = "SIGUIENTE RONDA";
                    else b = "GUARDAR Y VER SENSIBILIDAD";
                    dibujarBoton(c, b);
                    dibujarSalir(c);
                    break;
                }
            }
        }

        private String nombreFase(int i) {
            if (i == 0) return "REACCIÓN Y PRECISIÓN";
            if (i == 1) return "SEGUIMIENTO";
            return "DISPARO Y MULTITOUCH";
        }

        private String instruccionUnida(int i) {
            if (i == 0) return "Van a aparecer 6 círculos aquí dentro. Tócalos lo más rápido que puedas y lo más cerca del centro.";
            if (i == 1) return "Mantén un dedo pegado al círculo durante 8 segundos mientras se mueve, sin levantarlo.";
            return "Con un dedo mantén apretado MOVER (abajo a un lado) y con el otro toca DISPARO lo más rápido que puedas durante 9 segundos.";
        }

        // ------------------------------------------------------------ toques

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            int action = e.getActionMasked();
            float x = e.getX(), y = e.getY();
            boolean enSalir = x >= rectSalir.left && x <= rectSalir.right && y >= rectSalir.top && y <= rectSalir.bottom;

            if (modo == LISTO || modo == RESULTADO) {
                if (action == MotionEvent.ACTION_DOWN) {
                    if (enSalir) {
                        cerrar(null, false);
                    } else if (rectBoton.contains(x, y)) {
                        if (modo == LISTO) {
                            empezarFase();
                        } else {
                            if (!validaActual) {
                                modo = LISTO;
                                invalidate();
                            } else if (idx < 2) {
                                idx++;
                                modo = LISTO;
                                invalidate();
                            } else {
                                guardarYSalir();
                            }
                        }
                    }
                }
                return true;
            }

            if (action == MotionEvent.ACTION_DOWN && enSalir) {
                cerrar(null, false);
                return true;
            }

            if (modo == AIM) {
                if (action == MotionEvent.ACTION_DOWN && aimActivo) {
                    float d = (float) Math.hypot(x - aimTx, y - aimTy);
                    if (d <= dp(36)) {
                        long now = SystemClock.uptimeMillis();
                        aimReac.add((float) (now - aimT0));
                        aimErr.add(d);
                        aimHits++;
                        aimActivo = false;
                        h.removeCallbacks(spawnAim);
                        if (aimHits >= AIM_N) {
                            h.postDelayed(new Runnable() {
                                @Override public void run() { terminarAim(); }
                            }, 160);
                        } else {
                            h.postDelayed(spawnAim, 150);
                        }
                    } else {
                        aimFallos++;
                    }
                    invalidate();
                }
                return true;
            }

            if (modo == TRACK) {
                if (action == MotionEvent.ACTION_DOWN) {
                    trackPid = e.getPointerId(0);
                    tTocando = true;
                    tPx = x;
                    tPy = y;
                    tMuestras++;
                } else if (action == MotionEvent.ACTION_MOVE) {
                    int i = e.findPointerIndex(trackPid);
                    if (i >= 0) {
                        tPx = e.getX(i);
                        tPy = e.getY(i);
                        tMuestras += 1 + e.getHistorySize();
                    }
                } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL
                        || action == MotionEvent.ACTION_POINTER_UP) {
                    if (action == MotionEvent.ACTION_POINTER_UP) {
                        int id = e.getPointerId(e.getActionIndex());
                        if (id == trackPid) {
                            tTocando = false;
                            trackPid = -1;
                        }
                    } else {
                        tTocando = false;
                        trackPid = -1;
                    }
                }
                return true;
            }

            if (modo == FIRE) {
                maxPtr = Math.max(maxPtr, e.getPointerCount());
                if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
                    int idxP = e.getActionIndex();
                    int id = e.getPointerId(idxP);
                    float px = e.getX(idxP), py = e.getY(idxP);
                    if (action == MotionEvent.ACTION_POINTER_DOWN && dentroSalir(px, py)) {
                        cerrar(null, false);
                        return true;
                    }
                    float[] f = centroFuego(getWidth(), getHeight());
                    float[] j = centroMover(getWidth(), getHeight());
                    if (Math.hypot(px - f[0], py - f[1]) <= f[2]) disparos++;
                    if (Math.hypot(px - j[0], py - j[1]) <= j[2]) joyPtrs.add(id);
                    invalidate();
                } else if (action == MotionEvent.ACTION_POINTER_UP || action == MotionEvent.ACTION_UP) {
                    int idxP = e.getActionIndex();
                    if (action == MotionEvent.ACTION_UP) {
                        joyPtrs.clear();
                    } else {
                        joyPtrs.remove(e.getPointerId(idxP));
                    }
                    invalidate();
                } else if (action == MotionEvent.ACTION_CANCEL) {
                    joyPtrs.clear();
                }
                return true;
            }

            return true;
        }

        private boolean dentroSalir(float x, float y) {
            return x >= rectSalir.left && x <= rectSalir.right && y >= rectSalir.top && y <= rectSalir.bottom;
        }

        // ------------------------------------------------------------ fases

        private void empezarFase() {
            modo = idx == 0 ? AIM : (idx == 1 ? TRACK : FIRE);
            validaActual = true;
            resumenActual = "";
            avisoActual = "";
            invalidate();
            if (idx == 0) {
                aimHits = 0;
                aimFallos = 0;
                aimReac.clear();
                aimErr.clear();
                aimActivo = false;
                h.removeCallbacks(spawnAim);
                h.postDelayed(spawnAim, 350);
            } else if (idx == 1) {
                tTrack0 = SystemClock.uptimeMillis();
                lastTick = tTrack0;
                trackPid = -1;
                tTocando = false;
                tPx = 0;
                tPy = 0;
                tSumErr = 0;
                tSumDt = 0;
                tTouchMs = 0;
                tMuestras = 0;
                h.removeCallbacks(tickTrack);
                h.postDelayed(tickTrack, 16);
            } else {
                tFire0 = SystemClock.uptimeMillis();
                lastTick = tFire0;
                disparos = 0;
                maxPtr = 0;
                joyMs = 0;
                joyPtrs.clear();
                h.removeCallbacks(tickFire);
                h.postDelayed(tickFire, 16);
            }
        }

        private void nuevoBlanco() {
            if (modo != AIM) return;
            float w = getWidth(), hgt = getHeight();
            float r = dp(34);
            float minX = r + dp(8), maxX = Math.max(minX, w - r - dp(8));
            float minY = dp(76) + r, maxY = Math.max(minY, hgt - dp(16) - r);
            aimTx = minX + (float) Math.random() * Math.max(1f, maxX - minX);
            aimTy = minY + (float) Math.random() * Math.max(1f, maxY - minY);
            aimT0 = SystemClock.uptimeMillis();
            aimActivo = true;
            invalidate();
        }

        private void terminarAim() {
            if (modo != AIM) return;
            modo = RESULTADO;
            validaActual = !aimReac.isEmpty();
            if (!validaActual) {
                resumenActual = "No tocaste ningún círculo";
                avisoActual = "Toca el círculo cuando aparezca.";
                invalidate();
                return;
            }
            float sr = 0, se = 0;
            for (int i = 0; i < aimReac.size(); i++) { sr += aimReac.get(i); se += aimErr.get(i); }
            int reac = Math.round(sr / aimReac.size());
            float prec = Math.round((se / aimErr.size()) * 10f) / 10f;
            try {
                rAim = new JSONObject();
                rAim.put("reaccionMs", reac);
                rAim.put("precisionPx", prec);
                rAim.put("fallos", aimFallos);
            } catch (Throwable ignored) { }
            resumenActual = "Reacción " + reac + " ms · precisión " + prec + " px · fallos " + aimFallos;
            avisoActual = "";
            invalidate();
        }

        private void terminarTrack() {
            if (modo != TRACK) return;
            h.removeCallbacks(tickTrack);
            modo = RESULTADO;
            long now = SystemClock.uptimeMillis();
            long dur = Math.min(now - tTrack0, DUR_TRACK);
            double errMed = tSumDt > 0 ? tSumErr / tSumDt : 999 * den;
            double cobertura = dur > 0 ? tTouchMs / dur : 0;
            int coberturaPct = (int) Math.round(Math.max(0, Math.min(1, cobertura)) * 100);
            float trackingPx = Math.round((errMed / den) * 10f) / 10f;
            int hz = tMuestras > 0 ? Math.round(tMuestras / (DUR_TRACK / 1000f)) : 0;
            if (coberturaPct < 45) {
                validaActual = false;
                resumenActual = "Seguimiento " + trackingPx + " px · cobertura " + coberturaPct + "%";
                avisoActual = "Casi no mantuviste el dedo en la pantalla. Repite la ronda pegándolo al círculo.";
                invalidate();
                return;
            }
            validaActual = true;
            try {
                rTrack = new JSONObject();
                rTrack.put("trackingPx", trackingPx);
                rTrack.put("muestraHz", hz);
                rTrack.put("velocidadPxS", 0);
                rTrack.put("coberturaPct", coberturaPct);
                rTrack.put("muestras", tMuestras);
            } catch (Throwable ignored) { }
            resumenActual = "Seguimiento " + trackingPx + " px · muestra " + (hz > 0 ? hz + " Hz" : "—") + " · cobertura " + coberturaPct + "%";
            avisoActual = "";
            invalidate();
        }

        private void terminarFire() {
            if (modo != FIRE) return;
            h.removeCallbacks(tickFire);
            modo = RESULTADO;
            long now = SystemClock.uptimeMillis();
            double tps = Math.round((disparos / 9.0) * 10.0) / 10.0;
            int joyPct = (int) Math.round(joyMs / Math.max(1, (now - tFire0)) * 100);
            boolean multi = maxPtr >= 2;
            validaActual = true;
            String aviso = "";
            if (!multi) {
                aviso = "Usaste un solo dedo a la vez. Para 2 dedos mantén MOVER y dispara al mismo tiempo.";
            } else if (joyPct < 30) {
                aviso = "Casi no mantuviste MOVER presionado. Sostenlo con un dedo mientras disparas con el otro.";
            }
            try {
                rFire = new JSONObject();
                rFire.put("fuegoTps", tps);
                rFire.put("disparos", disparos);
                rFire.put("multitouch", multi);
                rFire.put("maxDedos", Math.max(1, maxPtr));
                rFire.put("joyPct", joyPct);
            } catch (Throwable ignored) { }
            resumenActual = "Disparos " + tps + "/s · " + disparos + " en 9 s · " + Math.max(1, maxPtr)
                    + (maxPtr == 1 ? " dedo" : " dedos") + " · mover " + joyPct + "%";
            avisoActual = aviso;
            invalidate();
        }

        private void guardarYSalir() {
            if (rAim == null || rTrack == null || rFire == null) {
                cerrar(null, false);
                return;
            }
            int n = 0;
            try {
                JSONObject ses = new JSONObject();
                ses.put("ts", System.currentTimeMillis());
                ses.put("reaccionMs", rAim.optInt("reaccionMs"));
                ses.put("precisionPx", rAim.optDouble("precisionPx", 0));
                ses.put("fallos", rAim.optInt("fallos", 0));
                ses.put("trackingPx", rTrack.optDouble("trackingPx", 0));
                ses.put("muestraHz", rTrack.optInt("muestraHz", 0));
                ses.put("velocidadPxS", rTrack.optInt("velocidadPxS", 0));
                ses.put("fuegoTps", rFire.optDouble("fuegoTps", 0));
                ses.put("disparos", rFire.optInt("disparos", 0));
                ses.put("multitouch", rFire.optBoolean("multitouch", false));
                ses.put("maxDedos", rFire.optInt("maxDedos", 1));
                ses.put("joyPct", rFire.optInt("joyPct", 0));
                ses.put("cfg", cfgJson);
                SharedPreferences sp = ctx.getSharedPreferences("macra_pro", Context.MODE_PRIVATE);
                JSONArray arr;
                try { arr = new JSONArray(sp.getString("sesiones", "[]")); } catch (Throwable t) { arr = new JSONArray(); }
                arr.put(ses);
                while (arr.length() > 30) arr.remove(0);
                sp.edit().putString("sesiones", arr.toString()).apply();
                n = arr.length();
            } catch (Throwable ignored) { }
            String resumen = "Reacción " + rAim.optInt("reaccionMs") + " ms · precisión " + rAim.optDouble("precisionPx", 0)
                    + " px · seguimiento " + rTrack.optDouble("trackingPx", 0) + " px · " + rTrack.optInt("muestraHz") + " Hz · "
                    + rFire.optDouble("fuegoTps", 0) + " disp/s · " + rFire.optInt("maxDedos", 1) + " dedos · " + n
                    + (n == 1 ? " sesión" : " sesiones");
            cerrar(resumen, true);
        }
    }
}
