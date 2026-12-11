package io.github.stalbin.fehmarnshopping;

import android.app.Activity;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;

import com.android.billingclient.api.AcknowledgePurchaseParams;
import com.android.billingclient.api.BillingClient;
import com.android.billingclient.api.BillingClientStateListener;
import com.android.billingclient.api.BillingFlowParams;
import com.android.billingclient.api.BillingResult;
import com.android.billingclient.api.PendingPurchasesParams;
import com.android.billingclient.api.ProductDetails;
import com.android.billingclient.api.Purchase;
import com.android.billingclient.api.PurchasesUpdatedListener;
import com.android.billingclient.api.QueryProductDetailsParams;
import com.android.billingclient.api.QueryPurchasesParams;

import org.json.JSONObject;

import java.util.Collections;
import java.util.List;
import java.util.function.Consumer;

/**
 * Free for 3 days from installation, then a one-time in-app product ("unlock", 1 EUR in Play Console).
 * Purchases are acknowledged here in the app (Google refunds purchases that are not acknowledged
 * within 3 days). The last known result is kept, so a bought app stays open when the phone is offline.
 */
class Unlock implements PurchasesUpdatedListener {
    static final String PRODUCT = "unlock";
    static final long TRIAL_MS = 3 * 24 * 3600_000L;

    private final Activity act;
    private final Consumer<String> onChange;   // gets stateJson()
    private final SharedPreferences prefs;
    private final long trialEnd;
    private final BillingClient billing;
    private volatile boolean owned, pending, ready;
    private volatile String price = "";
    private volatile ProductDetails product;

    Unlock(Activity act, Consumer<String> onChange) {
        this.act = act;
        this.onChange = onChange;
        prefs = act.getSharedPreferences("unlock", Activity.MODE_PRIVATE);
        owned = prefs.getBoolean("owned", false);
        price = prefs.getString("price", "");
        // counted from the first installation; survives "clear data" (but not uninstalling)
        long installed;
        try {
            installed = act.getPackageManager().getPackageInfo(act.getPackageName(), 0).firstInstallTime;
        } catch (PackageManager.NameNotFoundException e) {
            installed = System.currentTimeMillis();
        }
        trialEnd = installed + TRIAL_MS;
        billing = BillingClient.newBuilder(act)
                .setListener(this)
                .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
                .enableAutoServiceReconnection()
                .build();
        connect();
    }

    private void connect() {
        billing.startConnection(new BillingClientStateListener() {
            @Override
            public void onBillingSetupFinished(BillingResult r) {
                if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) return;
                ready = true;
                loadProduct();
                queryPurchases(false);
            }

            @Override
            public void onBillingServiceDisconnected() {
                ready = false;
            }
        });
    }

    String stateJson() {
        return stateJson(false, false);
    }

    private String stateJson(boolean err, boolean none) {
        try {
            JSONObject o = new JSONObject();
            o.put("trialEnd", trialEnd);
            o.put("owned", owned);
            o.put("pending", pending);
            o.put("price", price);
            if (err) o.put("err", true);
            if (none) o.put("none", true);
            return o.toString();
        } catch (Exception e) {
            return "{}";
        }
    }

    void refresh() {
        if (ready) queryPurchases(false);
    }

    void restore() {
        if (!ready) {
            onChange.accept(stateJson(true, false));
            connect();
            return;
        }
        queryPurchases(true);
    }

    void buy() {
        ProductDetails p = product;
        if (!ready || p == null) {
            onChange.accept(stateJson(true, false));
            if (!ready) connect(); else loadProduct();
            return;
        }
        BillingFlowParams params = BillingFlowParams.newBuilder()
                .setProductDetailsParamsList(Collections.singletonList(
                        BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(p).build()))
                .build();
        BillingResult r = billing.launchBillingFlow(act, params);
        int code = r.getResponseCode();
        if (code == BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED) queryPurchases(false);
        else if (code != BillingClient.BillingResponseCode.OK) onChange.accept(stateJson(true, false));
    }

    void close() {
        billing.endConnection();
    }

    private void loadProduct() {
        QueryProductDetailsParams q = QueryProductDetailsParams.newBuilder()
                .setProductList(Collections.singletonList(QueryProductDetailsParams.Product.newBuilder()
                        .setProductId(PRODUCT).setProductType(BillingClient.ProductType.INAPP).build()))
                .build();
        billing.queryProductDetailsAsync(q, (r, result) -> {
            if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) return;
            List<ProductDetails> list = result.getProductDetailsList();
            if (list.isEmpty()) return;
            product = list.get(0);
            ProductDetails.OneTimePurchaseOfferDetails offer = product.getOneTimePurchaseOfferDetails();
            if (offer != null) {
                price = offer.getFormattedPrice();      // in the buyer's currency, e.g. "1,00 €" or "11,90 kr"
                prefs.edit().putString("price", price).apply();
                onChange.accept(stateJson());
            }
        });
    }

    private void queryPurchases(boolean reportNone) {
        billing.queryPurchasesAsync(
                QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build(),
                (r, list) -> {
                    if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) {
                        if (reportNone) onChange.accept(stateJson(true, false));
                        return;   // keep the last known state
                    }
                    apply(list, true);
                    if (reportNone && !owned && !pending) onChange.accept(stateJson(false, true));
                });
    }

    @Override
    public void onPurchasesUpdated(BillingResult r, List<Purchase> list) {
        int code = r.getResponseCode();
        if (code == BillingClient.BillingResponseCode.OK && list != null) apply(list, false);
        else if (code == BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED) queryPurchases(false);
        else if (code != BillingClient.BillingResponseCode.USER_CANCELED) onChange.accept(stateJson(true, false));
    }

    /** complete: the list holds every purchase of the account, so a missing one means refunded or never bought */
    private void apply(List<Purchase> list, boolean complete) {
        boolean has = false, wait = false;
        for (Purchase p : list) {
            if (!p.getProducts().contains(PRODUCT)) continue;
            if (p.getPurchaseState() == Purchase.PurchaseState.PURCHASED) {
                has = true;
                if (!p.isAcknowledged()) {
                    billing.acknowledgePurchase(
                            AcknowledgePurchaseParams.newBuilder().setPurchaseToken(p.getPurchaseToken()).build(),
                            ack -> { });
                }
            } else if (p.getPurchaseState() == Purchase.PurchaseState.PENDING) {
                wait = true;
            }
        }
        if (complete || has) owned = has;
        pending = !owned && wait;
        prefs.edit().putBoolean("owned", owned).apply();
        onChange.accept(stateJson());
    }
}
