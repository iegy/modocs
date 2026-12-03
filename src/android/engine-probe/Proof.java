package net.iegy.modocs.engineproof;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.os.Bundle;
import android.os.Process;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.util.Log;
import java.io.File;
import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Proof extends Instrumentation {
    private static final String TAG = "MoDocsProof";
    private static native void roundtrip(String data, String cache, String apk, AssetManager assets,
                                         String input, String output);

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        start();
    }

    private static void unpack(AssetManager assets, String path, File target) throws IOException {
        String[] children = assets.list(path);
        if (children != null && children.length > 0) {
            if (!target.isDirectory() && !target.mkdirs()) throw new IOException(target.toString());
            for (String name : children) unpack(assets, path + "/" + name, new File(target, name));
            return;
        }
        try (InputStream in = assets.open(path); FileOutputStream out = new FileOutputStream(target)) {
            byte[] buffer = new byte[65536];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
        }
    }

    private static void checkOffline(Context context) throws Exception {
        if (context.checkSelfPermission(android.Manifest.permission.INTERNET) == PackageManager.PERMISSION_GRANTED)
            throw new IllegalStateException("Unexpected INTERNET permission");
        try {
            FileDescriptor fd = Os.socket(OsConstants.AF_INET, OsConstants.SOCK_STREAM, 0);
            Os.close(fd);
            throw new IllegalStateException("Unexpected IP socket permission");
        } catch (ErrnoException denied) {
            if (denied.errno != OsConstants.EACCES && denied.errno != OsConstants.EPERM) throw denied;
            Log.i(TAG, "IP socket denied, errno " + denied.errno);
        }
    }

    @Override public void onStart() {
        Bundle evidence = new Bundle();
        try {
            Context context = getTargetContext();
            if (!Process.is64Bit() || !"aarch64".equals(Os.uname().machine))
                throw new IllegalStateException("Expected a 64-bit ARM Android process");
            checkOffline(context);
            File data = context.getDataDir();
            File input = new File(context.getFilesDir(), "fixtures");
            File output = new File(context.getFilesDir(), "documents");
            if (!output.mkdir() || !new File(context.getFilesDir(), "reopened").mkdir())
                throw new IOException("Use a fresh proof installation");
            unpack(context.getAssets(), "unpack", data);
            unpack(context.getAssets(), "proof", input);
            // The Android engine reads its per-user macro policy from this profile.
            File user = new File(data, "user");
            if (!user.isDirectory() && !user.mkdirs()) throw new IOException("Cannot create profile");
            try (FileOutputStream file = new FileOutputStream(new File(user, "registrymodifications.xcu"))) {
                file.write(("<oor:items xmlns:oor=\"http://openoffice.org/2001/registry\">"
                    + "<item oor:path=\"/org.openoffice.Office.Common/Security/Scripting\">"
                    + "<prop oor:name=\"DisableMacrosExecution\" oor:op=\"fuse\"><value>true</value></prop>"
                    + "</item></oor:items>").getBytes(StandardCharsets.UTF_8));
            }
            System.loadLibrary("lo-native-code");
            System.loadLibrary("modocsproof");
            roundtrip(data.getAbsolutePath(), context.getCacheDir().getAbsolutePath(),
                      context.getApplicationInfo().sourceDir, context.getAssets(),
                      input.getAbsolutePath(), output.getAbsolutePath());
            checkOffline(context);
            evidence.putString("result", "passed");
            finish(Activity.RESULT_OK, evidence);
        } catch (Throwable failure) {
            Log.e(TAG, "Proof failed", failure);
            evidence.putString("result", failure.toString());
            finish(Activity.RESULT_CANCELED, evidence);
        }
    }
}
