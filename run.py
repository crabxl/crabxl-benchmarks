# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "crabxl[openpyxl]>=0.6.0",
#     "wolfxl",
#     "oxlsx",
#     "python-calamine",
#     "fastexcel",
#     "pyarrow",
#     "xlsxwriter",
#     "openpyxl==3.1.5",
# ]
# ///
"""Run the CrabXL benchmark suite.

Each case runs in its own process. Python libraries are compared only against
other Python libraries, and Rust crates (hypaxel vs crabxl via headtohead) are
reported in a separate Rust section. Results go to results/: results.json,
results.md and one SVG chart per scenario and size.

    uv run run.py
    uv run run.py --profile quick
    uv run run.py --tracks python rust
"""

import argparse
import ctypes
import datetime
import json
import math
import os
import platform
import signal
import statistics
import subprocess
import sys
import time
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
# Size name: (rows, columns). nyc311 is read only.
SIZES = {
    "tiny": (1_000, 10),
    "small": (10_000, 10),
    "medium": (100_000, 10),
    "large": (1_000_000, 10),
    # The NYC 311 sample that the calamine README uses. See the README.
    "nyc311": (1_000_001, 41),
}
PROFILES = {
    "quick": ["tiny", "small", "medium"],
    "full": list(SIZES),
}
LARGE_SIZES = ("large", "nyc311")
NYC311_CELLS = 28_056_975  # Non-empty fields of the CSV.
# Every library starts eligible on every scenario (no hardcoded blacklists).
# Promotion to the next size is decided purely by scaling extrapolation from
# the measured runtime(s) at smaller sizes.
NYC311_SCENARIO = {
    "read": [
        "crabxl (Reader)",
        "crabxl (Workbook)",
        "crabxl.openpyxl (read_only)",
        "crabxl.openpyxl",
        "wolfxl (read_only)",
        "wolfxl",
        "oxlsx",
        "python-calamine (iter_rows)",
        "python-calamine",
        "fastexcel",
        "openpyxl (read_only)",
        "openpyxl",
    ]
}
PINNED_CPU = 2  # Not CPU 0, which handles most interrupts.
COLUMNS = 10
SHEET = "Data"
EDIT_STEP = 100
EDIT_APPEND = 100
TIMEOUT = 45
LARGE_TIMEOUT = 60
SLOW_CASE = 3.0  # seconds; slower cases are measured once
TOLERANCE = 0.03  # relative spread at which the runs of a case agree

SCENARIOS = {
    "read": [
        "crabxl (Reader)",
        "crabxl (Workbook)",
        "crabxl.openpyxl (read_only)",
        "crabxl.openpyxl",
        "wolfxl (read_only)",
        "wolfxl",
        "oxlsx",
        "python-calamine (iter_rows)",
        "python-calamine",
        "fastexcel",
        "openpyxl (read_only)",
        "openpyxl",
    ],
    "write": [
        "crabxl (Writer)",
        "crabxl (Workbook)",
        "crabxl.openpyxl (write_only)",
        "crabxl.openpyxl",
        "wolfxl (write_only)",
        "wolfxl",
        "oxlsx",
        "XlsxWriter (constant_memory)",
        "XlsxWriter",
        "openpyxl (write_only)",
        "openpyxl",
    ],
    "edit": [
        "crabxl (Workbook)",
        "crabxl.openpyxl",
        "wolfxl (modify)",
        "oxlsx",
        "openpyxl",
    ],
}


def value(row, column):
    """The generated cell values."""
    if column == 0:
        return row
    if column == 1:
        return row * 1.5
    if column == 2:
        return f"item-{row % 1000}"
    if column == 3:
        return f"row {row} unique text"
    if column == 4:
        day = row % 3650
        return datetime.date(
            2000 + day // 365, 1 + (day % 365) // 31 % 12, 1 + day % 28
        )
    if column == 5:
        return row % 2 == 0
    if column < 10:
        return row * column / 7
    return value(row, column % 10)  # Wider sheets repeat the 10-column pattern.


def rows(start, stop):
    for row in range(start, stop):
        yield [value(row, column) for column in range(COLUMNS)]


# ---------------------------------------------------------------- cases
# Each case returns the number of cells it handled.


def read_values(rows_iter):
    """Count non-empty cells. Readers differ in how they return empty cells."""
    cells = 0
    for row in rows_iter:
        cells += sum(value is not None and value != "" for value in row)
    return cells


def openpyxl_style(library):
    """The module of a library with the openpyxl API."""
    import importlib

    return importlib.import_module(library.split()[0])


