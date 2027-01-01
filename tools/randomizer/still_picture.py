"""Keeps dragging the settings window smooth (library: used by window.py).

What it does:
  For each step of a move, Windows works through every widget in the window, hidden ones too, before it can show the next
  picture. With about 350 widgets that takes over 50 ms on a busy computer, so the window crawled behind the mouse.
  StillPicture puts a picture of the window's inside on top and takes the widgets out of the window until the drag is over.

How to use:
  from randomizer.still_picture import StillPicture, held, next_picture
  still = StillPicture(root, book); still.show(); still.away()

Notes:
  Windows only; elsewhere show() does nothing. What it was measured with: docs/randomizer/settings-window.md.
"""
import ctypes
import sys
import tkinter as tk

WIDGETS_NOWHERE, BOTTOM = -3, 1                 # Windows' HWND_MESSAGE (a parent that never shows) and HWND_BOTTOM
ONLY_ORDER = 0x1 | 0x2 | 0x10                   # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
WITH_WIDGETS = 0x2                              # DCX_CACHE alone: what the widgets in it drew is in the copy too
COPY = 0xCC0020                                 # SRCCOPY
P, INT = ctypes.c_void_p, ctypes.c_int

if sys.platform == "win32":
    user32, gdi32, dwmapi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("dwmapi")    # own copies: these types are ours
    for call, gives, takes in ((user32.SetParent, P, [P, P]), (user32.GetDC, P, [P]), (user32.ReleaseDC, INT, [P, P]),
                               (user32.GetDCEx, P, [P, P, ctypes.c_uint]),
                               (user32.SetWindowPos, INT, [P, P, INT, INT, INT, INT, ctypes.c_uint]),
                               (user32.GetAsyncKeyState, ctypes.c_short, [INT]),
                               (gdi32.CreateCompatibleDC, P, [P]), (gdi32.CreateCompatibleBitmap, P, [P, INT, INT]),
                               (gdi32.SelectObject, P, [P, P]), (gdi32.DeleteObject, INT, [P]), (gdi32.DeleteDC, INT, [P]),
                               (gdi32.BitBlt, INT, [P, INT, INT, INT, INT, P, INT, INT, ctypes.c_uint])):
        call.restype, call.argtypes = gives, takes


def next_picture():
    """Wait until Windows shows its next picture, about 1/60 s."""
    if sys.platform == "win32":
        dwmapi.DwmFlush()


def held():
    """Whether a mouse button is down now (the right one too: they can be swapped)."""
    return sys.platform == "win32" and any(user32.GetAsyncKeyState(button) & 0x8000 for button in (1, 2))


class StillPicture:
    """root: the window. inside: the widget that holds nearly all of its others."""
    def __init__(self, root, inside):
        self.root, self.inside = root, inside
        self.top = None         # the frame with the picture, while it shows
        self.memory = self.bitmap = self.old = None

    def show(self):
        """The picture instead of the widgets."""
        if self.top or sys.platform != "win32":
            return
        window, (self.width, self.height) = self.root.winfo_id(), (self.root.winfo_width(), self.root.winfo_height())
        source = user32.GetDCEx(window, None, WITH_WIDGETS)
        self.memory, self.bitmap = gdi32.CreateCompatibleDC(source), gdi32.CreateCompatibleBitmap(source, self.width, self.height)
        self.old = gdi32.SelectObject(self.memory, self.bitmap)
        copied = gdi32.BitBlt(self.memory, 0, 0, self.width, self.height, source, 0, 0, COPY)
        user32.ReleaseDC(window, source)
        if not copied:
            self.forget()       # no picture: the widgets stay
            return
        self.top = tk.Frame(self.root, borderwidth=0, highlightthickness=0, background="")      # no colour: only paint() draws
        self.top.bind("<Expose>", self.paint)
        self.top.place(x=0, y=0, relwidth=1, relheight=1)
        self.top.lift()
        self.root.update_idletasks()
        self.paint()
        user32.SetParent(self.inside.winfo_id(), WIDGETS_NOWHERE)

    def paint(self, _event=None):
        frame = self.top.winfo_id()
        to = user32.GetDC(frame)
        gdi32.BitBlt(to, 0, 0, self.width, self.height, self.memory, 0, 0, COPY)
        user32.ReleaseDC(frame, to)

    def away(self):
        """The widgets again. They are drawn under the picture first, so nothing flickers."""
        if not self.top:
            return
        inside = self.inside.winfo_id()
        user32.SetParent(inside, self.root.winfo_id())
        user32.SetWindowPos(inside, BOTTOM, 0, 0, 0, 0, ONLY_ORDER)     # under the picture and the "Dark mode" tick box
        self.root.update_idletasks()
        top, self.top = self.top, None
        top.destroy()
        self.forget()

    def forget(self):
        gdi32.SelectObject(self.memory, self.old)
        gdi32.DeleteObject(self.bitmap)
        gdi32.DeleteDC(self.memory)
        self.memory = self.bitmap = self.old = None
