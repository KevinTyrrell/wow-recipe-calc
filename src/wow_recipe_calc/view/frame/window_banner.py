#  Copyright (C) 2026  Kevin Tyrrell
#  GUI-driven WoW profession analyzer for material aggregation, cost calculation, and optimized crafting sequences
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>

from typing import Callable

from PySide6.QtCore import Qt, QObject, QEvent
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QHBoxLayout

import wow_recipe_calc.view.constants as C


class WindowBanner(QWidget):
    def __init__(self, window: QWidget) -> None:
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName(C.Banner.HANDLE)
        self.setFixedHeight(C.Banner.HEIGHT)
        button_w, button_h = C.Banner.Button.WIDTH, C.Banner.Button.HEIGHT
        options: OptionsButton = OptionsButton(window, button_w, button_h)
        pin: PinButton = PinButton(window, button_w, button_h)
        hide: MinimizeButton = MinimizeButton(window, button_w, button_h)
        close: CloseButton = CloseButton(window, button_w, button_h)
        ctn_left: QWidget = self.make_button_container(options, pin)
        ctn_right: QWidget = self.make_button_container(hide, close)
        self.install_layout(self.make_title(), ctn_left, ctn_right)
        self.install_dragging(window)

    def install_layout(self, title: QLabel, left_buttons: QWidget, right_buttons: QWidget) -> None:
        layout: QHBoxLayout = QHBoxLayout(self)
        layout.setContentsMargins(*C.Banner.MARGINS)
        layout.addWidget(left_buttons)
        layout.addStretch()
        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(right_buttons)

    def install_dragging(self, window: QWidget) -> None:
        dragger: WindowDragMover = WindowDragMover(window, self)
        self.installEventFilter(dragger)  # Allow banner to be dragged

    @staticmethod
    def make_button_container(left: QWidget, right: QWidget) -> QWidget:
        container: QWidget = QWidget()
        layout: QHBoxLayout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(left)
        layout.addWidget(right)
        return container

    @staticmethod
    def make_title() -> QLabel:
        label: QLabel = QLabel(C.Banner.TITLE)
        label.setAlignment(Qt.AlignCenter)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)
        return label


class BannerPushButton(QPushButton):
    def __init__(self, window: QWidget, name: str, symbol: str, width: int, height: int) -> None:
        super().__init__(symbol)
        self._window: QWidget = window
        self.setObjectName(name)
        self.setFixedHeight(height)
        self.setFixedWidth(width)
        self.clicked.connect(self.button_clicked)

    def button_clicked(self) -> None: raise NotImplementedError


class CloseButton(BannerPushButton):
    def __init__(self, window: QWidget, width: int, height: int) -> None:
        super().__init__(window, C.Banner.Button.Close.HANDLE, C.Banner.Button.Close.SYMBOl, width, height)
    def button_clicked(self) -> None:
        self._window.close()


class MinimizeButton(BannerPushButton):
    def __init__(self, window: QWidget, width: int, height: int) -> None:
        super().__init__(window, C.Banner.Button.Minimize.HANDLE, C.Banner.Button.Minimize.SYMBOL, width, height)
    def button_clicked(self) -> None:
        self._window.showMinimized()


class ToggleButton(BannerPushButton):
    def __init__(self, window: QWidget, style_on: str, style_off: str, symbol: str, width: int, height: int) -> None:
        super().__init__(window, style_off, symbol, width, height)
        self.__style_on: str = style_on
        self.__style_off: str = style_off
        self.__toggled: bool = False

    def button_clicked(self) -> None:
        self.__toggled = not self.__toggled
        self._refresh_style()

    def _refresh_style(self) -> None:
        # Swap object name so QSS can stylize toggled vs. untoggled states
        self.setObjectName(self.__style_on if self.__toggled else self.__style_off)
        self.style().unpolish(self)  # Force QSS to refresh the frame
        self.style().polish(self)

    @property
    def activated(self) -> bool: return self.__toggled


class PinButton(ToggleButton):
    def __init__(self, window: QWidget, width: int, height: int) -> None:
        super().__init__(window, C.Banner.Button.Pin.HANDLE_ON, C.Banner.Button.Pin.HANDLE_OFF,
                         C.Banner.Button.Pin.SYMBOL, width, height)
        self.setToolTip(C.Banner.Button.Pin.TOOLTIP)

    def button_clicked(self) -> None:
        super().button_clicked()
        print(f"button is now {self.activated}")
        flags: Qt.WindowFlags = self._window.windowFlags()
        if self.activated: self._window.setWindowFlags(flags | Qt.WindowStaysOnTopHint)  # disable
        else: self._window.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)  # enable
        self._window.show()  # required — setWindowFlags hides the window


class OptionsButton(ToggleButton):
    def __init__(self, window: QWidget, width: int, height: int) -> None:
        super().__init__(window, C.Banner.Button.Options.HANDLE_ON, C.Banner.Button.Options.HANDLE_OFF,
                         C.Banner.Button.Options.SYMBOL, width, height)
        self.setToolTip(C.Banner.Button.Options.TOOLTIP)


class WindowDragMover(QObject):
    def __init__(self, window: QWidget, draggable: QWidget):
        super().__init__(window)
        self.__window = window
        self.__draggable = draggable
        self.__dragging: bool = False
        self.__drag_pos: Optional[QPoint] = None
        self.__handlers: dict[QEvent.Type, Callable[[QEvent], bool]] = {
            QEvent.Type.MouseButtonPress: self._mouse_pressed,
            QEvent.Type.MouseMove: self._mouse_moved,
            QEvent.Type.MouseButtonRelease: self._mouse_released,
        }

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # override
        if not obj is self.__draggable: return False
        handler: Callable[[QEvent], bool] = self.__handlers.get(event.type(), None)
        return handler(event) if handler else False

    def _mouse_pressed(self, event: QEvent):
        if event.button() == Qt.LeftButton:
            self.__dragging = True
            self.__drag_pos = event.globalPosition().toPoint() - self.__window.frameGeometry().topLeft()
            event.accept()
            return True
        return False

    def _mouse_moved(self, event: QEvent) -> bool:
        if self.__dragging:
            self.__window.move(event.globalPosition().toPoint() - self.__drag_pos)
            event.accept()
            return True
        return False

    def _mouse_released(self, _: QEvent) -> bool:
        self.__dragging = False
        return False
