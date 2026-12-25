package com.macra.mobile;

import android.content.Context;
import android.os.Build;
import android.util.DisplayMetrics;
import android.view.Display;
import android.view.WindowManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/**
 * Calculo de la "sensibilidad perfecta" (escala 0-200%, minimo 20%, SIN Francotirador ni
 * Mira libre/camara): replica exactamente las formulas de calcularPerfil()/sensPerfecta() de
 * la pestana Pro (index.html) para poder mostrar los valores en la ventana flotante sin abrir
 * la app (abrir la app saca del juego y lo pausa).
 */
public final class SensiCalc {

    public static final String[] ORDEN = {"freefire", "pubg", "cod", "generico"};
    public static final String[] CORTOS = {"Free Fire", "PUBG", "COD", "Otro"};

    private SensiCalc() { }

    public static String clave(int i) {
        return ORDEN[Math.max(0, Math.min(ORDEN.length - 1, i))];
    }

    public static String nombreJuego(String k) {
        if ("pubg".equals(k)) return "PUBG / BGMI (BR)";
        if ("cod".equals(k)) return "Call of Duty Mobile";
        if ("generico".equals(k)) return "Otro juego";
        return "Free Fire / Max (Lobo)";
    }

    /** Solo las miras de disparo: sin Francotirador ni Mira libre/camara. */
    public static String[][] camposBase(String k) {
        if ("pubg".equals(k)) return new String[][]{
                {"Punto rojo", "190"}, {"Mira 2x", "170"}, {"Mira 3x", "150"}, {"Mira 4x", "130"}, {"Mira 6x", "100"}};
        if ("cod".equals(k)) return new String[][]{
                {"Estándar", "190"}, {"Punto rojo", "180"}, {"Mira 2x", "160"}, {"Mira 3x", "150"}, {"Mira 4x", "130"}};
        if ("generico".equals(k)) return new String[][]{
                {"General", "190"}, {"Mira", "170"}, {"Mira 2x", "150"}};
        return new String[][]{
                {"General", "190"}, {"Punto rojo", "185"}, {"Mira 2x", "160"}, {"Mira 4x", "130"}};
    }

    private static double clamp(double v, double a, double b) {
        return Math.max(a, Math.min(b, v));
    }

