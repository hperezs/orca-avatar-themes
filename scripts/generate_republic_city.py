import math
import os
import subprocess
import cv2
import numpy as np
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, "assets")
os.makedirs(OUT_DIR, exist_ok=True)

SRC_IMAGE = r"C:\Users\hpere\OneDrive\Pictures\Avatar Aang Wallpapers\08_harbor_city_mountains.png"

# Preserve native 2.39:1 cinemascope aspect ratio near Orca's 2.3M px max (2320x972 = 2.255M px <= 2.3M)
W, H = 2320, 972
FPS = 24
DURATION = 24  # seconds, seamless loop
N_FRAMES = FPS * DURATION

im_src = Image.open(SRC_IMAGE).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
arr = np.asarray(im_src, dtype=np.float32) / 255.0

# Gentle daylight lift + luminance sharpening so the scene looks airy, luminous, and crisp in light mode
lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
L = lab[:, :, 0]
# Soft midtone lift (keeps deep water rich while making the sunlit sky & city feel brighter for light UI)
L_norm = np.clip(L / 100.0, 0.0, 1.0)
L_lifted = (L_norm ** 0.86) * 100.0
# Subtle halo-free luminance sharpen
blur_fine = cv2.GaussianBlur(L_lifted, (0, 0), 1.3)
L_final = np.clip(L_lifted + np.clip((L_lifted - blur_fine) * 0.75, -10.0, 10.0), 0.0, 100.0)
lab[:, :, 0] = L_final
base_img = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB) * 255.0, 0.0, 255.0)

# Save crisp WebP static fallback (under 2 MB limit)
webp_path = os.path.join(OUT_DIR, "republic-city.webp")
Image.fromarray(base_img.astype(np.uint8)).save(webp_path, format="WEBP", quality=92, method=6)

rng = np.random.default_rng(808)

y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
nx = x_grid / W
ny = y_grid / H

# Smooth water mask strictly below the city shoreline (y ~ 0.655)
water_mask = np.clip((ny - 0.648) / 0.028, 0.0, 1.0)
# Central sunlit reflection corridor in the harbor bay (under the city tower)
sun_corridor = np.exp(-((nx - 0.505) ** 2) / (2.0 * 0.075 ** 2)) * water_mask
# Broader gentle harbor water shimmer envelope
bay_envelope = water_mask * (0.35 + 0.65 * np.exp(-((nx - 0.50) ** 2) / (2.0 * 0.34 ** 2)))

# Exclude the two foreground sailboats from water ripples using simple masks around their hulls/sails
boat1 = np.exp(-(((nx - 0.355) / 0.036) ** 2 + ((ny - 0.625) / 0.065) ** 2))
boat2 = np.exp(-(((nx - 0.645) / 0.048) ** 2 + ((ny - 0.620) / 0.072) ** 2))
boat_protect = np.clip(1.0 - (boat1 + boat2) * 1.4, 0.0, 1.0)
water_active = bay_envelope * boat_protect
corridor_active = sun_corridor * boat_protect

# Subtle sky/mountain sunlight breathing patches
sky_glow1 = np.exp(-(((nx - 0.54) / 0.24) ** 2 + ((ny - 0.16) / 0.16) ** 2))
sky_glow2 = np.exp(-(((nx - 0.24) / 0.20) ** 2 + ((ny - 0.20) / 0.14) ** 2))


def make_glint_stamp(rx, ry):
    px = int(math.ceil(rx * 4.0)) + 2
    py = int(math.ceil(ry * 4.0)) + 2
    yy, xx = np.mgrid[-py:py + 1, -px:px + 1].astype(np.float32)
    d2 = (xx / rx) ** 2 + (yy / ry) ** 2
    core = np.exp(-d2 / (2.0 * 0.6 ** 2))
    halo = 0.32 * np.exp(-d2 / (2.0 * 1.8 ** 2))
    return px, py, core + halo


