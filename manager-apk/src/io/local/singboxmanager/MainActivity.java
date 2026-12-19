package io.local.singboxmanager;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MainActivity extends Activity {
    private static final String CTL = "/data/adb/singbox-root/singboxctl.sh";
    private static final String PAGE = "https://manager.local/";
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService jobs = Executors.newSingleThreadExecutor();
    private final ExecutorService readers = Executors.newCachedThreadPool();
    private final AtomicBoolean operating = new AtomicBoolean();
    private final AtomicBoolean apiPending = new AtomicBoolean();
    private final List<Button> controls = new ArrayList<>();
    private WebView web;
    private TextView status;
    private volatile String secret;
    private volatile boolean connected;
    private volatile boolean destroyed;
    private boolean pageReady;
    private String state = "disconnected";
    private String stateMessage = "正在读取服务状态…";

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(Color.rgb(15, 23, 35));
        getWindow().setNavigationBarColor(Color.rgb(15, 23, 35));
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(Color.rgb(15, 23, 35));
        layout.setOnApplyWindowInsetsListener((v, insets) -> {
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(
                    android.view.WindowInsets.Type.systemBars() | android.view.WindowInsets.Type.displayCutout());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            } else {
                v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
        TextView title = new TextView(this);
        title.setText("Sing-box 管理");
        title.setTextSize(21);
        title.setTextColor(Color.WHITE);
        title.setPadding(dp(16), dp(12), dp(16), dp(4));
        layout.addView(title);
        TextView community = new TextView(this);
        community.setText("dandan社区版本1.0");
        community.setTextSize(12);
        community.setTextColor(Color.rgb(138, 226, 203));
        community.setPadding(dp(16), 0, dp(16), dp(4));
        layout.addView(community);
        status = new TextView(this);
        status.setTextColor(Color.rgb(157, 178, 198));
        status.setTextSize(12);
        status.setText(stateMessage);
        status.setOnClickListener(v -> showRootHelp());
        status.setPadding(dp(16), 0, dp(16), dp(8));
        layout.addView(status);
        LinearLayout toolbar = new LinearLayout(this);
        toolbar.setPadding(dp(8), 0, dp(8), dp(5));
        addControl(toolbar, "连接", () -> operate("connect"));
        addControl(toolbar, "启动", () -> operate("enable"));
        addControl(toolbar, "停止", () -> new AlertDialog.Builder(this)
            .setTitle("停止 sing-box？")
            .setMessage("会恢复手机直连，并关闭开机自启。下次点击「启动」即可恢复。")
            .setNegativeButton("取消", null)
            .setPositiveButton("停止", (d, w) -> operate("disable")).show());
        addControl(toolbar, "重启", () -> operate("restart"));
        layout.addView(toolbar);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(15, 23, 35));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        web.addJavascriptInterface(new PanelBridge(), "Manager");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return !isPanel(req.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                if (isPanel(req.getUrl()) && "/".equals(req.getUrl().getPath())) {
                    try {
                        WebResourceResponse response = new WebResourceResponse("text/html", "UTF-8", getAssets().open("index.html"));
                        java.util.Map<String, String> headers = new java.util.HashMap<>();
                        headers.put("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'");
                        headers.put("Cache-Control", "no-store");
                        response.setResponseHeaders(headers);
                        return response;
                    } catch (Exception ignored) { }
                }
                return new WebResourceResponse("text/plain", "UTF-8", 403, "Blocked", null,
                    new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (!PAGE.equals(url)) return;
                pageReady = true;
                publishState();
            }
        });
        layout.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(layout);
        web.loadUrl(PAGE);
    }

    private boolean isPanel(Uri url) {
        return "https".equals(url.getScheme()) && "manager.local".equals(url.getHost())
            && (url.getPort() == -1 || url.getPort() == 443);
    }
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void showRootHelp() {
        if (destroyed || isFinishing()) return;
        new AlertDialog.Builder(this).setTitle("允许 root 后再连接")
            .setMessage("Magisk 31.1 起不会自动弹出授权请求。\n\n请打开 Magisk → 超级用户 → 添加/搜索「Sing-box 管理」，允许超级用户权限。若列表没有显示本应用，请检查列表筛选。\n\n完成后回到这里会自动重新连接，也可点击「连接」重试。旧版 Magisk 则在请求窗口点允许。")
            .setNegativeButton("知道了", null)
            .setPositiveButton("打开 Magisk", (d, w) -> {
                android.content.Intent intent = getPackageManager().getLaunchIntentForPackage("com.topjohnwu.magisk");
                if (intent != null) startActivity(intent);
                else new AlertDialog.Builder(this).setMessage("没有找到标准 Magisk 应用，请手动打开你使用的 root 管理器。").setPositiveButton("确定", null).show();
            }).show();
    }
    private void addControl(LinearLayout row, String label, Runnable click) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextSize(13);
        button.setTextColor(Color.rgb(232, 242, 246));
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.rgb(30, 47, 65)));
        button.setAllCaps(false);
        button.setMinWidth(0);
        button.setMinimumWidth(0);
        button.setOnClickListener(v -> click.run());
        row.addView(button, new LinearLayout.LayoutParams(0, dp(44), 1));
        controls.add(button);
    }
    private void setState(String newState, String message) {
        main.post(() -> {
            if (destroyed) return;
            state = newState;
            stateMessage = message;
            status.setText(message);
            for (Button b : controls) b.setEnabled(!"busy".equals(newState));
            publishState();
        });
    }
    private void publishState() {
        if (pageReady && !destroyed) web.evaluateJavascript(
            "window.onServiceState && window.onServiceState(" + JSONObject.quote(state) + "," + JSONObject.quote(stateMessage) + ")", null);
    }

    private static final class CommandResult {
        final int exit;
        final String text;
        CommandResult(int code, String output) { exit = code; text = output; }
    }
    private CommandResult root(String command) throws Exception {
        Process process = new ProcessBuilder("su", "-c", command).redirectErrorStream(true).start();
        Future<String> output = readers.submit(() -> {
            try (InputStream stream = process.getInputStream()) { return readText(stream, 1024 * 1024); }
        });
        try {
            if (!process.waitFor(50, TimeUnit.SECONDS)) {
                process.destroy();
                throw new Exception("root 请求超时。请在 Magisk 中确认已授权本应用，然后点击连接查看状态。");
            }
            CommandResult result = new CommandResult(process.exitValue(), output.get(3, TimeUnit.SECONDS));
            if (result.exit == 13) main.post(() -> showRootHelp());
            return result;
        } finally {
            if (process.isAlive()) process.destroy();
            output.cancel(true);
        }
    }
    private static String readText(InputStream stream, int limit) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = stream.read(buf)) != -1) {
            if (out.size() + n > limit) throw new Exception("返回数据过大");
            out.write(buf, 0, n);
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }
    private void loadCredentials() throws Exception {
        CommandResult result = root("cat /data/adb/singbox-root/config.json");
        if (result.exit != 0) throw new Exception("无法读取管理配置，请在 Magisk 中允许「Sing-box 管理」使用 root。");
        JSONObject config;
        try { config = new JSONObject(result.text).getJSONObject("experimental").getJSONObject("clash_api"); }
        catch (Exception ignored) { throw new Exception("管理配置格式不兼容，未读取到 Clash API 设置。"); }
        if (!"127.0.0.1:9090".equals(config.optString("external_controller")))
            throw new Exception("目前只支持手机本机 127.0.0.1:9090 管理接口。");
        secret = config.optString("secret", "");
    }
    private void operate(String action) {
        if (!operating.compareAndSet(false, true)) return;
        connected = false;
        setState("busy", "connect".equals(action) ? "正在请求 root 并连接…" : "正在执行，请稍候…");
        jobs.execute(() -> {
            try {
                if (!"connect".equals(action)) {
                    String command;
                    if ("enable".equals(action)) command = CTL + " enable";
                    else if ("disable".equals(action)) command = CTL + " disable";
                    else if ("restart".equals(action)) command = CTL + " stop && " + CTL + " enable";
                    else throw new Exception("不支持的操作");
                    CommandResult result = root(command);
                    if (result.exit != 0) throw new Exception("服务操作未成功，请检查 root 授权或核心日志（退出码 " + result.exit + "）。");
                }
                CommandResult statusResult = root(CTL + " status");
                if (statusResult.exit != 0) {
                    String detail = statusResult.text.trim();
                    if ("stopped".equals(detail)) {
                        setState("disconnected", "服务未运行，点击「启动」即可运行。");
                    } else {
                        if (detail.length() > 160) detail = detail.substring(0, 160);
                        setState("disconnected", "无法通过 root 查询状态（" + statusResult.exit + "），请检查 Magisk 授权。" + detail);
                    }
                    return;
                }
                loadCredentials();
                api("GET", "/version", null);
                connected = true;
                setState("connected", "服务运行中 · 本机面板已连接");
            } catch (Exception e) {
                secret = null;
                setState("disconnected", safeError(e));
            } finally { operating.set(false); }
        });
    }
    private JSONObject api(String method, String path, JSONObject body) throws Exception {
        if (secret == null) throw new Exception("请先点击顶部「连接」授权 root。");
        HttpURLConnection connection = (HttpURLConnection) new URL("http://127.0.0.1:9090" + path).openConnection(Proxy.NO_PROXY);
        connection.setConnectTimeout(4000);
        connection.setReadTimeout(path.contains("/delay") ? 7000 : 5000);
        connection.setInstanceFollowRedirects(false);
        connection.setRequestMethod(method);
        if (!secret.isEmpty()) connection.setRequestProperty("Authorization", "Bearer " + secret);
        try {
            if (body != null) {
                byte[] data = body.toString().getBytes(StandardCharsets.UTF_8);
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "application/json");
                connection.setFixedLengthStreamingMode(data.length);
                try (java.io.OutputStream out = connection.getOutputStream()) { out.write(data); }
            }
            int code = connection.getResponseCode();
            if (code < 200 || code > 299) throw new Exception("管理接口 HTTP " + code + (code == 401 ? "，请重新连接以更新认证。" : ""));
            if (code == 204) return new JSONObject();
            try (InputStream stream = connection.getInputStream()) {
                String text = readText(stream, 8 * 1024 * 1024);
                return text.trim().isEmpty() ? new JSONObject() : new JSONObject(text);
            }
        } finally { connection.disconnect(); }
    }
    private String safeError(Exception e) {
        if (e instanceof java.net.ConnectException) return "核心管理接口未响应，请点击「连接」检查或「启动」服务。";
        if (e instanceof java.net.SocketTimeoutException) return "管理接口响应超时，请稍后刷新。";
        if (e instanceof org.json.JSONException) return "面板收到的数据格式不兼容。";
        String text = e.getMessage();
        if (text == null) return "操作失败，请重试。";
        if (secret != null && !secret.isEmpty()) text = text.replace(secret, "[已隐藏]");
        return text.length() > 200 ? text.substring(0, 200) : text;
    }
    private final class PanelBridge {
        @JavascriptInterface public void request(String id, String action, String arg) {
            if (id == null || id.length() > 80) return;
            if (!connected || operating.get()) { deliver(id, false, null, "请先连接正在运行的服务。"); return; }
            if (!apiPending.compareAndSet(false, true)) { deliver(id, false, null, "上个请求正在处理，请稍候。"); return; }
            jobs.execute(() -> {
                try {
                    JSONObject data;
                    if ("snapshot".equals(action)) {
                        data = new JSONObject();
                        data.put("version", api("GET", "/version", null));
                        data.put("proxies", api("GET", "/proxies", null));
                        data.put("connections", api("GET", "/connections", null));
                        data.put("config", api("GET", "/configs", null));
                    } else if ("select".equals(action)) {
                        JSONObject input = new JSONObject(arg);
                        String group = input.getString("group"), name = input.getString("name");
                        JSONObject groupData = api("GET", "/proxies", null).getJSONObject("proxies").optJSONObject(group);
                        if (groupData == null || !"Selector".equalsIgnoreCase(groupData.optString("type"))) throw new Exception("这个组不支持手动切换。");
                        JSONArray members = groupData.optJSONArray("all");
                        boolean found = false;
                        if (members != null) for (int i = 0; i < members.length(); i++) if (name.equals(members.optString(i))) found = true;
                        if (!found) throw new Exception("节点不属于所选分组，请刷新列表。");
                        data = api("PUT", "/proxies/" + Uri.encode(group), new JSONObject().put("name", name));
                    } else if ("mode".equals(action)) {
                        if (!"rule".equals(arg) && !"global".equals(arg) && !"direct".equals(arg)) throw new Exception("无效的运行模式。");
                        data = api("PATCH", "/configs", new JSONObject().put("mode", arg));
                    } else if ("delay".equals(action)) {
                        if (arg == null || arg.length() > 512 || !api("GET", "/proxies", null).getJSONObject("proxies").has(arg)) throw new Exception("节点不存在。");
                        data = api("GET", "/proxies/" + Uri.encode(arg) + "/delay?timeout=5000&url=" + Uri.encode("https://www.gstatic.com/generate_204"), null);
                    } else throw new Exception("不支持的面板操作。");
                    deliver(id, true, data, null);
                } catch (Exception e) { deliver(id, false, null, safeError(e)); }
                finally { apiPending.set(false); }
            });
        }
    }
    private void deliver(String id, boolean ok, JSONObject data, String error) {
        main.post(() -> {
            if (destroyed || !pageReady) return;
            try {
                JSONObject result = new JSONObject().put("ok", ok);
                if (ok) result.put("data", data); else result.put("error", error);
                web.evaluateJavascript("window.onNativeResult && window.onNativeResult(" + JSONObject.quote(id) + "," + result.toString() + ")", null);
            } catch (Exception ignored) { }
        });
    }
    @Override protected void onResume() {
        super.onResume();
        if (web != null) {
            web.onResume();
            operate("connect");
        }
    }
    @Override protected void onPause() { if (web != null) web.onPause(); super.onPause(); }
    @Override protected void onDestroy() {
        destroyed = true;
        connected = false;
        secret = null;
        if (web != null) { web.removeJavascriptInterface("Manager"); web.destroy(); }
        jobs.shutdownNow();
        readers.shutdownNow();
        super.onDestroy();
    }
}