def no_limits(module):
    """Safety limits that would reject the large files are not part of a speed test."""
    if module.__name__ == "wolfxl":
        big = 1 << 40
        return {
            "limits": module.Limits(
                max_package_bytes=big,
                max_part_bytes=big,
                max_cells=big,
                max_shared_string_bytes=big,
                max_materialized_string_bytes=big,
            )
        }
    return {}


def read(library, path):
    """Read the first worksheet, whatever its name."""
    if library.startswith("wolfxl"):
        # wolfxl's native ZIP guard reads these before the package is opened.
        for name in ("ENTRY_BYTES", "TOTAL_BYTES", "ENTRIES", "COMPRESSION_RATIO"):
            os.environ[f"WOLFXL_MAX_ZIP_{name}"] = str(1 << 40)
    if library == "crabxl (Reader)":
        import crabxl

        with crabxl.Reader.open(path, limits="unlimited") as reader:
            return read_values(reader.worksheets[0].iter_rows())
    if library == "crabxl (Workbook)":
        import crabxl

        with crabxl.Workbook.open(path, limits="unlimited") as book:
            used = book.worksheets[0].used_range
            return read_values(used.iter_rows()) if used else 0
    if library.startswith(("crabxl.openpyxl", "wolfxl", "openpyxl")):
        module = openpyxl_style(library)
        book = module.load_workbook(
            path, read_only="read_only" in library, **no_limits(module)
        )
        cells = read_values(book.worksheets[0].iter_rows(values_only=True))
        book.close()
        return cells
    if library == "oxlsx":
        import oxlsx

        return read_values(
            oxlsx.load_workbook(str(path)).worksheets[0].iter_rows(values_only=True)
        )
    if library.startswith("python-calamine"):
        from python_calamine import CalamineWorkbook

        sheet = CalamineWorkbook.from_path(str(path)).get_sheet_by_index(0)
        return read_values(
            sheet.iter_rows() if "iter_rows" in library else sheet.to_python()
        )
    if library == "fastexcel":
        import fastexcel

        sheet = fastexcel.read_excel(str(path)).load_sheet(0, header_row=None)
        table = sheet.to_arrow()
        empty = sum(column.null_count for column in table.columns)
        return table.num_rows * table.num_columns - empty
    raise ValueError(library)


def write(library, count, path):
    if library == "crabxl (Writer)":
        import crabxl

        with crabxl.Writer.create(path) as writer:
            writer.worksheets.add(SHEET).extend(rows(0, count))
    elif library == "crabxl (Workbook)":
        import crabxl

        with crabxl.Workbook() as book:
            book.worksheets.add(SHEET).extend(rows(0, count))
            book.save(path)
    elif library.startswith(("crabxl.openpyxl", "wolfxl", "openpyxl")):
        module = openpyxl_style(library)
        book = module.Workbook(write_only="write_only" in library)
        if "write_only" in library:
            sheet = book.create_sheet(SHEET)
        else:
            sheet = book.active
            sheet.title = SHEET
        for row in rows(0, count):
            sheet.append(row)
        book.save(path)
    elif library == "oxlsx":
        import oxlsx

        book = oxlsx.Workbook()
        sheet = book.active  # oxlsx cannot rename or add sheets.
        for row in rows(0, count):
            sheet.append(row)
        book.save(str(path))
    elif library.startswith("XlsxWriter"):
        import xlsxwriter

        options = {
            "constant_memory": "constant_memory" in library,
            "default_date_format": "yyyy-mm-dd",
        }
        with xlsxwriter.Workbook(str(path), options) as book:
            sheet = book.add_worksheet(SHEET)
            for index, row in enumerate(rows(0, count)):
                sheet.write_row(index, 0, row)
    else:
        raise ValueError(library)
    return count * COLUMNS


def edit(library, source, path, count):
    """Change column B in one row of every 100, append 100 rows and save."""
    name = library.split()[0]
    if library == "crabxl (Workbook)":
        import crabxl

        with crabxl.Workbook.open(source, limits="unlimited") as book:
            sheet = book.worksheets[SHEET]
            changed = 0
            for row in range(1, count + 1, EDIT_STEP):
                sheet[f"B{row}"].value = "changed"
                changed += 1
            sheet.extend(rows(count, count + EDIT_APPEND))
            book.save(path)
        return changed + EDIT_APPEND * COLUMNS
    if name in ("crabxl.openpyxl", "openpyxl", "wolfxl"):
        module = openpyxl_style(library)
        options = {"modify": True} if name == "wolfxl" else {}
        book = module.load_workbook(source, **options, **no_limits(module))
    elif name == "oxlsx":
        import oxlsx

        book = oxlsx.load_workbook(str(source))
    else:
        raise ValueError(library)
    sheet = book[SHEET]
    changed = 0
    for row in range(1, count + 1, EDIT_STEP):
        sheet[f"B{row}"] = "changed"
        changed += 1
    for row in rows(count, count + EDIT_APPEND):
        sheet.append(row)
        changed += COLUMNS
    book.save(str(path) if name == "oxlsx" else path)
    return changed


