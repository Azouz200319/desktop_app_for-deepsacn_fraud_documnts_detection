import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io


def jpeg_ghost_detection(image_path, quality_range=None):
    if quality_range is None:
        quality_range = list(range(10, 100, 5))

    img = Image.open(image_path).convert('RGB')
    orig = np.array(img, dtype=np.float32)
    h, w = orig.shape[:2]

    diff_maps = []
    for q in quality_range:
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=q)
        buf.seek(0)
        rc = np.array(Image.open(buf).convert('RGB'), dtype=np.float32)
        diff_maps.append(np.mean((orig - rc) ** 2, axis=2))

    diff_stack = np.stack(diff_maps, axis=0)
    min_diff_map = np.min(diff_stack, axis=0)
    best_q_map   = np.argmin(diff_stack, axis=0)

    min_diff_norm = (min_diff_map - min_diff_map.min()) / (min_diff_map.max() - min_diff_map.min() + 1e-10)

    dominant_q_idx = int(np.bincount(best_q_map.flatten()).argmax())
    dominant_quality = quality_range[dominant_q_idx]

    ghost_mask   = (best_q_map != dominant_q_idx).astype(np.float32)
    ghost_smooth = uniform_filter(ghost_mask, size=max(8, min(h, w) // 40))

    ghost_score = float(ghost_smooth.mean())
    tamper_intensity = float(min_diff_norm[ghost_mask > 0.3].mean()) if ghost_mask.sum() > 0 else 0.0
    combined = float(np.clip(0.6 * min(ghost_score * 5, 1.0) + 0.4 * tamper_intensity, 0.0, 1.0))

    if combined > 0.55:
        verdict, color = "LIKELY FORGED", "#ff4455"
    elif combined > 0.30:
        verdict, color = "SUSPICIOUS", "#ffaa22"
    else:
        verdict, color = "AUTHENTIC", "#34d98a"

    # Plot
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.8))
    fig.patch.set_facecolor('#0d0d1a')

    axes[0].imshow(img)
    axes[0].set_title('Original Image', color='white', fontsize=10, pad=6)
    axes[0].axis('off')

    axes[1].set_facecolor('#0d0d1a')
    im2 = axes[1].imshow(ghost_smooth, cmap='inferno', vmin=0, vmax=1)
    axes[1].set_title('Ghost Map  (bright = suspicious)', color='white', fontsize=10, pad=6)
    axes[1].axis('off')
    cb2 = plt.colorbar(im2, ax=axes[1], fraction=0.046, pad=0.04)
    cb2.ax.yaxis.set_tick_params(color='white')
    plt.setp(cb2.ax.yaxis.get_ticklabels(), color='white', fontsize=7)

    axes[2].set_facecolor('#0d0d1a')
    im3 = axes[2].imshow(best_q_map, cmap='coolwarm')
    axes[2].set_title(f'Quality Map  (dominant = {dominant_quality}%)', color='white', fontsize=10, pad=6)
    axes[2].axis('off')
    cb3 = plt.colorbar(im3, ax=axes[2], fraction=0.046, pad=0.04)
    cb3.set_label('Quality Index', color='white', fontsize=7)
    cb3.ax.yaxis.set_tick_params(color='white')
    plt.setp(cb3.ax.yaxis.get_ticklabels(), color='white', fontsize=7)

    plt.tight_layout(pad=1.5)
    buf_out = io.BytesIO()
    plt.savefig(buf_out, format='png', dpi=110, bbox_inches='tight', facecolor='#0d0d1a')
    plt.close()
    buf_out.seek(0)

    return {
        "verdict": verdict, "score": round(combined, 3), "color": color,
        "plot_bytes": buf_out.read(),
        "dominant_quality": dominant_quality,
        "explanation": (
            f"Dominant quality: {dominant_quality}%  |  "
            f"Ghost coverage: {ghost_score*100:.1f}%  |  "
            f"Tamper intensity: {tamper_intensity:.3f}  |  "
            f"Score: {combined:.3f}"
        )
    }
