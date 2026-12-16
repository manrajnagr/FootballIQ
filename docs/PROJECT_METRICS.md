# Measured project results

Local run on 15 December 2026 with Python 3.12.10. Results are recorded in [metrics.json](../artifacts/metrics.json), [predictions.csv](../artifacts/predictions.csv) and [sources.json](../data/sources.json).

| Measure | Observed value |
|---|---:|
| Historical files | 25 |
| Source records | 8,908 |
| Scored records | 8,897 |
| Unusable records | 11 |
| Eligible training matches | 4,963 |
| Eligible validation matches | 1,597 |
| Eligible test matches | 1,606 |
| Scored matches excluded by history threshold | 731 |
| Original local tests passed | 16 |
| Initial expanded suite passed | 43 |
| Release suite passed on Windows · 16 December 2026 | 45 |
| Release suite passed on Debian Linux · 16 December 2026 | 45 |
| Sections checked in Chromium | 6 |

| Split and method | Accuracy | Log loss | Brier | Top-label ECE |
|---|---:|---:|---:|---:|
| Validation · training prior | 42.33% | 1.0766 | 0.6521 | 1.94% |
| Validation · logistic | 48.09% | 1.0333 | 0.6206 | 2.08% |
| Test · training prior | 43.59% | 1.0741 | 0.6499 | 0.68% |
| Test · logistic | 47.45% | 1.0350 | 0.6222 | 1.12% |

### Test confusion matrix

| Actual outcome | Predicted away | Predicted draw | Predicted home |
|---|---:|---:|---:|
| Away win | 198 | 0 | 293 |
| Draw | 111 | 1 | 303 |
| Home win | 137 | 0 | 563 |

### Live checks at collection time

European provider responses contained 380 Premier League, 306 Ligue 1, 306 Bundesliga, 380 La Liga and 380 Serie A fixtures. The experimental MLS query returned 539 records and retained 538 involving listed clubs. The observed Premier League snapshot contained 150 completed matches, 419 goals and 230 scheduled matches. Computed wins, losses, draws, played, points and both goal totals matched all 20 provider rows. All 230 forecast triples summed to 100% to within 0.000001 percentage point. Live snapshots change and are excluded from the release.

### Match detail validation

The archive join matched 92 StatsBomb index entries across three league seasons. These counts measure matching fixture keys. Detailed event-file downloads were sampled. One completed ESPN report from each of the six competitions returned 22 starters. The browser test checked all five detail sections and opened a scheduled fixture. See [match data notes](MATCH_ENGINE.md) for the measurement method.
