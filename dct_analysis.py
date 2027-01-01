import numpy as np
from PIL import Image
from scipy.fftpack import dct
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io


def rgb_to_y(img_array):
    r = img_array[:, :, 0].astype(float)
    g = img_array[:, :, 1].astype(float)
    b = img_array[:, :, 2].astype(float)
    return 0.299 * r + 0.587 * g + 0.114 * b


def compute_dct_coefficients(y_channel):
    h, w = y_channel.shape
    h8, w8 = (h // 8) * 8, (w // 8) * 8
    y = y_channel[:h8, :w8]
    all_coeffs = []
    for i in range(0, h8, 8):
        for j in range(0, w8, 8):
            block = y[i:i+8, j:j+8] - 128.0
            dct_block = dct(dct(block.T, norm='ortho').T, norm='ortho')
            all_coeffs.extend(dct_block.flatten()[1:].tolist())
    return np.array(all_coeffs)


def detect_double_compression(image_path):
    img = Image.open(image_path).convert('RGB')
    y = rgb_to_y(np.array(img))
    coeffs = np.round(compute_dct_coefficients(y)).astype(int)
    coeffs_f = coeffs[(coeffs >= -50) & (coeffs <= 50)]
    counts = np.bincount(coeffs_f + 50, minlength=101).astype(float)

    hist_c = counts - counts.mean()
    autocorr = np.correlate(hist_c, hist_c, mode='full')
    autocorr = autocorr[len(autocorr)//2:]
    autocorr /= autocorr[0] + 1e-10

    peak_score = max((float(autocorr[lag]) for lag in range(2, 17) if lag < len(autocorr)), default=0.0)

    sorted_counts = np.sort(counts)
    hole_ratio = float(sorted_counts[:20].mean() / (sorted_counts[-20:].mean() + 1e-10))

    score = float(np.clip(0.5 * peak_score + 0.5 * (1.0 - hole_ratio), 0.0, 1.0))

    if score > 0.55:
        verdict, color = "LIKELY FORGED", "#ff4455"
    elif score > 0.35:
        verdict, color = "SUSPICIOUS", "#ffaa22"
    else:
        verdict, color = "AUTHENTIC", "#34d98a"

    # Plot
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
    fig.patch.set_facecolor('#0d0d1a')
    for ax in axes:
        ax.set_facecolor('#0d0d1a')
        for sp in ax.spines.values():
            sp.set_edgecolor('#333355')
        ax.tick_params(colors='#aaaacc')

    axes[0].bar(np.arange(-50, 51), counts, color='#4488ff', alpha=0.85, width=0.9)
    axes[0].set_title('DCT Coefficient Histogram', color='white', fontsize=10, pad=6)
    axes[0].set_xlabel('Coefficient Value', color='#aaaacc', fontsize=8)
    axes[0].set_ylabel('Frequency', color='#aaaacc', fontsize=8)

    axes[1].stem(np.arange(30), autocorr[:30], linefmt='#ff6644', markerfmt='o', basefmt='#333355')
    axes[1].axhline(0.35, color='#ffaa22', ls='--', alpha=0.7, label='Suspicious')
    axes[1].axhline(0.55, color='#ff4455', ls='--', alpha=0.7, label='Forged')
    axes[1].set_title('Autocorrelation (Periodicity)', color='white', fontsize=10, pad=6)
    axes[1].set_xlabel('Lag', color='#aaaacc', fontsize=8)
    axes[1].legend(facecolor='#1a1a2e', labelcolor='white', fontsize=7)

    plt.tight_layout(pad=1.5)
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=110, bbox_inches='tight', facecolor='#0d0d1a')
    plt.close()
    buf.seek(0)

    return {
        "verdict": verdict, "score": round(score, 3), "color": color,
        "plot_bytes": buf.read(),
        "explanation": (
            f"Peak autocorrelation: {peak_score:.3f}  |  "
            f"Hole ratio: {hole_ratio:.3f}  |  "
            f"Score: {score:.3f}"
        )
    }
