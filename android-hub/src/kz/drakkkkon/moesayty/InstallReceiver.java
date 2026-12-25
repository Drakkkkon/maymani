package kz.drakkkkon.moesayty;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;

/** Ответ установщика Android: показать окно подтверждения или записать итог. */
public class InstallReceiver extends BroadcastReceiver {
    @Override
    @SuppressWarnings("deprecation")
    public void onReceive(Context context, Intent intent) {
        String id = intent.getStringExtra("id");
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (id == null) return;
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirm = intent.getParcelableExtra(Intent.EXTRA_INTENT);
            if (confirm != null) context.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return;
        }
        String problem = null;
        if (status == PackageInstaller.STATUS_FAILURE_ABORTED) problem = "";
        else if (status == PackageInstaller.STATUS_FAILURE_CONFLICT) problem = "У установленной программы другой ключ. Прежняя версия на месте";
        else if (status == PackageInstaller.STATUS_FAILURE_INCOMPATIBLE) problem = "Эта сборка не подходит устройству";
        else if (status == PackageInstaller.STATUS_FAILURE_STORAGE) problem = "Мало места на устройстве";
        else if (status != PackageInstaller.STATUS_SUCCESS) problem = "Android не установил программу. Прежняя версия на месте";
        Jobs.finish(context.getApplicationContext(), id, problem);
    }
}
