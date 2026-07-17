# Aspect-Based Sentiment Analysis for Vietnamese E-commerce Reviews with Weak Supervision

A research project evaluating **weak supervision (Snorkel)** as a cost-effective alternative to manual annotation for **Aspect-Based Sentiment Analysis (ABSA)** on Vietnamese e-commerce product reviews from [Tiki.vn](https://tiki.vn).

> **Course:** DSP391m — Data Science Project | **Institution:** FPT University, Ho Chi Minh City, Vietnam

---

## Table of Contents

- [Overview](#overview)
- [Key Results](#key-results)
- [Project Structure](#project-structure)
- [Data Pipeline](#data-pipeline)
- [Methodology](#methodology)
- [Demo](#demo)
- [Setup & Reproduction](#setup--reproduction)
- [Known Limitations & Errors](#known-limitations--errors)
- [Future Work](#future-work)
- [Authors](#authors)
- [References](#references)

---

## Overview

Large-scale manual annotation for Vietnamese NLP tasks is expensive and time-consuming. This project investigates whether **programmatic labeling functions** (via [Snorkel](https://www.snorkel.org/)) can replace manual annotation for ABSA — classifying product reviews along **6 aspects** with **4 sentiment labels** each.

### Aspects & Labels

| Aspect | Description |
|---|---|
| **PRICE** | Cost, deals, shipping fees, value for money |
| **QUALITY** | Material, durability, performance, appearance |
| **DELIVERY** | Speed, timeliness, delivery staff, package arrival |
| **PACKAGING** | Box, bubble wrap, padding, outer container |
| **SERVICE** | Shop responsiveness, warranty, customer support |
| **AUTHENTICITY** | Genuine product, matches description, certification |

Each aspect is assigned one of: **POS** (positive), **NEG** (negative), **NEU** (neutral/objective), **NONE** (not mentioned).

---

## Key Results

| Method | Description | Macro-F1 | Training Data |
|---|---|---|---|
| Majority Vote | Rule-based baseline | 0.403 | — |
| **Snorkel-LM** | 14 LFs + LabelModel | **0.416** | 6,769 (auto) |
| **Snorkel + PhoBERT** | Soft-label KL-divergence training | **0.421** | 5,414 (auto) |
| **PhoBERT (Manual)** | Manually annotated training | **0.584** | 2,990 (manual) |

### Key Finding

**Label quality matters more than data quantity.** 2,990 manually-annotated reviews significantly outperform 5,414 Snorkel-labeled reviews (+16.3% relative F1). Weak supervision alone is insufficient for Vietnamese ABSA due to **distributional shift** between rule-based labels and human judgment.

### Per-Aspect F1 (Snorkel+PhoBERT vs PhoBERT Manual)

| Aspect | Snorkel+PhoBERT | PhoBERT Manual | Gap |
|---|---|---|---|
| PRICE | 0.443 | 0.639 | +0.196 |
| QUALITY | 0.295 | 0.686 | +0.391 |
| DELIVERY | 0.588 | 0.670 | +0.082 |
| PACKAGING | 0.564 | 0.666 | +0.102 |
| SERVICE | 0.282 | 0.395 | +0.113 |
| AUTHENTICITY | 0.354 | 0.450 | +0.096 |

---

## Project Structure

```
.
├── README.md
├── .gitignore
├── notebooks/
│   ├── 01_data_collection.ipynb      # Data crawling & raw exploration
│   ├── 02_eda.ipynb                  # Exploratory data analysis
│   ├── 03_snorkel_labeling.ipynb     # Snorkel LabelModel development
│   ├── 04_method1_2_weak_supervision.ipynb  # Snorkel-LM & Snorkel+PhoBERT
│   └── 05_method3_manual_annotation.ipynb   # PhoBERT with manual labels
├── absa/
│   ├── labeling_functions.py         # 14 rule-based LFs (standalone)
│   └── snorkel_labeling_functions.py # Snorkel-compatible LF wrappers
├── crawler_app/
│   ├── __init__.py                   # FastAPI app factory
│   ├── models.py                     # Pydantic data models
│   ├── job_manager.py                # Async crawl job orchestration
│   ├── websocket_manager.py          # Real-time progress via WebSocket
│   ├── requirements.txt
│   ├── data_processing/
│   │   ├── normalizer.py             # 8-step text preprocessing
│   │   ├── pii_masker.py             # SHA-256 pseudonymization
│   │   └── schema.py                 # Data validation schemas
│   ├── templates/                    # Jinja2 HTML templates
│   └── static/                       # CSS & JS assets
├── data/
│   ├── raw/                          # Original crawled CSVs (12,306 reviews)
│   ├── processed/
│   │   ├── tiki_clean.csv            # Cleaned corpus (7,269 reviews)
│   │   └── tiki_labeled_snorkel.csv  # Snorkel probabilistic labels
│   └── annotation/
│       ├── gold_labels.csv           # 500 gold-standard test set
│       ├── labeled_data.csv          # 2,990 manually annotated training set
│       ├── annotation_guideline.md   # Detailed labeling rules (Vietnamese)
│       └── results/                  # Evaluation outputs
├── demo/
│   ├── phobert-api/                  # FastAPI inference server (HuggingFace)
│   └── phobert-extension/            # Chrome extension for Tiki.vn
├── dictionaries/
│   ├── emoji_pos.txt                 # 40 positive emoji mappings
│   ├── emoji_neg.txt                 # 22 negative emoji mappings
│   ├── slang_dict.txt                # 42 Vietnamese slang expansions
│   └── generic_phrases.txt           # Formulaic review phrases
├── figures/                          # All plots and visualizations
├── docs/
│   └── final_report/                 # LaTeX source of the research paper
│       ├── main.tex
│       └── references.bib
└── models/                           # Trained weights (gitignored, ~1GB each)
    └── vncorenlp/                    # VnCoreNLP word segmenter
```

---

## Data Pipeline

```
Tiki.vn API  ──►  Raw Reviews (12,306)
                      │
                ┌─────▼──────┐
                │  Filtering  │  Remove null, short (≤3 words), duplicates
                └─────┬──────┘
                      │
              Cleaned Corpus (7,269)
                      │
         ┌────────────┼────────────┐
         ▼            ▼            ▼
   Gold Test Set   Training     Snorkel LFs
   (500 reviews)    Pool        (14 per aspect)
   stratified     (6,769)           │
   sampling           │            ▼
         │       Manual Label   LabelModel
         │       (2,990)       soft labels
         │            │            │
         │            ▼            ▼
         │       PhoBERT       PhoBERT
         │       Method 3      Method 2
         │            │            │
         └────► Evaluate on Gold Set ◄──┘
```

### Preprocessing (8 steps, affects 89.3% of reviews)

1. Unicode NFC normalization
2. Invisible character removal (zero-width spaces, BOM)
3. Emoji mapping → `[EMOJI_POS]` / `[EMOJI_NEG]`
4. Censored content → `[CENSORED]`
5. Lowercasing
6. Currency normalization (`100k` → `100000 dong`)
7. Slang expansion (42 rules: `sp` → `san pham`, `ship` → `giao hang`, `ko` → `khong`, etc.)
8. Fixed-expression substitution for idiomatic phrases

---

## Methodology

### Method 1 — Snorkel Label Model

14 rule-based **Labeling Functions (LFs)** per aspect, covering:
- Keyword + sentiment window analysis
- Rating heuristic fallback
- Contrast pattern detection (`nhung`, `tuy nhien`)
- Strong polarity lexicons
- Aspect-specific patterns (e.g., shop anchor for SERVICE, mismatch for AUTHENTICITY)
- NONE/neutral signal detection

The Snorkel **LabelModel** aggregates LF votes with cardinality k=4, learning per-LF accuracy weights.

### Method 2 — Snorkel + PhoBERT

- Uses Snorkel **soft labels** (probability distributions) for training
- **PhoBERT-base-v2** encoder with 6 parallel classification heads
- KL-divergence loss for soft-label training
- Class weights: `[2.0, 2.0, 1.5, 0.5]` for `[POS, NEG, NEU, NONE]`
- Hyperparameters optimized via **Optuna** (15 Bayesian trials)
- Training: NVIDIA RTX 4070 Super, ~23 minutes

### Method 3 — PhoBERT with Manual Annotation

- 2,990 manually annotated reviews (following detailed annotation guidelines)
- Standard cross-entropy loss with same class weights
- Same Optuna-tuned hyperparameters
- Best performing model: **Macro-F1 = 0.584**

---

## Demo

A working demo consists of:

1. **FastAPI inference server** — deployed on HuggingFace Spaces, serves PhoBERT predictions
2. **Chrome extension** — injects ABSA analysis directly into Tiki.vn product pages

See [demo/README.md](demo/README.md) for setup instructions.

---

## Setup & Reproduction

### Requirements

- Python 3.10+
- PyTorch 1.13+
- CUDA-capable GPU (recommended: 12GB+ VRAM)

### Installation

```bash
# Clone the repository
git clone https://github.com/<your-username>/vietnamese-absa-weak-supervision.git
cd vietnamese-absa-weak-supervision

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install torch transformers snorkel scikit-learn pandas optuna
pip install vncorenlp underthesea
pip install fastapi uvicorn aiohttp playwright

# Download VnCoreNLP (for word segmentation)
mkdir -p models/vncorenlp
# Place VnCoreNLP-1.2.jar and models/ in models/vncorenlp/
```

### Running Notebooks

Execute notebooks in order:
1. `notebooks/01_data_collection.ipynb` — Crawl reviews (or use provided CSVs)
2. `notebooks/02_eda.ipynb` — Exploratory data analysis
3. `notebooks/03_snorkel_labeling.ipynb` — Generate Snorkel labels
4. `notebooks/04_method1_2_weak_supervision.ipynb` — Train Method 1 & 2
5. `notebooks/05_method3_manual_annotation.ipynb` — Train Method 3

### Model Weights

Trained model weights (~540MB each) are not included in the repository. To reproduce:
- Run notebook 04 for `phobert_absa.pt` (Method 2)
- Run notebook 05 for `phobert_method3_best.pt` (Method 3)

---

## Known Limitations & Errors

### Critical Limitations

1. **Distributional Shift (Primary Bottleneck)**
   - Snorkel LFs apply rigid rule-based logic (e.g., "giao nhanh" always maps to DELIVERY-POS)
   - Human annotators apply contextual judgment (e.g., "giao nhanh nhung hang bi hong" gets both DELIVERY-POS and QUALITY-NEG)
   - This mismatch causes a **37-point train-val F1 gap** for Snorkel+PhoBERT (train ~0.80, val ~0.43), indicating severe overfitting to LF patterns rather than learning genuine sentiment

2. **NEU (Neutral) Detection Completely Fails**
   - Snorkel produces **F1 = 0.00** for NEU across all aspects
   - Root cause: LF14 (neutral detector) fires on <3% of reviews; other LFs cannot generate reliable neutral signals
   - The LabelModel learns near-zero NEU prior, making it structurally impossible to predict neutral sentiment
   - PhoBERT with manual labels partially recovers (NEU F1 = 0.350 for QUALITY)

3. **Incomplete Manual Annotation**
   - Only 2,990 out of 6,769 training reviews (~44%) were manually annotated due to time constraints
   - The remaining ~3,769 reviews were not labeled, reducing the supervised model's potential

4. **Severe Class Imbalance**
   - PRICE: 86.2% NONE | SERVICE: 76% NONE
   - Minority classes (POS/NEG for rare aspects) have very few gold examples
   - Class weighting mitigates but does not fully resolve this

### Per-Aspect Error Analysis

| Aspect | Error Rate | Root Cause |
|---|---|---|
| **QUALITY** | **65.4%** (327/500) | Category-dependent vocabulary (e.g., "nhanh" means QUALITY for cables but DELIVERY for shipping); NEU F1 = 0.00 |
| **SERVICE** | 37.2% (186/500) | Only 22 POS examples in gold set; context-sensitive contrast markers flip polarity |
| **AUTHENTICITY** | 30.8% (154/500) | Requires inferencing about product expectations; implicit sentiment signals |
| **DELIVERY** | 10.8% (54/500) | Easiest — distinctive vocabulary (giao, nhanh, tre) |
| **PACKAGING** | 10.8% (54/500) | Easiest — distinctive vocabulary (dong goi, hop, boc) |

### Methodological Issues

- **Not a fully controlled comparison**: Method 2 uses 5,414 Snorkel-labeled samples vs Method 3 uses 2,990 manual samples — different sizes AND different label sources. A cleaner ablation would compare on equal-sized subsets.
- **Gold set construction**: The 500-review gold set was constructed via keyword-based stratified sampling, which may not perfectly represent the natural review distribution.
- **PRICE excluded from Snorkel-LM**: PRICE aspect was not evaluated for Methods 1 (Snorkel-LM) and Majority Vote due to LF coverage issues.

---

## Future Work

- Complete annotation of the full 6,769-review training corpus
- Explore **curriculum learning**: pre-train on Snorkel labels, then fine-tune on manual labels
- Add **semi-supervised** approaches (self-training, label propagation)
- Improve LFs for QUALITY and SERVICE with category-aware keyword lists
- Investigate **active learning** to prioritize annotation of the most informative reviews
- Expand to other Vietnamese e-commerce platforms (Shopee, Lazada)

---

## Authors

| Name | Email |
|---|---|
| Nguyen Trong Hieu | hieutrongnguyen2004@gmail.com |
| Vu Hoang Minh Khanh | khanhvumkb00@gmail.com |
| Luu Duc Anh | anhluu230204@gmail.com |
| Nguyen Duc Hien | maroonaf4@gmail.com |

---

## References

1. Nguyen, D. Q., & Nguyen, A. T. (2020). PhoBERT: Pre-trained language models for Vietnamese. *Findings of EMNLP 2020*.
2. Ratner, A., et al. (2017). Snorkel: Rapid training data creation with weak supervision. *VLDB 2018*.
3. Vo, Q. H., et al. (2023). A Systematic Literature Review on Vietnamese Aspect-based Sentiment Analysis.
4. Nguyen, H. T., et al. (2024). Aspect Extraction Based on Weakly-Supervised Learning for Vietnamese.

---

## License

This project was developed as part of the DSP391m course at FPT University. The dataset was collected from publicly available Tiki.vn reviews with pseudonymized customer identifiers.
