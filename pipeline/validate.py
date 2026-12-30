#!/usr/bin/env python3
"""
validate.py: test measure.py against the EBU loudness test signals.

    python3 pipeline/validate.py                    run the built-in test signals
    python3 pipeline/validate.py --write            also save the result to docs/data/validation.json
    python3 pipeline/validate.py --ebu-set DIR      also run the EBU's own test files from DIR

What it tests
  The measurement code in measure.py is run on test signals defined in the standards, and each
  result is compared with the value the standard requires, using the tolerance the standard gives.

    EBU Tech 3341 (loudness metering, built on ITU-R BS.1770-4)
      cases 1 to 5    integrated loudness, absolute and relative gating
      cases 9 to 11   short-term loudness (3 s windows)
      cases 15 to 23  true peak (4x oversampling), tolerance +0.2 / -0.4 dB
    EBU Tech 3342 (loudness range)
      cases 1 to 4    loudness range, tolerance 1 LU

  Every case is run at 44.1 kHz (the CD rate) and at 48 kHz (the rate the EBU files use).

What it does not test
  Momentary loudness (3341 cases 12 to 14) is not measured or published by this project.
  The 5.0 surround case (3341 case 6) does not apply: the tool measures stereo CDs.
  The authentic programme cases (3341 cases 7 and 8, 3342 cases 5 and 6) are recordings that
  cannot be built from a description. Use --ebu-set to run them from the EBU's own files.

The built-in signals are built from the written definitions in the standards, not copied from
the EBU files. The EBU test set (free from https://tech.ebu.ch/loudness) is the reference, so
running with --ebu-set is the stronger check.
"""
import argparse, datetime as dt, json, math, platform, re, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure as M
import scipy
import soundfile as sf
from scipy.signal import firwin, lfilter

RATES = (44100, 48000)
TP_TOL = (-0.4, 0.2)      # true peak: allowed (measured - expected), EBU Tech 3341 cases 15 to 23
LU_TOL = (-0.1, 0.1)      # loudness: EBU Tech 3341, +/- 0.1
LRA_TOL = (-1.0, 1.0)     # loudness range: EBU Tech 3342, +/- 1 LU


# ---------- signal building ----------
def tone(fs, secs, dbfs, freq=1000.0):
    n = int(round(secs * fs)); t = np.arange(n) / fs
    return 10 ** (dbfs / 20) * np.sin(2 * np.pi * freq * t)


def silence(fs, secs):
    return np.zeros(int(round(secs * fs)))


def stereo(mono):
    return np.column_stack([mono, mono])


def cat(*parts):
    return np.concatenate(parts)


def fade(x, fs, ms=10):
    n = int(fs * ms / 1000); w = np.ones(len(x)); r = np.linspace(0, 1, n)
    w[:n] = r; w[-n:] = r[::-1]
    return x * w


def analyse(x, fs):
    """The same steps measure.py takes for a track: K-weighted energy, 100 ms bins, gating."""
    b = M.Binner(fs); b.add(M.k_energy(x, fs)); bins = b.bins(); B = b.B
    st = M.to_lufs(M.win_ms(bins, B, 30))               # short-term loudness, 3 s windows, 100 ms hop
    return {"I": M.integrated(bins, B), "LRA": M.loudness_range(bins, B), "st": st}


def tp_db(x, fs):
    return 20 * math.log10(M.true_peak(x, fs) + 1e-12)


# ---------- the cases ----------
CASES = []


def case(ref, desc):
    def deco(f):
        CASES.append((ref, desc, f)); return f
    return deco


def seg_case(ref, desc, segs, expected):
    @case(ref, desc)
    def run(fs):
        x = stereo(cat(*[tone(fs, s, d) for s, d in segs]))
        a = analyse(x, fs)
        return [("integrated loudness", a["I"], expected, *LU_TOL)]


