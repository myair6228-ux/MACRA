package com.macra.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.view.MotionEvent;
import android.view.View;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/**
 * Vista compacta que muestra la "sensibilidad perfecta" (0-200%, sin Francotirador ni Mira
 * libre/camara) DENTRO de la misma ventana flotante del panel, encima del juego. Asi el
 * usuario ve su sensibilidad sin abrir la app de MACRA ni salir del juego.
 */
public class SensiVista extends View {

    public interface Listener {
        void alElegirJuego(String clave);
        void alVolver();
        void alOcultar();
    }

    private final Listener listener;
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pt = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Typeface bold = Typeface.DEFAULT_BOLD;
    private final float den;
    private String juego;
    private JSONObject perfil;
    private JSONObject disp = new JSONObject();
    private final RectF[] chips = new RectF[SensiCalc.ORDEN.length];
    private final RectF rectOcultar = new RectF();
    private final RectF rectVolver = new RectF();

    public SensiVista(Context ctx, String juego, Listener listener) {
        super(ctx);
        this.den = ctx.getResources().getDisplayMetrics().density;
        this.listener = listener;
        this.juego = juego;
        for (int i = 0; i < chips.length; i++) chips[i] = new RectF();
        cargarDatos();
        setBackgroundColor(0x00000000);
    }

    private void cargarDatos() {
        try {
            SharedPreferences sp = ctx().getSharedPreferences("macra_pro", Context.MODE_PRIVATE);
            JSONArray sesiones;
            try { sesiones = new JSONArray(sp.getString("sesiones", "[]")); } catch (Throwable t) { sesiones = new JSONArray(); }
            JSONObject cfg;
            try { cfg = new JSONObject(sp.getString("cfg", "{}")); } catch (Throwable t) { cfg = new JSONObject(); }
            // El perfil debe mirar la variante aleatoria del juego que se esta mostrando.
            cfg.put("juego", juego);
            disp = SensiCalc.dispositivo(ctx());
            perfil = SensiCalc.perfil(sesiones, cfg, disp);
        } catch (Throwable t) {
            perfil = new JSONObject();
        }
    }

    private Context ctx() { return getContext(); }

    private float dp(float v) { return v * den; }

    private void textos(Canvas c, String s, float x, float y, float sp, int color, boolean negrita) {
        pt.setTextAlign(Paint.Align.CENTER);
        pt.setTypeface(negrita ? bold : Typeface.DEFAULT);
        pt.setTextSize(sp * den);
        pt.setColor(color);
        c.drawText(s, x, y, pt);
    }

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

