# Python benchmark results

Machine: Windows 11, AMD Ryzen 5 5600G with Radeon Graphics. Every library is pinned to the same single logical CPU. Median of 3 runs. Time is the wall time of the whole process. Memory is the peak resident memory of the process.

Python 3.15.2. crabxl 0.6.0, wolfxl 2.0.38, oxlsx 0.2.0, python-calamine 0.10.0, fastexcel 0.21.0, XlsxWriter 3.3.5, openpyxl 3.1.5.

## Read, small (10,000 rows × 10 columns, 1 MiB file)

![read small](read-small.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Reader) | 0.293 | 0.281 | 29.3 |
| crabxl (Workbook) | 0.307 | 0.297 | 36.0 |
| crabxl.openpyxl (read_only) | 0.419 | 0.375 | 30.0 |
| crabxl.openpyxl | 0.385 | 0.344 | 34.3 |
| wolfxl (read_only) | 0.777 | 0.719 | 39.3 |
| wolfxl | 0.813 | 0.750 | 66.7 |
| oxlsx | 0.445 | 0.422 | 136.3 |
| python-calamine (iter_rows) | 0.236 | 0.203 | 28.2 |
| python-calamine | 0.235 | 0.234 | 29.4 |
| fastexcel | 0.314 | 0.281 | 38.0 |
| openpyxl (read_only) | 1.217 | 1.188 | 33.9 |
| openpyxl | 1.531 | 1.500 | 72.9 |

## Write, small (10,000 rows × 10 columns)

![write small](write-small.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Writer) | 0.359 | 0.328 | 27.4 |
| crabxl (Workbook) | 0.371 | 0.328 | 33.7 |
| crabxl.openpyxl (write_only) | 0.593 | 0.531 | 30.6 |
| crabxl.openpyxl | 0.433 | 0.406 | 34.0 |
| wolfxl (write_only) | 0.953 | 0.859 | 41.3 |
| wolfxl | 0.826 | 0.750 | 63.9 |
| oxlsx | 11.402 | 11.266 | 112.1 |
| XlsxWriter (constant_memory) | 0.909 | 0.844 | 43.3 |
| XlsxWriter | 0.855 | 0.812 | 45.3 |
| openpyxl (write_only) | 1.666 | 1.609 | 33.7 |
| openpyxl | 1.603 | 1.547 | 68.4 |

## Edit, small (10,000 rows × 10 columns, 1 MiB file)

![edit small](edit-small.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Workbook) | 0.447 | 0.359 | 28.8 |
| crabxl.openpyxl | 0.663 | 0.594 | 31.0 |
| wolfxl (modify) | 1.833 | 1.734 | 79.1 |
| oxlsx | 1.118 | 1.047 | 98.8 |
| openpyxl | 2.577 | 2.453 | 81.9 |

## Read, medium (100,000 rows × 10 columns, 6 MiB file)

![read medium](read-medium.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Reader) | 1.047 | 1.000 | 34.6 |
| crabxl (Workbook) | 0.797 | 0.766 | 80.7 |
| crabxl.openpyxl (read_only) | 0.832 | 0.812 | 34.0 |
| crabxl.openpyxl | 0.885 | 0.875 | 77.4 |
| wolfxl (read_only) | 1.408 | 1.328 | 61.6 |
| wolfxl | 1.939 | 1.859 | 62.0 |
| oxlsx | 4.206 | 4.141 | 1472.2 |
| python-calamine (iter_rows) | 0.952 | 0.875 | 94.6 |
| python-calamine | 0.939 | 0.906 | 105.8 |
| fastexcel | 0.665 | 0.641 | 96.9 |

## Write, medium (100,000 rows × 10 columns)

![write medium](write-medium.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Writer) | 1.605 | 1.453 | 27.2 |
| crabxl (Workbook) | 1.685 | 1.609 | 75.8 |
| crabxl.openpyxl (write_only) | 1.740 | 1.688 | 30.6 |
| crabxl.openpyxl | 1.710 | 1.656 | 75.9 |
| wolfxl (write_only) | 2.542 | 2.484 | 49.9 |
| wolfxl | 2.223 | 2.047 | 298.6 |
| oxlsx | > 120 | – | – |
| XlsxWriter (constant_memory) | 5.713 | 5.562 | 43.3 |
| XlsxWriter | 4.977 | 4.906 | 183.0 |

## Edit, medium (100,000 rows × 10 columns, 6 MiB file)

![edit medium](edit-medium.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Workbook) | 1.794 | 1.750 | 35.4 |
| crabxl.openpyxl | 2.205 | 2.125 | 36.7 |
| wolfxl (modify) | 4.812 | 4.750 | 444.4 |
| oxlsx | 13.784 | 13.406 | 1261.6 |

## Read, nyc311 (1,000,001 rows × 41 columns, 210 MiB file)

![read nyc311](read-nyc311.svg)

| Library | Time (s) | CPU time (s) | Peak memory (MiB) |
|---|---:|---:|---:|
| crabxl (Reader) | 18.408 | 18.094 | 193.4 |
| crabxl.openpyxl (read_only) | 13.890 | 13.766 | 165.3 |
| wolfxl (read_only) | 22.125 | 21.859 | 801.6 |
| python-calamine (iter_rows) | 24.342 | 24.188 | 2500.1 |
| fastexcel | 17.247 | 17.141 | 2658.7 |
| crabxl (Workbook) | 19.995 | 19.797 | 1865.7 |
| crabxl.openpyxl | 17.785 | 17.453 | 1829.4 |
| python-calamine | 26.716 | 26.406 | 4022.9 |