seg_case("3341 #1", "20 s at -23.0 dBFS", [(20, -23.0)], -23.0)
seg_case("3341 #2", "20 s at -33.0 dBFS", [(20, -33.0)], -33.0)
seg_case("3341 #3", "10 s -36, 60 s -23, 10 s -36 dBFS (relative gate)", [(10, -36), (60, -23), (10, -36)], -23.0)
seg_case("3341 #4", "-72, -36, -23, -36, -72 dBFS (absolute and relative gate)",
         [(10, -72), (10, -36), (60, -23), (10, -36), (10, -72)], -23.0)
seg_case("3341 #5", "20 s -26, 20.1 s -20, 20 s -26 dBFS", [(20, -26), (20.1, -20), (20, -26)], -23.0)


@case("3341 #1 and #2", "short-term loudness of a steady tone")
def _(fs):
    rows = []
    for lvl in (-23.0, -33.0):
        st = analyse(stereo(tone(fs, 20, lvl)), fs)["st"]
        rows.append((f"short-term max at {lvl:.0f} dBFS", float(st.max()), lvl, *LU_TOL))
    return rows


@case("3341 #9", "short-term loudness of a two-level pattern, constant once 3 s have passed")
def _(fs):
    part = cat(tone(fs, 1.34, -20), tone(fs, 1.66, -30))
    st = analyse(stereo(np.tile(part, 5)), fs)["st"]
    return [("short-term, lowest window", float(st.min()), -23.0, *LU_TOL),
            ("short-term, highest window", float(st.max()), -23.0, *LU_TOL)]


@case("3341 #10", "short-term maximum of 20 files whose 3 s tone starts at different offsets")
def _(fs):
    m = [float(analyse(stereo(cat(silence(fs, i * 0.15), tone(fs, 3, -23.0), silence(fs, 1))), fs)["st"].max()) for i in range(20)]
    return [("short-term max, lowest of 20 files", min(m), -23.0, *LU_TOL),
            ("short-term max, highest of 20 files", max(m), -23.0, *LU_TOL)]


@case("3341 #11", "short-term maximum as the tone level steps from -38 to -19 dBFS")
def _(fs):
    parts = [cat(silence(fs, i * 0.15), tone(fs, 3, -38.0 + i), silence(fs, 3 - i * 0.15)) for i in range(20)]
    st = analyse(stereo(cat(*parts)), fs)["st"]
    worst = None
    for i in range(20):
        lo, hi = int(round(6 * i * 10)), int(round((6 * i + 3.2) * 10))       # windows that start inside segment i
        got = float(st[lo:hi + 1].max()); want = -38.0 + i
        if worst is None or abs(got - want) > abs(worst[0] - worst[1]):
            worst = (got, want)
    return [("short-term max, worst of 20 steps", worst[0], worst[1], *LU_TOL)]


def lra_case(ref, desc, segs, expected):
    @case(ref, desc)
    def run(fs):
        x = stereo(cat(*[tone(fs, 20, d) for d in segs]))
        return [("loudness range", analyse(x, fs)["LRA"], expected, *LRA_TOL)]


lra_case("3342 #1", "20 s at -20 dBFS then 20 s at -30 dBFS", [-20, -30], 10.0)
lra_case("3342 #2", "20 s at -20 dBFS then 20 s at -15 dBFS", [-20, -15], 5.0)
lra_case("3342 #3", "20 s at -40 dBFS then 20 s at -20 dBFS", [-40, -20], 20.0)
lra_case("3342 #4", "five 20 s steps: -50, -35, -20, -35, -50 dBFS", [-50, -35, -20, -35, -50], 15.0)


def tp_tone(ref, desc, cycles_per_sample, amp, phase_deg, expected):
    @case(ref, desc)
    def run(fs):
        n = int(fs * 1.0); t = np.arange(n)
        x = stereo(fade(amp * np.sin(2 * np.pi * cycles_per_sample * t + math.radians(phase_deg)), fs))
        return [("true peak", tp_db(x, fs), expected, *TP_TOL)]


