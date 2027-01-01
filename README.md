# DocShield — Document Forgery Detector (PyQt5 Desktop App)

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the application
```bash
python main.py
```

---

## Project Files

| File | Role |
|------|------|
| `main.py` | PyQt5 GUI — all windows, widgets, threading |
| `dct_analysis.py` | DCT Double Compression detection algorithm |
| `ghost.py` | JPEG Ghost Detection algorithm |
| `requirements.txt` | Python dependencies |

---

## How to Use

1. Launch the app with `python main.py`
2. **Drop** a JPEG image onto the drop zone, or click to browse
3. Click **RUN ANALYSIS**
4. Wait a few seconds — both algorithms run in a background thread
5. Read the **Final Verdict** banner and the two side-by-side analysis cards

---

## Algorithms

### DCT Double Compression
Extracts 8×8 DCT blocks from the image and analyses the histogram of AC
coefficients. A manipulated JPEG that has been saved twice will show periodic
gaps ("holes") in the histogram — a tell-tale sign of **double quantisation**.
The autocorrelation of the histogram is used to detect this periodicity.

### JPEG Ghost Detection
Recompresses the image at 19 quality levels (10 % → 95 %, step 5).
For each pixel the quality that produces the **minimum difference** from the
original is recorded. Legitimate images have a uniform dominant quality.
Tampered regions "ghost" at a different quality level, producing a visible
heatmap of suspicious zones.

---

## Verdict Scale

| Score | Verdict |
|-------|---------|
| > 55 % | 🔴 LIKELY FORGED |
| 30 – 55 % | 🟡 SUSPICIOUS |
| < 30 % | 🟢 AUTHENTIC |

---

## Requirements
- Python 3.8+
- PyQt5 5.15+
- Works on Windows, macOS, Linux
