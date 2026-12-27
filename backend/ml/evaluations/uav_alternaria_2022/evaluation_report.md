# UAV Potato Alternaria Dataset 2022 — Evaluation Report

- **Dataset**: UAV Potato Alternaria Dataset 2022 (`3,157` patches total; matched by `Original_name` fallback since `Random_name` files were absent on disk)
- **Split (Zero Data Leakage)**: Train `20220704 + 20220706` (`1350`) · Val `20220708` (`899`) · Test `20220712` (`908`)
- **Model**: `aerial-alternaria-mobilenetv3_large_100-v1` (frozen val threshold `0.7`)

## Measured Test Results (`n = 908`)
| Pipeline | Accuracy | Precision | Recall | F1 Score | Balanced Acc |
|---|---:|---:|---:|---:|---:|
| Majority Baseline | 0.6256 | N/A | 0.0 | 0.0 | 0.5 |
| Vegetation Anomaly (ExG/VARI/HSV) | 0.5209 | 0.4207 | 0.7412 | 0.5367 | 0.5651 |
| **Fine-Tuned Aerial Classifier** | **0.9064** | **0.8632** | **0.8912** | **0.877** | **0.9033** |
| Combined (Veg + Aerial) | 0.8381 | 0.8876 | 0.65 | 0.7504 | 0.8004 |

- **ROC-AUC**: `0.9652` · **PR-AUC**: `0.9547`
- **AOI Inspection**: `38.66%` patches flagged, `89.12%` positive patches captured, `61.34%` patch inspection reduction.
