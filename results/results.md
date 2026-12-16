# Python benchmark results

Measured on 2026-12-16 with Intel(R) Xeon(R) Processor, 31 GiB, Ubuntu 22.04.5 LTS, Python 3.13.18. Every library is pinned to the same single logical CPU. Time is the wall time of the whole process, including start-up and imports. Memory is the peak resident memory of the process. Each value is the median of up to 3 runs.

The × columns compare a library with the fastest library, or the one with the lowest peak memory, in the same table. 1.0× is the best.

| Package | Version |
|---|---|
| crabxl | 0.6.0 |
| wolfxl | 2.0.38 |
| oxlsx | 0.3.0 |
| python-calamine | 0.10.0 |
| fastexcel | 0.22.0 |
| hypaxel | 0.5.0 |
| XlsxWriter | 3.3.6 |
| openpyxl | 3.1.5 |

## Summary

| Case | Fastest | Fastest CrabXL | Lowest memory | Lowest CrabXL memory |
|---|---|---|---|---|
| Read, small | hypaxel, 0.066 s | crabxl (Reader), 0.107 s (1.6×) | hypaxel, 22.3 MiB | crabxl.openpyxl (read_only), 33.6 MiB (1.5×) |
| Write, small | hypaxel, 0.071 s | crabxl (Writer), 0.151 s (2.1×) | hypaxel, 21.9 MiB | crabxl (Writer), 28.7 MiB (1.3×) |
| Edit, small | crabxl (Workbook), 0.200 s | crabxl (Workbook), 0.200 s (1.0×) | crabxl (Workbook), 33.3 MiB | crabxl (Workbook), 33.3 MiB (1.0×) |
| Read, medium | hypaxel, 0.237 s | crabxl.openpyxl (read_only), 0.435 s (1.8×) | hypaxel, 24.4 MiB | crabxl.openpyxl (read_only), 37.5 MiB (1.5×) |
| Write, medium | hypaxel, 0.274 s | crabxl (Writer), 0.927 s (3.4×) | hypaxel, 21.8 MiB | crabxl (Writer), 28.7 MiB (1.3×) |
| Edit, medium | crabxl (Workbook), 1.342 s | crabxl (Workbook), 1.342 s (1.0×) | crabxl (Workbook), 39.7 MiB | crabxl (Workbook), 39.7 MiB (1.0×) |
| Read, nyc311 | hypaxel, 6.396 s | crabxl.openpyxl (read_only), 12.184 s (1.9×) | hypaxel, 41.1 MiB | crabxl.openpyxl (read_only), 74.5 MiB (1.8×) |

## Read, small (10,000 rows × 10 columns, 1 MiB file)

