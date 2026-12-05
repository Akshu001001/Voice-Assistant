from email.mime import text
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QPoint
from PySide6.QtGui import QColor, QPainter, QRadialGradient, QPen, QBrush
from PySide6.QtWidgets import QApplication, QWidget
import pyttsx3

import jarvis


class AssistantWorker(QThread):
    state_changed = Signal(str)

    def run(self):
        original_speak = jarvis.speak
        import pyttsx3

        jarvis.engine = pyttsx3.init()
        jarvis.engine.setProperty("rate", 170)
        jarvis.engine.setProperty("volume", 1.0)

        def speak_with_state(text, lang="en"):
            self.state_changed.emit("speaking")
            try:
                original_speak(text, lang)
            except Exception as e:
                print("Speech output error:", e, flush=True)
            finally:
                self.state_changed.emit("processing")

        jarvis.speak = speak_with_state

        try:
            jarvis.wish_me("en")
            while not self.isInterruptionRequested():
                self.state_changed.emit("listening")
                query = jarvis.take_command()
                if not query:
                    continue

                self.state_changed.emit("processing")
                q = query.lower()
                lang = "en"

                if any(w in q for w in ["heure", "time"]):
                    jarvis.get_time(lang)
                elif any(w in q for w in ["hello", "hi", "hey"]):
                    jarvis.speak("Hello! I am Jarvis. How can I help you?", lang)
                elif "date" in q:
                    jarvis.get_date(lang)
                elif "wikipedia" in q:
                    jarvis.wiki_search(q.replace("wikipedia", "").strip(), lang)
                elif any(w in q for w in ["musique", "music"]):
                    jarvis.music_player(q, lang)
                elif any(w in q for w in ["ouvre youtube", "open youtube"]):
                    jarvis.wb.open("https://www.youtube.com")
                elif any(w in q for w in ["ouvre google", "open google"]):
                    jarvis.wb.open("https://www.google.com")
                elif any(w in q for w in ["capture", "screenshot"]):
                    jarvis.take_screenshot(lang)
                elif "extinction" in q or "shutdown" in q:
                    jarvis.speak(jarvis.STRINGS[lang]["shutdown"], lang)
                    # Avoid triggering an OS shutdown accidentally from a GUI demo.
                    # Uncomment the next line if you explicitly want voice shutdown.
                    # jarvis.os.system("shutdown /s /f /t 1")
                    break
                elif "redémarrage" in q or "restart" in q:
                    jarvis.speak(jarvis.STRINGS[lang]["restart"], lang)
                    # Uncomment the next line if you explicitly want voice restart.
                    # jarvis.os.system("shutdown /r /f /t 1")
                    break
                elif any(w in q for w in ["repos", "offline", "exit"]):
                    jarvis.speak(jarvis.STRINGS[lang]["offline"], lang)
                    break
        except Exception as exc:
            print(f"Jarvis worker error: {exc}")
        finally:
            jarvis.speak = original_speak
            self.state_changed.emit("idle")


class OrbWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Jarvis")
        self.setFixedSize(300, 300)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.state = "starting"
        self.phase = 0.0
        self.drag_position = None

        self.worker = AssistantWorker()
        self.worker.state_changed.connect(self.set_state)
        self.worker.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(30)

    def set_state(self, state):
        self.state = state
        self.update()

    def animate(self):
        self.phase += 0.045 if self.state == "listening" else 0.025
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx, cy = self.width() / 2, self.height() / 2
        pulse = (1.0 + __import__("math").sin(self.phase)) / 2.0

        if self.state == "speaking":
            color = QColor(80, 255, 220)
            pulse = 0.35 + 0.65 * pulse
        elif self.state == "processing":
            color = QColor(170, 105, 255)
        elif self.state == "listening":
            color = QColor(40, 175, 255)
        elif self.state == "idle":
            color = QColor(65, 125, 210)
        else:
            color = QColor(70, 155, 255)

        radius = 62 + pulse * 9
        # Layered soft glow
        for i in range(7, 0, -1):
            glow_radius = radius + i * 11
            gradient = QRadialGradient(QPoint(int(cx), int(cy)), glow_radius)
            glow = QColor(color)
            glow.setAlpha(max(3, int(13 - i)))
            gradient.setColorAt(0.0, glow)
            gradient.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(gradient))
            p.drawEllipse(QPoint(int(cx), int(cy)), int(glow_radius), int(glow_radius))

        # Glass-like orb body
        body = QRadialGradient(cx - radius * 0.28, cy - radius * 0.35, radius * 1.55)
        highlight = QColor(210, 245, 255)
        highlight.setAlpha(220)
        mid = QColor(color)
        mid.setAlpha(235)
        deep = QColor(5, 23, 55)
        body.setColorAt(0.0, highlight)
        body.setColorAt(0.20, mid.lighter(135))
        body.setColorAt(0.62, mid)
        body.setColorAt(1.0, deep)
        p.setBrush(QBrush(body))
        p.setPen(QPen(QColor(170, 230, 255, 150), 1.2))
        p.drawEllipse(QPoint(int(cx), int(cy)), int(radius), int(radius))

        # Subtle inner ring
        ring_pen = QPen(QColor(180, 235, 255, 105), 1.2)
        p.setPen(ring_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPoint(int(cx), int(cy)), int(radius * 0.73), int(radius * 0.73))
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif event.button() == Qt.MouseButton.RightButton:
            self.close()

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_position)

    def mouseReleaseEvent(self, event):
        self.drag_position = None

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait(1500)
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = OrbWindow()
    # Place orb near the centre of the primary screen.
    screen = app.primaryScreen().availableGeometry()
    window.move(
        screen.x() + (screen.width() - window.width()) // 2,
        screen.y() + (screen.height() - window.height()) // 2
    )
    window.show()
    sys.exit(app.exec())
