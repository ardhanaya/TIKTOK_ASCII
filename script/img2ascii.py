#!/usr/bin/env python3


from __future__ import annotations

import sys
import os
import argparse
import subprocess
import webbrowser
from typing import Tuple, Optional, Dict, Any
import time
import html

try:
    from PIL import Image
except Exception as e:  # pragma: no cover - friendly error
    print("Pillow (PIL) dibutuhkan. Pasang dengan: pip install pillow", file=sys.stderr)
    raise

try:
    import numpy as np
except Exception as e:  # pragma: no cover - friendly error
    print("NumPy dibutuhkan. Pasang dengan: pip install numpy", file=sys.stderr)
    raise

from utils import load_config
# Muat konfigurasi
CONFIG = load_config()
# Dapatkan pengaturan gambar dengan nilai default
IMAGE_CONFIG = CONFIG.get('image', {})
RAMP = IMAGE_CONFIG.get('chars', " .:-=+*#%@")
DEFAULT_WIDTH = IMAGE_CONFIG.get('width', 100)
BRIGHTNESS_FACTOR = IMAGE_CONFIG.get('brightness_factor', 1.0)
DEFAULT_INVERT = IMAGE_CONFIG.get('invert', False)

# Pengaturan output HTML
HTML_CONFIG = CONFIG.get('html', {})
DEFAULT_BG_COLOR = HTML_CONFIG.get('background_color', "#000000")
DEFAULT_TEXT_COLOR = HTML_CONFIG.get('text_color', "#FFFFFF")
DEFAULT_FONT_FAMILY = HTML_CONFIG.get('font_family', "Courier New")
DEFAULT_ANIMATION = HTML_CONFIG.get('animation', "fade-in")
DEFAULT_CENTER_CONTENT = HTML_CONFIG.get('center_content', True)
DEFAULT_PADDING = HTML_CONFIG.get('padding', 20)

# Ramp skala abu-abu teroptimasi dari gelap ke terang (disediakan)
RAMP = "$@B%8&WM#*oahkbdpqwmZ0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^'`'. "

# (pywinauto import dihapus — autotype tidak lagi didukung di sini)

LOADING_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]


def _friendly_path(path: str) -> str:
    try:
        return os.path.relpath(path, start=os.getcwd())
    except Exception:
        return path


def _play_loading_animation(message: str, duration: float = 1.0, final_message: Optional[str] = None) -> None:
    """Tampilkan animasi loading sederhana di terminal."""
    end_time = time.time() + max(0.2, duration)
    idx = 0
    while time.time() < end_time:
        frame = LOADING_FRAMES[idx % len(LOADING_FRAMES)]
        sys.stdout.write(f"\r{frame} {message}...")
        sys.stdout.flush()
        time.sleep(0.08)
        idx += 1
    if final_message:
        sys.stdout.write(f"\r{final_message}{' ' * 10}\n")
    else:
        sys.stdout.write("\r")
    sys.stdout.flush()


def _print_output_summary(txt_path: str, html_path: str, ansi_path: Optional[str]) -> None:
    print("\n✨ Gambar berhasil dikonversi:")
    print(f"   📄 TXT   : {_friendly_path(txt_path)}")
    # jika ada file ANSI, tampilkan juga
    # if ansi_path:
    #     print(f"   🎨 ANSI  : {_friendly_path(ansi_path)}")
    # print(f"   🌐 HTML  : {_friendly_path(html_path)}")


def clamp(v, a=0.0, b=255.0):
    return max(a, min(b, v))


def calc_new_size(img_w: int, img_h: int, out_width: int, height_scale: float) -> Tuple[int, int]:
    # Pertahankan rasio aspek sambil menyesuaikan rasio tinggi/lebar sel karakter
    if img_w <= 0 or out_width <= 0:
        return (max(1, out_width), max(1, int(img_h * height_scale)))
    scale = out_width / img_w
    new_h = max(1, int(round(img_h * scale * height_scale)))
    return out_width, new_h


def apply_gamma(arr: np.ndarray, gamma: float) -> np.ndarray:
    if gamma <= 0:
        return arr
    # arr berada di rentang 0..255 (float)
    arr_norm = arr / 255.0
    corrected = np.power(arr_norm, float(gamma)) * 255.0
    return corrected


