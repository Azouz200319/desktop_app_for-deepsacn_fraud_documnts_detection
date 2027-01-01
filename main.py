import sys
import os
import threading

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QFrame, QScrollArea,
    QProgressBar, QGraphicsDropShadowEffect, QSizePolicy
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve, QSize
from PyQt5.QtGui import (
    QPixmap, QImage, QFont, QFontDatabase, QColor,
    QPalette, QLinearGradient, QPainter, QBrush, QPen
)

from dct_analysis import detect_double_compression
from ghost import jpeg_ghost_detection


# ─────────────────────────────────────────────
#  COLOURS
# ─────────────────────────────────────────────
BG       = "#07080f"
PANEL    = "#0e101c"
PANEL2   = "#13162a"
BORDER   = "#1e2240"
ACCENT   = "#4f7fff"
ACCENT2  = "#7b5ef8"
DANGER   = "#ff4455"
WARN     = "#ffaa22"
OK       = "#34d98a"
TEXT     = "#e2e4f0"
MUTED    = "#6a6e90"


# ─────────────────────────────────────────────
#  WORKER THREAD
# ─────────────────────────────────────────────
class AnalysisWorker(QThread):
    progress = pyqtSignal(str)      # status message
    finished = pyqtSignal(dict)     # results dict
    error    = pyqtSignal(str)

    def __init__(self, path):
        super().__init__()
        self.path = path

    def run(self):
        try:
            self.progress.emit("Extracting DCT coefficients…")
            dct_result = detect_double_compression(self.path)

            self.progress.emit("Running JPEG Ghost Detection…")
            ghost_result = jpeg_ghost_detection(self.path)

            self.progress.emit("Computing final verdict…")
            avg = (dct_result["score"] + ghost_result["score"]) / 2
            if avg > 0.55:
                fv, fc, fi = "LIKELY FORGED", DANGER, "⚠"
            elif avg > 0.30:
                fv, fc, fi = "SUSPICIOUS",    WARN,   "⚡"
            else:
                fv, fc, fi = "AUTHENTIC",     OK,     "✓"

            self.finished.emit({
                "dct": dct_result, "ghost": ghost_result,
                "final": {"verdict": fv, "color": fc, "icon": fi, "score": round(avg, 3)}
            })
        except Exception as e:
            import traceback; traceback.print_exc()
            self.error.emit(str(e))


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────
def make_label(text, size=10, bold=False, color=TEXT, mono=False):
    lbl = QLabel(text)
    font = QFont("Courier New" if mono else "Segoe UI", size)
    font.setBold(bold)
    lbl.setFont(font)
    lbl.setStyleSheet(f"color: {color}; background: transparent;")
    return lbl


def pixmap_from_bytes(data: bytes) -> QPixmap:
    img = QImage.fromData(data)
    return QPixmap.fromImage(img)


def score_bar(score: float, color: str) -> QProgressBar:
    pb = QProgressBar()
    pb.setRange(0, 100)
    pb.setValue(int(score * 100))
    pb.setTextVisible(False)
    pb.setFixedHeight(6)
    pb.setStyleSheet(f"""
        QProgressBar {{
            background: {PANEL2};
            border-radius: 3px;
            border: none;
        }}
        QProgressBar::chunk {{
            background: {color};
            border-radius: 3px;
        }}
    """)
    return pb


