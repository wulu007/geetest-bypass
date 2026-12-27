# wulu-geetest-bypass-icon

Offline **icon**-type solver for Geetest v4 CAPTCHAs, supporting both **direction** (arrow) and **similarity** (general icon matching) challenges. Locates the background collage icon matching each question thumbnail and returns normalized `(x, y)` click coordinates in `[0, 1]`.

## How it works

`solve_icon(imgs, ques, icon_type='direction')` routes between two offline ONNX pipelines via the optional `icon_type` argument (default `'direction'`; when called through `wulu-geetest-bypass`, `detect_icon_type()` infers the subtype automatically from `/load` `ques` resource paths):

### 1. Direction (`icon_type='direction'`, default)

1. The background collage goes through `yolo-icon/20260825/direction.onnx` (YOLO9-t ONNX, `320x320`, `xyxy` output `[1, 12, 2100]`, 8 direction classes: `u`, `d`, `l`, `r`, `lu`, `ld`, `ru`, `rd`).
2. Each question thumbnail is MD5-hashed and mapped directly to a direction via `DIR_HASHES`.
3. A global one-to-one assignment over `log(probs)` matches the requested directions to distinct detected icons.

### 2. Similarity (`icon_type='similarity'`, experimental)

1. **YOLO Detection**: `locate.onnx` (YOLO9-t single-class detector, `320x320`, `xyxy` output `[1, 5, 2100]`) locates candidate icons on the background and applies confidence filtering + NMS (top `5` boxes).
2. **Siamese Embeddings + Rotation TTA**: Both the question thumbnails (RGBA composited over white) and candidate crops are resized to the model's `img_size` (`64x64`), normalized with its metadata `mean`/`std`, and embedded in one batch through `siamese.onnx` (`convnextv2_atto.fcmae` + MS-GeM BNNeck, 256-dim L2-normalized embeddings). Each prompt is evaluated across `SIM_ANGLES` (default `0°, +45°, -45°`), taking the max cosine similarity per `(prompt, crop)` pair.
3. **Global Assignment**: Finds the one-to-one assignment maximizing total cosine similarity across all permutations `P(m, n)` (with greedy fallback if `P(m, n) > 20,000`).

An unknown direction MD5, unsupported `icon_type`, or insufficient detections raises `UnsupportedQuestionError` instead of guessing.

## Models

| Mode | Asset | Shape / Details | License / Source |
| --- | --- | --- | --- |
| direction | `yolo-icon/20260825/direction.onnx` | YOLO9-t (`[1, 3, 320, 320]` → `[1, 12, 2100]`, `xyxy`, 8 directions) | Trained in-house (`wulu007/gt`) |
| similarity | `yolo-icon/20260825/locate.onnx` | YOLO9-t (`[1, 3, 320, 320]` → `[1, 5, 2100]`, `xyxy`) | Trained in-house (`wulu007/gt`) |
| similarity | `yolo-icon/20260825/siamese.onnx` | ConvNeXtV2-Atto (`[B, 3, 64, 64]` → `[B, 256]`) | Trained in-house (`wulu007/gt`) |

See [THIRD_PARTY_NOTICES.md](https://github.com/wulu007/geetest-bypass/blob/main/THIRD_PARTY_NOTICES.md) for third-party attributions.

### Lookup order

Each asset resolves in this order:

1. Environment variable override (`$WULU_ICON_MODEL_PATH` / `$WULU_ICON_MODEL`, `$WULU_ICON_LOCATE_PATH`, `$WULU_ICON_SIAMESE_PATH`) if it points to an existing file
2. Local submodule path `repo/gt/<rel_path>` (for workspace development)
3. Pooch cache under `$WULU_CACHE_DIR` (defaults to `platformdirs.user_cache_dir('wulu-geetest-bypass', appauthor=False)`), auto-downloaded from `https://huggingface.co/wulu007/gt` on first use with SHA256 verification

Prefetch all three assets via the main package's CLI (`get_fetcher()` registered under `wulu_geetest_bypass.fetcher`):

```bash
gt-pull download icon
```

For mirrors or gated repos, set `HF_ENDPOINT` (e.g. `https://hf-mirror.com`) and optionally `HF_TOKEN`:

```bash
export HF_ENDPOINT=https://hf-mirror.com
gt-pull download icon
```

### Environment variables

| Variable | Meaning | Default |
| --- | --- | --- |
| `WULU_ICON_MODEL_PATH` / `WULU_ICON_MODEL` | Path to direction YOLO model | unset → cache / HF |
| `WULU_ICON_DIRECTIONS` | Fallback class names when `names` metadata is absent | `u,d,l,r,lu,ld,ru,rd` |
| `WULU_ICON_CONF_THRES` | Direction confidence threshold | `0.15` |
| `WULU_ICON_IOU_THRES` | Direction NMS IoU threshold | `0.45` |
| `WULU_ICON_MAX_DET` | Max boxes kept per background (direction) | `4` |
| `WULU_ICON_LOCATE_PATH` | Path to similarity `locate.onnx` detector | unset → cache / HF |
| `WULU_ICON_SIAMESE_PATH` | Path to similarity `siamese.onnx` encoder | unset → cache / HF |
| `WULU_ICON_SIM_CONF_THRES` | Similarity detector confidence threshold | `0.25` |
| `WULU_ICON_SIM_IOU_THRES` | Similarity detector NMS IoU threshold | `0.45` |
| `WULU_ICON_SIM_MAX_DET` | Max candidate boxes kept per background (similarity) | `5` |
| `WULU_ICON_SIM_ANGLES` | Comma-separated prompt rotation TTA angles (degrees) | `0,45,-45` |
| `WULU_CACHE_DIR` | Override model cache directory | `user_cache_dir('wulu-geetest-bypass')` |
| `HF_ENDPOINT` | Base URL for model downloads | `https://huggingface.co` |
| `HF_TOKEN` | Bearer token for HuggingFace downloads | unset |

### Direction model metadata requirements

`names` is read from the direction model metadata when present (otherwise `WULU_ICON_DIRECTIONS`), and `box_format` / `libreyolo_version` selects `xyxy` vs `cxcywh` decoding. `names` must be a permutation of the eight known directions and not exported with `end2end=True` (built-in NMS), or `UnsupportedModelError` is raised.

## Usage

```bash
uv add "wulu-geetest-bypass[icon]"
```

The solver registers as an entry point of `wulu_geetest_bypass.solvers` under `icon`:

```python
from wulu_geetest_bypass import Geetest

# Automatically detects direction vs similarity from /load resource paths
solver = Geetest(captcha_id='your_captcha_id', risk_type='icon')
seccode = await solver.resolve()
```

Direct / standalone usage:

```python
from wulu_geetest_bypass_icon import (
    detect_similarity_boxes,
    match_similarity,
    solve_icon,
    solve_similarity,
)

# Direction (default)
clicks = solve_icon(imgs_bytes, ques_bytes_list)

# Similarity
clicks = solve_icon(imgs_bytes, ques_bytes_list, icon_type='similarity')
```

## Accuracy (Similarity)

Measured 2026-12-22 against live Geetest (`54088bb07d2df3c46b79f80300b0abbe`, 200 challenges, CPU `CPUExecutionProvider`):

- **First-try pass rate**: **97.0%** (`194/200`, 95% CI `93.6% ~ 98.6%`)
- **Solver latency (P50 / P95)**: `24.1 ms` / `29.0 ms`
