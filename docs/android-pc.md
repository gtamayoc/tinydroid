# Trying Android apps on Windows

For a quick check, open `Android liviano.cmd` at the root of this checkout or drop an APK on it.
It starts Tinydroid with the Colombian Spanish locale, networking, adb and statistics switched off.
Tinydroid runs apps on its Android 11 compatibility layer. It does not boot a guest OS.
For a full Android device, use the Android SDK's emulator with a separate virtual device.

## Set up the launcher

Extract the [Windows ZIP for Tinydroid 0.11.5](https://github.com/zhinea/tinydroid/releases/tag/v0.11.5)
into `.android-local\tinydroid` at the root of this checkout. Keep the program and its image together.
The default path is `.android-local\tinydroid\tinydroid-windows\tinydroid-v0.11.5.exe`.
For another build, set `TINYDROID_EXE` to the absolute path of its executable.
The launcher keeps app data in the program's regular storage.

The ZIP tested here has SHA-256 `0910ddda1ae66799388774db561e46dbca3a2990ea157acf505d5259c171b941`.
Check other versions against their own release checksums.

## Build the example APKs

Run from the checkout with Python 3.10 or later, JDK 17 on PATH, Android SDK Platform 35 and Build Tools 35.0.0.

```powershell
python tools/opt/build-samples.py
& '.\Android liviano.cmd' '.android-local\samples\hello.apk'
```

Press the button three times to open a list, then scroll. Use `--hello-only` to skip Large.
The script checks `ANDROID_HOME`, `ANDROID_SDK_ROOT` and the Windows SDK default in that order.
Use `--sdk`, `--platform` or `--tools` to override them.

The builder compiles the existing [Hello](../tests/hello) and [Large](../tests/large) examples.
It packs the same Large bytecode twice, once deflated and once stored, then aligns, signs and verifies each test APK.
It puts the APKs and a disposable debug signing key in `.android-local\samples` by default.
Keep these files local. The key is for the sample apps only.

## Measure and inspect

Three standalone tools inspect APK layout and compare local Windows behavior without modifying the runtime.

- `tools/blood/td-opt` reads ZIP32 metadata from an APK and prints JSON with entry offsets, 4 KiB alignment, and `possible_cache_bytes` matching `inflate_cached` (`core/src/fw/mod.rs`). Run `blood test --engine vm` inside `tools/blood/td-opt` to execute its unit tests without Clang, or run `td-opt FILE.apk` after building it.
- `python tools/opt/measure-pc.py` runs Home, Hello, and compressed versus stored Large APKs on Windows, records first-frame latency, RSS, and `.bin` cache bytes, honors `TINYDROID_EXE`, and cross-checks observed cache bytes against `td-opt`. Pass `--check-cache` to fail on a mismatch.
- `python tools/blood/inflate/compare.py` compares `core/src/inflate.rs::whole` against Blood's raw DEFLATE decoder on the same `classes.dex` stream from `tests/large`, verifying full output equality outside the timed loop.
