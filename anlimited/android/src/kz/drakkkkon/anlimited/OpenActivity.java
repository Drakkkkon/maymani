package kz.drakkkkon.anlimited;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import org.json.JSONObject;

/** Нажатие на иконку в виджете: открыть программу или предложить скачать. */
public class OpenActivity extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        String id = getIntent().getStringExtra("id");
        JSONObject a = id == null ? null : Store.find(this, id);
        if (a != null && !Store.launch(this, a.optString("pkg"))) {
            startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("install", id));
        }
        finish();
    }
}
