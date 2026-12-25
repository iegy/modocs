package net.iegy.modocs;

import android.Manifest;
import android.app.LocaleManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.LocaleList;
import android.provider.DocumentsContract;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.util.Log;
import android.view.HapticFeedbackConstants;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.FileProvider;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.webkit.WebViewAssetLoader;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.libreoffice.androidapp.BuildConfig;
import org.libreoffice.androidlib.LOActivity;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * The home of MoDocs on the phone. The screens are the pages in assets/phone; this class gives them
 * the phone's files. Pages are served from inside the application. Nothing leaves the phone, except to the one
 * device on the same Wi-Fi that the person lets into a Mo Drop room.
 */
public class HomeActivity extends AppCompatActivity {
    private static final String TAG = "MoDocs", HOST = "appassets.androidplatform.net", START = "https://" + HOST + "/assets/phone/index.html";
    private static final int PICK = 1, STORAGE = 2, CAMERA = 3, STUDIO = 4, FOLDER = 5, MOST = 2000;
    private static final List<String> OFFICE = Arrays.asList("docx", "doc", "odt", "rtf", "xlsx", "xls", "ods", "csv", "pptx", "ppt", "odp", "dotx", "xltx", "potx", "ppsx", "ott", "ots", "otp", "xlsm", "docm", "pptm");

    private final ExecutorService work = Executors.newSingleThreadExecutor();
    /** Files the pages may read, by number. The pages never name a path or an address of their own. */
    private final List<Uri> shown = new ArrayList<>();
    private final Map<Integer, Saving> savings = new HashMap<>();
    private final List<Uri> given = new ArrayList<>();
    /** The files this application wrote since it started: the only ones it may write again. */
    private final List<Uri> made = Collections.synchronizedList(new ArrayList<>());
    private WebView web;
    private FrameLayout root;
    private int picking = -1, tickets;
    private boolean remember, left;
    private int converting = -1;
    private File converted;
    private Uri photo;
    private ValueCallback<Uri[]> chooser;
    private CountDownLatch storage;
    private volatile DropRoom room;