def luminance_from_rgb(rgb: np.ndarray) -> np.ndarray:
    # rgb bentuk (...,3) dalam rentang 0..255
    # gunakan luminansi standar (Rec. 709)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def floyd_steinberg_dither(lum: np.ndarray, levels: int) -> np.ndarray:
    """Terapkan Floyd–Steinberg dithering pada array luminansi 2D (float 0..255).
    Mengembalikan indeks integer dalam rentang [0, levels-1].
    """
    h, w = lum.shape
    out = lum.copy().astype(np.float32)
    step = 255.0 / float(max(1, levels - 1))
    indices = np.zeros((h, w), dtype=np.int32)
    for y in range(h):
        for x in range(w):
            old = out[y, x]
            idx = int(round(old / step))
            idx = max(0, min(levels - 1, idx))
            new = idx * step
            error = old - new
            indices[y, x] = idx
            # distribusikan galat
            if x + 1 < w:
                out[y, x + 1] += error * (7 / 16)
            if y + 1 < h:
                if x - 1 >= 0:
                    out[y + 1, x - 1] += error * (3 / 16)
                out[y + 1, x] += error * (5 / 16)
                if x + 1 < w:
                    out[y + 1, x + 1] += error * (1 / 16)
    return indices


def map_indices_to_chars(indices: np.ndarray, ramp: str) -> list[str]:
    """Peta indeks kuantisasi menjadi karakter ASCII menurut ramp.

    Args:
        indices: array 2D berisi indeks untuk setiap piksel
        ramp: string berisi karakter dari gelap ke terang

    Returns:
        list baris string ASCII
    """
    levels = len(ramp)
    h, w = indices.shape
    lines = []
    for y in range(h):
        line_chars = [ramp[idx] for idx in indices[y, :]]
        lines.append("".join(line_chars))
    return lines


