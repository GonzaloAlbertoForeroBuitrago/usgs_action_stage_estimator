# Blind rising limbs · research record

This is the current research workflow. Preserve the input station files. Do not detect peaks again. No Action Stage or prior estimates in fitting, filtering, derivative calculations, window selection, tie-breaking, fallback or clipping. Freeze each prediction set before joining evaluation data by state and string USGS ID. Without a compatible reference, do not invent an error.

## Evidence for the rule, not a new validation of the wheel

The original blind run covered 3,163 pre-screened stations. The cohort used reference coverage and datum review for evaluation; it is not an unscreened sample of all USGS gauges. Of 472,684 eligible rises, the strict peak-or-rise rule selected 151,524. This fixed rule uses no learned weights. Its scientific performance is exploratory, not independent prospective validation. The package adds diagnostics, not an accuracy claim.

| Joint signal error in ft | Stations |
|---|---:|
| Below -5 | 955 |
| [-5,0) | 1,817 |
| Exactly 0 | 0 |
| (0,+5] | 267 |
| Above +5 | 14 |
| No estimate | 110 |

3,053 valid; 1,816 strictly inside (-5,0); 2,084 within ±5; 1,236 valid outside the preferred band. Minimum -27.6875 ft; maximum +8.1275 ft. The secondary [-10,0) band contains 2,488 estimates. Both tails matter. Missing stations are not included in the histogram.

### Signed-error histogram · 1 ft bins

Left edge in ft, station count and a bar (approximately 15 stations per block, minimum one for nonempty bins). All 3,053 finite errors are included; bins are left-closed, right-open.

```text
-28   1  ▏
-27   0
-26   3  ▏
-25   1  ▏
-24   3  ▏
-23   2  ▏
-22   4  ▏
-21  12  █
-20   4  ▏
-19  13  █
-18   4  ▏
-17  15  █
-16  15  █
-15  23  ██
-14  29  ██
-13  35  ██
-12  56  ████
-11  64  ████
-10  72  █████
 -9  98  ███████
 -8 139  █████████
 -7 161  ███████████
 -6 201  █████████████
 -5 258  █████████████████
 -4 372  █████████████████████████
 -3 389  ██████████████████████████
 -2 434  █████████████████████████████
 -1 364  ████████████████████████
  0 147  ██████████
  1  59  ████
  2  32  ██
  3  22  █
  4   7  ▏
  5   7  ▏
  6   3  ▏
  7   3  ▏
  8   1  ▏
```

### Reproduction identifiers (SHA-256)

- Blind research script: `c2834a93fdc9b79a2982f33159e84ef8ae56824ffdf9eec89dac4c538f20c041`
- Original predictions CSV, all research variants: `169d0a9fc30101b65958f269b77bfcb2e06f7e34f121d8d815a2de315ff56d1e`
- Selected events CSV: `aeb0a441f2fed4debfc84e88140f7f8adb11de00a2090b163575e61768369d5f`
- Station roster CSV: `44f159829fc4a5ecf3c98214a705ffd92799e16a2fbda4e0542ae94560bcaded`

## Change control

The original script ran with pandas 2.3.3, NumPy 2.4.6 and PyArrow 26.0.1. Do not assume a national replay of refactored code until it is checked on the full audited Parquet inventories. For release, check the precise commit, portable suite, Ruff, distribution metadata and a clean wheel install including the detector Parquet round trip. Use the GitHub Release workflow only after checks pass. Verify the wheel and source archive on PyPI separately.

The next experiment should compare fixed station-local percentile rules, then examine stage, rise-rate and acceleration moments, changing only one factor per run. Keep the roster fixed, record which stations gain or lose a prediction, check both tails and use separate, untouched stations for confirmation. Do not optimize an individual station against its known threshold. Never use these candidates for operational decisions.
