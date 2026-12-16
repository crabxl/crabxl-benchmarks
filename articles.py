# /// script
# requires-python = ">=3.13"
# dependencies = ["crabxl-openpyxl>=0.6.0", "openpyxl==3.1.5", "lxml"]
# ///
"""Time the cases of the "Why is openpyxl slow" article: 20,000 rows, 10 columns.

    uv run articles.py

Each time is the median of three runs in one process, without start-up.
"""

import importlib
import io
import statistics
import time
from importlib.metadata import version

ROWS, COLS, RUNS = 20_000, 10, 3


def build(lib):
    book = lib.Workbook()
    sheet = book.active
    for r in range(ROWS):
        sheet.append([r, r * 1.5, f"item-{r % 1000}", f"row {r} text", r % 2 == 0] * 2)
    return book, sheet


def saved(lib):
    book, _ = build(lib)
    out = io.BytesIO()
    book.save(out)
    return out


def read_all(lib, sheet):
    cells = sum(len(row) for row in sheet.iter_rows(values_only=True))
    assert cells == ROWS * COLS, cells


def cases(lib):
    """Name, setup and timed function. The setup is not timed."""
    styles = importlib.import_module(lib.__name__ + ".styles")
    side = styles.Side(style="thin")

    def read_cells(sheet):
        assert (
            sum(1 for row in sheet.iter_rows() for c in row if c.value is not None)
            == ROWS * COLS
        )

    def write_cells(_):
        sheet = lib.Workbook().active
        for r in range(1, ROWS + 1):
            for c in range(1, COLS + 1):
                sheet.cell(row=r, column=c, value=r * c)

    def style(sheet):
        for row in sheet.iter_rows():
            for c in row:
                c.font = styles.Font(bold=True)
                c.fill = styles.PatternFill("solid", fgColor="DDEBF7")
                c.border = styles.Border(left=side, right=side)
                c.alignment = styles.Alignment(horizontal="center")

    def max_row(_):
        sheet = lib.Workbook().active
        for r in range(5_000):
            sheet.cell(row=sheet.max_row + 1, column=1, value=r)

    def round_trip(_):
        read_all(lib, lib.load_workbook(saved(lib)).active)

    def edit(data):
        data.seek(0)
        book = lib.load_workbook(data)
        for r in range(1, 2_001):
            book.active.cell(row=r, column=2, value="changed")
        book.save(io.BytesIO())

    sheet = lambda: build(lib)[1]
    none = lambda: None
    return [
        ("append", none, lambda _: build(lib)),
        ("read values_only", sheet, lambda s: read_all(lib, s)),
        ("read Cell objects", sheet, read_cells),
        ("write ws.cell()", none, write_cells),
        ("style every cell", sheet, style),
        ("5,000 max_row + 1", none, max_row),
        ("build and save", none, lambda _: saved(lib)),
        ("build, save, open, read", none, round_trip),
        ("open, edit 2,000, save", lambda: saved(lib), edit),
    ]


def measure(setup, work):
    times = []
    for _ in range(RUNS):
        state = setup()
        start = time.perf_counter()
        work(state)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


if __name__ == "__main__":
    print(
        "openpyxl", version("openpyxl"), "crabxl-openpyxl", version("crabxl-openpyxl")
    )
    libs = [importlib.import_module(n) for n in ("openpyxl", "crabxl_openpyxl")]
    for theirs, ours in zip(*map(cases, libs)):
        print(
            f"| {theirs[0]} | {measure(*theirs[1:]):.2f} | {measure(*ours[1:]):.2f} |",
            flush=True,
        )