tp_tone("3341 #15", "sine at fs/4, 0.50 full scale, phase 0 degrees", 1 / 4, 0.50, 0.0, -6.0)
tp_tone("3341 #16", "sine at fs/4, 0.50 full scale, phase 45 degrees", 1 / 4, 0.50, 45.0, -6.0)
tp_tone("3341 #17", "sine at fs/6, 0.50 full scale, phase 60 degrees", 1 / 6, 0.50, 60.0, -6.0)
tp_tone("3341 #18", "sine at fs/8, 0.50 full scale, phase 67.5 degrees", 1 / 8, 0.50, 67.5, -6.0)
tp_tone("3341 #19", "sine at fs/4, 1.41 full scale, phase 45 degrees", 1 / 4, 1.41, 45.0, 3.0)


def burst_signal(fs, offset):
    """3341 cases 20 to 23: a fs/6 sine at 0.5 with one fs/4 cycle at 1.0 inserted, phase continuous,
    built at 4x the sample rate, low-pass filtered and reduced to fs starting at a 0 to 3 sample offset."""
    up = 4; n1 = int(0.1 * fs * up)
    k = np.arange(n1)
    a = 0.5 * np.sin(2 * np.pi * k / 24)                         # fs/6 is 1/24 cycle per sample at 4x
    ph = 2 * np.pi * n1 / 24
    b = 1.0 * np.sin(ph + 2 * np.pi * np.arange(16) / 16)        # one cycle of fs/4 is 16 samples at 4x
    c = 0.5 * np.sin(ph + 2 * np.pi * k / 24)                    # carries on from where the burst began
    y = cat(a, b, c)
    taps = firwin(511, 0.45 / up * 2, window=("kaiser", 8.0))      # low-pass at 0.45 fs before reducing
    y = lfilter(taps, 1.0, y)[255:]                              # remove the filter delay
    return stereo(y[offset::up])


for _off in range(4):
    def _mk(off):
        @case(f"3341 #{20 + off}", f"fs/6 sine with one fs/4 cycle inserted, reduced from 4x with a {off} sample offset")
        def run(fs):
            return [("true peak", tp_db(burst_signal(fs, off), fs), 0.0, *TP_TOL)]
    _mk(_off)


# ---------- running ----------
def run_builtin(log):
    rows = []
    for fs in RATES:
        for ref, desc, f in CASES:
            for label, got, want, lo, hi in f(fs):
                rows.append(record(ref, desc, label, fs, got, want, lo, hi))
                log(rows[-1])
    return rows


def record(ref, desc, label, fs, got, want, lo, hi, source="built-in signal"):
    dev = None if got is None else got - want
    ok = dev is not None and lo - 1e-9 <= dev <= hi + 1e-9
    return {"case": ref, "signal": desc, "check": label, "sample_rate": fs, "source": source,
            "measured": None if got is None else round(float(got), 3), "expected": want,
            "allowed_low": lo, "allowed_high": hi, "pass": bool(ok)}


def show(r):
    dev = "n/a" if r["measured"] is None else f"{r['measured'] - r['expected']:+.2f}"
    print(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['case']:<14} {r['check']:<38} {str(r['measured']):>8} "
          f"(want {r['expected']:+.1f}, off by {dev}, allowed {r['allowed_low']:+.1f} to {r['allowed_high']:+.1f})  {r['sample_rate'] // 1000}k")