def fixture(count, path):
    import xlsxwriter

    with xlsxwriter.Workbook(str(path), {"default_date_format": "yyyy-mm-dd"}) as book:
        sheet = book.add_worksheet(SHEET)
        for index, row in enumerate(rows(0, count)):
            sheet.write_row(index, 0, row)


def worker(args):
    scenario, library, *rest = args
    if scenario == "read":
        cells = read(library, Path(rest[0]))
    elif scenario == "write":
        cells = write(library, int(rest[0]), Path(rest[1]))
    else:
        cells = edit(library, Path(rest[0]), Path(rest[1]), int(rest[2]))
    print(cells)
    if sys.platform == "linux":
        # The parent's wait4 ru_maxrss would include the RSS of the forked parent.
        status = Path("/proc/self/status").read_text()
        print(int(status.split("VmHWM:")[1].split()[0]) * 1024)


# ---------------------------------------------------------------- measurement


def workload_size(size, scenario):
    """Comparable cell count used for scaling extrapolation."""
    rows_count, cols = SIZES[size]
    if size == "nyc311" and scenario == "read":
        return NYC311_CELLS
    return rows_count * cols


def predict_explosion(history, scenario, library, next_size, timeout_limit):
    """Return a skip reason if prior tiers predict `next_size` will exceed `timeout_limit`.

    Uses observed growth exponent when >=2 prior measurements exist (clamped to
    [1.0, 2.5] to catch superlinear blow-ups without overreacting to startup
    noise), and linear scaling when only 1 prior measurement exists.
    """
    prior = history.get((scenario, library), [])
    if not prior:
        return None
    last = prior[-1]
    if "timeout" in last:
        return f"timed out at {last['size']}"
    if "error" in last:
        return f"failed at {last['size']}"
    if "seconds" not in last:
        return None
    n_last = last["work_cells"]
    t_last = max(last["seconds"], 1e-6)
    n_next = workload_size(next_size, scenario)
    if n_next <= n_last:
        return None
    ratio_n = n_next / n_last
    exp = 1.0
    if len(prior) >= 2 and "seconds" in prior[-2]:
        prev = prior[-2]
        n_prev = prev["work_cells"]
        t_prev = max(prev["seconds"], 1e-6)
        if n_last > n_prev and t_last > t_prev:
            measured_exp = math.log(t_last / t_prev) / math.log(n_last / n_prev)
            exp = max(1.0, min(2.5, measured_exp))
    predicted = t_last * (ratio_n ** exp)
    if predicted > timeout_limit:
        return f"predicted {predicted:.1f} s (exp {exp:.2f}) > {timeout_limit} s"
    return None


def tier_scenarios(size):
    return NYC311_SCENARIO if size == "nyc311" else SCENARIOS


def measure(command, env, runs, warm):
    """Run one case up to `runs` times and return the record fields.

    A case slower than SLOW_CASE seconds is measured once. Otherwise the suite
    stops as soon as half of the runs agree within TOLERANCE in time and
    memory: the median of all `runs` would lie between the smallest and
    largest of them, so the remaining runs cannot move it further than that.
    """
    measured = []
    try:
        if warm:
            result = run(command, env)
            if result is None:
                return {"timeout": TIMEOUT}
            if result[0] > SLOW_CASE:
                measured.append(result)
        while not measured or (
            len(measured) < runs
            and measured[0][0] <= SLOW_CASE
            and not settled(measured, runs)
        ):
            result = run(command, env)
            if result is None:
                return {"timeout": TIMEOUT}
            measured.append(result)
    except RuntimeError as error:
        return {"error": str(error).strip().splitlines()[-1]}
    return {
        "runs": len(measured),
        "seconds": statistics.median(m[0] for m in measured),
        "peak_mib": statistics.median(m[1] for m in measured) / 2**20,
        "cpu_seconds": statistics.median(m[2] for m in measured),
        "cells": int(measured[0][3]),
    }