    /** Datos del dispositivo para generar sensi y boton: pulgadas, Hz y ancho en dp reales. */
    public static JSONObject dispositivo(Context c) {
        JSONObject d = new JSONObject();
        try {
            DisplayMetrics dm = c.getResources().getDisplayMetrics();
            float xdpi = dm.xdpi > 0 ? dm.xdpi : dm.density * 160f;
            float ydpi = dm.ydpi > 0 ? dm.ydpi : dm.density * 160f;
            double pulg = Math.sqrt(Math.pow(dm.widthPixels / xdpi, 2) + Math.pow(dm.heightPixels / ydpi, 2));
            float refresh = 60f;
            try {
                WindowManager wm = (WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
                Display disp = wm.getDefaultDisplay();
                if (disp != null) refresh = disp.getRefreshRate();
            } catch (Throwable ignored) { }
            d.put("pulgadas", Math.round(pulg * 100) / 100.0);
            d.put("refrescoHz", Math.round(refresh * 10) / 10.0);
            d.put("anchoDp", Math.round(dm.widthPixels / (xdpi / 160f)));
            d.put("modelo", Build.MANUFACTURER + " " + Build.MODEL);
        } catch (Throwable ignored) { }
        return d;
    }

    /** Mismo factor que factorSensiDisp() del HTML: pantalla chica = un poco mas; 90/120 Hz = bonus. */
    public static double factorSensi(JSONObject disp) {
        double pulg = disp != null ? disp.optDouble("pulgadas", 6.5) : 6.5;
        double hz = disp != null ? disp.optDouble("refrescoHz", 60) : 60;
        if (!(pulg > 0)) pulg = 6.5;
        if (!(hz > 0)) hz = 60;
        double f = 1 + (6.5 - pulg) * 0.035;
        if (hz >= 115) f += 0.03;
        else if (hz >= 85) f += 0.02;
        return Math.round(clamp(f, 0.9, 1.1) * 1000.0) / 1000.0;
    }

    /** Mismo tamDisp() del HTML: boton de disparo proporcional al ancho real de la pantalla. */
    public static int tamDisp(JSONObject disp) {
        double anchoDp = disp != null ? disp.optDouble("anchoDp", 393) : 393;
        if (!(anchoDp > 0)) anchoDp = 393;
        return (int) Math.round(clamp(52 * (anchoDp / 393.0), 42, 68));
    }

    private static double promedio(List<JSONObject> ult, String k) {
        double s = 0;
        int n = 0;
        for (JSONObject o : ult) {
            double v = o.optDouble(k, 0);
            if (!Double.isNaN(v) && !Double.isInfinite(v) && v > 0) {
                s += v;
                n++;
            }
        }
        return n > 0 ? s / n : 0;
    }

    /** Mismo perfil que calcularPerfil() del HTML. Sin datos del dispositivo usa el factor neutro. */
    public static JSONObject perfil(JSONArray sesiones, JSONObject cfg) {
        return perfil(sesiones, cfg, null);
    }

    /** Igual que calcularPerfil(sesiones, info, cfg) del HTML: factor y tamano segun el dispositivo. */
    public static JSONObject perfil(JSONArray sesiones, JSONObject cfg, JSONObject disp) {
        List<JSONObject> todas = new ArrayList<JSONObject>();
        if (sesiones != null) {
            for (int i = 0; i < sesiones.length(); i++) {
                JSONObject s = sesiones.optJSONObject(i);
                if (s == null) continue;
                if (s.optDouble("reaccionMs", 0) != 0 && s.optDouble("trackingPx", 0) != 0) todas.add(s);
            }
        }
        int n = todas.size();
        List<JSONObject> ult = new ArrayList<JSONObject>();
        for (int i = Math.max(0, n - 3); i < n; i++) ult.add(todas.get(i));

        String juego = cfg != null ? cfg.optString("juego", "freefire") : "freefire";
        String dedos = cfg != null ? cfg.optString("dedos", "2") : "2";
        double fdev = factorSensi(disp);
        boolean tamAuto = cfg == null || cfg.optBoolean("tamanoAuto", true);
        int tamCfg = tamAuto && disp != null ? tamDisp(disp) : (cfg != null ? cfg.optInt("tamano", 52) : 52);
        if (tamCfg <= 0) tamCfg = 52;
        JSONObject out = new JSONObject();
        try {
            out.put("n", n);
            out.put("juego", juego);
            out.put("factorDisp", fdev);
            out.put("tamDisp", tamDisp(disp));
            if (n == 0) {
                out.put("confianza", "Sin medir");
                out.put("ajuste", 0);
                out.put("tamano", tamCfg);
                out.put("multitouch", false);
                JSONArray notas = new JSONArray();
                notas.put("Aún no hay sesiones: estos valores son la base para tu pantalla. Haz el entrenamiento 1 o 2 veces y se ajustan a tu toque.");
                out.put("notas", notas);
                ponerAleatorio(out, cfg, juego);
                return out;
            }
            String conf = n == 1 ? "Inicial (1 sesión)"
                    : (n < 4 ? "Afinado (" + n + " sesiones)" : "Estable (" + n + " sesiones)");
            double reac = promedio(ult, "reaccionMs");
            double prec = promedio(ult, "precisionPx");
            double track = promedio(ult, "trackingPx");
            double hz = promedio(ult, "muestraHz");
            double tps = promedio(ult, "fuegoTps");
            int cMulti = 0;
            for (JSONObject s : ult) if (s.optBoolean("multitouch", false)) cMulti++;
            boolean multi = cMulti >= (int) Math.ceil(ult.size() / 2.0);
            int ajuste = 0;
            JSONArray notas = new JSONArray();
            if (prec > 26) {
                ajuste -= 10;
                notas.put("Tu toque se desvía bastante del centro: bajé la sensibilidad para que no te pases de largo.");
            } else if (prec > 18) {
                ajuste -= 5;
                notas.put("Precisión mejorable: sensibilidad un poco más baja.");
            } else if (prec < 10) {
                ajuste += 4;
                notas.put("Muy buena precisión: puedes subir un poco la sensibilidad.");
            }
            if (track > 60) {
                ajuste -= 8;
                notas.put("Te cuesta seguir el blanco: sensibilidad más baja para controlar mejor el arrastre.");
            } else if (track > 40) {
                ajuste -= 4;
                notas.put("Seguimiento regular: sensibilidad moderada.");
            } else if (track < 24) {
                ajuste += 4;
                notas.put("Sigues muy bien el blanco: aguanta algo más de sensibilidad.");
            }
            if (reac > 480) {
                ajuste -= 4;
                notas.put("Reacción lenta (>480 ms): botón de disparo más grande y mira con más margen.");
            }
            if (hz > 0 && hz < 80) {
                ajuste -= 5;
                notas.put("La muestra táctil medida es baja (" + Math.round(hz) + " Hz): sensibilidad un poco más baja para evitar saltos.");
            }
            if (multi && tps >= 5) ajuste += 2;
            ajuste = (int) Math.round(clamp(ajuste, -18, 10));
            int tamano = tamCfg;
            if (n >= 2) {
                if (reac > 480) tamano += 5;
                if (prec > 26) tamano += 4;
                if (multi && tps >= 6) tamano -= 3;
            }
            if ("3".equals(dedos) || "4".equals(dedos)) tamano -= 3;
            tamano = (int) Math.round(clamp(tamano, 42, 68));
            out.put("confianza", conf);
            out.put("ajuste", ajuste);
            out.put("tamano", tamano);
            out.put("reaccionMs", Math.round(reac));
            out.put("precisionPx", Math.round(prec * 10.0) / 10.0);
            out.put("trackingPx", Math.round(track * 10.0) / 10.0);
            out.put("muestraHz", Math.round(hz));
            out.put("fuegoTps", Math.round(tps * 10.0) / 10.0);
            out.put("multitouch", multi);
            out.put("notas", notas);
            ponerAleatorio(out, cfg, juego);
        } catch (Throwable ignored) { }
        return out;
    }

    /** Si el usuario genero una variante aleatoria, la pega al perfil para el juego actual. */
    private static void ponerAleatorio(JSONObject out, JSONObject cfg, String juego) {
        try {
            JSONObject ale = cfg != null ? cfg.optJSONObject("aleatorio") : null;
            if (ale == null) return;
            JSONObject juegos = ale.optJSONObject("juegos");
            JSONArray arr = juegos != null ? juegos.optJSONArray(juego) : null;
            if (arr == null || arr.length() == 0) return;
            out.put("aleatorioJuego", arr);
            out.put("aleatorioId", ale.optString("id", ""));
        } catch (Throwable ignored) { }
    }

    /**
     * Filas {nombre, base para tu dispositivo, valor, delta} para el juego (escala 0-200%,
     * clamp 20-200). Si hay variante aleatoria en el perfil, el valor es el de esa variante
     * (mismo orden de campos que camposBase) y el delta se marca como aleatorio.
     */
    public static String[][] valores(JSONObject perfil, String juego) {
        String[][] base = camposBase(juego);
        int ajuste = perfil != null ? perfil.optInt("ajuste", 0) : 0;
        double f = perfil != null ? perfil.optDouble("factorDisp", 1.0) : 1.0;
        if (!(f > 0)) f = 1.0;
        JSONArray ale = perfil != null ? perfil.optJSONArray("aleatorioJuego") : null;
        boolean usarAle = ale != null && ale.length() >= base.length;
        String[][] out = new String[base.length][4];
        for (int i = 0; i < base.length; i++) {
            int b = 100;
            try { b = Integer.parseInt(base[i][1]); } catch (Throwable ignored) { }
            int bd = (int) Math.round(clamp(b * f, 20, 200));
            int v;
            if (usarAle) {
                v = (int) Math.round(clamp(ale.optDouble(i, bd), 20, 200));
            } else {
                v = (int) Math.round(clamp(b * f * (1 + ajuste / 100.0), 20, 200));
            }
            String delta;
            if (usarAle) {
                delta = v == bd ? "aleatorio (igual a base)" : ("aleatorio " + (v > bd ? "+" + (v - bd) : String.valueOf(v - bd)));
            } else {
                delta = v == bd ? "base" : (v > bd ? "+" + (v - bd) + " (subir)" : (v - bd) + " (bajar)");
            }
            out[i][0] = base[i][0];
            out[i][1] = String.valueOf(bd);
            out[i][2] = String.valueOf(v);
            out[i][3] = delta;
        }
        return out;
    }
}
