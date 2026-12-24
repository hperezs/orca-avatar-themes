import math
import os
import subprocess
import numpy as np
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, "assets")
os.makedirs(OUT_DIR, exist_ok=True)

SRC_IMAGE = r"C:\Users\hpere\OneDrive\Pictures\Avatar Aang Wallpapers\03_mossy_stone_steps_sharp.png"

# Preserve native 2.39:1 cinemascope aspect ratio near Orca's 2.3M px max (2320x972 = 2.255M px <= 2.3M)
W, H = 2320, 972
FPS = 24
DURATION = 24  # seconds, seamless loop
N_FRAMES = FPS * DURATION

im = Image.open(SRC_IMAGE).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
base_img = np.asarray(im, dtype=np.float32)

# Save crisp WebP static fallback (under 2 MB limit)
webp_path = os.path.join(OUT_DIR, "mossy-stone-steps.webp")
im.save(webp_path, format="WEBP", quality=90, method=6)

rng = np.random.default_rng(303)

# Subtle dappled sunlight breathing patches on the mossy stone steps
y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
nx = x_grid / W
ny = y_grid / H
dapple1 = np.exp(-((nx - 0.56) ** 2 / 0.045 + (ny - 0.56) ** 2 / 0.055))
dapple2 = np.exp(-((nx - 0.68) ** 2 / 0.030 + (ny - 0.34) ** 2 / 0.040))

# Build subtle drifting sunlit forest pollen & soft firefly motes
# Each mote smoothly fades 0 -> peak -> 0 while floating lazily upward/diagonally
def make_mote_stamp(radius):
    pad = int(math.ceil(radius * 4.2)) + 2
    yy, xx = np.mgrid[-pad:pad + 1, -pad:pad + 1].astype(np.float32)
    dist2 = xx ** 2 + yy ** 2
    core = np.exp(-dist2 / (2.0 * (radius * 0.65) ** 2))
    halo = 0.35 * np.exp(-dist2 / (2.0 * (radius * 2.1) ** 2))
    return pad, core + halo

motes = []
# 1. Tiny sunlit forest dust/pollen motes (~65) drifting gently through the scene
for _ in range(65):
    mx = float(rng.uniform(40, W - 40))
    my = float(rng.uniform(40, H - 40))
    radius = float(rng.uniform(1.1, 2.2))
    vx = float(rng.uniform(-22.0, 34.0))
    vy = float(rng.uniform(-42.0, -14.0))  # lazy upward drift
    sway_amp = float(rng.uniform(6.0, 16.0))
    sway_phase = float(rng.uniform(0, 2.0 * math.pi))
    t_start = float(rng.uniform(0.0, 1.0))
    life = float(rng.uniform(0.22, 0.40))  # 5.3s..9.6s smooth fade in/out
    peak = float(rng.uniform(85.0, 145.0))
    c_roll = rng.random()
    if c_roll < 0.55:
        color = np.array([0.92, 0.96, 0.78], dtype=np.float32)  # sunlit pollen gold-sage
    elif c_roll < 0.85:
        color = np.array([0.74, 0.94, 0.76], dtype=np.float32)  # soft moss-glow green
    else:
        color = np.array([0.78, 0.82, 1.0], dtype=np.float32)   # faint wildflower periwinkle glint
    pad, stamp = make_mote_stamp(radius)
    motes.append((mx, my, vx, vy, sway_amp, sway_phase, t_start, life, pad, stamp[:, :, None] * (color[None, None, :] * peak)))

# 2. A few slightly warmer, soft glowing firefly/spirit motes (~18) nestled near the foliage & mossy steps
for _ in range(18):
    mx = float(rng.uniform(80, W - 120))
    my = float(rng.uniform(H * 0.25, H - 60))
    radius = float(rng.uniform(2.6, 4.4))
    vx = float(rng.uniform(-28.0, 38.0))
    vy = float(rng.uniform(-55.0, -18.0))
    sway_amp = float(rng.uniform(12.0, 24.0))
    sway_phase = float(rng.uniform(0, 2.0 * math.pi))
    t_start = float(rng.uniform(0.0, 1.0))
    life = float(rng.uniform(0.20, 0.36))
    peak = float(rng.uniform(115.0, 175.0))
    color = np.array([0.96, 0.93, 0.62], dtype=np.float32)  # warm calm firefly gold-lime
    pad, stamp = make_mote_stamp(radius)
    motes.append((mx, my, vx, vy, sway_amp, sway_phase, t_start, life, pad, stamp[:, :, None] * (color[None, None, :] * peak)))

mp4_path = os.path.join(OUT_DIR, "mossy-stone-steps.mp4")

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

    # Ultra-subtle dappled sunlight breathing on the stone steps
    b1 = 0.5 + 0.5 * math.sin(angle)
    b2 = 0.5 + 0.5 * math.sin(angle + 2.2)
    frame[:, :, 0] += dapple1 * (7.0 * b1) + dapple2 * (5.0 * b2)
    frame[:, :, 1] += dapple1 * (8.5 * b1) + dapple2 * (6.0 * b2)
    frame[:, :, 2] += dapple1 * (5.5 * b1) + dapple2 * (4.0 * b2)

    # Render floating motes (smooth 0 -> peak -> 0 lifecycle)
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
        sx0 = max(0, -x0)
        sy0 = max(0, -y0)
        dx0 = max(0, x0)
        dy0 = max(0, y0)
        dx1 = min(W, x1)
        dy1 = min(H, y1)
        sx1 = sx0 + (dx1 - dx0)
        sy1 = sy0 + (dy1 - dy0)
        frame[dy0:dy1, dx0:dx1] += stamp_rgb[sy0:sy1, sx0:sx1] * env

    img_u8 = np.clip(frame, 0, 255).astype(np.uint8)
    proc.stdin.write(img_u8.tobytes())

proc.stdin.close()
_, stderr = proc.communicate()
if proc.returncode != 0:
    raise RuntimeError(f"ffmpeg failed:\n{stderr.decode('utf-8', errors='replace')}")

print(f"Generated {mp4_path} ({os.path.getsize(mp4_path)/1024:.1f} KB) and {webp_path} ({os.path.getsize(webp_path)/1024:.1f} KB)")
