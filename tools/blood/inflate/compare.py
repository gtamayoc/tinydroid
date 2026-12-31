"""Compare the two native decoders on the same raw DEX stream from tests/large."""
import argparse
import json
from pathlib import Path
from statistics import median
import struct
import subprocess
import tempfile
import zipfile

LAB = Path(__file__).resolve().parents[3] / ".android-local"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, default=LAB / "samples/large.apk")
    parser.add_argument("--rust-bin", type=Path, default=LAB / "dex-rust.exe")
    parser.add_argument("--blood-bin", type=Path, default=LAB / "dex-blood.exe")
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--out", type=Path, default=LAB / "inflate-ms.json")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    for label, path in (("--apk", args.apk), ("--rust-bin", args.rust_bin), ("--blood-bin", args.blood_bin)):
        if not path.exists():
            parser.error(f"{label} not found: {path}")

    bins = {"rust": args.rust_bin.resolve(), "blood": args.blood_bin.resolve()}
    times = {"rust": [], "blood": []}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        with zipfile.ZipFile(args.apk) as z:
            dex = z.getinfo("classes.dex")
            if dex.compress_type != zipfile.ZIP_DEFLATED:
                raise ValueError("Expected a compressed classes.dex")
            z.fp.seek(dex.header_offset + 26)
            extra = sum(struct.unpack("<HH", z.fp.read(4)))
            z.fp.seek(extra, 1)
            Path(tmp, "classes.deflate").write_bytes(z.fp.read(dex.compress_size))
            Path(tmp, "classes.dex").write_bytes(z.read(dex))
        for i in range(args.rounds):
            for lang in (times if i % 2 == 0 else reversed(times)):
                result = subprocess.check_output([str(bins[lang])], cwd=tmp,
                                                 timeout=30, text=True)
                batch = [int(x) / 1e6 for x in result.splitlines()]
                if len(batch) != 10 or min(batch) <= 0:
                    raise ValueError(result)
                times[lang].extend(batch)
    medians = {}
    for lang, ms in times.items():
        s = sorted(ms)
        p95 = s[max(0, (len(s) * 95 + 99) // 100 - 1)]
        medians[lang] = median(s)
        print(f"{lang}: median {medians[lang]:.3f} ms, p95 {p95:.3f} ms (n={len(s)})")
    delta_pct = (medians["blood"] - medians["rust"]) / medians["rust"] * 100
    print(f"blood vs rust median: {delta_pct:+.1f}%")
    args.out.write_text(json.dumps(times, indent=2))


if __name__ == "__main__":
    main()