def settled(measured, runs):
    if 2 * len(measured) < runs + 1:
        return False
    return all(
        max(m[key] for m in measured) <= min(m[key] for m in measured) * (1 + TOLERANCE)
        for key in (0, 1)
    )


def progress(record):
    """One readable line per case for the terminal."""
    name = f"{record['scenario']} {record['size']} {record['library']}"
    if "seconds" in record:
        return (
            f"{name}: {record['seconds']:.3f} s, {record['peak_mib']:.1f} MiB"
            f" ({record['runs']} runs)"
        )
    if record.get("skipped"):
        return f"{name}: skipped ({record['skipped']})"
    if "timeout" in record:
        return f"{name}: timeout"
    return f"{name}: {record['error']}"


def check(record):
    """Mark a case that did not handle every expected cell as incomplete."""
    rows, columns = record["rows"], record.get("columns", 10)
    expected = {
        "read": rows * columns,
        "write": rows * columns,
        "edit": -(-rows // 100) + 1000,
    }
    want = record.get("expected_cells") or expected[record["scenario"]]
    if "cells" in record and record["cells"] != want:
        record["error"] = f"incomplete: handled {record['cells']:,} of {want:,} cells"
        for key in ("seconds", "peak_mib"):
            record.pop(key, None)
    return record


def peak_memory(process):
    """Peak resident memory of a finished child, in bytes."""
    if os.name == "nt":

        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t)
                for name in ("peak", "rss", "a", "b", "c", "d", "e", "f")
            ]

        counters = Counters(cb=ctypes.sizeof(Counters))
        # The Popen handle stays open after exit, so the counters are still readable.
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(int(process._handle)), ctypes.byref(counters), counters.cb
        ):
            raise ctypes.WinError()
        return counters.peak
    return process.peak


def interpreter():
    """The command and environment that start this Python in one process.

    A virtual environment's python.exe on Windows is a launcher that starts the
    real interpreter as a child, so its peak memory would be the launcher's.
    """
    base = getattr(sys, "_base_executable", sys.executable)
    if os.name != "nt" or base == sys.executable:
        return [sys.executable], None
    import sysconfig

    paths = [sysconfig.get_paths()["purelib"], sysconfig.get_paths()["platlib"]]
    return [base], {**os.environ, "PYTHONPATH": os.pathsep.join(dict.fromkeys(paths))}


def cpu_time(process):
    """User plus kernel CPU time of a finished child on Windows, in seconds."""
    times = [ctypes.c_ulonglong() for _ in range(4)]
    if not ctypes.windll.kernel32.GetProcessTimes(
        ctypes.c_void_p(int(process._handle)), *map(ctypes.byref, times)
    ):
        raise ctypes.WinError()
    return (times[2].value + times[3].value) / 1e7


def run(command, env=None):
    """Run one case pinned to one CPU, so that every library runs single-threaded.

    Return (seconds, peak bytes, CPU seconds, stdout), or None on a timeout. The
    child starts suspended and gets its CPU before it runs any code, so it
    cannot size thread pools for more CPUs.
    """
    options = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "env": env}
    if os.name == "nt":
        options["creationflags"] = 0x4  # CREATE_SUSPENDED
    elif hasattr(os, "sched_setaffinity"):
        options["preexec_fn"] = lambda: os.sched_setaffinity(0, {PINNED_CPU})
    else:
        raise SystemExit("This platform cannot pin a process to one CPU.")
    process = subprocess.Popen(command, **options)
    if os.name == "nt":
        handle = ctypes.c_void_p(int(process._handle))
        mask = ctypes.c_size_t(1 << PINNED_CPU)
        if not ctypes.windll.kernel32.SetProcessAffinityMask(handle, mask):
            process.kill()
            raise ctypes.WinError()
        ctypes.windll.ntdll.NtResumeProcess(handle)
    start = time.perf_counter()
    if os.name == "nt":
        try:
            out, err = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            return None
        seconds = time.perf_counter() - start
        code = process.returncode
        used = cpu_time(process)
    else:
        import threading  # Not imported at the top: every case imports this file.

        # wait4 reads the CPU time of the child, so the child is reaped by hand
        # and killed by a timer instead of by communicate(timeout=...).
        # os.kill, not Popen.kill: Popen polls first and could reap the child
        # before wait4 does.
        timer = threading.Timer(TIMEOUT, os.kill, (process.pid, signal.SIGKILL))
        timer.start()
        reader = threading.Thread(
            target=lambda: setattr(process, "err", process.stderr.read())
        )
        reader.start()
        out = process.stdout.read()
        reader.join()
        _, status, usage = os.wait4(process.pid, 0)
        seconds = time.perf_counter() - start
        timer.cancel()
        process.returncode = code = os.waitstatus_to_exitcode(status)
        if seconds >= TIMEOUT:
            return None
        err = process.err
        process.peak = usage.ru_maxrss  # bytes on macOS
        used = usage.ru_utime + usage.ru_stime
    if code != 0:
        raise RuntimeError(f"{command} failed: {err.decode(errors='replace')}")
    lines = out.decode().split()
    peak = int(lines[1]) if sys.platform == "linux" else peak_memory(process)
    return seconds, peak, used, lines[0]