    private static class Saving { Uri uri; File file; OutputStream stream; String name; File draft; }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        setContentView(root);
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        ViewCompat.setOnApplyWindowInsetsListener(root, (view, insets) -> {
            Insets edge = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout() | WindowInsetsCompat.Type.ime());
            view.setPadding(edge.left, edge.top, edge.right, edge.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                web.evaluateJavascript("window.phoneBack ? phoneBack() : false", handled -> { if (!"true".equals(handled)) moveTaskToBack(true); });
            }
        });
        if (state == null) receive(getIntent());
        begin();
    }

    private void begin() {
        final WebViewAssetLoader assets = new WebViewAssetLoader.Builder().addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this)).build();
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setTextZoom(100);
        web.addJavascriptInterface(new Phone(), "MoDocsPhone");
        // TMO Studio chooses its files and asks its questions the way a page in a browser does.
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> answer, FileChooserParams wanted) {
                if (chooser != null) chooser.onReceiveValue(null);
                chooser = answer;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, wanted.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                boolean pictures = wanted.getAcceptTypes().length > 0;
                for (String type : wanted.getAcceptTypes()) pictures &= type.startsWith("image/");
                if (pictures) intent.setType("image/*");
                try { startActivityForResult(intent, STUDIO); return true; } catch (ActivityNotFoundException e) { chooser = null; return false; }
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri address = request.getUrl();
                if (!HOST.equals(address.getHost())) return null;
                WebResourceResponse found = null;
                if (address.getPath() != null && address.getPath().startsWith("/file/")) found = file(address);
                else found = assets.shouldInterceptRequest(address);
                // Without an answer here the request would leave the phone.
                return found != null && found.getData() != null ? found : new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null, new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (HOST.equals(request.getUrl().getHost())) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl())); } catch (ActivityNotFoundException e) { Log.w(TAG, "No browser", e); }
                return true;
            }

            @Override
            public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                // The phone took the memory back. Start the pages again instead of closing.
                root.removeAllViews();
                view.destroy();
                begin();
                return true;
            }
        });
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.loadUrl(START);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        receive(intent);
        web.evaluateJavascript("window.phoneOpen && phoneOpen()", null);
    }

    @Override
    protected void onResume() {
        super.onResume();
        finishConversion();
        web.evaluateJavascript("window.phoneShown && phoneShown()", null);
    }

    @Override
    protected void onDestroy() {
        leaveRoom();
        work.shutdown();
        web.destroy();
        super.onDestroy();
    }

    @SuppressWarnings("deprecation")
    private void receive(Intent intent) {
        if (intent == null || intent.getAction() == null) return;
        given.clear();
        switch (intent.getAction()) {
            case Intent.ACTION_VIEW: if (intent.getData() != null) given.add(intent.getData()); break;
            case Intent.ACTION_SEND: Uri one = intent.getParcelableExtra(Intent.EXTRA_STREAM); if (one != null) given.add(one); break;
            case Intent.ACTION_SEND_MULTIPLE: List<Uri> many = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM); if (many != null) given.addAll(many); break;
            default:
        }
        // Only documents another application shares; never a path inside this one.
        for (int i = given.size() - 1; i >= 0; i--) if (!ContentResolver.SCHEME_CONTENT.equals(given.get(i).getScheme())) given.remove(i);
    }

    // What the pages can ask for ------------------------------------------------

    private class Phone {
        @JavascriptInterface
        public void vibrate(final int time) {
            runOnUiThread(() -> web.performHapticFeedback(time >= 15 ? HapticFeedbackConstants.LONG_PRESS : HapticFeedbackConstants.CLOCK_TICK));
        }

        @JavascriptInterface
        public void call(final int id, final String action, final String text) {
            work.execute(() -> {
                try {
                    Object value = answer(id, action, new JSONObject(text));
                    if (value != this) reply(id, value, null);
                } catch (Exception e) {
                    Log.w(TAG, action, e);
                    reply(id, null, action + ": " + e.getClass().getSimpleName());
                }
            });
        }

        /** The value to send back, or this object when the answer comes later. */
        private Object answer(int id, String action, JSONObject args) throws Exception {
            switch (action) {
                case "pick": pick(id, args); return this;
                case "folder": folder(id); return this;
                case "camera": camera(id); return this;
                case "saveStart": return saveStart(args.getString("name"), args.optString("folder"));
                case "saveAgain": return saveAgain(Uri.parse(args.getString("uri")));
                case "savePart": savings.get(args.getInt("ticket")).stream.write(Base64.decode(args.getString("data"), Base64.DEFAULT)); return true;
                case "saveEnd": return saveEnd(args.getInt("ticket"));
                case "open": open(Uri.parse(args.getString("uri"))); return true;
                case "convert": convert(id, Uri.parse(args.getString("uri")), args.getString("format"), args.getString("name")); return this;
                case "share": share(args.getJSONArray("uris")); return true;
                case "create": return create(args.getString("kind"), args.getString("name"));
                case "version": return JSONObject.quote(BuildConfig.VERSION_NAME + " (" + BuildConfig.VERSION_CODE + ")");
                case "recent": return recent();
                case "forget": keep(args.getString("uri"), null); return true;
                case "given": { JSONArray files = new JSONArray(); for (Uri uri : new ArrayList<>(given)) files.put(describe(uri)); given.clear(); return files; }
                case "addresses": return addresses();
                case "roomStart": return startRoom(args.getString("host"), args.getString("pem"));
                case "room": return room == null || room.closed() ? new JSONObject().put("closed", true) : room.status();
                case "roomOffer": offer(Uri.parse(args.getString("uri"))); return true;
                case "roomAllow": room.allow(args.getString("id"), args.getBoolean("yes")); return true;
                case "roomWithdraw": room.withdraw(args.getString("id")); return true;
                case "roomStop": leaveRoom(); return true;
                case "look": look(args.getBoolean("dark"), args.getString("lang"), args.getString("back")); return true;
                default: throw new IllegalArgumentException(action);
            }
        }
    }

    private void reply(int id, Object value, String failure) {
        String script = "fromPhone(" + id + "," + (value == null ? "null" : value.toString()) + "," + (failure == null ? "null" : JSONObject.quote(failure)) + ")";
        runOnUiThread(() -> web.evaluateJavascript(script, null));
    }

    private JSONObject describe(Uri uri) throws JSONException {
        String name = null;
        long size = 0;
        try (Cursor row = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}, null, null, null)) {
            if (row != null && row.moveToFirst()) { name = row.getString(0); size = row.isNull(1) ? 0 : row.getLong(1); }
        }
        if (name == null) name = uri.getLastPathSegment();
        if (extension(name).isEmpty()) {
            String type = MimeTypeMap.getSingleton().getExtensionFromMimeType(getContentResolver().getType(uri));
            if (type != null) name += "." + type;
        }
        int place;
        synchronized (shown) { place = shown.indexOf(uri); if (place < 0) { shown.add(uri); place = shown.size() - 1; } }
        return new JSONObject().put("name", name).put("size", size).put("uri", uri.toString()).put("url", "/file/" + place);
    }

    private WebResourceResponse file(Uri address) {
        try {
            Uri uri;
            synchronized (shown) { uri = shown.get(Integer.parseInt(address.getLastPathSegment())); }
            InputStream stream = getContentResolver().openInputStream(uri);
            return new WebResourceResponse("application/octet-stream", null, stream);
        } catch (Exception e) {
            Log.w(TAG, "A file is no longer available", e);
            return null;
        }
    }

    private static String extension(String name) {
        int dot = name == null ? -1 : name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
    }

    private static String type(String name) {
        String type = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension(name));
        return type == null ? "application/octet-stream" : type;
    }

    // Choosing ------------------------------------------------------------------

    private void pick(int id, JSONObject args) throws JSONException {
        LinkedHashSet<String> types = new LinkedHashSet<>();
        JSONArray accept = args.optJSONArray("accept");
        boolean sure = accept != null && accept.length() > 0;
        // Only types every phone names correctly narrow the list. For the others the pages check the name.
        for (int i = 0; sure && i < accept.length(); i++) {
            String type = MimeTypeMap.getSingleton().getMimeTypeFromExtension(accept.getString(i).replace(".", ""));
            if (type != null && (type.equals("application/pdf") || type.startsWith("image/"))) types.add(type); else sure = false;
        }
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, args.optBoolean("many"));
        if (sure) intent.putExtra(Intent.EXTRA_MIME_TYPES, types.toArray(new String[0]));
        runOnUiThread(() -> {
            if (picking >= 0) reply(picking, null, "replaced");
            picking = id;
            remember = args.optBoolean("any");
            try { startActivityForResult(intent, PICK); } catch (ActivityNotFoundException e) { picking = -1; reply(id, null, "pick: no file chooser"); }
        });
    }

    /** A whole folder, chosen by the person in the system's own screen. */
    private void folder(int id) {
        runOnUiThread(() -> {
            if (picking >= 0) reply(picking, null, "replaced");
            picking = id;
            try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), FOLDER); } catch (ActivityNotFoundException e) { picking = -1; reply(id, null, "folder: no chooser"); }
        });
    }

    private void walk(Uri tree, String document, String path, JSONArray files) throws JSONException {
        List<String[]> inside = new ArrayList<>();
        String[] wanted = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE};
        try (Cursor row = getContentResolver().query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, document), wanted, null, null, null)) {
            while (row != null && row.moveToNext()) inside.add(new String[]{row.getString(0), row.getString(1), row.getString(2)});
        }
        for (String[] item : inside) {
            if (files.length() >= MOST) return;
            if (DocumentsContract.Document.MIME_TYPE_DIR.equals(item[2])) walk(tree, item[0], path + item[1] + "/", files);
            else files.put(describe(DocumentsContract.buildDocumentUriUsingTree(tree, item[0])).put("path", path + item[1]));
        }
    }

    /** The phone's own camera application takes the picture, so this application needs no camera permission. */
    private void camera(int id) throws IOException {
        File folder = new File(getCacheDir(), "camera");
        if (!folder.isDirectory() && !folder.mkdirs()) throw new IOException("No place for the picture");
        Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", File.createTempFile("page-", ".jpg", folder));
        Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, uri).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        intent.setClipData(ClipData.newRawUri("", uri));
        runOnUiThread(() -> {
            if (picking >= 0) reply(picking, null, "replaced");
            picking = id;
            photo = uri;
            try { startActivityForResult(intent, CAMERA); } catch (ActivityNotFoundException e) { picking = -1; reply(id, null, "camera: none"); }
        });
    }

    @Override
    public void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == CAMERA && picking >= 0) {
            final int id = picking;
            picking = -1;
            work.execute(() -> {
                JSONArray files = new JSONArray();
                try { if (result == RESULT_OK) files.put(describe(photo)); } catch (JSONException e) { Log.w(TAG, "No picture", e); }
                reply(id, files, null);
            });
            return;
        }
        final List<Uri> uris = new ArrayList<>();
        if (result == RESULT_OK && data != null) {
            if (data.getClipData() != null) for (int i = 0; i < data.getClipData().getItemCount(); i++) uris.add(data.getClipData().getItemAt(i).getUri());
            else if (data.getData() != null) uris.add(data.getData());
        }
        if (request == STUDIO && chooser != null) {
            chooser.onReceiveValue(uris.isEmpty() ? null : uris.toArray(new Uri[0]));
            chooser = null;
            return;
        }
        if (request != PICK && request != FOLDER || picking < 0) return;
        final int id = picking;
        picking = -1;
        if (request == FOLDER) {
            work.execute(() -> {
                try {
                    if (uris.isEmpty()) { reply(id, new JSONObject().put("files", new JSONArray()), null); return; }
                    Uri tree = uris.get(0);
                    String top = DocumentsContract.getTreeDocumentId(tree);
                    JSONArray files = new JSONArray();
                    walk(tree, top, "", files);
                    reply(id, new JSONObject().put("name", describe(DocumentsContract.buildDocumentUriUsingTree(tree, top)).getString("name")).put("files", files).put("cut", files.length() >= MOST), null);
                } catch (Exception e) { Log.w(TAG, "A folder cannot be read", e); reply(id, null, "folder: " + e.getClass().getSimpleName()); }
            });
            return;
        }
        final int rights = data == null ? 0 : data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        final boolean keeps = remember;
        work.execute(() -> {
            JSONArray files = new JSONArray();
            for (Uri uri : uris) {
                try {
                    JSONObject file = describe(uri);
                    if (keeps) {
                        // Without this the file could not be opened again from the list of recent files.
                        try { getContentResolver().takePersistableUriPermission(uri, rights); keep(uri.toString(), file.getString("name")); } catch (SecurityException e) { Log.i(TAG, "This file opens once only"); }
                    }
                    files.put(file);
                } catch (Exception e) { Log.w(TAG, "A chosen file cannot be read", e); }
            }
            reply(id, files, null);
        });
    }

    // Saving: new files only, in Downloads/MoDocs --------------------------------

    private JSONObject saveStart(String name, String folder) throws Exception {
        Saving saving = place(Environment.DIRECTORY_DOWNLOADS, folder, name);
        savings.put(++tickets, saving);
        return new JSONObject().put("ticket", tickets);
    }

    private Saving place(String shelf, String folder, String name) throws Exception {
        Saving saving = new Saving();
        saving.name = name.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_");
        String inside = "MoDocs" + (folder == null || folder.isEmpty() ? "" : "/" + folder.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]|^\\.+", "_"));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentValues row = new ContentValues();
            row.put(MediaStore.MediaColumns.DISPLAY_NAME, saving.name);
            row.put(MediaStore.MediaColumns.MIME_TYPE, type(saving.name));
            row.put(MediaStore.MediaColumns.RELATIVE_PATH, shelf + "/" + inside);
            row.put(MediaStore.MediaColumns.IS_PENDING, 1);
            Uri shelfUri = shelf.equals(Environment.DIRECTORY_DOWNLOADS) ? MediaStore.Downloads.EXTERNAL_CONTENT_URI : MediaStore.Files.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
            saving.uri = getContentResolver().insert(shelfUri, row);
            if (saving.uri == null) throw new IOException("No place to save");
            saving.stream = getContentResolver().openOutputStream(saving.uri);
        } else {
            if (checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
                storage = new CountDownLatch(1);
                runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, STORAGE));
                storage.await(2, TimeUnit.MINUTES);
            }
            File home = new File(Environment.getExternalStoragePublicDirectory(shelf), inside);
            if (!home.isDirectory() && !home.mkdirs()) throw new IOException("No place to save");
            int dot = saving.name.lastIndexOf('.');
            String stem = dot > 0 ? saving.name.substring(0, dot) : saving.name, tail = dot > 0 ? saving.name.substring(dot) : "";
            saving.file = new File(home, saving.name);
            for (int n = 1; !saving.file.createNewFile(); n++) saving.file = new File(home, stem + " (" + n + ")" + tail);
            saving.name = saving.file.getName();
            saving.stream = new FileOutputStream(saving.file);
        }
        return saving;
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] names, int[] results) {
        super.onRequestPermissionsResult(request, names, results);
        if (request == STORAGE && storage != null) storage.countDown();
    }

    private JSONObject saveEnd(int ticket) throws Exception { return finish(savings.remove(ticket)); }

    /** The new contents wait beside the file until they are complete. */
    private JSONObject saveAgain(Uri uri) throws Exception {
        if (!made.contains(uri)) throw new SecurityException("Not a file of this application");
        Saving saving = new Saving();
        saving.uri = uri;
        saving.draft = File.createTempFile("save-", ".part", getCacheDir());
        saving.stream = new FileOutputStream(saving.draft);
        savings.put(++tickets, saving);
        return new JSONObject().put("ticket", tickets);
    }

    private JSONObject finish(Saving saving) throws Exception {
        saving.stream.close();
        if (saving.draft != null) {
            try (InputStream in = new FileInputStream(saving.draft); OutputStream out = getContentResolver().openOutputStream(saving.uri, "wt")) {
                byte[] part = new byte[262144];
                for (int n; (n = in.read(part)) > 0; ) out.write(part, 0, n);
            } finally { saving.draft.delete(); }
            return describe(saving.uri);
        }
        if (saving.file != null) saving.uri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", saving.file);
        else { ContentValues row = new ContentValues(); row.put(MediaStore.MediaColumns.IS_PENDING, 0); getContentResolver().update(saving.uri, row, null, null); }
        made.add(saving.uri);
        return describe(saving.uri);
    }

    // Opening, sharing and new documents ------------------------------------------

    private void open(Uri uri) throws JSONException {
        String name = describe(uri).getString("name");
        boolean office = OFFICE.contains(extension(name));
        Intent intent = new Intent(office ? Intent.ACTION_EDIT : Intent.ACTION_VIEW).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        if (office) { intent.setData(uri).setClass(this, LOActivity.class); keep(uri.toString(), name); } else intent.setDataAndType(uri, type(name));
        startActivity(intent);
    }

    /** The document engine opens the file, writes the new kind and closes. Its answer is the file itself. */
    private void convert(int id, Uri uri, String format, String name) throws IOException {
        if (!format.matches("[a-z]{3,4}")) throw new IllegalArgumentException(format);
        File folder = new File(getCacheDir(), "converted/" + System.nanoTime());
        if (!folder.mkdirs()) throw new IOException("No place for the new file");
        File target = new File(folder, name.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_"));
        Intent intent = new Intent(Intent.ACTION_VIEW, uri).setClass(this, LOActivity.class).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                .putExtra(LOActivity.CONVERT_TO, format).putExtra(LOActivity.CONVERT_FILE, target.getPath());
        runOnUiThread(() -> {
            // A file chosen long ago can be out of reach by now. That is an answer, not a crash.
            try { startActivity(intent); converting = id; converted = target; left = false; } catch (SecurityException e) { reply(id, null, "convert: no access"); }
        });
    }

    @Override
    protected void onStop() {
        super.onStop();
        left = true;
    }

    private void finishConversion() {
        if (converting < 0 || !left) return;
        final int id = converting;
        final File file = converted;
        converting = -1;
        work.execute(() -> {
            try {
                if (!file.isFile()) throw new IOException("not converted");
                reply(id, describe(FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", file)), null);
            } catch (Exception e) { reply(id, null, "convert: " + e.getMessage()); }
        });
    }

    private void share(JSONArray list) throws JSONException {
        ArrayList<Uri> uris = new ArrayList<>();
        for (int i = 0; i < list.length(); i++) uris.add(Uri.parse(list.getString(i)));
        if (uris.isEmpty()) return;
        Intent intent = new Intent(uris.size() == 1 ? Intent.ACTION_SEND : Intent.ACTION_SEND_MULTIPLE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        String type = null;
        ClipData clip = null;
        for (Uri uri : uris) {
            String own = type(describe(uri).getString("name"));
            type = type == null || type.equals(own) ? own : "*/*";
            if (clip == null) clip = ClipData.newRawUri("", uri); else clip.addItem(new ClipData.Item(uri));
        }
        intent.setType(type).setClipData(clip);
        if (uris.size() == 1) intent.putExtra(Intent.EXTRA_STREAM, uris.get(0)); else intent.putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris);
        startActivity(Intent.createChooser(intent, null));
    }

    private JSONObject create(String kind, String name) throws Exception {
        if (!Arrays.asList("docx", "xlsx", "pptx").contains(kind)) throw new IllegalArgumentException(kind);
        Saving saving = place(Environment.DIRECTORY_DOCUMENTS, "", name + "." + kind);
        try (InputStream blank = getAssets().open("templates/untitled." + kind)) {
            byte[] part = new byte[8192];
            for (int n; (n = blank.read(part)) > 0; ) saving.stream.write(part, 0, n);
        }
        JSONObject file = finish(saving);
        open(saving.uri);
        return file;
    }

    // Mo Drop: a private room on this phone for one browser on the same Wi-Fi --------------

    /** Private addresses of Wi-Fi, this phone's own hotspot and cables. The mobile network's address is never offered. */
    private JSONArray addresses() throws IOException {
        List<String> found = new ArrayList<>();
        for (NetworkInterface way : Collections.list(NetworkInterface.getNetworkInterfaces())) {
            if (!way.isUp() || way.isLoopback() || way.getName().matches("(rmnet|ccmni|pdp|ppp|tun|dummy|v4-|clat).*")) continue;
            for (InetAddress address : Collections.list(way.getInetAddresses())) if (address instanceof Inet4Address && address.isSiteLocalAddress()) found.add(way.getName().startsWith("wlan") ? 0 : found.size(), address.getHostAddress());
        }
        return new JSONArray(found);
    }

    private JSONObject startRoom(String host, String pem) throws Exception {
        leaveRoom();
        boolean own = false;
        JSONArray known = addresses();
        for (int i = 0; i < known.length(); i++) own |= known.getString(i).equals(host);
        if (!own) throw new IOException("Not an address of this phone");
        room = new DropRoom(host, pem, new File(getCacheDir(), "room-" + System.nanoTime()), new DropRoom.Phone() {
            @Override
            public InputStream page(String name) throws IOException { return getAssets().open("phone/drop/" + name); }

            @Override
            public JSONObject keep(File file, String name, String sha256) throws Exception {
                Saving saving = place(Environment.DIRECTORY_DOWNLOADS, "Mo Drop", name);
                MessageDigest hash = MessageDigest.getInstance("SHA-256");
                try (InputStream in = new FileInputStream(file)) {
                    byte[] part = new byte[262144];
                    for (int n; (n = in.read(part)) > 0; ) { saving.stream.write(part, 0, n); hash.update(part, 0, n); }
                }
                StringBuilder found = new StringBuilder();
                for (byte b : hash.digest()) found.append(String.format(Locale.ROOT, "%02x", b));
                if (!found.toString().equals(sha256)) {
                    saving.stream.close();
                    if (saving.file != null) saving.file.delete(); else getContentResolver().delete(saving.uri, null, null);
                    throw new IOException("The file changed while it was being kept");
                }
                return finish(saving).put("size", file.length());
            }
        });
        // A phone that sleeps also drops its connections.
        runOnUiThread(() -> getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON));
        return room.status();
    }

    private void offer(Uri uri) throws Exception {
        final ContentResolver files = getContentResolver();
        room.offer(describe(uri).getString("name"), new DropRoom.Source() {
            @Override
            public InputStream open() throws IOException {
                InputStream stream = files.openInputStream(uri);
                if (stream == null) throw new IOException("The file is gone");
                return stream;
            }

            @Override
            public String stamp() throws IOException {
                try (Cursor row = files.query(uri, null, null, null, null)) {
                    if (row == null || !row.moveToFirst()) throw new IOException("The file is gone");
                    StringBuilder stamp = new StringBuilder();
                    for (String name : new String[]{OpenableColumns.SIZE, DocumentsContract.Document.COLUMN_LAST_MODIFIED, MediaStore.MediaColumns.DATE_MODIFIED}) { int column = row.getColumnIndex(name); if (column >= 0) stamp.append(row.getString(column)).append('/'); }
                    return stamp.toString();
                }
            }
        });
    }

    private void leaveRoom() {
        final DropRoom old = room;
        room = null;
        if (old == null) return;
        // Saying goodbye to a guest uses the network, which Android does not allow on the screen's thread.
        new Thread(old::close).start();
        runOnUiThread(() -> getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON));
    }

    // Recent files --------------------------------------------------------------

    private SharedPreferences notes() { return getSharedPreferences("home", MODE_PRIVATE); }

    /** Puts a file first in the list, or takes it out when it has no name. */
    private synchronized void keep(String uri, String name) throws JSONException {
        JSONArray old = new JSONArray(notes().getString("recent", "[]")), now = new JSONArray();
        if (name != null) now.put(new JSONObject().put("uri", uri).put("name", name));
        for (int i = 0; i < old.length() && now.length() < 20; i++) if (!uri.equals(old.getJSONObject(i).getString("uri"))) now.put(old.getJSONObject(i));
        notes().edit().putString("recent", now.toString()).apply();
    }

    private JSONArray recent() throws JSONException {
        JSONArray list = new JSONArray(notes().getString("recent", "[]")), found = new JSONArray();
        for (int i = 0; i < list.length(); i++) {
            Uri uri = Uri.parse(list.getJSONObject(i).getString("uri"));
            try (Cursor row = getContentResolver().query(uri, null, null, null, null)) { if (row != null && row.moveToFirst()) found.put(describe(uri)); } catch (Exception e) { Log.i(TAG, "A recent file is gone"); }
        }
        return found;
    }

    private void look(boolean dark, String language, String back) {
        runOnUiThread(() -> {
            root.setBackgroundColor(Color.parseColor(back));
            WindowInsetsControllerCompat bars = WindowCompat.getInsetsController(getWindow(), root);
            bars.setAppearanceLightStatusBars(!dark);
            bars.setAppearanceLightNavigationBars(!dark);
            // The document editor follows the same brightness and language as these pages.
            getSharedPreferences(LOActivity.EXPLORER_PREFS_KEY, MODE_PRIVATE).edit().putInt(LOActivity.NIGHT_MODE_KEY, dark ? 2 : 1).apply();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                LocaleManager manager = getSystemService(LocaleManager.class);
                LocaleList wanted = LocaleList.forLanguageTags(language);
                if (!wanted.equals(manager.getApplicationLocales())) manager.setApplicationLocales(wanted);
            }
        });
    }
}