    @Override
    protected void onDraw(Canvas c) {
        super.onDraw(c);
        float w = getWidth(), hgt = getHeight();
        if (w <= 0 || hgt <= 0) return;
        float cx = w / 2f;

        // barra superior: titulo + OCULTAR
        rectOcultar.set(w - dp(82), dp(6), w - dp(4), dp(38));
        float barL = dp(4), barR = rectOcultar.left - dp(6), barT = dp(6), barB = dp(38);
        p.setStyle(Paint.Style.FILL);
        p.setColor(0xCC060E2A);
        c.drawRoundRect(new RectF(barL, barT, Math.max(barL + dp(60), barR), barB), dp(12), dp(12), p);
        String tit = "TU SENSIBILIDAD · 0–200%";
        pt.setTextAlign(Paint.Align.LEFT);
        pt.setTypeface(bold);
        float sp = 12f;
        pt.setTextSize(sp * den);
        float avail = Math.max(dp(20), barR - barL - dp(16));
        while (pt.measureText(tit) > avail && sp > 8.5f) {
            sp -= 0.5f;
            pt.setTextSize(sp * den);
        }
        pt.setColor(0xFF7FE9FF);
        c.drawText(tit, barL + dp(8), (barT + barB) / 2f + dp(4.2f), pt);

        p.setStyle(Paint.Style.FILL);
        p.setColor(0xE63A1230);
        c.drawRoundRect(rectOcultar, dp(12), dp(12), p);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(dp(1.5f));
        p.setColor(0xFFFF7A9A);
        c.drawRoundRect(rectOcultar, dp(12), dp(12), p);
        p.setStyle(Paint.Style.FILL);
        textos(c, "OCULTAR", rectOcultar.centerX(), rectOcultar.centerY() + dp(3.6f), 10.5f, 0xFFFFD5DE, true);

        // estado del perfil
        int n = perfil.optInt("n", 0);
        int ajuste = perfil.optInt("ajuste", 0);
        String idAle = perfil.optString("aleatorioId", "");
        String estado = n + (n == 1 ? " sesión" : " sesiones") + " · ajuste " + (ajuste > 0 ? "+" : "") + ajuste + "% · escala 0–200%"
                + (idAle.length() > 0 ? " · ALEATORIO #" + idAle : "");
        pt.setTextAlign(Paint.Align.CENTER);
        pt.setTypeface(bold);
        pt.setTextSize(10.5f * den);
        while (pt.measureText(estado) > w - dp(12) && pt.getTextSize() > 7.5f * den) pt.setTextSize(pt.getTextSize() - 0.5f);
        pt.setColor(0xFFFFE08A);
        c.drawText(estado, cx, dp(58), pt);

        // chips de juego
        float gap = dp(4);
        float chipsTop = dp(68), chipsBot = dp(96);
        float chipW = (w - dp(8) - gap * 3) / 4f;
        for (int i = 0; i < chips.length; i++) {
            String k = SensiCalc.ORDEN[i];
            float left = dp(4) + i * (chipW + gap);
            chips[i].set(left, chipsTop, left + chipW, chipsBot);
            boolean sel = k.equals(juego);
            p.setStyle(Paint.Style.FILL);
            p.setColor(sel ? 0xFF2FD8FF : 0xCC0B1740);
            c.drawRoundRect(chips[i], dp(11), dp(11), p);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(dp(1.2f));
            p.setColor(sel ? 0xFFFFFFFF : 0xFF2A4A9A);
            c.drawRoundRect(chips[i], dp(11), dp(11), p);
            p.setStyle(Paint.Style.FILL);
            textos(c, SensiCalc.CORTOS[i], chips[i].centerX(), chips[i].centerY() + dp(4f), 10.5f,
                    sel ? 0xFF04102E : 0xFFCFE4FF, true);
        }

        // nombre del juego + linea del dispositivo (para el que se genero la sensi)
        textos(c, SensiCalc.nombreJuego(juego), cx, dp(116), 13.5f, 0xFF7FE9FF, true);
        String modelo = disp.optString("modelo", "tu celular");
        if (modelo.length() > 22) modelo = modelo.substring(0, 22) + "…";
        String lineaDisp = "Para " + modelo + " · " + disp.optDouble("pulgadas", 6.5) + "\" · "
                + Math.round(disp.optDouble("refrescoHz", 60)) + " Hz · sensi ×" + disp.optDouble("factorDisp", perfil.optDouble("factorDisp", 1.0));
        float spDisp = 9.5f;
        pt.setTextAlign(Paint.Align.CENTER);
        pt.setTypeface(Typeface.DEFAULT);
        pt.setTextSize(spDisp * den);
        while (pt.measureText(lineaDisp) > w - dp(10) && spDisp > 7.5f) {
            spDisp -= 0.5f;
            pt.setTextSize(spDisp * den);
        }
        pt.setColor(0xFF9FC3FF);
        c.drawText(lineaDisp, cx, dp(132), pt);

        // tabla de valores
        String[][] filas = SensiCalc.valores(perfil, juego);
        float y = dp(158);
        float rowH = dp(26);
        for (int i = 0; i < filas.length; i++) {
            String nom = filas[i][0], val = filas[i][2], delta = filas[i][3];
            // nombre a la izquierda
            pt.setTextAlign(Paint.Align.LEFT);
            pt.setTypeface(Typeface.DEFAULT);
            pt.setTextSize(12.5f * den);
            pt.setColor(0xFFEAF4FF);
            c.drawText(nom, dp(4), y, pt);
            // delta a la derecha (antes del valor)
            pt.setTextAlign(Paint.Align.RIGHT);
            pt.setTypeface(Typeface.DEFAULT);
            pt.setTextSize(9.5f * den);
            pt.setColor(0xFF9FC3FF);
            c.drawText(delta, w - dp(62), y, pt);
            // valor grande
            pt.setTextAlign(Paint.Align.RIGHT);
            pt.setTypeface(bold);
            pt.setTextSize(17f * den);
            pt.setColor(0xFF7FE9FF);
            c.drawText(val + "%", w - dp(4), y + dp(1), pt);
            // linea separadora
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(dp(0.8f));
            p.setColor(0x33FFFFFF);
            c.drawLine(dp(2), y + dp(7), w - dp(2), y + dp(7), p);
            y += rowH;
        }
        p.setStyle(Paint.Style.FILL);
        pt.setTextAlign(Paint.Align.CENTER);

        // nota
        String nota = "Copia estos valores tal cual en tu juego (hasta 200%). Sin Francotirador ni Mira libre (cámara). Si tu juego solo llega a 100, usa la mitad (ej. 190% → 95).";
        if (idAle.length() > 0) nota = "Variante aleatoria #" + idAle + " para tu dispositivo. " + nota;
        else if (n == 0) nota = "Aún no hay sesiones: estos son valores base. Entrena para afinarlos. " + nota;
        float notaY = y + dp(8);
        parrafo(c, nota, cx, notaY, w - dp(12), 10f, 0xFF9FC3FF, false, dp(14));

        // boton volver
        float bw = Math.min(dp(240), w - dp(24));
        float bh = dp(40);
        float bb = hgt - dp(8);
        float bt = bb - bh;
        rectVolver.set(cx - bw / 2f, bt, cx + bw / 2f, bb);
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(rectVolver.left, rectVolver.top, rectVolver.right, rectVolver.bottom,
                new int[]{0xFF2FD8FF, 0xFF2F6BFF, 0xFF6D5BFF}, null, Shader.TileMode.CLAMP));
        c.drawRoundRect(rectVolver, dp(14), dp(14), p);
        p.setShader(null);
        textos(c, "VOLVER AL PANEL", cx, rectVolver.centerY() + dp(4.5f), 13f, 0xFF04102E, true);
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        if (e.getActionMasked() != MotionEvent.ACTION_DOWN) return true;
        float x = e.getX(), y = e.getY();
        if (rectOcultar.contains(x, y)) {
            if (listener != null) listener.alOcultar();
            return true;
        }
        if (rectVolver.contains(x, y)) {
            if (listener != null) listener.alVolver();
            return true;
        }
        for (int i = 0; i < chips.length; i++) {
            if (chips[i].contains(x, y)) {
                String k = SensiCalc.ORDEN[i];
                if (!k.equals(juego)) {
                    juego = k;
                    if (listener != null) listener.alElegirJuego(k);
                    cargarDatos();
                    invalidate();
                }
                return true;
            }
        }
        return true;
    }
}
