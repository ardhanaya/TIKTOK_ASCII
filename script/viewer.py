#!/usr/bin/env python3
"""
ascii_viewer.py - Penampil ASCII Art

Penampil grafis modern untuk file ASCII art yang menyediakan fitur:
- Mendukung ASCII art berupa teks biasa dan HTML
- Pengaturan ukuran jendela dan perilaku yang dapat dikonfigurasi
- Mempertahankan rasio aspek jika diperlukan
- Desain responsif dengan konten yang terpusat
- Dukungan animasi dan styling sederhana

Penampil ini menggunakan PyQt5 atau PySide6 untuk antarmuka dan
mengambil konfigurasi dari `config.yml` di root proyek. Opsi konfigurasi
utama meliputi ukuran jendela, auto-resize, dan judul jendela.

Persyaratan:
- Python 3.8+
- PyQt5 atau PySide6
- PyQtWebEngine (untuk menampilkan HTML)

Lihat `README.md` untuk petunjuk pemasangan dan penggunaan.
"""

import sys
import os
from utils import load_config, get_project_root

# Muat konfigurasi
CONFIG = load_config()
VIEWER_CONFIG = CONFIG.get('viewer', {})
WINDOW_CONFIG = VIEWER_CONFIG.get('window', {})
MIN_WINDOW_CONFIG = VIEWER_CONFIG.get('min_window', {})

# Window settings
TARGET_WINDOW_CONFIG = VIEWER_CONFIG.get('target_window', {})
TARGET_WIDTH = TARGET_WINDOW_CONFIG.get('width', 300)  # Default 300x250
TARGET_HEIGHT = TARGET_WINDOW_CONFIG.get('height', 250)
DEFAULT_WIDTH = WINDOW_CONFIG.get('width', 800)
DEFAULT_HEIGHT = WINDOW_CONFIG.get('height', 600)
MIN_WIDTH = MIN_WINDOW_CONFIG.get('width', 400)
MIN_HEIGHT = MIN_WINDOW_CONFIG.get('height', 300)
AUTO_RESIZE = VIEWER_CONFIG.get('auto_resize', True)
AUTO_SCALE_FONT = VIEWER_CONFIG.get('auto_scale_font', True)
MAINTAIN_ASPECT_RATIO = VIEWER_CONFIG.get('maintain_aspect_ratio', True)
WINDOW_TITLE = VIEWER_CONFIG.get('title', 'ASCII Art Viewer')
# Optional scaling factor (percent). If set to 40, sizes will be scaled to 40%.
SCALE_PERCENT = VIEWER_CONFIG.get('scale_percent', None)

# Coba gunakan PyQt5 terlebih dahulu; jika tidak tersedia, gunakan PySide6
QT_BINDING = None
try:
    from PyQt5.QtWidgets import (
        QApplication, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QSlider, QPushButton, QSizePolicy
    )
    from PyQt5.QtCore import Qt, QUrl, QTimer
    from PyQt5.QtGui import QIcon
    from PyQt5.QtWebEngineWidgets import QWebEngineView
    QT_BINDING = "PyQt5"
except Exception:
    try:
        from PySide6.QtWidgets import (
                QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                QLabel, QSlider, QPushButton, QSizePolicy
            )
        from PySide6.QtCore import Qt, QUrl, QTimer
        from PySide6.QtGui import QIcon
        from PySide6.QtWebEngineWidgets import QWebEngineView
        QT_BINDING = "PySide6"
    except Exception:
        QT_BINDING = None

if QT_BINDING is None:
    print("❌ Tidak menemukan PyQt5 atau PySide6.\n"
          "Pasang salah satu dengan perintah:\n"
          "  pip install PyQt5 PyQtWebEngine\n"
          "  atau\n"
          "  pip install PySide6")
    sys.exit(1)