def generate_html(lines: list[str], colors: Optional[np.ndarray], bg: str = DEFAULT_BG_COLOR, 
                  target_width: Optional[int] = None, target_height: Optional[int] = None) -> str:
    """Hasilkan HTML dengan desain responsif untuk ASCII art
    
    Args:
        lines: Daftar baris ASCII art
        colors: Array warna RGB (opsional)
        bg: Warna background
        target_width: Target lebar window untuk auto-scaling (None = tidak auto-scale)
        target_height: Target tinggi window untuk auto-scaling (None = tidak auto-scale)
    """
    
    # Hitung dimensi ASCII art untuk menentukan ukuran container
    if lines:
        max_line_length = max(len(line) for line in lines)
        num_lines = len(lines)
    else:
        max_line_length = 0
        num_lines = 0
    
    # Ukuran font dasar dan tinggi baris
    base_font_size = 8
    base_line_height = 9
    
    # Auto-scale font size jika target size diberikan (untuk TikTok/OBS - seluruh konten harus muat)
    if target_width and target_height and max_line_length > 0 and num_lines > 0:
        # Hitung font size optimal agar seluruh ASCII art muat dalam target window
        # Karakter monospace: width = font_size, height = font_size * line_height_ratio
        # Line height ratio untuk monospace font biasanya ~1.15-1.2 untuk tag <pre>
        
        # Untuk tag <pre>, gunakan line height ratio yang lebih konservatif (~1.15)
        # Ini memastikan tidak ada clipping di bagian bawah
        line_height_ratio = 1.15  # Lebih konservatif dari 1.125
        
        # Hitung font size berdasarkan width (gunakan 98% untuk memastikan tidak terpotong)
        # Karakter monospace: lebar total = max_line_length * font_size
        font_size_by_width = (target_width * 0.98) / max_line_length
        
        # Hitung font size berdasarkan height
        # Untuk tag <pre> dengan line-height, tinggi total = num_lines * font_size * line_height_ratio
        # Kita ingin seluruh konten terlihat, jadi gunakan 95% untuk margin
        font_size_by_height = (target_height * 0.95) / (num_lines * line_height_ratio)
        
        # Gunakan yang lebih kecil agar muat di kedua dimensi
        optimal_font_size = min(font_size_by_width, font_size_by_height)
        
        # Pastikan font size tidak terlalu kecil (min 2px) atau terlalu besar (max 30px)
        optimal_font_size = max(2, min(optimal_font_size, 30))
        
        # Update base font size dan line height
        base_font_size = optimal_font_size
        base_line_height = optimal_font_size * line_height_ratio
    
    # Estimasi ukuran konten (akan disesuaikan dengan media queries)
    # Font size default 8px, jadi per karakter ~8px lebar
    estimated_width = max_line_length * base_font_size
    estimated_height = num_lines * base_line_height
    
    total_chars = max_line_length * num_lines
    reveal_step = 0.00001  # ~6000x
    blink_duration = 0.0001
    blink_iterations = 300  # total 0.03 s
    blink_start = total_chars * reveal_step + 0.02  # mulai setelah semua karakter tampil

    accent_color = HTML_CONFIG.get('accent_color', '#4fe3c1')
    text_color = HTML_CONFIG.get('text_color', '#d9f0ff')

    # Buat HTML untuk TikTok content
    html_output = f"""<!doctype html>
<html>
<head>
    <meta charset='utf-8'>
    <meta name='viewport' content='width=device-width, initial-scale=1'>
    <style>
        /* Clean TikTok content - no scrollbar, no overflow, pas dengan konten */
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        :root {{
            --bg: {bg};
            --fg: {text_color};
            --accent: {accent_color};
            --blink-start: {blink_start:.2f}s;
            --blink-duration: {blink_duration}s;
            --blink-iterations: {blink_iterations};
        }}

        html, body {{
            width: 100%;
            height: 100%;
            overflow: hidden;
            background: var(--bg);
            color: var(--fg);
            display: flex;
            justify-content: center;
            align-items: center;
            -webkit-font-smoothing: antialiased;
        }}

        .container {{
            display: inline-block;
            padding: 0 !important;
            margin: 0 !important;
            width: fit-content;
            height: fit-content;
            overflow: visible !important;
        }}

        .ascii-art {{
            display: block;
            font-family: 'Courier New', 'Consolas', monospace;
            font-size: {base_font_size:.2f}px;
            line-height: {base_line_height:.2f}px;
            white-space: pre;
            text-align: left;
            margin: 0 !important;
            padding: 0 !important;
            border: none;
            width: fit-content;
            height: fit-content;
            overflow: visible !important;
            max-width: 100%;
            max-height: 100%;
        }}

        pre.ascii-art {{
            margin: 0 !important;
            padding: 0 !important;
            border: none;
            background: transparent;
            overflow: visible !important;
            white-space: pre;
            word-wrap: normal;
            overflow-wrap: normal;
        }}

        .ascii-char {{
            display: inline-block;
            opacity: 0;
            color: var(--fg);
            --char-color: var(--fg);
            animation-name: reveal, blink;
            animation-duration: 0.5s, var(--blink-duration);
            animation-delay: var(--offset, 0s), calc(var(--blink-start) + var(--offset, 0s));
            animation-fill-mode: forwards, forwards;
            animation-timing-function: ease-out, ease-in-out;
            animation-iteration-count: 1, var(--blink-iterations);
            text-shadow: 0 0 10px rgba(79, 227, 193, 0.35);
        }}

        @keyframes reveal {{
            from {{
                opacity: 0;
                transform: translateY(8px);
            }}
            to {{
                opacity: 1;
                transform: translateY(0);
            }}
        }}

        @keyframes blink {{
            0%, 100% {{
                color: var(--char-color);
                text-shadow: 0 0 10px rgba(79, 227, 193, 0.35);
            }}
            50% {{
                color: var(--accent);
                text-shadow: 0 0 20px rgba(120, 248, 255, 0.85);
            }}
        }}
        
        /* Font size sudah dihitung otomatis untuk muat dalam target window (TikTok/OBS) */
    </style>
</head>
<body>
    <div class='container'>
        <pre class='ascii-art'>"""
    
    # Generate content dengan animasi pada setiap karakter
    content_parts = []
    current_offset = 0.0
    for y, line in enumerate(lines):
        row_colors = colors[y] if colors is not None else None
        line_parts = []
        for x, ch in enumerate(line):
            escaped = html.escape(ch)
            style_parts = [f"--offset:{current_offset:.3f}s"]
            if row_colors is not None:
                r, g, b = [int(v) for v in row_colors[x]]
                style_parts.append(f"--char-color:rgb({r},{g},{b})")
            line_parts.append(f'<span class="ascii-char" style="{";".join(style_parts)}">{escaped}</span>')
            current_offset += reveal_step
        content_parts.append(''.join(line_parts))
    
    html_output += '\n'.join(content_parts) + """
        </pre>
    </div>
</body>
</html>"""
    return html_output


def to_ansi_line(line: str, colors_row: np.ndarray) -> str:
    parts = []
    for ch, col in zip(line, colors_row):
        r, g, b = int(col[0]), int(col[1]), int(col[2])
        parts.append(f"\x1b[38;2;{r};{g};{b}m{ch}")
    parts.append("\x1b[0m")
    return ''.join(parts)


# Fungsi autotype telah dihapus karena pywinauto tidak lagi digunakan dalam proyek ini.