# ─────────────────────────────────────────────
#  CARD WIDGET
# ─────────────────────────────────────────────
class AnalysisCard(QFrame):
    def __init__(self, number: str, title: str, accent: str, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            AnalysisCard {{
                background: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 14px;
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background: {PANEL2};
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
                border-bottom: 1px solid {BORDER};
            }}
        """)
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(18, 12, 18, 12)

        num_lbl = QLabel(number)
        num_lbl.setStyleSheet(f"""
            color: {MUTED}; font-family: 'Courier New'; font-size: 9px;
            background: {PANEL}; border: 1px solid {BORDER};
            border-radius: 4px; padding: 2px 7px;
        """)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"color: white; font-size: 11px; font-weight: 600; background: transparent;")

        self.badge = QLabel("—")
        self.badge.setStyleSheet(f"""
            color: {MUTED}; font-family: 'Courier New'; font-size: 9px;
            background: transparent; border: 1px solid {BORDER};
            border-radius: 10px; padding: 3px 10px;
        """)

        hlay.addWidget(num_lbl)
        hlay.addWidget(title_lbl)
        hlay.addStretch()
        hlay.addWidget(self.badge)
        root.addWidget(header)

        # Body
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        self.body_lay = QVBoxLayout(body)
        self.body_lay.setContentsMargins(18, 16, 18, 18)
        self.body_lay.setSpacing(10)
        root.addWidget(body)

        # Plot image label
        self.img_lbl = QLabel()
        self.img_lbl.setAlignment(Qt.AlignCenter)
        self.img_lbl.setStyleSheet(f"""
            background: {PANEL2};
            border: 1px solid {BORDER};
            border-radius: 8px;
            min-height: 160px;
            color: {MUTED};
            font-size: 10px;
        """)
        self.img_lbl.setText("Awaiting analysis…")
        self.body_lay.addWidget(self.img_lbl)

        # Score row
        score_row = QHBoxLayout()
        self.score_lbl  = make_label("Score", 8, color=MUTED, mono=True)
        self.score_val  = make_label("—", 9, bold=True, color=TEXT, mono=True)
        score_row.addWidget(self.score_lbl)
        score_row.addStretch()
        score_row.addWidget(self.score_val)
        self.body_lay.addLayout(score_row)

        self.bar_widget = score_bar(0, accent)
        self.body_lay.addWidget(self.bar_widget)

        # Explanation
        self.expl_lbl = QLabel("—")
        self.expl_lbl.setStyleSheet(f"""
            color: {MUTED}; font-family: 'Courier New'; font-size: 8px;
            background: {PANEL2}; border: 1px solid {BORDER};
            border-radius: 8px; padding: 10px;
        """)
        self.expl_lbl.setWordWrap(True)
        self.body_lay.addWidget(self.expl_lbl)

    def update_result(self, result: dict):
        color = result["color"]
        verdict = result["verdict"]

        # Badge
        self.badge.setText(verdict)
        self.badge.setStyleSheet(f"""
            color: {color}; font-family: 'Courier New'; font-size: 9px;
            background: {color}22; border: 1px solid {color}55;
            border-radius: 10px; padding: 3px 10px;
        """)

        # Plot image
        px = pixmap_from_bytes(result["plot_bytes"])
        self.img_lbl.setPixmap(
            px.scaledToWidth(self.img_lbl.width() or 600, Qt.SmoothTransformation)
        )
        self.img_lbl.setAlignment(Qt.AlignCenter)

        # Score bar
        s = result["score"]
        self.score_val.setText(f"{int(s*100)}%")
        self.score_val.setStyleSheet(f"color: {color}; font-family: 'Courier New'; font-size: 9px; font-weight: bold; background: transparent;")
        self.bar_widget.setValue(int(s * 100))
        self.bar_widget.setStyleSheet(f"""
            QProgressBar {{ background: {PANEL2}; border-radius: 3px; border: none; }}
            QProgressBar::chunk {{ background: {color}; border-radius: 3px; }}
        """)

        # Explanation
        self.expl_lbl.setText(result["explanation"])


# ─────────────────────────────────────────────
#  VERDICT BANNER
# ─────────────────────────────────────────────
class VerdictBanner(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            VerdictBanner {{
                background: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 14px;
            }}
        """)
        self.setVisible(False)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(20)

        self.icon_lbl  = make_label("", 28)
        self.icon_lbl.setFixedWidth(48)
        self.icon_lbl.setAlignment(Qt.AlignCenter)

        info = QVBoxLayout()
        info.setSpacing(4)
        self.tag_lbl     = make_label("FINAL VERDICT", 7, color=MUTED, mono=True)
        self.verdict_lbl = make_label("—", 18, bold=True)
        info.addWidget(self.tag_lbl)
        info.addWidget(self.verdict_lbl)

        score_col = QVBoxLayout()
        score_col.setSpacing(2)
        score_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.score_big = make_label("—", 22, bold=True, mono=True)
        self.score_big.setAlignment(Qt.AlignRight)
        self.score_tag  = make_label("RISK SCORE", 7, color=MUTED, mono=True)
        self.score_tag.setAlignment(Qt.AlignRight)
        score_col.addWidget(self.score_big)
        score_col.addWidget(self.score_tag)

        lay.addWidget(self.icon_lbl)
        lay.addLayout(info)
        lay.addStretch()
        lay.addLayout(score_col)

    def update(self, final: dict):
        c = final["color"]
        self.icon_lbl.setText(final["icon"])
        self.verdict_lbl.setText(final["verdict"])
        self.verdict_lbl.setStyleSheet(f"color: {c}; background: transparent; font-size: 18px; font-weight: bold;")
        self.score_big.setText(f"{int(final['score']*100)}%")
        self.score_big.setStyleSheet(f"color: {c}; background: transparent; font-size: 22px; font-weight: bold; font-family: 'Courier New';")
        self.setStyleSheet(f"""
            VerdictBanner {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {c}18, stop:1 {PANEL});
                border: 1px solid {c}55;
                border-radius: 14px;
            }}
        """)
        self.setVisible(True)


