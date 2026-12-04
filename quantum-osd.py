#!/usr/bin/env python3

import sys
import json
import os

from PyQt6.QtCore import Qt, QTimer, QRectF, QSocketNotifier
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QPen,
    QGuiApplication, QPainterPath
)
from PyQt6.QtWidgets import QApplication, QWidget


def clamp(value, low=0, high=100):
    return max(low, min(high, value))


serving = "--serve" in sys.argv
mode = "balance" if serving else (sys.argv[1] if len(sys.argv) > 1 else "balance")
value = clamp(int(sys.argv[2])) if not serving and len(sys.argv) > 2 else 50
master = clamp(int(sys.argv[3])) if not serving and len(sys.argv) > 3 else 50

game = value
chat = 100 - game

BG = QColor("#242527")
BLUE = QColor("#69aaff")
PURPLE = QColor("#c49aff")
WHITE = QColor("#ffffff")
GRAY = QColor("#aaaaaa")
DIVIDER = QColor("#454545")


class OSD(QWidget):

    def __init__(self):
        super().__init__()

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )

        self.resize(460, 220 if mode == "balance" else 140)

        screen = QGuiApplication.primaryScreen().availableGeometry()

        x = screen.x() + (screen.width() - self.width()) // 2
        y = screen.bottom() - self.height() - 80

        self.move(x, y)

        self.dismiss = QTimer(self)
        self.dismiss.setSingleShot(True)
        self.dismiss.timeout.connect(self.hide if serving else QApplication.instance().quit)
        if not serving:
            self.dismiss.start(2500)
        else:
            self.input_buffer = b""
            os.set_blocking(sys.stdin.fileno(), False)
            self.notifier = QSocketNotifier(sys.stdin.fileno(), QSocketNotifier.Type.Read, self)
            self.notifier.activated.connect(self.read_updates)

    def read_updates(self, *args):
        global game, chat, master
        try:
            data = os.read(sys.stdin.fileno(), 65536)
        except BlockingIOError:
            return
        if not data:
            self.notifier.setEnabled(False)
            QApplication.instance().quit()
            return
        self.input_buffer += data
        if len(self.input_buffer) > 65536:
            self.input_buffer = b""
            return
        latest = None
        while b"\n" in self.input_buffer:
            line, self.input_buffer = self.input_buffer.split(b"\n", 1)
            try:
                message = json.loads(line)
                latest = (clamp(int(message["game"])), clamp(int(message["master"])))
            except (ValueError, KeyError, TypeError):
                continue
        if latest is not None:
            game, master = latest
            chat = 100 - game
            self.update()
            self.show()
            self.dismiss.start(2500)

    def text(self, p, rect, content, size,
             color=WHITE, bold=False,
             align=Qt.AlignmentFlag.AlignCenter):

        font = QFont()
        font.setPixelSize(size)
        font.setBold(bold)

        p.setFont(font)
        p.setPen(color)
        p.drawText(QRectF(*rect), align, content)

    def icon_pen(self, p, color):
        pen = QPen(color, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def gamepad(self, p, x, y):
        p.save()
        p.translate(x, y)
        self.icon_pen(p, BLUE)

        path = QPainterPath()
        path.moveTo(-7, -7)
        path.lineTo(7, -7)
        path.quadTo(11, -7, 12, 0)
        path.lineTo(13, 6)
        path.quadTo(13, 10, 9, 8)
        path.lineTo(5, 4)
        path.lineTo(-5, 4)
        path.lineTo(-9, 8)
        path.quadTo(-13, 10, -13, 6)
        path.lineTo(-12, 0)
        path.quadTo(-11, -7, -7, -7)

        p.drawPath(path)
        p.drawLine(-8, -1, -2, -1)
        p.drawLine(-5, -4, -5, 2)
        p.drawPoint(5, -2)
        p.drawPoint(8, 1)

        p.restore()

    def headphones(self, p, x, y):
        p.save()
        p.translate(x, y)
        self.icon_pen(p, GRAY)

        p.drawArc(QRectF(-8, -9, 16, 18), 0, 180 * 16)
        p.drawRoundedRect(QRectF(-9, -1, 5, 9), 2, 2)
        p.drawRoundedRect(QRectF(4, -1, 5, 9), 2, 2)

        p.restore()

    def chat_icon(self, p, x, y):
        p.save()
        p.translate(x, y)
        self.icon_pen(p, PURPLE)

        back = QPainterPath()
        back.moveTo(3, -2)
        back.lineTo(11, -2)
        back.quadTo(13, -2, 13, 0)
        back.lineTo(13, 10)
        back.lineTo(9, 6)
        back.lineTo(1, 6)
        back.quadTo(-1, 6, -1, 4)

        p.drawPath(back)

        front = QPainterPath()
        front.moveTo(-11, -10)
        front.lineTo(2, -10)
        front.quadTo(4, -10, 4, -8)
        front.lineTo(4, 0)
        front.quadTo(4, 2, 2, 2)
        front.lineTo(-7, 2)
        front.lineTo(-13, 7)
        front.lineTo(-13, -8)
        front.quadTo(-13, -10, -11, -10)

        p.drawPath(front)
        p.restore()

    def speaker(self, p, x, y):
        p.save()
        p.translate(x, y)
        self.icon_pen(p, GRAY)

        path = QPainterPath()
        path.moveTo(-8, -3)
        path.lineTo(-4, -3)
        path.lineTo(0, -7)
        path.lineTo(0, 7)
        path.lineTo(-4, 3)
        path.lineTo(-8, 3)
        path.closeSubpath()

        p.drawPath(path)
        p.drawArc(QRectF(-3, -5, 10, 10), -60 * 16, 120 * 16)
        p.drawArc(QRectF(-5, -8, 16, 16), -60 * 16, 120 * 16)

        p.restore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        # Rounded charcoal panel
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(BG)

        p.drawRoundedRect(
            QRectF(0, 0, self.width(), self.height()),
            16, 16
        )

        self.text(
            p, (0, 10, 460, 25),
            "JBL Quantum 950", 17, WHITE, True
        )

        if mode == "balance":

            # Icons
            self.gamepad(p, 55, 53)
            self.headphones(p, 230, 67)
            self.chat_icon(p, 405, 53)

            # Labels
            self.text(p, (15, 67, 80, 20),
                      "GAME", 12, WHITE, True)

            self.text(p, (365, 67, 80, 20),
                      "CHAT", 12, WHITE, True)

            self.text(p, (180, 79, 100, 19),
                      "Balance", 11, GRAY)

            # Percentages
            self.text(p, (10, 87, 90, 32),
                      f"{game}%", 23, BLUE, True)

            self.text(p, (360, 87, 90, 32),
                      f"{chat}%", 23, PURPLE, True)

            # Continuous two-colour balance track
            left = 27
            center = 230
            right = 433
            bar_y = 139
            bar_h = 12

            p.setPen(Qt.PenStyle.NoPen)

            p.setBrush(BLUE)
            p.drawRoundedRect(
                QRectF(left, bar_y, center-left, bar_h),
                6, 6
            )

            p.setBrush(PURPLE)
            p.drawRoundedRect(
                QRectF(center, bar_y, right-center, bar_h),
                6, 6
            )

            # Fixed centre marker
            p.setPen(QPen(GRAY, 2))
            p.drawLine(center, 126, center, 164)

            # Movable white balance indicator
            knob_x = left + (right-left) * chat / 100

            p.setPen(QPen(BG, 3))
            p.setBrush(WHITE)
            p.drawEllipse(
                QRectF(knob_x-13, bar_y+bar_h/2-13, 26, 26)
            )

            # Footer divider
            p.setPen(QPen(DIVIDER, 1))
            p.drawLine(15, 181, 445, 181)

            # Master volume footer
            self.speaker(p, 21, 200)

            self.text(
                p, (35, 188, 200, 24),
                "Master volume", 12, GRAY, False,
                Qt.AlignmentFlag.AlignVCenter
                | Qt.AlignmentFlag.AlignLeft
            )

            self.text(
                p, (365, 188, 80, 24),
                f"{master}%", 13, WHITE, True,
                Qt.AlignmentFlag.AlignVCenter
                | Qt.AlignmentFlag.AlignRight
            )

        else:

            # Master volume overlay
            self.speaker(p, 200, 64)

            self.text(
                p, (220, 44, 90, 40),
                f"{value}%", 25, WHITE, True,
                Qt.AlignmentFlag.AlignVCenter
                | Qt.AlignmentFlag.AlignLeft
            )

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(DIVIDER)
            p.drawRoundedRect(
                QRectF(27, 94, 406, 12), 6, 6
            )

            if value > 0:
                p.setBrush(BLUE)
                p.drawRoundedRect(
                    QRectF(27, 94, 406*value/100, 12),
                    6, 6
                )

            self.text(
                p, (0, 112, 460, 20),
                "Master volume", 11, GRAY
            )

        p.end()


app = QApplication(sys.argv)
window = OSD()
if not serving:
    window.show()
sys.exit(app.exec())
