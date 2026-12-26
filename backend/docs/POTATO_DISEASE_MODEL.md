# AgriVyaan Potato Leaf Disease Classifier Integration

## 1. Architecture Overview (Detect → Verify → Act)

```mermaid
flowchart TD
    A["Stage 1: Aerial Field Image"] --> B["ExG / VARI / HSV + Grid Anomaly Scoring"]
    B --> C["AOI Clustering & Priority Ranking"]
    C --> D["Stage 2: Select Suspicious AOI"]
    D --> E["Capture Close-Up Potato Leaf Photo"]
    E --> F["Deterministic Image Quality Gate (Format, Size, Blur, Brightness)"]
    F -->|Fail| G["Retake Required Message"]
    F -->|Pass| H["ConvNeXt-Small Classifier (ixrbhii/potato-disease-convnext)"]
    H --> I["Stage 3: Deterministic Evidence Fusion (Aerial + Close-up + Environment + Human Verification)"]
    I --> J["Stage 4: Crop Check Report (JSON + Self-Contained HTML) & Operator Verification"]
```

- **Why vegetation indices first?** Aerial ExG/VARI/HSV analysis narrows down large fields into prioritised Areas of Interest (AOIs) without running heavy close-up leaf classifiers on whole-field orthomosaics.
- **Why ConvNeXt second?** Targeted close-up leaf photos at flagged AOIs are classified into `Early Blight`, `Healthy`, or `Late Blight` using a pretrained image classifier.
- **Why human verification is required?** Image-level classifiers cannot confirm field diagnosis, measure severity, or reject non-potato objects with certainty. Every prediction starts as `pending` verification.

---

## 2. Model Source, Attribution & Limitations

- **Model**: ConvNeXt-Small Potato Disease Classifier (`convnext_small`)
- **Hugging Face Repository**: `ixrbhii/potato-disease-convnext` (`https://huggingface.co/ixrbhii/potato-disease-convnext`)
- **Pinned Revision**: `c14b0e9b3410078e16d9df8a001e8d5caad90f06`
- **Weights Size**: ~94.4 MB (`model.safetensors`, loaded in `float32` on CPU)
- **Input**: `224 x 224` RGB image (bilinear resize, ImageNet mean `[0.485, 0.456, 0.406]`, std `[0.229, 0.224, 0.225]`, `crop_pct=1.0`)
- **Supported Classes (from `config.json` `label_names`)**:
  - `Early Blight`
  - `Healthy`
  - `Late Blight`
- **Attribution & License**: Multi-crop disease models, IXR (`agritechixr`) and original training datasets. Licensed under **CC BY 4.0**.
- **Author-Reported Evaluation**: 96.0% accuracy, 0.971 Macro F1 on 247 held-out test images. **This is NOT AgriVyaan's measured field accuracy.**

### Limitations
1. **Potato leaves only**: Requests with any other `crop_type` are rejected with HTTP `422` (`unsupported_crop`).
2. **No crop identity verification**: Quality checks (blur, brightness, dimensions) cannot verify that an image actually contains a potato leaf. The classifier may output a confident score on unrelated images.
3. **Not an object detector**: Does not output bounding boxes, lesion masks, or spatial coordinates.
4. **Confidence ≠ Severity**: `model_score` reflects softmax probability over the 3 classes, not disease severity or field accuracy.
5. **Provisional uncertainty threshold**: Scores below `0.45` (`DISEASE_CONFIDENCE_THRESHOLD`) are marked `uncertain`.

---

## 3. Windows PowerShell Setup & Offline Caching

Run all commands from `backend/`:

```powershell
# 1. Install CPU PyTorch + timm + huggingface_hub + safetensors
.\.venv\Scripts\python.exe -m pip install --upgrade torch torchvision --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install timm huggingface_hub safetensors

# 2. Download and verify weights into backend/models_cache/potato-disease-convnext (excluded from Git)
.\.venv\Scripts\python.exe scripts\download_potato_model.py
```

### Offline Mode
After running `scripts/download_potato_model.py` once, set in `backend/.env`:
```env
ENABLE_HF_CLASSIFIER=true
HF_LOCAL_MODEL_DIR=models_cache/potato-disease-convnext
HF_OFFLINE_ONLY=true
```
The backend will load weights from disk with zero internet access.

---

## 4. Starting the Backend

```powershell
cd backend
$env:ENABLE_HF_CLASSIFIER="true"
$env:HF_LOCAL_MODEL_DIR="models_cache/potato-disease-convnext"
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --workers 1
```
> Keep `--workers 1` so the ~94 MB model is loaded once per process and does not duplicate memory.

---

## 5. API Reference & Test Commands

### Health Check: `GET /api/disease/health` (and `/v1/disease/health`)
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/disease/health" -Method Get
```

### Predict: `POST /api/disease/predict` (and `/v1/disease/predict`)
```bash
curl -X POST "http://127.0.0.1:8000/api/disease/predict" \
  -F "crop_type=potato" \
  -F "field_id=1" \
  -F "aoi_id=AOI-B4" \
  -F "image=@path/to/potato_leaf.jpg"
```

### HTML Crop Check Report: `GET /v1/reports/{report_id}/html`
Returns a self-contained HTML report including **Stage 1 Aerial Findings**, **AI Leaf Disease Classification**, **Environmental & Field Context**, **Recommended Next Steps**, and **Limitations**.

---

## 6. Deployment Notes (Render)

- **Free Tier (512 MB RAM)**: Insufficient for PyTorch + ConvNeXt-Small + OpenCV + FastAPI under concurrent requests.
- **Recommended**:
  1. **Live Demo**: Run the FastAPI backend locally with `--workers 1` and `HF_LOCAL_MODEL_DIR=models_cache/potato-disease-convnext`.
  2. **Production Render**: Use at least a 2 GB RAM instance (e.g. Standard plan) or deploy the classifier as a separate inference microservice.
  3. **Smaller Alternative**: Export to ONNX (`onnxruntime` is already in `backend/.venv`) if PyTorch memory overhead must be reduced.

---

## 7. Automated & Manual Testing

Run automated tests:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_disease_classifier.py -v
```

### Manual Test Procedure
Test `POST /api/disease/predict` with:
1. Healthy potato leaf photo → `healthy_leaf`
2. Early blight potato leaf photo → `possible_disease` (`Early Blight`)
3. Late blight potato leaf photo → `possible_disease` (`Late Blight`)
4. Blurry / dark leaf photo → HTTP `422` (`poor_quality`)
5. Unsupported crop (`crop_type=tomato`) → HTTP `422` (`unsupported_crop`)
6. Unrelated object photo → verify limitation documented (classifier may still return a confident score because no crop-identity filter exists).