def process_image(
    img_path: str,
    out_width: int = 100,
    height_scale: float = 0.5,
    gamma: float = 1.0,
    invert: bool = False,
    color: bool = False,
    dither: bool = True,
) -> Tuple[list[str], Optional[np.ndarray]]:
    # Mengembalikan daftar baris dan warna opsional (h x w x 3) untuk pewarnaan HTML/ANSI.
    # Jika colors None maka hanya ASCII polos yang relevan.
    if not os.path.isfile(img_path):
        raise FileNotFoundError(f"Image not found: {img_path}")

    with Image.open(img_path) as im:
        im = im.convert('RGB')
        img_w, img_h = im.size
        new_w, new_h = calc_new_size(img_w, img_h, out_width, height_scale)
        im_small = im.resize((new_w, new_h), resample=Image.BICUBIC)
        arr = np.asarray(im_small).astype(np.float32)

    # Terapkan koreksi gamma pada RGB
    if gamma != 1.0:
        arr = apply_gamma(arr, gamma)

    # Hitung luminansi
    lum = luminance_from_rgb(arr)

    if invert:
        lum = 255.0 - lum

    levels = len(RAMP)

    if dither:
        indices = floyd_steinberg_dither(lum, levels)
    else:
        # kuantisasi sederhana
        step = 255.0 / float(max(1, levels - 1))
        indices = np.clip(np.rint(lum / step).astype(np.int32), 0, levels - 1)

    lines = map_indices_to_chars(indices, RAMP)

    colors = None
    if color:
        # Gunakan warna RGB akhir (setelah koreksi/gamma dan invert bila diminta)
        # Jika invert aktif, lakukan invert pada RGB juga agar cocok dengan pembalikan kecerahan
        cols = arr.copy()
        if invert:
            cols = 255.0 - cols
        cols = np.clip(cols, 0.0, 255.0).astype(np.uint8)
        colors = cols

    return lines, colors


def save_output(lines: list[str], colors: Optional[np.ndarray], out_path: Optional[str]) -> None:
    if not out_path:
        return
    ext = os.path.splitext(out_path)[1].lower()
    if ext == '.html':
        bg = '#000'
        # Ambil target window size dari config untuk auto-scaling (TikTok/OBS)
        viewer_cfg = CONFIG.get('viewer', {})
        target_cfg = viewer_cfg.get('target_window', {})
        auto_scale = viewer_cfg.get('auto_scale_font', True)
        
        target_width = None
        target_height = None
        if auto_scale and target_cfg:
            target_width = target_cfg.get('width')
            target_height = target_cfg.get('height')
        
        html = generate_html(lines, colors, bg=bg, target_width=target_width, target_height=target_height)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(html)
    elif ext == '.ansi':
        # Simpan dengan kode warna ANSI
        if colors is not None:
            with open(out_path, 'w', encoding='utf-8') as f:
                for line, colors_row in zip(lines, colors):
                    ansi_line = to_ansi_line(line, colors_row)
                    f.write(ansi_line + '\n')
        else:
            # Jika tidak ada warna, simpan sebagai teks biasa
            with open(out_path, 'w', encoding='utf-8') as f:
                for line in lines:
                    f.write(line + '\n')
    else:
        # teks biasa (tanpa ANSI/warna dalam file)
        with open(out_path, 'w', encoding='utf-8') as f:
            for line in lines:
                f.write(line + '\n')


