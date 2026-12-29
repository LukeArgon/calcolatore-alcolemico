package it.lukeargon.safenight;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowInsets;
import android.webkit.WebView;
import android.widget.FrameLayout;

/** Mostra la schermata salvata in assets/. Calcoli e interfaccia sono lì. */
public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        int fondo = Color.rgb(0x14, 0x17, 0x1B);

        web = new WebView(this);
        web.setBackgroundColor(fondo);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);

        FrameLayout cornice = new FrameLayout(this);
        cornice.setBackgroundColor(fondo);
        cornice.addView(web);
        cornice.setOnApplyWindowInsetsListener((vista, insets) -> {
            // Da Android 15 l'app occupa tutto lo schermo: lascia libere barre, fotocamera e tastiera
            if (Build.VERSION.SDK_INT >= 30) {
                Insets bordi = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                vista.setPadding(bordi.left, bordi.top, bordi.right, bordi.bottom);
                return WindowInsets.CONSUMED;
            }
            vista.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        setContentView(cornice);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("indietro()", chiuso -> {
            if (!"true".equals(chiuso)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