class HtmlViewer(QWidget):
    def __init__(self, html_path: str):
        super().__init__()
        self._positioned_once = False
        self.setWindowTitle(WINDOW_TITLE)
        # Set window icon if available
        icon_path = os.path.join(get_project_root(), "media", "icons", "app.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        # Untuk konten TikTok: jendela dibuat tanpa interaksi dan tidak bisa diubah ukuran
        # Atur flag jendela agar tidak bisa di-resize
        self.setWindowFlags(Qt.Window | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        
        # Set initial size - gunakan target size untuk TikTok/OBS jika auto_scale aktif
        if AUTO_SCALE_FONT and TARGET_WIDTH and TARGET_HEIGHT:
            self.resize(TARGET_WIDTH, TARGET_HEIGHT)
        else:
            self.resize(DEFAULT_WIDTH, DEFAULT_HEIGHT)
        
        # Buat widget WebEngine untuk menampilkan HTML
        self.view = QWebEngineView()
        # Gunakan kebijakan ukuran tetap agar tidak mengembang
        self.view.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        
        # Disable context menu dan interaksi untuk clean TikTok content
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        
        # Disable scrollbar untuk TikTok - clean content
        self.view.page().settings().setAttribute(
            getattr(self.view.page().settings(), 'ScrollAnimatorEnabled', None), False
        )
        
        # Sisipkan CSS untuk menyembunyikan scrollbar setelah halaman dimuat
        self.view.loadFinished.connect(self._hide_scrollbars)

        # Pastikan path absolut benar
        abs_path = os.path.abspath(html_path)
        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"❌ File HTML tidak ditemukan:\n{abs_path}")

        # Load file HTML lokal
        self.view.load(QUrl.fromLocalFile(abs_path))
        
        # Setelah HTML dimuat, sesuaikan ukuran jendela dengan konten
        self.view.loadFinished.connect(self._on_page_loaded)

        # Tata letak: tanpa margin untuk konten TikTok (tampilan bersih, pas dengan konten)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._positioned_once:
            self._position_window()
            self._positioned_once = True
        
        # Posisikan window di tengah agak kiri
        self._position_window()
    
    def _on_page_loaded(self, success: bool):
        """Dipanggil ketika halaman HTML selesai dimuat; sesuaikan ukuran jendela dengan konten."""
        if not success:
            return
        
        # Tunggu sebentar agar DOM selesai render
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(self._adjust_window_size)
        timer.start(150)  # Tunggu 150ms setelah load untuk TikTok content
    
    def _hide_scrollbars(self, success: bool):
        """Sembunyikan scrollbar untuk tampilan TikTok agar tampil bersih."""
        if not success:
            return
        
        # Inject CSS untuk hide semua scrollbar
        js_code = """
        (function() {
            var style = document.createElement('style');
            style.innerHTML = `
                * {
                    scrollbar-width: none !important;
                    -ms-overflow-style: none !important;
                }
                *::-webkit-scrollbar {
                    display: none !important;
                    width: 0 !important;
                    height: 0 !important;
                }
                html, body {
                    overflow: hidden !important;
                    margin: 0 !important;
                    padding: 0 !important;
                }
                .container {
                    overflow: visible !important;
                }
                pre.ascii-art {
                    overflow: visible !important;
                    clip: none !important;
                    clip-path: none !important;
                }
            `;
            document.head.appendChild(style);
        })();
        """
        try:
            self.view.page().runJavaScript(js_code)
        except Exception:
            pass

    def _position_window(self):
        """Tempatkan window di tengah layar dengan sedikit bias ke kiri."""
        app = QApplication.instance()
        if app is None:
            return
        screen = app.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        center_point = geometry.center()
        bias = int(geometry.width() * 0.08)  # geser 8% dari lebar layar ke kiri
        frame_geo = self.frameGeometry()
        frame_width = frame_geo.width() if frame_geo.width() > 0 else self.width()
        frame_height = frame_geo.height() if frame_geo.height() > 0 else self.height()
        new_x = center_point.x() - (frame_width // 2) - bias
        new_y = center_point.y() - (frame_height // 2)
        min_x = geometry.left()
        max_x = geometry.right() - frame_width
        min_y = geometry.top()
        max_y = geometry.bottom() - frame_height
        new_x = max(min_x, min(new_x, max_x))
        new_y = max(min_y, min(new_y, max_y))
        self.move(new_x, new_y)
    
    def _adjust_window_size(self):
        """Sesuaikan ukuran window berdasarkan konten HTML."""
        # Gunakan JavaScript untuk mendapatkan ukuran konten
        js_code = """
        (function() {
            var container = document.querySelector('.container');
            var asciiArt = document.querySelector('.ascii-art');
            if (container && asciiArt) {
                var rect = asciiArt.getBoundingClientRect();
                // Untuk TikTok: ukuran pas dengan konten, tanpa padding tambahan
                return {
                    width: Math.ceil(rect.width),
                    height: Math.ceil(rect.height)
                };
            }
            return null;
        })();
        """
        
        def handle_result(result):
            if result and isinstance(result, dict):
                width = result.get('width', DEFAULT_WIDTH)
                height = result.get('height', DEFAULT_HEIGHT)
                # Jika auto_scale aktif, gunakan target size (untuk TikTok/OBS - seluruh konten harus muat)
                if AUTO_SCALE_FONT and TARGET_WIDTH and TARGET_HEIGHT:
                    width = TARGET_WIDTH
                    height = TARGET_HEIGHT

                # Apply scale percent from config if provided (e.g., 40 => 40%)
                applied_scale = None
                try:
                    sp = SCALE_PERCENT
                    if sp is not None:
                        s = float(sp)
                        if s > 1.0:
                            s = s / 100.0
                        # safety bounds
                        if 0.01 <= s <= 10.0:
                            width = max(1, int(width * s))
                            height = max(1, int(height * s))
                            applied_scale = s
                except Exception:
                    applied_scale = None

                # Pastikan ukuran tidak terlalu kecil atau terlalu besar
                width = max(MIN_WIDTH if MIN_WIDTH else 300, min(width, 2000))
                height = max(MIN_HEIGHT if MIN_HEIGHT else 300, min(height, 2000))

                # Log chosen sizes so we can debug why scale may not apply
                try:
                    print(f"[viewer] width_after_choice={width} height_after_choice={height} applied_scale={applied_scale} SCALE_PERCENT={SCALE_PERCENT}", flush=True)
                except Exception:
                    pass

                # Untuk TikTok: set fixed size - pas dengan konten, tidak bisa di-resize
                self.setFixedSize(width, height)
                self.view.setFixedSize(width, height)
                self._position_window()
        
        # Eksekusi JavaScript dan dapatkan hasilnya
        try:
            self.view.page().runJavaScript(js_code, handle_result)
        except Exception:
            # Jika gagal, gunakan ukuran default
            pass


def main():
    # >>>>> Path diperbaiki di sini <<<<<
    base_dir = os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(base_dir, "..", "output", "sample.html")

    # Kalau file belum ketemu, coba juga path tanpa ".."
    if not os.path.exists(html_path):
        html_path = os.path.join(base_dir, "output", "sample.html")

    app = QApplication(sys.argv)
    try:
        viewer = HtmlViewer(html_path)
    except FileNotFoundError as e:
        print(e)
        sys.exit(1)
    viewer.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