def machine():
    """The CPU name."""
    name = platform.processor() or platform.machine()
    if os.name == "nt":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            name = winreg.QueryValueEx(handle, "ProcessorNameString")[0].strip()
    elif sys.platform == "linux":
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                name = line.split(":", 1)[1].strip()
                break
    elif sys.platform == "darwin":
        command = ["sysctl", "-n", "machdep.cpu.brand_string"]
        name = subprocess.run(
            command, check=False, capture_output=True, text=True
        ).stdout.strip()
    return name


def operating_system():
    if sys.platform == "linux":
        try:
            return platform.freedesktop_os_release()["PRETTY_NAME"]
        except OSError:
            pass
    if sys.platform == "darwin":
        return f"macOS {platform.mac_ver()[0]}"
    return f"{platform.system()} {platform.release()}"


def memory_gib():
    """Installed memory in GiB."""
    if os.name == "nt":

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong)
                for name in ("total", "free", "a", "b", "c", "d", "e")
            ]

        status = Status(length=ctypes.sizeof(Status))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.total / 2**30
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30


def versions():
    from importlib.metadata import version

    names = [
        "crabxl",
        "wolfxl",
        "oxlsx",
        "python-calamine",
        "fastexcel",
        "XlsxWriter",
        "openpyxl",
    ]
    return {name: version(name) for name in names}


def run_rust_track(sizes, work):
    """Run Rust-vs-Rust headtohead benchmarks (crabxl vs hypaxel) separately."""
    crate_dir = ROOT / "headtohead"
    exe = crate_dir / "target" / "release" / ("headtohead.exe" if os.name == "nt" else "headtohead")
    if not exe.exists():
        print("Building Rust headtohead benchmark...", file=sys.stderr, flush=True)
        res = subprocess.run(
            ["cargo", "build", "--release"], cwd=crate_dir, check=False
        )
        if res.returncode != 0 or not exe.exists():
            print("Skipping Rust track: headtohead build failed.", file=sys.stderr)
            return []
    rust_results = []
    out = work / "rust_out.xlsx"
    rust_sizes = [s for s in sizes if s != "nyc311"]
    for size in rust_sizes:
        count, columns = SIZES[size]
        for scenario in ("write", "read"):
            for engine in ("crabxl", "hypaxel"):
                if scenario == "read" and not out.exists():
                    continue
                cmd = (
                    [str(exe), "write", engine, str(count), str(out), "1"]
                    if scenario == "write"
                    else [str(exe), "read", engine, str(out), "1"]
                )
                t0 = time.perf_counter()
                try:
                    proc = subprocess.run(
                        cmd,
                        capture_output=True,
                        text=True,
                        timeout=LARGE_TIMEOUT if size in LARGE_SIZES else TIMEOUT,
                    )
                    elapsed = time.perf_counter() - t0
                    if proc.returncode != 0:
                        rec = {
                            "size": size,
                            "rows": count,
                            "columns": columns,
                            "scenario": scenario,
                            "library": f"{engine} (Rust)",
                            "error": (proc.stderr or proc.stdout).strip().splitlines()[-1],
                        }
                    else:
                        rec = {
                            "size": size,
                            "rows": count,
                            "columns": columns,
                            "scenario": scenario,
                            "library": f"{engine} (Rust)",
                            "seconds": elapsed,
                            "summary": proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "",
                        }
                except subprocess.TimeoutExpired:
                    rec = {
                        "size": size,
                        "rows": count,
                        "columns": columns,
                        "scenario": scenario,
                        "library": f"{engine} (Rust)",
                        "timeout": LARGE_TIMEOUT if size in LARGE_SIZES else TIMEOUT,
                    }
                rust_results.append(rec)
                label = f"[rust] {scenario} {size} {engine}"
                detail = f"{rec['seconds']:.3f} s" if "seconds" in rec else rec.get("error", "timeout")
                print(f"{label}: {detail}", file=sys.stderr, flush=True)
        out.unlink(missing_ok=True)
    return rust_results


