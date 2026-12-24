import math
import os
import subprocess
import numpy as np
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, "assets")
os.makedirs(OUT_DIR, exist_ok=True)

SRC_IMAGE = r"C:\Users\hpere\OneDrive\Pictures\Avatar Aang Wallpapers\09_night_pavilion_tower.png"

# Preserve native 2.39:1 cinemascope aspect ratio near Orca's 2.3M px max (2320x972 = 2.255M px <= 2.3M)
W, H = 2320, 972
FPS = 24
DURATION = 24  # seconds, seamless loop
N_FRAMES = FPS * DURATION

im = Image.open(SRC_IMAGE).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
base_img = np.asarray(im, dtype=np.float32)

# Save crisp WebP static fallback (under 2 MB limit)
webp_path = os.path.join(OUT_DIR, "night-pavilion.webp")
im.save(webp_path, format="WEBP", quality=92, method=6)

rng = np.random.default_rng(909)

y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
nx = x_grid / W
ny = y_grid / H


def make_gaussian_patch(cx_n, cy_n, sx_n, sy_n):
    return np.exp(-(((nx - cx_n) ** 2) / (2.0 * sx_n ** 2) + ((ny - cy_n) ** 2) / (2.0 * sy_n ** 2)))


# 1. Hanging lanterns: exact detected centers with independent gentle warm candlelight flicker
lantern_specs = [
    (0.083, 0.681, 0.018, 0.036, 1, 0.4, 24.0),   # far-left hanging lantern
    (0.138, 0.627, 0.022, 0.044, 2, 1.7, 26.0),   # left pavilion lantern
    (0.226, 0.634, 0.024, 0.048, 2, 3.1, 25.0),   # front-left lantern
    (0.462, 0.621, 0.028, 0.056, 1, 4.4, 28.0),   # bright front-right lantern
    (0.562, 0.657, 0.020, 0.040, 2, 5.2, 24.0),   # right eave upper lantern
    (0.565, 0.700, 0.018, 0.036, 3, 2.3, 20.0),   # right eave lower lantern
]
lantern_patches = [
    (make_gaussian_patch(cx, cy, sx, sy), freq, phase, amp)
    for cx, cy, sx, sy, freq, phase, amp in lantern_specs
]

# 2. Warm interior shoji/lattice window band breathing softly
window_glow = make_gaussian_patch(0.375, 0.665, 0.125, 0.045)
# Subtle mystical blue glow near the balcony silhouette
balcony_blue = make_gaussian_patch(0.534, 0.702, 0.018, 0.032)
# Soft crescent moon halo shimmer
moon_halo = make_gaussian_patch(0.810, 0.254, 0.065, 0.130)

# 3. Twinkling night stars in the upper-left & upper-center dark sky
def make_star_stamp(radius):
    pad = int(math.ceil(radius * 4.0)) + 2
    yy, xx = np.mgrid[-pad:pad + 1, -pad:pad + 1].astype(np.float32)
    dist2 = xx ** 2 + yy ** 2
    core = np.exp(-dist2 / (2.0 * (radius * 0.55) ** 2))
    halo = 0.30 * np.exp(-dist2 / (2.0 * (radius * 1.9) ** 2))
    return pad, core + halo


stars = []
for _ in range(55):
    # Place stars strictly in the dark open night sky (avoiding pavilion roof & bright moon cloud)
    sx = float(rng.uniform(0.02, 0.62))
    sy = float(rng.uniform(0.03, 0.42))
    # Skip inside the central pagoda spire/roof silhouette
    if 0.20 < sx < 0.48 and sy > 0.22:
        continue
    px, py = int(sx * W), int(sy * H)
    # Only place where base sky is genuinely dark
    if base_img[py, px].mean() > 42:
        continue
    radius = float(rng.uniform(0.9, 1.7))
    pad, stamp = make_star_stamp(radius)
    freq = int(rng.choice([1, 2, 3]))
    phase = float(rng.uniform(0, 2.0 * math.pi))
    peak = float(rng.uniform(55.0, 115.0))
    tint = np.array([0.82, 0.90, 1.0], dtype=np.float32) if rng.random() < 0.7 else np.array([1.0, 0.94, 0.80], dtype=np.float32)
    stars.append((px, py, pad, stamp[:, :, None] * (tint[None, None, :] * peak), freq, phase))

