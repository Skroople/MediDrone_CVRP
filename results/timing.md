# Timing (Task 6)

Hardware: Apple M3 Pro, 11 logical CPUs, Darwin 27.0.0, Python 3.13.13

| Measurement | Fitted slope | Predicted exponent |
|---|---|---|
| TS iteration | 2.05 | 2 |
| GA generation (fleet-limited Split) | 1.84 | 2 |
| Split, unlimited fleet | 1.08 | 1 |
| Split, at most K routes | 1.86 | 2 |
| Relocate neighbourhood, delta evaluation O(1) per move | 2.06 | 2 |
| Relocate neighbourhood, full re-evaluation O(n) per move | 2.92 | 3 |

| n | Delta (s) | Full (s) | Speed-up |
|---|---|---|---|
| 25 | 0.0001 | 0.0014 | 11x |
| 50 | 0.0005 | 0.0106 | 21x |
| 100 | 0.0021 | 0.0756 | 35x |
| 200 | 0.0089 | 0.6165 | 70x |
