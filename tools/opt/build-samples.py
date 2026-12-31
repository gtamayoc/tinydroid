"""Build the repo's Hello and Large debug APKs with the Windows SDK and JDK 17."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / ".android-local" / "samples"


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def build(app, work, tools, platform, out, key):
    src = ROOT / "tests" / app
    if app == "large":
        src = work / "large"
        run(sys.executable, ROOT / "tests/large/make.py", src)
    for name in ("gen", "classes", "dex"):
        (work / name).mkdir()

    aapt = tools / "aapt2.exe"
    resources = []
    if (src / "res").is_dir():
        run(aapt, "compile", "--dir", src / "res", "-o", "res.zip", cwd=work)
        resources.append("res.zip")
    run(aapt, "link", "--debug-mode", "-o", "base.apk", "-I", platform,
        "--manifest", src / "AndroidManifest.xml", "--java", "gen", *resources, cwd=work)
    files = [f'"{p.as_posix()}"' for d in (src / "src", work / "gen")
             for p in sorted(d.rglob("*.java"))]
    (work / "sources.txt").write_text("\n".join(files), encoding="utf-8")
    run("javac", "-J-Xmx384m", "-encoding", "UTF-8", "--release", "8", "-cp", platform,
        "-d", "classes", "@sources.txt", cwd=work)
    run("jar", "cf0", "classes.jar", "-C", "classes", ".", cwd=work)
    run("java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", tools / "lib/d8.jar",
        "com.android.tools.r8.D8", "--release", "--min-api", "23", "--lib", platform,
        "--output", "dex", "classes.jar", cwd=work)

    # Both variants use the same DEX and resources. Only change compression, then
    # align and sign each debug APK, never edit an existing signed application.
    variants = [(app, zipfile.ZIP_DEFLATED)]
    if app == "large":
        variants.append(("large-stored", zipfile.ZIP_STORED))
    for name, method in variants:
        apk = out / (name + ".apk")
        shutil.copyfile(work / "base.apk", work / "unsigned.apk")
        with zipfile.ZipFile(work / "unsigned.apk", "a", method) as z:
            for dex in sorted((work / "dex").glob("classes*.dex")):
                z.write(dex, dex.name)
        run(tools / "zipalign.exe", "-f", "4", "unsigned.apk", "aligned.apk", cwd=work)
        signer = ["java", "-Xmx128m", "-jar", tools / "lib/apksigner.jar"]
        run(*signer, "sign", "--ks", key, "--ks-pass", "pass:android",
            "--v4-signing-enabled", "false", "--out", "signed.apk", "aligned.apk", cwd=work)
        run(*signer, "verify", "signed.apk", cwd=work)
        (work / "signed.apk").replace(apk)
        print(apk, apk.stat().st_size, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, default=os.getenv("ANDROID_HOME") or
                        os.getenv("ANDROID_SDK_ROOT") or Path(os.getenv("LOCALAPPDATA", "")) / "Android/Sdk")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Directory for APKs and the local test key")
    parser.add_argument("--tools", default="35.0.0")
    parser.add_argument("--platform", default="android-35")
    parser.add_argument("--hello-only", action="store_true")
    args = parser.parse_args()
    tools = args.sdk.resolve() / "build-tools" / args.tools
    platform = args.sdk.resolve() / "platforms" / args.platform / "android.jar"
    if not platform.exists() or not (tools / "aapt2.exe").exists():
        parser.error("Check --sdk, --platform and --tools against your Android SDK.")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    key = out / "test.keystore"
    if not key.exists():
        run("keytool", "-genkeypair", "-keystore", key, "-alias", "test", "-storepass",
            "android", "-keypass", "android", "-keyalg", "RSA", "-keysize", "2048",
            "-validity", "3650", "-dname", "CN=TinyDroid Local Test")
    for app in (["hello"] if args.hello_only else ["hello", "large"]):
        with tempfile.TemporaryDirectory(dir=out) as work:
            build(app, Path(work), tools, platform, out, key)


if __name__ == "__main__":
    main()