# ─────────────────────────────────────────────
#  DROP ZONE
# ─────────────────────────────────────────────
class DropZone(QFrame):
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._path = None
        self.setMinimumHeight(140)
        self._set_style(False)

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)

        self.icon = make_label("📄", 28)
        self.icon.setAlignment(Qt.AlignCenter)
        self.head = make_label("Drop a JPEG document here", 11, bold=True, color="white")
        self.head.setAlignment(Qt.AlignCenter)
        self.sub  = make_label("or click Browse to select a file", 9, color=MUTED)
        self.sub.setAlignment(Qt.AlignCenter)
        self.file_lbl = make_label("", 8, color=ACCENT, mono=True)
        self.file_lbl.setAlignment(Qt.AlignCenter)

        lay.addWidget(self.icon)
        lay.addWidget(self.head)
        lay.addWidget(self.sub)
        lay.addWidget(self.file_lbl)

    def _set_style(self, hover):
        border = ACCENT if hover else BORDER
        bg     = f"{ACCENT}08" if hover else PANEL
        self.setStyleSheet(f"""
            DropZone {{
                background: {bg};
                border: 2px dashed {border};
                border-radius: 14px;
            }}
        """)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._set_style(True)

    def dragLeaveEvent(self, e):
        self._set_style(False)

    def dropEvent(self, e):
        self._set_style(False)
        urls = e.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path.lower().endswith(('.jpg', '.jpeg')):
                self._accept(path)

    def mousePressEvent(self, e):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select JPEG image", "", "JPEG Images (*.jpg *.jpeg)"
        )
        if path:
            self._accept(path)

    def _accept(self, path):
        self._path = path
        self.file_lbl.setText(f"📎  {os.path.basename(path)}")
        self.file_dropped.emit(path)


