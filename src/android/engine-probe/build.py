"""Build a local test APK using the verified ARM64 engine and Android SDK tools."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
from zipfile import ZipFile, ZIP_STORED

SOURCE = Path(__file__).resolve().parent
FIXTURES = SOURCE.parents[2] / "tests/fixtures/windows-engine"
APK_SHA = "79e72f810d711706d205a9ff457b4bb830c607a2b988cf44246829ec4593c393"
SIGNER = "573258c84e149b5f4d9299e7434b2b69a8410372921d4ae586ba91ec767892cc"
REV = "2333344185931274f9c49d6c12a408cefcef6844"
HEADER_SHA = "d5602e3c06cc847d7c123aad62c7c4d6d7b77b47195740c575b49d510e61a1fd"
HEADER_URL = f"https://gerrit.collaboraoffice.com/projects/online/commits/{REV}/files/engine%2Finclude%2FCOKit%2FCOKit.hxx/content"
FIXTURE_NAMES = ("writer.docx", "calc.xlsx", "impress.pptx", "original.png", "added.png")


def run(*cmd):
    subprocess.run([str(item) for item in cmd], check=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(sdk, apk, out):
    bt = sdk / "build-tools/37.0.0"
    android = sdk / "platforms/android-27/android.jar"
    clang = sdk / "ndk/29.0.14206865/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android26-clang++"
    if digest(apk) != APK_SHA:
        raise ValueError("Upstream ARM64 APK hash mismatch")
    verified = subprocess.check_output([bt / "apksigner", "verify", "--print-certs", apk], text=True)
    signers = [line.split(": ", 1)[1] for line in verified.splitlines() if "certificate SHA-256 digest:" in line]
    if not signers or set(signers) != {SIGNER}:
        raise ValueError("Upstream APK signer mismatch")
    print(verified, end="")

    out.mkdir(parents=True, exist_ok=False)
    include = out / "include/COKit"
    include.mkdir(parents=True)
    with urllib.request.urlopen(HEADER_URL, timeout=45) as response:
        header = base64.b64decode(response.read(), validate=False)
    if hashlib.sha256(header).hexdigest() != HEADER_SHA:
        raise ValueError("Upstream COKit header hash mismatch")
    (include / "COKit.hxx").write_bytes(header)
    classes = out / "classes"
    classes.mkdir()
    run("javac", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-bootclasspath", android,
        "-d", classes, SOURCE / "Proof.java")
    run(bt / "d8", "--min-api", "26", "--lib", android, "--output", out, *classes.rglob("*.class"))
    unsigned = out / "unsigned.apk"
    run(bt / "aapt2", "link", "-I", android, "--manifest", SOURCE / "AndroidManifest.xml", "-o", unsigned)
    with ZipFile(apk) as upstream, ZipFile(unsigned, "a") as package:
        engine = "lib/arm64-v8a/liblo-native-code.so"
        with upstream.open(engine) as source, (out / "liblo-native-code.so").open("xb") as target:
            shutil.copyfileobj(source, target)
        for info in upstream.infolist():
            name = info.filename
            is_native = name.startswith("lib/arm64-v8a/") and name.endswith(".so") and not name.endswith("/libandroidapp.so")
            if is_native or name.startswith(("assets/unpack/", "assets/program/", "assets/share/")) or name in ("assets/license.html", "assets/notice.txt"):
                if name == "assets/unpack/etc/fonts/fonts.conf":
                    config = upstream.read(info).replace(b"com.collabora.libreoffice", b"net.iegy.modocs.engineproof")
                    package.writestr(info, config)
                else:
                    with upstream.open(info) as source, package.open(info, "w") as target:
                        shutil.copyfileobj(source, target, 1024 * 1024)
        native = out / "libmodocsproof.so"
        run(clang, "-std=c++20", "-O2", "-shared", "-fPIC", "-Wl,--no-undefined",
            "-Wl,-z,max-page-size=16384", "-I" + str(include.parent), SOURCE / "roundtrip.cpp",
            "-L" + str(out), "-llo-native-code", "-llog", "-o", native)
        package.write(native, "lib/arm64-v8a/libmodocsproof.so", ZIP_STORED)
        package.write(out / "classes.dex", "classes.dex", ZIP_STORED)
        for name in FIXTURE_NAMES:
            package.write(FIXTURES / name, "assets/proof/" + name)
    aligned = out / "aligned.apk"
    run(bt / "zipalign", "-P", "16", "4", unsigned, aligned)
    # Ephemeral debug key inside the requested work directory.
    store = out / "test.p12"
    run("keytool", "-genkeypair", "-keystore", store, "-storepass", "android", "-alias", "debug",
        "-keyalg", "RSA", "-validity", "7", "-dname", "CN=MoDocs ephemeral local test")
    result = out / "proof.apk"
    run(bt / "apksigner", "sign", "--ks", store, "--ks-pass", "pass:android", "--out", result, aligned)
    run(bt / "apksigner", "verify", result)
    print("Test APK SHA-256", digest(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream_apk", type=Path)
    parser.add_argument("output", type=Path, help="New local build directory")
    parser.add_argument("--sdk", type=Path, default=os.getenv("ANDROID_HOME"), required=not bool(os.getenv("ANDROID_HOME")))
    args = parser.parse_args()
    build(args.sdk.resolve(), args.upstream_apk.resolve(), args.output.resolve())