# ---------- the EBU's own files ----------
def run_ebu_set(folder, log):
    rows = []; skipped = []
    files = sorted(p for p in Path(folder).expanduser().rglob("*") if p.suffix.lower() in (".wav", ".flac"))
    if not files:
        sys.exit(f"No .wav or .flac files found in {folder}")
    for p in files:
        hits = re.findall(r"seq-(3341|3342)-(\d+)", p.name)
        if not hits:
            skipped.append((p.name, "name not recognised")); continue
        with sf.SoundFile(str(p)) as f:
            fs = f.samplerate; ch = f.channels; x = f.read(dtype="float64", always_2d=True)
        if ch > 2:
            skipped.append((p.name, f"{ch} channels; this tool measures stereo CDs")); continue
        a = analyse(x, fs); label = p.name
        for doc, num in hits:
            n = int(num)
            if doc == "3341" and n in (1, 3, 4, 5, 7, 8):
                rows.append(record(f"3341 #{n}", label, "integrated loudness", fs, a["I"], -23.0, *LU_TOL, source="EBU file"))
            elif doc == "3341" and n == 2:
                rows.append(record("3341 #2", label, "integrated loudness", fs, a["I"], -33.0, *LU_TOL, source="EBU file"))
            elif doc == "3341" and n == 9:
                rows.append(record("3341 #9", label, "short-term, lowest window", fs, float(a["st"].min()), -23.0, *LU_TOL, source="EBU file"))
                rows.append(record("3341 #9", label, "short-term, highest window", fs, float(a["st"].max()), -23.0, *LU_TOL, source="EBU file"))
            elif doc == "3341" and n == 10:
                rows.append(record("3341 #10", label, "short-term max", fs, float(a["st"].max()), -23.0, *LU_TOL, source="EBU file"))
            elif doc == "3341" and n in (15, 16, 17, 18):
                rows.append(record(f"3341 #{n}", label, "true peak", fs, tp_db(x, fs), -6.0, *TP_TOL, source="EBU file"))
            elif doc == "3341" and n == 19:
                rows.append(record("3341 #19", label, "true peak", fs, tp_db(x, fs), 3.0, *TP_TOL, source="EBU file"))
            elif doc == "3341" and 20 <= n <= 23:
                rows.append(record(f"3341 #{n}", label, "true peak", fs, tp_db(x, fs), 0.0, *TP_TOL, source="EBU file"))
            elif doc == "3342" and n in (1, 2, 3, 4, 5, 6):
                want = {1: 10.0, 2: 5.0, 3: 20.0, 4: 15.0, 5: 5.0, 6: 15.0}[n]
                rows.append(record(f"3342 #{n}", label, "loudness range", fs, a["LRA"], want, *LRA_TOL, source="EBU file"))
            else:
                skipped.append((p.name, f"{doc} case {n} is not tested here")); continue
            log(rows[-1])
    return rows, skipped


def main():
    ap = argparse.ArgumentParser(description="Test measure.py against the EBU loudness test signals.")
    ap.add_argument("--ebu-set", help="folder with the EBU loudness test files (optional, the strongest check)")
    ap.add_argument("--write", action="store_true", help="save the result to <data-dir>/validation.json")
    ap.add_argument("--data-dir", default="docs/data")
    args = ap.parse_args()

    print(f"Testing {M.TOOL}\n\nBuilt-in test signals, at {' and '.join(str(r) for r in RATES)} Hz:")
    rows = run_builtin(show)
    skipped = []
    if args.ebu_set:
        print(f"\nEBU's own test files from {args.ebu_set}:")
        more, skipped = run_ebu_set(args.ebu_set, show); rows += more
        for name, why in skipped:
            print(f"  skipped  {name}: {why}")
    failed = [r for r in rows if not r["pass"]]
    print(f"\n{len(rows) - len(failed)} of {len(rows)} checks passed." + ("" if not failed else f"  {len(failed)} FAILED."))

    if args.write:
        out = Path(args.data_dir) / "validation.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "schema": 1, "tool": M.TOOL, "run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
            "standards": ["ITU-R BS.1770-4", "EBU Tech 3341", "EBU Tech 3342"],
            "used_ebu_files": bool(args.ebu_set),
            "not_tested": ["momentary loudness (3341 cases 12 to 14): not measured by this project",
                           "5.0 surround (3341 case 6): the tool measures stereo CDs",
                           *([] if args.ebu_set else ["authentic programme cases (3341 cases 7 and 8, 3342 cases 5 and 6): need the EBU files"])],
            "summary": {"passed": len(rows) - len(failed), "failed": len(failed)},
            "results": rows}, indent=1) + "\n")
        print(f"Saved {out}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