# 4. Very gentle warm rising lantern-glow embers/motes drifting softly upward from the pavilion
motes = []
for _ in range(28):
    mx = float(rng.uniform(W * 0.08, W * 0.62))
    my = float(rng.uniform(H * 0.48, H * 0.80))
    radius = float(rng.uniform(1.2, 2.4))
    vx = float(rng.uniform(-16.0, 26.0))
    vy = float(rng.uniform(-48.0, -18.0))
    sway_amp = float(rng.uniform(6.0, 16.0))
    sway_phase = float(rng.uniform(0, 2.0 * math.pi))
    t_start = float(rng.uniform(0.0, 1.0))
    life = float(rng.uniform(0.24, 0.42))
    peak = float(rng.uniform(80.0, 145.0))
    color = np.array([1.0, 0.82, 0.46], dtype=np.float32) if rng.random() < 0.82 else np.array([0.55, 0.85, 1.0], dtype=np.float32)
    pad, stamp = make_star_stamp(radius)
    motes.append((mx, my, vx, vy, sway_amp, sway_phase, t_start, life, pad, stamp[:, :, None] * (color[None, None, :] * peak)))

mp4_path = os.path.join(OUT_DIR, "night-pavilion.mp4")

ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
    "-i", "-",
    "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    mp4_path,
]

proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

for f in range(N_FRAMES):
    t_norm = f / N_FRAMES
    angle = 2.0 * math.pi * t_norm

    frame = base_img.copy()

    # Warm hanging lantern flicker (multi-harmonic seamless loop)
    warm_acc = np.zeros((H, W), dtype=np.float32)
    for patch, freq, phase, amp in lantern_patches:
        flicker = 0.5 + 0.35 * math.sin(freq * angle + phase) + 0.15 * math.sin((freq + 2) * angle + phase * 1.7)
        warm_acc += patch * (amp * flicker)

    # Gentle warm interior window breathing
    win_b = 0.5 + 0.5 * math.sin(angle + 0.9)
    warm_acc += window_glow * (9.0 * win_b)

    frame[:, :, 0] += warm_acc * 1.00
    frame[:, :, 1] += warm_acc * 0.72
    frame[:, :, 2] += warm_acc * 0.28

    # Soft crescent moon shimmer + balcony blue pulse
    moon_b = 0.5 + 0.5 * math.sin(angle + 2.4)
    blue_b = 0.5 + 0.5 * math.sin(2.0 * angle + 1.1)
    frame[:, :, 0] += moon_halo * (5.0 * moon_b) + balcony_blue * (4.0 * blue_b)
    frame[:, :, 1] += moon_halo * (6.5 * moon_b) + balcony_blue * (11.0 * blue_b)
    frame[:, :, 2] += moon_halo * (8.5 * moon_b) + balcony_blue * (17.0 * blue_b)

    # Twinkling stars
    for px, py, pad, stamp_rgb, freq, phase in stars:
        twinkle = (0.5 + 0.5 * math.sin(freq * angle + phase)) ** 2
        x0, x1 = px - pad, px + pad + 1
        y0, y1 = py - pad, py + pad + 1
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(W, x1), min(H, y1)
        if dx1 > dx0 and dy1 > dy0:
            frame[dy0:dy1, dx0:dx1] += stamp_rgb[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)] * twinkle

    # Gently rising warm lantern motes
    for mx, my, vx, vy, sway_amp, sway_phase, t_start, life, pad, stamp_rgb in motes:
        dt = (t_norm - t_start) % 1.0
        if dt >= life:
            continue
        u = dt / life
        env = math.sin(math.pi * u) ** 2
        cx = mx + vx * (u - 0.5) + sway_amp * math.sin(2.0 * math.pi * u + sway_phase)
        cy = my + vy * (u - 0.5)
        ix, iy = int(round(cx)), int(round(cy))
        x0, x1 = ix - pad, ix + pad + 1
        y0, y1 = iy - pad, iy + pad + 1
        if x1 <= 0 or x0 >= W or y1 <= 0 or y0 >= H:
            continue
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(W, x1), min(H, y1)
        frame[dy0:dy1, dx0:dx1] += stamp_rgb[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)] * env

    img_u8 = np.clip(frame, 0, 255).astype(np.uint8)
    proc.stdin.write(img_u8.tobytes())

proc.stdin.close()
_, stderr = proc.communicate()
if proc.returncode != 0:
    raise RuntimeError(f"ffmpeg failed:\n{stderr.decode('utf-8', errors='replace')}")

print(f"Generated {mp4_path} ({os.path.getsize(mp4_path)/1024:.1f} KB) and {webp_path} ({os.path.getsize(webp_path)/1024:.1f} KB)")