# ─────────────────────────────────────────────
#  MAIN WINDOW
# ─────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DocShield — Document Forgery Detector")
        self.setMinimumSize(960, 700)
        self._worker = None
        self._build_ui()
        self._apply_global_style()

    def _apply_global_style(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {BG}; color: {TEXT}; }}
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                background: {PANEL}; width: 8px; border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {BORDER}; border-radius: 4px; min-height: 20px;
            }}
        """)

    def _build_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ──
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background: rgba(7,8,15,220);
                border-bottom: 1px solid {BORDER};
            }}
        """)
        header.setFixedHeight(62)
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(36, 0, 36, 0)

        logo_icon = QLabel("🛡")
        logo_icon.setStyleSheet(f"""
            background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                stop:0 {ACCENT}, stop:1 {ACCENT2});
            border-radius: 8px; font-size: 18px; padding: 4px 7px;
        """)
        logo_text = make_label("Doc", 13, bold=True, color="white")
        logo_span = make_label("Shield", 13, bold=True, color=ACCENT)
        badge_lbl = QLabel("FORGERY DETECTOR  v1.0")
        badge_lbl.setStyleSheet(f"""
            color: {MUTED}; font-family: 'Courier New'; font-size: 8px;
            border: 1px solid {BORDER}; border-radius: 10px; padding: 4px 12px;
        """)

        hlay.addWidget(logo_icon)
        hlay.addWidget(logo_text)
        hlay.addWidget(logo_span)
        hlay.addStretch()
        hlay.addWidget(badge_lbl)
        root.addWidget(header)

        # ── Content ──
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        clay = QVBoxLayout(content)
        clay.setContentsMargins(48, 40, 48, 60)
        clay.setSpacing(22)

        # Hero
        h1 = make_label("Detect Document Forgery & Tampering", 20, bold=True, color="white")
        h1.setAlignment(Qt.AlignCenter)
        sub = make_label(
            "Upload a JPEG document image. Two independent algorithms will analyse it for signs of manipulation.",
            9, color=MUTED
        )
        sub.setAlignment(Qt.AlignCenter)
        sub.setWordWrap(True)
        clay.addWidget(h1)
        clay.addWidget(sub)

        # Methods row
        mrow = QHBoxLayout()
        mrow.setSpacing(12)
        for dot_color, name, desc in [
            (ACCENT,  "DCT Double Compression",
             "Detects JPEG re-compression artifacts via frequency analysis"),
            (ACCENT2, "JPEG Ghost Detection",
             "Localises tampered regions by matching compression quality levels"),
        ]:
            pill = QFrame()
            pill.setStyleSheet(f"""
                QFrame {{
                    background: {PANEL}; border: 1px solid {BORDER};
                    border-radius: 10px;
                }}
            """)
            play = QHBoxLayout(pill)
            play.setContentsMargins(14, 12, 14, 12)
            play.setSpacing(12)

            dot = QLabel("●")
            dot.setStyleSheet(f"color: {dot_color}; font-size: 10px; background: transparent;")

            txt = QVBoxLayout()
            txt.setSpacing(2)
            txt.addWidget(make_label(name, 9, bold=True, color="white", mono=True))
            txt.addWidget(make_label(desc, 8, color=MUTED))

            play.addWidget(dot)
            play.addLayout(txt)
            mrow.addWidget(pill)
        clay.addLayout(mrow)

        # Drop zone
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._on_file_selected)
        clay.addWidget(self.drop_zone)

        # Analyse button
        self.btn = QPushButton("  RUN ANALYSIS  ")
        self.btn.setEnabled(False)
        self.btn.setFixedHeight(48)
        self.btn.setFont(QFont("Courier New", 10, QFont.Bold))
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {ACCENT}, stop:1 {ACCENT2});
                color: white; border: none; border-radius: 12px;
                letter-spacing: 2px;
            }}
            QPushButton:hover:enabled {{
                opacity: 0.88;
            }}
            QPushButton:disabled {{
                background: {PANEL2}; color: {MUTED};
            }}
        """)
        self.btn.clicked.connect(self._run_analysis)
        clay.addWidget(self.btn)

        # Status / progress
        self.status_lbl = make_label("", 8, color=ACCENT, mono=True)
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setVisible(False)
        clay.addWidget(self.status_lbl)

        # Error label
        self.error_lbl = QLabel("")
        self.error_lbl.setStyleSheet(f"""
            color: {DANGER}; font-family: 'Courier New'; font-size: 9px;
            background: {DANGER}11; border: 1px solid {DANGER}44;
            border-radius: 8px; padding: 10px 14px;
        """)
        self.error_lbl.setWordWrap(True)
        self.error_lbl.setVisible(False)
        clay.addWidget(self.error_lbl)

        # Verdict banner
        self.verdict_banner = VerdictBanner()
        clay.addWidget(self.verdict_banner)

        # Cards row
        cards_row = QHBoxLayout()
        cards_row.setSpacing(18)
        self.dct_card   = AnalysisCard("01", "DCT Double Compression", ACCENT)
        self.ghost_card = AnalysisCard("02", "JPEG Ghost Detection",   ACCENT2)
        cards_row.addWidget(self.dct_card)
        cards_row.addWidget(self.ghost_card)
        clay.addLayout(cards_row)

        root.addWidget(content)
        self._current_path = None

    # ── slots ──
    def _on_file_selected(self, path):
        self._current_path = path
        self.btn.setEnabled(True)
        self.error_lbl.setVisible(False)
        self.verdict_banner.setVisible(False)

    def _run_analysis(self):
        if not self._current_path:
            return
        self.btn.setEnabled(False)
        self.status_lbl.setVisible(True)
        self.error_lbl.setVisible(False)

        self._worker = AnalysisWorker(self._current_path)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, msg):
        self.status_lbl.setText(f"⏳  {msg}")

    def _on_finished(self, data):
        self.status_lbl.setVisible(False)
        self.btn.setEnabled(True)

        self.verdict_banner.update(data["final"])
        self.dct_card.update_result(data["dct"])
        self.ghost_card.update_result(data["ghost"])

    def _on_error(self, msg):
        self.status_lbl.setVisible(False)
        self.btn.setEnabled(True)
        self.error_lbl.setText(f"⚠  {msg}")
        self.error_lbl.setVisible(True)


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Dark palette base
    pal = QPalette()
    pal.setColor(QPalette.Window,          QColor(BG))
    pal.setColor(QPalette.WindowText,      QColor(TEXT))
    pal.setColor(QPalette.Base,            QColor(PANEL))
    pal.setColor(QPalette.AlternateBase,   QColor(PANEL2))
    pal.setColor(QPalette.Text,            QColor(TEXT))
    pal.setColor(QPalette.Button,          QColor(PANEL))
    pal.setColor(QPalette.ButtonText,      QColor(TEXT))
    pal.setColor(QPalette.Highlight,       QColor(ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("white"))
    app.setPalette(pal)

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())