def main():
    global TIMEOUT
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--profile", choices=PROFILES, default="full")
    parser.add_argument("--sizes", nargs="+", choices=SIZES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument(
        "--tracks",
        nargs="+",
        choices=("python", "rust"),
        default=["python"],
        help="tracks to run (kept strictly separate in reports)",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="rewrite results.md from results.json",
    )
    parser.add_argument("--libraries", nargs="+", help="run only these Python libraries")
    args = parser.parse_args()
    selected_sizes = args.sizes or PROFILES[args.profile]
    if args.report_only:
        report = json.loads((RESULTS / "results.json").read_text(encoding="utf-8"))
        report["results"] = [check(record) for record in report["results"]]
        (RESULTS / "results.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8"
        )
        write_report(report, "Python")
        return

    work = ROOT / "data"
    work.mkdir(exist_ok=True)
    started = time.perf_counter()
    results = []
    rust_results = []

    if "python" in args.tracks:
        python, env = interpreter()
        if "nyc311" in selected_sizes and not (work / "nyc311.xlsx").exists():
            raise SystemExit(
                f"{work / 'nyc311.xlsx'} is missing. See the README to build it."
            )
        import concurrent.futures

        missing = [s for s in selected_sizes if not (work / f"{s}.xlsx").exists()]
        if missing:
            with concurrent.futures.ProcessPoolExecutor() as pool:
                counts = [SIZES[size][0] for size in missing]
                list(pool.map(fixture, counts, [work / f"{s}.xlsx" for s in missing]))
        warmed = set()
        history = {}
        for size in selected_sizes:
            TIMEOUT = LARGE_TIMEOUT if size in LARGE_SIZES else 45
            case_runs = 1 if size in LARGE_SIZES else args.runs
            count, columns = SIZES[size]
            source = work / f"{size}.xlsx"
            source.read_bytes()  # Every case reads its input from the file cache.
            for scenario, libraries in tier_scenarios(size).items():
                for library in libraries:
                    if args.libraries and library not in args.libraries:
                        continue
                    output = work / "out.xlsx"
                    extra = {
                        "read": [source],
                        "write": [count, output],
                        "edit": [source, output, count],
                    }[scenario]
                    command = [
                        *python,
                        __file__,
                        "worker",
                        scenario,
                        library,
                        *map(str, extra),
                    ]
                    record = {
                        "size": size,
                        "rows": count,
                        "columns": columns,
                        "work_cells": workload_size(size, scenario),
                        "file_mib": source.stat().st_size / 2**20,
                        "scenario": scenario,
                        "library": library,
                    }
                    if size == "nyc311":
                        record["expected_cells"] = NYC311_CELLS
                    reason = predict_explosion(history, scenario, library, size, TIMEOUT)
                    if reason is not None:
                        record["skipped"] = reason
                    else:
                        warm = (scenario, library) not in warmed
                        warmed.add((scenario, library))
                        record.update(measure(command, env, case_runs, warm))
                        if "seconds" in record and output.exists():
                            record["output_mib"] = output.stat().st_size / 2**20
                    checked = check(record)
                    results.append(checked)
                    if "seconds" in checked or "timeout" in checked or "error" in checked:
                        history.setdefault((scenario, library), []).append(checked)
                    print(json.dumps(checked), flush=True)
                    print(progress(checked), file=sys.stderr, flush=True)
                    output.unlink(missing_ok=True)

    if "rust" in args.tracks:
        rust_results = run_rust_track(selected_sizes, work)

    minutes, seconds = divmod(round(time.perf_counter() - started), 60)
    print(f"Measured in {minutes} min {seconds} s.", file=sys.stderr)

    report = {
        "date": datetime.date.today().isoformat(),
        "machine": machine(),
        "os": operating_system(),
        "cpus": os.cpu_count(),
        "memory_gib": memory_gib(),
        "python": platform.python_version(),
        "versions": versions(),
        "runs": args.runs,
        "results": results,
        "rust_results": rust_results,
    }
    RESULTS.mkdir(exist_ok=True)
    saved = RESULTS / "results.json"
    if saved.exists():
        old = json.loads(saved.read_text(encoding="utf-8"))
        if "python" in args.tracks:
            kept = [
                r
                for r in old.get("results", [])
                if r["size"] not in selected_sizes and r["size"] in SIZES
            ]
            order = list(SIZES)
            report["results"] = sorted(kept + results, key=lambda r: order.index(r["size"]))
        else:
            report["results"] = old.get("results", [])
        if "rust" not in args.tracks:
            report["rust_results"] = old.get("rust_results", [])
    saved.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    write_report(report, "Python")


# ---------------------------------------------------------------- report


def write_report(report, title):
    when = f" on {report['date']}" if "date" in report else ""
    setup = [report["machine"]]
    if "memory_gib" in report:
        setup.append(f"{report['memory_gib']:.0f} GiB")
    setup += [report[key] for key in ("os",) if key in report]
    setup.append(f"Python {report['python']}")
    lines = [
        f"# {title} benchmark results",
        "",
        (
            f"Measured{when} with {', '.join(setup)}. Every library is pinned to "
            "the same single logical CPU. Time is the wall time of the whole process, including start-up and "
            "imports. Memory is the peak resident memory of the process. Each value "
            f"is the median of up to {report['runs']} runs."
        ),
        "",
        (
            "The × columns compare a library with the fastest library, or the one "
            "with the lowest peak memory, in the same table. 1.0× is the best."
        ),
        "",
    ]
    if "versions" in report:
        lines += ["| Package | Version |", "|---|---|"]
        lines += [f"| {name} | {v} |" for name, v in report["versions"].items()]
        lines.append("")
    groups = {}
    for record in report["results"]:
        groups.setdefault((record["scenario"], record["size"]), []).append(record)
    lines += summary(groups)
    for (scenario, size), records in groups.items():
        records = ranked(records)
        name = f"{scenario}-{size}"
        best = {key: low(records, key) for key in ("seconds", "peak_mib")}
        output = any("output_mib" in r for r in records)
        lines += [
            f"## {heading(scenario, size, records[0])}",
            "",
            f"![{scenario} {size}]({name}.svg)",
            "",
            "| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) "
            "| × lowest | " + ("Output (MiB) | " if output else "") + "Runs |",
            "|---|---:|---:|---:|---:|---:|" + ("---:|" if output else "") + "---:|",
        ]
        for record in records:
            library = record["library"]
            if "seconds" not in record:
                cells = ["–"] * (6 if output else 5)
                if record.get("skipped"):
                    cells[0] = f"skipped ({record['skipped']})"
                elif "timeout" in record:
                    note = " (estimated)" if record.get("estimated") else ""
                    cells[0] = f"> {record['timeout']}{note}"
                else:
                    cells[0] = f"failed: {record['error']}"
                lines.append(f"| {library} | " + " | ".join(cells) + " |")
                continue
            used = record.get("cpu_seconds")
            cells = [
                f"{record['seconds']:.3f}",
                ratio(record["seconds"], best["seconds"]),
                "–" if used is None else f"{used:.3f}",
                f"{record['peak_mib']:.1f}",
                ratio(record["peak_mib"], best["peak_mib"]),
            ]
            if output:
                size_mib = record.get("output_mib")
                cells.append("–" if size_mib is None else f"{size_mib:.1f}")
            cells.append(str(record.get("runs", "–")))
            lines.append(f"| {library} | " + " | ".join(cells) + " |")
        lines.append("")
        if any("timeout" in r and r.get("estimated") for r in records):
            lines += [
                (
                    "Estimated: the case took more than a tenth of the time limit "
                    "at the smaller size, so it was not run."
                ),
                "",
            ]
        (RESULTS / f"{name}.svg").write_text(
            chart(records, heading(scenario, size, records[0])), encoding="utf-8"
        )
    if report.get("rust_results"):
        lines += [
            "## Rust track (crabxl vs hypaxel)",
            "",
            "Compared directly in Rust (`headtohead`, single-threaded, same compression setting).",
            "",
            "| Scenario | Size | Library | Time (s) | Note |",
            "|---|---|---|---:|---|",
        ]
        for rec in report["rust_results"]:
            val = (
                f"{rec['seconds']:.3f}"
                if "seconds" in rec
                else (f"> {rec['timeout']}" if "timeout" in rec else f"failed: {rec.get('error', '')}")
            )
            lines.append(
                f"| {rec['scenario']} | {rec['size']} | {rec['library']} | {val} | {rec.get('summary', '')} |"
            )
        lines.append("")
    (RESULTS / "results.md").write_text("\n".join(lines), encoding="utf-8")


def heading(scenario, size, first):
    shape = f"{first['rows']:,} rows × {first.get('columns', 10)} columns"
    if scenario != "write" and "file_mib" in first:
        shape += f", {first['file_mib']:,.0f} MiB file"
    return f"{scenario.capitalize()}, {size} ({shape})"


def ranked(records):
    """Fastest first; cases without a time keep their order at the end."""
    return sorted(records, key=lambda r: r.get("seconds", float("inf")))


def low(records, key):
    return min((r[key] for r in records if key in r), default=None)


def ratio(value, best):
    return f"{value / best:.1f}×" if best else "–"


def crabxl(library):
    return library.startswith("crabxl")


def summary(groups):
    """The fastest and leanest library of each table next to the best CrabXL case."""
    lines = [
        "## Summary",
        "",
        "| Case | Fastest | Fastest CrabXL | Lowest memory | Lowest CrabXL memory |",
        "|---|---|---|---|---|",
    ]
    for (scenario, size), records in groups.items():
        done = [r for r in records if "seconds" in r]
        if not done:
            continue
        cells = []
        for key, unit, digits in (("seconds", "s", 3), ("peak_mib", "MiB", 1)):
            best = min(done, key=lambda r: r[key])
            ours = min(
                (r for r in done if crabxl(r["library"])),
                key=lambda r: r[key],
                default=None,
            )
            cells.append(f"{best['library']}, {best[key]:.{digits}f} {unit}")
            cells.append(
                "–"
                if ours is None
                else f"{ours['library']}, {ours[key]:.{digits}f} {unit} "
                f"({ratio(ours[key], best[key])})"
            )
        lines.append(f"| {scenario.capitalize()}, {size} | " + " | ".join(cells) + " |")
    return lines + [""]


def chart(records, title):
    """Two horizontal bar panels (time and memory) for one scenario and size."""
    label_width, panel, gap, bar, row = 250, 330, 40, 20, 28
    top = 64
    height = top + len(records) * row + 12
    width = label_width + 2 * panel + gap + 20
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="system-ui, sans-serif" '
            'font-size="13" role="img">'
        ),
        f"<title>{escape(title)}</title>",
        (
            "<style>text{fill:#24292f}.h{font-size:15px;font-weight:600}"
            ".t{font-weight:600}.n{fill:#57606a}.band{fill:#f6f8fa}"
            ".crabxl{fill:#d9480f}.other{fill:#8c959f}"
            "@media (prefers-color-scheme: dark){text{fill:#e6edf3}.n{fill:#9198a1}"
            ".band{fill:#161b22}.other{fill:#6e7681}.crabxl{fill:#f76707}}</style>"
        ),
        f'<text class="h" x="10" y="22">{escape(title)}</text>',
    ]
    for index in range(len(records)):
        if index % 2 == 0:
            y = top + index * row - 4
            parts.append(
                f'<rect class="band" x="0" y="{y}" width="{width}" height="{row}"/>'
            )
    for index, (key, name, unit) in enumerate(
        [("seconds", "Time", "s"), ("peak_mib", "Peak memory", "MiB")]
    ):
        x0 = label_width + index * (panel + gap)
        best = low(records, key)
        scale = max((r[key] for r in records if key in r), default=1) or 1
        parts.append(
            f'<text class="t" x="{x0}" y="48">{name} ({unit}, lower is better)</text>'
        )
        for position, record in enumerate(records):
            y = top + position * row
            if index == 0:
                parts.append(
                    f'<text x="{label_width - 12}" y="{y + 15}" text-anchor="end">'
                    f"{escape(record['library'])}</text>"
                )
            if key not in record:
                text = "failed"
                if record.get("skipped"):
                    text = "skipped (slow)"
                elif "timeout" in record:
                    text = f"> {record['timeout']} s"
                    text += " (estimated)" if record.get("estimated") else " (timeout)"
                parts.append(f'<text class="n" x="{x0}" y="{y + 15}">{text}</text>')
                continue
            length = max(2, record[key] / scale * (panel - 110))
            css = "crabxl" if crabxl(record["library"]) else "other"
            value = record[key]
            value = (
                f"{value:.0f}"
                if key == "peak_mib"
                else f"{value:.{3 if value < 1 else 2}f}"
            )
            parts.append(
                f'<rect class="{css}" x="{x0}" y="{y}" width="{length:.1f}" '
                f'height="{bar}" rx="3"/>'
            )
            parts.append(
                f'<text x="{x0 + length + 6:.1f}" y="{y + 15}">{value} '
                f'<tspan class="n">{ratio(record[key], best)}</tspan></text>'
            )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        worker(sys.argv[2:])
    else:
        main()