# 1. Delicate sunlit water sparkles dancing in the harbor reflection corridor (~52)
glints = []
for _ in range(52):
    # Concentrate horizontally along the sunlit reflection path, tapering wider closer to viewer
    gy = float(rng.uniform(0.662, 0.945))
    spread = 0.032 + (gy - 0.66) * 0.14
    gx = float(rng.normal(0.505, spread))
    gx = min(max(gx, 0.10), 0.90)
    # Skip if inside sailboat silhouettes
    px_i, py_i = int(gx * W), int(gy * H)
    if boat_protect[py_i, px_i] < 0.7:
        continue
    rx = float(rng.uniform(2.8, 7.5)) * (0.7 + 1.2 * (gy - 0.65))
    ry = float(rng.uniform(0.9, 1.7))
    sx, sy, stamp = make_glint_stamp(rx, ry)
    t_start = float(rng.uniform(0.0, 1.0))
    life = float(rng.uniform(0.14, 0.28))
    peak = float(rng.uniform(60.0, 115.0))
    tint = np.array([1.0, 0.97, 0.88], dtype=np.float32) if rng.random() < 0.75 else np.array([0.84, 0.95, 1.0], dtype=np.float32)
    drift_x = float(rng.uniform(-12.0, 12.0))
    glints.append((px_i, py_i, sx, sy, stamp[:, :, None] * (tint[None, None, :] * peak), t_start, life, drift_x))

# 2. Ultra-subtle high-altitude sunlit mist wisps drifting horizontally across the mountain valley
mist_wisps = []
for _ in range(4):
    wy = float(rng.uniform(0.14, 0.38))
    wx0 = float(rng.uniform(0.0, 1.0))
    sx_n = float(rng.uniform(0.14, 0.24))
    sy_n = float(rng.uniform(0.035, 0.065))
    amp = float(rng.uniform(6.0, 11.0))
    direction = 1.0 if rng.random() < 0.7 else -1.0
    mist_wisps.append((wx0, wy, sx_n, sy_n, amp, direction))

# Precompute horizontal wave frequency grids for smooth seamless water ripple shimmer
wave_y1 = ny * 115.0
wave_x1 = nx * 26.0
wave_y2 = ny * 185.0
wave_x2 = nx * 44.0

mp4_path = os.path.join(OUT_DIR, "republic-city.mp4")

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

    # 1. Subtle sunlit sky warmth breathing
    s1 = 0.5 + 0.5 * math.sin(angle)
    s2 = 0.5 + 0.5 * math.sin(angle + 2.1)
    sky_add = sky_glow1 * (6.0 * s1) + sky_glow2 * (4.5 * s2)
    frame[:, :, 0] += sky_add * 1.00
    frame[:, :, 1] += sky_add * 0.98
    frame[:, :, 2] += sky_add * 0.94

    # 2. Gentle drifting sunlit mist wisps across the mountain valley (seamless wrap via sin envelope)
    mist_acc = np.zeros((H, W), dtype=np.float32)
    for wx0, wy, sx_n, sy_n, amp, direction in mist_wisps:
        cx = (wx0 + direction * t_norm) % 1.0
        # Periodic horizontal distance so it wraps seamlessly without edge pops
        dx = np.minimum(np.abs(nx - cx), 1.0 - np.abs(nx - cx))
        wisp = np.exp(-((dx / sx_n) ** 2 + ((ny - wy) / sy_n) ** 2))
        mist_acc += wisp * amp
    frame[:, :, 0] += mist_acc * 0.92
    frame[:, :, 1] += mist_acc * 0.96
    frame[:, :, 2] += mist_acc * 1.00

    # 3. Seamless rippling harbor water sheen (integer harmonic cycles over 24s)
    w1 = np.sin(wave_y1 - 3.0 * angle + 0.45 * np.sin(wave_x1 + angle))
    w2 = np.sin(wave_y2 + 5.0 * angle - 0.35 * np.cos(wave_x2 - 2.0 * angle))
    ripple = (0.55 * w1 + 0.45 * w2)
    # Soft sunlit crests on the bay water
    crest = np.maximum(ripple, 0.0) ** 1.6
    water_light = water_active * (5.5 * ripple) + corridor_active * (15.0 * crest)
    frame[:, :, 0] += water_light * 0.90
    frame[:, :, 1] += water_light * 0.96
    frame[:, :, 2] += water_light * 1.00

    # 4. Twinkling specular sun glints on the bay
    for px_i, py_i, sx, sy, stamp_rgb, t_start, life, drift_x in glints:
        dt = (t_norm - t_start) % 1.0
        if dt >= life:
            continue
        u = dt / life
        env = math.sin(math.pi * u) ** 2
        cx = int(round(px_i + drift_x * (u - 0.5)))
        cy = py_i
        x0, x1 = cx - sx, cx + sx + 1
        y0, y1 = cy - sy, cy + sy + 1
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