def open_viewer_subprocess(html_path: str, show_loading: bool = True) -> None:
    """Jalankan `viewer.py` sebagai subprocess non-blocking untuk membuka file HTML hasil."""
    if not html_path or not os.path.exists(html_path):
        print(f"⚠️ Tidak dapat membuka viewer: file HTML tidak ditemukan: {html_path}")
        return
    # Cari script viewer relatif terhadap skrip ini
    viewer_script = os.path.join(os.path.dirname(__file__), 'viewer.py')
    if not os.path.exists(viewer_script):
        # coba nama alternatif 'ascii_viewer.py'
        alt = os.path.join(os.path.dirname(__file__), 'ascii_viewer.py')
        if os.path.exists(alt):
            viewer_script = alt
        else:
            print(f"⚠️ Viewer script tidak ditemukan di {viewer_script} atau {alt}")
            return

    try:
        # Pada Windows, hindari munculnya jendela konsol baru; redirect output ke log
        creationflags = 0
        if os.name == 'nt':
            creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

        # Pastikan folder output ada
        out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'output'))
        os.makedirs(out_dir, exist_ok=True)
        log_path = os.path.join(out_dir, 'viewer.log')
        log_file = open(log_path, 'a', encoding='utf-8')

        # Tentukan target lebar viewer (px) dari config.viewer.max_width jika tersedia
        viewer_cfg = CONFIG.get('viewer', {})
        viewer_px = int(viewer_cfg.get('max_width', 300))
        p = subprocess.Popen(
            [sys.executable, viewer_script, html_path, str(viewer_px)],
            creationflags=creationflags,
            stdout=log_file,
            stderr=log_file,
        )

        # Jika proses langsung keluar (mis. karena missing Qt), lakukan fallback membuka browser
        if show_loading:
            _play_loading_animation("Menyiapkan viewer", duration=0.9, final_message="✅ Siap diluncurkan")
        else:
            time.sleep(0.4)
        if p.poll() is not None:
            # proses telah selesai segera — baca log dan fallback
            log_file.flush()
            log_file.close()
            print("⚠️ Viewer gagal dijalankan; membuka HTML di browser default sebagai fallback.")
            try:
                webbrowser.open(html_path)
            except Exception:
                print(f"⚠️ Gagal membuka browser untuk: {html_path}")
        else:
            # proses berjalan; biarkan log_file terbuka sampai proses selesai
            # kita menutup handle ini karena subprocess menulis langsung ke file descriptor yang terbuka
            log_file.close()
            print("🚀 Sudah meluncur.")
    except Exception as e:
        print(f"⚠️ Gagal menjalankan viewer sebagai subprocess: {e}")
        try:
            webbrowser.open(html_path)
        except Exception:
            pass


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='Convert images to ASCII art and save outputs (text + HTML).')
    parser.add_argument('image', help='Path to input image (JPG, PNG, ...).')
    parser.add_argument('-w', '--width', type=int, default=DEFAULT_WIDTH, 
                       help=f'Output width in characters (default: {DEFAULT_WIDTH}).')
    parser.add_argument('-hs', '--height-scale', type=float, default=0.55, 
                       help='Height scale ratio to correct non-square characters (default: 0.55).')
    parser.add_argument('-g', '--gamma', type=float, default=BRIGHTNESS_FACTOR, 
                       help=f'Gamma correction exponent (default: {BRIGHTNESS_FACTOR}).')
    parser.add_argument('-i', '--invert', action='store_true', default=DEFAULT_INVERT,
                       help='Invert brightness.')
    parser.add_argument('-c', '--color', action='store_true', help='Include color in HTML output.')
    parser.add_argument('--no-dither', dest='dither', action='store_false', help='Disable Floyd–Steinberg dithering.')
    parser.add_argument('--simple', action='store_true', help='Use simpler ASCII ramp for clearer small output')
    parser.add_argument('-b', '--basename', help='Basename for output files (default: derived from input image)')
    parser.add_argument('--force', action='store_true', help='Overwrite existing files in output folder')
    parser.add_argument('--version', action='version', version='img2ascii 1.0')

    args = parser.parse_args(argv)

    try:
        lines, colors = process_image(
            args.image,
            out_width=args.width,
            height_scale=args.height_scale,
            gamma=args.gamma,
            invert=args.invert,
            color=args.color,
            dither=args.dither,
        )
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 2
    except Exception as e:
        print(f"Error processing image: {e}", file=sys.stderr)
        return 3

    # Siapkan folder output (relatif terhadap direktori skrip)
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'output'))
    os.makedirs(out_dir, exist_ok=True)

    base = args.basename if args.basename else os.path.splitext(os.path.basename(args.image))[0]
    txt_path = os.path.join(out_dir, base + '.txt')
    html_path = os.path.join(out_dir, base + '.html')
    ansi_path = os.path.join(out_dir, base + '.ansi')

    if (os.path.exists(txt_path) or os.path.exists(html_path) or os.path.exists(ansi_path)) and not args.force:
        print(f"Output exists for '{base}'. Use --force to overwrite.")
        return 1

    try:
        # Simpan teks biasa
        save_output(lines, None, txt_path)
        # Simpan HTML (dengan warna jika diminta)
        save_output(lines, colors if args.color else None, html_path)
        ansi_summary = None
        # Simpan versi ANSI jika mode warna aktif
        if args.color:
            save_output(lines, colors, ansi_path)
            ansi_summary = ansi_path
        _print_output_summary(txt_path, html_path, ansi_summary)
        print("\n💡 Menyalakan...")
        # Setelah menyimpan HTML, coba jalankan viewer sebagai subprocess (tidak blocking)
        try:
            open_viewer_subprocess(html_path, show_loading=True)
        except Exception:
            # jangan ganggu alur utama jika viewer gagal
            pass
    except Exception as e:
        print(f"Error saving output: {e}", file=sys.stderr)
        return 4

    return 0


if __name__ == '__main__':
    raise SystemExit(main())