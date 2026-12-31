"""Compare first frames on Windows with separate app data and a shared OS file cache."""
import argparse
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import tempfile
import zipfile

LAB = Path(__file__).resolve().parents[2] / ".android-local"
DEFAULT_EXE = (Path(os.environ["TINYDROID_EXE"]) if os.environ.get("TINYDROID_EXE")
               else LAB / "tinydroid/tinydroid-windows/tinydroid-v0.11.5.exe")
APPS = ["home", "hello", "large", "large-stored"]


def predict_cache(td_opt: Path, apk: Path) -> int:
    output = subprocess.check_output([str(td_opt), str(apk)], timeout=20,
                                     text=True, encoding="utf-8")
    report = json.loads(output.strip().splitlines()[-1])
    return int(report["possible_cache_bytes"])


def sample(exe: Path, samples: Path, app: str, data: Path):
    args = [str(exe), "--data", str(data), "--no-stats", "--offline", "--no-adb", "--locale", "es-CO"]
    if app != "home":
        args.append(str(samples / (app + ".apk")))
    activity = {"home": ".Home", "hello": ".MainActivity"}.get(app, ".Large")
    args.extend(["--script", f"until {activity} 10000; wait 1000; mem"])
    log = subprocess.check_output(args, stderr=subprocess.STDOUT, timeout=20, text=True,
                                  encoding="utf-8", errors="replace")
    drawn = re.search(r'^\s*([\d.]+) Drawn\("([^"]+)"\)', log, re.M)
    mem = re.search(r"mem : rss (\d+) KiB", log)
    if not drawn or not drawn[2].endswith(activity) or not mem or "FATAL" in log or "Crash(" in log:
        raise RuntimeError(log)
    return dict(first_ms=round(float(drawn[1]) * 1000), rss_kib=int(mem[1]),
                cache_bytes=sum(p.stat().st_size for p in data.rglob("*.bin")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", type=int, default=6)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE,
                        help="Path to the Tinydroid executable (defaults to TINYDROID_EXE or .android-local)")
    parser.add_argument("--samples", type=Path, default=LAB / "samples",
                        help="Directory containing sample APKs")
    parser.add_argument("--td-opt", type=Path, default=LAB / "td-opt.exe",
                        help="Path to td-opt binary for cache size predictions")
    parser.add_argument("--no-td-opt", action="store_true",
                        help="Skip td-opt cache prediction checks")
    parser.add_argument("--apps", nargs="+", choices=APPS, default=APPS,
                        help="Apps to measure")
    parser.add_argument("--out", type=Path, default=LAB / "measurements.json",
                        help="Path to write JSON results")
    parser.add_argument("--check-cache", action="store_true",
                        help="Fail if observed cache_bytes do not match td-opt predictions")
    args = parser.parse_args()
    if args.n < 1:
        parser.error("n must be positive")
    if not args.exe.exists():
        parser.error(f"Tinydroid executable not found: {args.exe}")
    if "large" in args.apps and "large-stored" in args.apps:
        with (zipfile.ZipFile(args.samples / "large.apk") as a,
              zipfile.ZipFile(args.samples / "large-stored.apk") as b):
            if a.read("classes.dex") != b.read("classes.dex"):
                parser.error("Large variants contain different bytecode")
    td_opt = None if args.no_td_opt else (args.td_opt if args.td_opt.exists() else None)
    if args.check_cache and td_opt is None:
        parser.error("--check-cache requires --td-opt to point to an existing td-opt binary")
    predicted = {}
    if td_opt is not None:
        predicted = {
            app: (0 if app == "home" else predict_cache(td_opt, args.samples / f"{app}.apk"))
            for app in args.apps
        }
        print("td-opt predicted cache_bytes:", predicted, flush=True)
    apps = args.apps
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(args.n):
        for app in (apps if i % 2 == 0 else reversed(apps)):
            with tempfile.TemporaryDirectory(dir=LAB) as temp:
                for phase in ("fresh", "repeat"):
                    row = dict(round=i+1, app=app, phase=phase, **sample(args.exe, args.samples, app, Path(temp)))
                    if td_opt is not None:
                        row["predicted_cache_bytes"] = predicted[app]
                        if args.check_cache and row["cache_bytes"] != predicted[app]:
                            raise RuntimeError(
                                f"Cache mismatch for {app} ({phase}, round {i+1}): "
                                f"observed {row['cache_bytes']} bytes, predicted {predicted[app]} bytes"
                            )
                    rows.append(row)
                    print(row, flush=True)
        args.out.write_text(json.dumps(rows, indent=2))
    for app in apps:
        for phase in ("fresh", "repeat"):
            group = [r for r in rows if r["app"] == app and r["phase"] == phase]
            summary = {k: median(r[k] for r in group) for k in ("first_ms", "rss_kib", "cache_bytes")}
            if td_opt is not None:
                summary["predicted_cache_bytes"] = predicted[app]
                summary["cache_match"] = all(r["cache_bytes"] == predicted[app] for r in group)
            print(app, phase, summary)


if __name__ == "__main__":
    main()