![read small](read-small.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Runs |
|---|---:|---:|---:|---:|---:|---:|
| hypaxel | 0.066 | 1.0× | 0.067 | 22.3 | 1.0× | 2 |
| fastexcel | 0.104 | 1.6× | 0.104 | 58.1 | 2.6× | 2 |
| crabxl (Reader) | 0.107 | 1.6× | 0.108 | 34.5 | 1.5× | 2 |
| python-calamine (iter_rows) | 0.107 | 1.6× | 0.108 | 27.5 | 1.2× | 2 |
| python-calamine | 0.107 | 1.6× | 0.108 | 28.5 | 1.3× | 2 |
| crabxl (Workbook) | 0.111 | 1.7× | 0.113 | 41.1 | 1.8× | 2 |
| crabxl.openpyxl (read_only) | 0.118 | 1.8× | 0.119 | 33.6 | 1.5× | 2 |
| crabxl.openpyxl | 0.125 | 1.9× | 0.126 | 37.4 | 1.7× | 2 |
| wolfxl (read_only) | 0.178 | 2.7× | 0.179 | 35.7 | 1.6× | 2 |
| wolfxl | 0.218 | 3.3× | 0.219 | 64.0 | 2.9× | 2 |
| oxlsx | 0.302 | 4.6× | 0.303 | 149.1 | 6.7× | 2 |
| openpyxl (read_only) | 0.493 | 7.4× | 0.494 | 30.7 | 1.4× | 2 |
| openpyxl | 0.756 | 11.4× | 0.757 | 70.2 | 3.1× | 2 |

## Write, small (10,000 rows × 10 columns)

![write small](write-small.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Output (MiB) | Runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| hypaxel | 0.071 | 1.0× | 0.073 | 21.9 | 1.0× | 0.5 | 2 |
| crabxl (Writer) | 0.151 | 2.1× | 0.150 | 28.7 | 1.3× | 0.6 | 2 |
| crabxl (Workbook) | 0.171 | 2.4× | 0.168 | 38.2 | 1.7× | 0.6 | 2 |
| crabxl.openpyxl | 0.174 | 2.4× | 0.175 | 35.8 | 1.6× | 0.6 | 2 |
| crabxl.openpyxl (write_only) | 0.178 | 2.5× | 0.179 | 32.7 | 1.5× | 0.6 | 2 |
| wolfxl | 0.220 | 3.1× | 0.221 | 60.4 | 2.8× | 1.0 | 3 |
| wolfxl (write_only) | 0.243 | 3.4× | 0.244 | 36.6 | 1.7× | 1.0 | 3 |
| XlsxWriter | 0.443 | 6.2× | 0.444 | 38.5 | 1.8× | 0.6 | 3 |
| XlsxWriter (constant_memory) | 0.447 | 6.3× | 0.447 | 25.2 | 1.2× | 0.6 | 2 |
| openpyxl | 0.815 | 11.4× | 0.817 | 64.0 | 2.9× | 0.6 | 2 |
| openpyxl (write_only) | 0.828 | 11.6× | 0.829 | 28.6 | 1.3× | 0.6 | 3 |
| oxlsx | 19.309 | 270.3× | 19.306 | 112.8 | 5.1× | 0.6 | 1 |

## Edit, small (10,000 rows × 10 columns, 1 MiB file)

![edit small](edit-small.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Output (MiB) | Runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| crabxl (Workbook) | 0.200 | 1.0× | 0.199 | 33.3 | 1.0× | 0.6 | 3 |
| crabxl.openpyxl | 0.236 | 1.2× | 0.231 | 34.5 | 1.0× | 0.6 | 2 |
| wolfxl (modify) | 0.414 | 2.1× | 0.415 | 76.3 | 2.3× | 0.7 | 2 |
| oxlsx | 0.811 | 4.1× | 0.811 | 103.9 | 3.1× | 0.6 | 3 |
| openpyxl | 1.412 | 7.1× | 1.414 | 79.0 | 2.4× | 0.6 | 3 |

## Read, medium (100,000 rows × 10 columns, 6 MiB file)

![read medium](read-medium.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Runs |
|---|---:|---:|---:|---:|---:|---:|
| hypaxel | 0.237 | 1.0× | 0.238 | 24.4 | 1.0× | 3 |
| crabxl.openpyxl (read_only) | 0.435 | 1.8× | 0.436 | 37.5 | 1.5× | 3 |
| fastexcel | 0.447 | 1.9× | 0.448 | 99.3 | 4.1× | 3 |
| crabxl (Reader) | 0.464 | 2.0× | 0.465 | 39.3 | 1.6× | 2 |
| crabxl.openpyxl | 0.541 | 2.3× | 0.542 | 80.7 | 3.3× | 3 |
| crabxl (Workbook) | 0.556 | 2.3× | 0.557 | 85.6 | 3.5× | 3 |
| wolfxl (read_only) | 0.780 | 3.3× | 0.781 | 57.7 | 2.4× | 2 |
| python-calamine | 0.964 | 4.1× | 0.965 | 106.8 | 4.4× | 3 |
| wolfxl | 0.968 | 4.1× | 0.969 | 57.7 | 2.4× | 3 |
| python-calamine (iter_rows) | 0.999 | 4.2× | 1.000 | 93.9 | 3.8× | 3 |
| oxlsx | 5.046 | 21.3× | 5.045 | 1629.5 | 66.8× | 3 |

## Write, medium (100,000 rows × 10 columns)

![write medium](write-medium.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Output (MiB) | Runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| hypaxel | 0.274 | 1.0× | 0.275 | 21.8 | 1.0× | 5.4 | 2 |
| crabxl (Writer) | 0.927 | 3.4× | 0.924 | 28.7 | 1.3× | 5.8 | 3 |
| crabxl.openpyxl (write_only) | 1.046 | 3.8× | 1.045 | 32.7 | 1.5× | 5.8 | 3 |
| crabxl (Workbook) | 1.070 | 3.9× | 1.062 | 81.5 | 3.7× | 5.8 | 2 |
| wolfxl | 1.238 | 4.5× | 1.240 | 293.5 | 13.5× | 10.0 | 2 |
| crabxl.openpyxl | 1.308 | 4.8× | 1.308 | 78.8 | 3.6× | 5.8 | 3 |
| wolfxl (write_only) | 1.384 | 5.0× | 1.382 | 45.6 | 2.1× | 10.0 | 2 |
| XlsxWriter (constant_memory) | 4.154 | 15.1× | 4.128 | 25.2 | 1.2× | 5.6 | 3 |
| XlsxWriter | 4.818 | 17.6× | 4.807 | 163.0 | 7.5× | 5.8 | 3 |
| oxlsx | > 120 (estimated) | – | – | – | – | – |

Estimated: the case took more than a tenth of the time limit at the smaller size, so it was not run.

## Edit, medium (100,000 rows × 10 columns, 6 MiB file)

![edit medium](edit-medium.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Output (MiB) | Runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| crabxl (Workbook) | 1.342 | 1.0× | 1.338 | 39.7 | 1.0× | 6.0 | 2 |
| crabxl.openpyxl | 1.620 | 1.2× | 1.617 | 40.1 | 1.0× | 6.0 | 2 |
| wolfxl (modify) | 3.943 | 2.9× | 3.943 | 424.8 | 10.7× | 6.9 | 2 |
| oxlsx | 14.991 | 11.2× | 14.987 | 1359.7 | 34.3× | 5.8 | 1 |

## Read, nyc311 (1,000,001 rows × 41 columns, 173 MiB file)

![read nyc311](read-nyc311.svg)

| Library | Time (s) | × fastest | CPU time (s) | Peak memory (MiB) | × lowest | Runs |
|---|---:|---:|---:|---:|---:|---:|
| hypaxel | 6.396 | 1.0× | 6.389 | 41.1 | 1.0× | 3 |
| crabxl.openpyxl (read_only) | 12.184 | 1.9× | 12.184 | 74.5 | 1.8× | 1 |
| crabxl (Reader) | 15.168 | 2.4× | 15.163 | 86.5 | 2.1× | 1 |
| crabxl.openpyxl | 15.681 | 2.5× | 15.678 | 1745.0 | 42.5× | 1 |
| crabxl (Workbook) | 17.171 | 2.7× | 17.172 | 1768.9 | 43.0× | 1 |
| fastexcel | 17.376 | 2.7× | 17.372 | 2703.5 | 65.8× | 1 |
| wolfxl (read_only) | 19.060 | 3.0× | 19.053 | 194.3 | 4.7× | 1 |
| python-calamine | 22.642 | 3.5× | 22.639 | 3982.3 | 96.9× | 1 |
| python-calamine (iter_rows) | 23.097 | 3.6× | 23.095 | 2386.4 | 58.1× | 1 |
