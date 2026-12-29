package it.lukeargon.safenight;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import com.google.zxing.client.android.Intents;
import com.journeyapps.barcodescanner.ScanIntentResult;
import com.journeyapps.barcodescanner.ScanOptions;

import org.json.JSONObject;

/** Mostra la schermata salvata in assets/. Calcoli e interfaccia sono lì. */
public class MainActivity extends Activity {
    private static final int SCANSIONE = 1;

    private WebView web;
    private boolean paginaPronta;
    private String daEseguire;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        int fondo = Color.rgb(0x14, 0x17, 0x1B);

        web = new WebView(this);
        web.setBackgroundColor(fondo);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);

        web.addJavascriptInterface(this, "Telefono");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView vista, String url) {
                paginaPronta = true;
                if (daEseguire != null) esegui(daEseguire);
            }
        });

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

    /** Chiamata dalla pagina: apre la fotocamera e, se manca, chiede il permesso. */
    @JavascriptInterface
    public void scansiona() {
        ScanOptions opzioni = new ScanOptions()
                .setDesiredBarcodeFormats(ScanOptions.EAN_13, ScanOptions.EAN_8, ScanOptions.UPC_A)
                .setPrompt("Inquadra il codice a barre. Per uscire torna indietro.")
                .setOrientationLocked(false)
                .setBeepEnabled(false)
                // Senza permesso si torna alla pagina, che spiega come continuare
                .addExtra(Intents.Scan.SHOW_MISSING_CAMERA_PERMISSION_DIALOG, false);
        runOnUiThread(() -> startActivityForResult(opzioni.createScanIntent(this), SCANSIONE));
    }

    @Override
    protected void onActivityResult(int richiesta, int esito, Intent dati) {
        super.onActivityResult(richiesta, esito, dati);
        if (richiesta != SCANSIONE) return;
        String codice = ScanIntentResult.parseActivityResult(esito, dati).getContents();
        if (codice != null) {
            esegui("codiceLetto(" + JSONObject.quote(codice) + ")");
        } else if (dati != null && dati.hasExtra(Intents.Scan.MISSING_CAMERA_PERMISSION)) {
            esegui("senzaFotocamera()");
        }
    }

    /** Durante la scansione Android può chiudere la pagina: in quel caso aspetta che sia ricaricata. */
    private void esegui(String script) {
        daEseguire = paginaPronta ? null : script;
        if (paginaPronta) web.evaluateJavascript(script, null);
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
