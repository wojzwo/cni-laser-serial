# CNI FL-CW model catalog

Source inventory reviewed 2026-11-28: [CNI FL-CW overview](https://www.cnilaser.com/CW-Fiber-Laser.htm)
and its 15 datasheets, covering 23 standard families. Ratings are offered nominal
configurations, not a single device's adjustable output range. Named suffixes are
included only where the datasheet uses them; a dash denotes an unlabelled layout.

| Family | Wavelength (nm) | Nominal rating (W) | Named suffixes | Datasheet | Layout notes |
| --- | ---: | ---: | --- | --- | --- |
| `FL-488-CW` | 488 | 0.001–0.1 | — | [FL-488-CW.pdf](https://www.cnilaser.com/PDF/FL-488-CW.pdf) | Fundamental + second-harmonic units |
| `FL-589-CW` | 589 | 0.001–0.5 | — | [FL-589-CW.pdf](https://www.cnilaser.com/PDF/FL-589-CW.pdf) | Fundamental + second-harmonic units |
| `FL-620-CW` | 620 | 0.001–0.5 | — | [FL-620-CW.pdf](https://www.cnilaser.com/PDF/FL-620-CW.pdf) | Fundamental + second-harmonic units |
| `FL-976-CW` | 976 | 1–2 | — | [FL-976-CW.pdf](https://www.cnilaser.com/PDF/FL-976-CW.pdf) | II-sized drawing, no suffix |
| `FL-1018-CW` | 1018 | 1–10 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); larger drawing not applicable to listed range |
| `FL-1030-CW` | 1030 | 1–100 | I, II, III | [FL-1030-CW.pdf](https://www.cnilaser.com/PDF/FL-1030-CW.pdf) | Integrated driver; see variant table |
| `FL-1040-CW` | 1040 | 1–100 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); III-sized (>50 W) |
| `FL-1050-CW` | 1050 | 1–100 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); III-sized (>50 W) |
| `FL-1053-CW` | 1053 | 1–200 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); III-sized (>50 W) |
| `FL-1060-CW` | 1060 | 1–200 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); III-sized (>50 W) |
| `FL-1064-CW` | 1064 | 1–500 | I, II, III | [FL-10xx-CW.pdf](https://www.cnilaser.com/PDF/FL-10xx-CW.pdf) | Integrated driver; see variant table |
| `FL-1070-CW` | 1070 | 1–200 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); III-sized (>50 W) |
| `FL-1080-CW` | 1080 | 1–500 | I, II, III | [FL-10xx-CW.pdf](https://www.cnilaser.com/PDF/FL-10xx-CW.pdf) | Integrated driver; see variant table |
| `FL-1090-CW` | 1090 | 1–20 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); larger drawing not applicable to listed range |
| `FL-1100-CW` | 1100 | 1–10 | — | [FL-1xxx-CW.pdf](https://www.cnilaser.com/PDF/FL-1xxx-CW.pdf) | II-sized (1–50 W); larger drawing not applicable to listed range |
| `FL-1120-CW` | 1120 | 1–20 | — | [FL-1120-CW.pdf](https://www.cnilaser.com/PDF/FL-1120-CW.pdf) | II-sized drawing, no suffix |
| `FL-1178-CW` | 1178 | 1–10 | — | [FL-1178-CW.pdf](https://www.cnilaser.com/PDF/FL-1178-CW.pdf) | II-sized drawing, no suffix |
| `FL-1240-CW` | 1240 | 1–15 | — | [FL-1240-CW.pdf](https://www.cnilaser.com/PDF/FL-1240-CW.pdf) | II-sized drawing, no suffix |
| `FL-1270-CW` | 1270 | 1 | — | [FL-1270-CW.pdf](https://www.cnilaser.com/PDF/FL-1270-CW.pdf) | II-sized drawing, no suffix |
| `FL-1310-CW` | 1310 | 1–5 | — | [FL-1310-CW.pdf](https://www.cnilaser.com/PDF/FL-1310-CW.pdf) | II-sized drawing, no suffix |
| `FL-1484-CW` | 1484 | 1–10 | — | [FL-1484-CW.pdf](https://www.cnilaser.com/PDF/FL-1484-CW.pdf) | II-sized drawing, no suffix |
| `FL-1550-CW` | 1550 | 1–20 | I, II | [FL-1550-CW.pdf](https://www.cnilaser.com/PDF/FL-1550-CW.pdf) | Family-specific layouts; see variant table |
| `FL-1940-CW` | 1940 | 1–100 | I, II, III | [FL-1940-CW.pdf](https://www.cnilaser.com/PDF/FL-1940-CW.pdf) | Family-specific layouts; see variant table |

## Driver and enclosure layouts

| Layout group | Wavelengths (nm) | Datasheets |
| --- | --- | --- |
| II-like only | 488, 589, 620, 976, 1120, 1178, 1240, 1270, 1310, 1484 | 10 individual sheets |
| II-like / III-like | 1018, 1040, 1050, 1053, 1060, 1070, 1090, 1100 | FL-1xxx-CW.pdf |
| Explicit I / II / III | 1030, 1064, 1080 | FL-1030-CW.pdf, FL-10xx-CW.pdf (1064/1080) |
| Family-specific I / II | 1550 | FL-1550-CW.pdf |
| Family-specific I / II / III | 1940 | FL-1940-CW.pdf |

II-like means a comparable enclosure, not a confirmed electronics or firmware
identity. The ten individual II-like sheets show an 8 kg, 483 × 411 × 89 mm
housing; the visible-light 488/589/620 sheets additionally depict a second-harmonic
assembly (252 × 114 × 38 mm, 1 kg), not an alternative driver. The shared
FL-1xxx-CW sheet shows a II-like 8 kg, 411 × 483 × 89 mm housing (1–50 W)
and a III-like 33 kg, 612.5 × 482 × 178 mm housing (>50 W). Within the listed
ratings, 1018/1090/1100 only use the smaller range; the other five span both.
Neither layout has a formal Roman numeral in that sheet.

### Explicit manufacturer variants

Dimensions in mm (L × W × H); ratings in W. Variant labels are family-local;
endpoints overlap, so nominal power alone does not determine the enclosure.

| Family/designation | Rating (W) | Dimensions (mm) | Mass (kg) | Supply |
| --- | ---: | --- | ---: | --- |
| FL-1030-CW-I / FL-10xx-CW-I (1064/1080) | 1–10 | 247 × 200 × 65 | 3.5 | 12 V DC |
| FL-1030-CW-II / FL-10xx-CW-II (1064/1080) | 10–50 | 483 × 411 × 89 | 8 | 220 V AC |
| FL-1030-CW-III | 50–100 | 482 × 612.5 × 178 | 33 | 220 V AC |
| FL-10xx-CW-III (1064/1080) | 50–500 | 482 × 612.5 × 178 | 33 | 220 V AC |
| FL-1550-CW-I | 1–10 | 247 × 200 × 65 | 3.5 | 12 V DC, 11.5 A |
| FL-1550-CW-II | 10–20 | 270 × 261 × 75 | 6 | 24 V DC, 21 A |
| FL-1940-CW-I | 1–10 | 483 × 411 × 89 | 8 | 110/220 V AC (family) |
| FL-1940-CW-II | 10–80 | 383 × 483 × 134 | 20 | 110/220 V AC (family) |
| FL-1940-CW-III | 80–100 | 689 × 481 × 132 | 30 | 110/220 V AC (family) |

The 1030/1064/1080 and 1550 sheets explicitly describe integrated drivers.
The 1940 sheet names layouts, not electronics revisions. Optional external AC
supplies for 1030/1064/1080-I and 1550 are not separate drivers.

## Source discrepancies and custom models

- FL-1270-CW: overview 1 W; PDF 1 mW–1 W.
- FL-1484-CW: overview and PDF title 1–10 W; PDF table 1 mW–10 W.
- FL-1940-CW: the table specifies water cooling above 30 W, but variant
  footnotes specify air cooling through 80 W and water cooling for III.
- Custom wavelengths include 1078, 1104, 1123, 1132, 1133, 1160, 1192, 1193,
  1258, 1260, 1292, 1311, 1331, 1334, 1370, 1392, 1414, 1417, 1458, 1480, 1510 nm.

The typed catalog follows the overview. Confirm actual ratings and construction
with CNI; these tables are not installation specifications.

## Typed catalog and verified presets

`MODEL_FAMILIES` and `HARDWARE_VERIFIED_MODELS` are immutable mappings exported
from `cni_laser_serial.devices.flcw`. Only `FL_1064_CW_20W` (`FL-10xx-CW-II` layout) is
hardware-verified, on Linux/WSL2 with a PL2303GT adapter. `FL_XXXX_CW` is the
unverified generic preset; both use the same `FLCWLaser` class.

`LaserSpec` contains only the model name, nominal wavelength and rated power.
Device construction fills missing values from recognized name fragments; explicit
values take precedence and unrecognized values remain `None`. For example,
`FL-488-CW-250mW` resolves to 488 nm and 0.25 W. Standalone resolution is
available through `resolve_laser_spec()` from `cni_laser_serial.devices.flcw`.
The catalog and verified model registry do not participate in name inference.

Driver and enclosure designations are documentation only. They do not select a
protocol or establish firmware compatibility. `FLCWSession` implements the
binary protocol in [protocol.md](protocol.md); no manufacturer protocol version
is known. The offered nominal ratings are distinct from the adjustable output
specifications and the 1–100 controller register range.

`laser.info.matches_verified_model` compares the declared model and nominal
ratings to a verified preset. It cannot identify the connected unit, its enclosure
or its firmware. Record the actual construction and tested communication when
adding a verified preset. Other configurations remain unverified.
