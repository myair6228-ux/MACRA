package com.macra.mobile;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

/**
 * Si el usuario dejo el "Vigilante" (booster en segundo plano) encendido,
 * lo volvemos a levantar cuando se reinicia el telefono.
 */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            if (intent == null || !Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
            if (!BoostService.estaActivo(context)) return;
            Intent i = new Intent(context, BoostService.class);
            if (Build.VERSION.SDK_INT >= 26) {
                context.startForegroundService(i);
            } else {
                context.startService(i);
            }
        } catch (Throwable ignored) { }
    }
}
