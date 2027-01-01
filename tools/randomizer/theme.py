"""The window's light and dark look (library: used by window.py and its tabs).

What it does:
  apply() switches the whole window. Light is Windows' own look. Windows draws that itself and lets nobody recolour it, so
  dark uses Tk's "clam" look in our colours. ttk widgets follow by themselves; the older kinds (text boxes, sliders,
  drawings, drop-down lists) and the title bar are set one by one: dress() does that for a window opened later.

How to use:
  from randomizer import theme
  theme.apply(root, theme.load(path)); theme.dress(a_new_window); theme.color("tip")

Notes:
  A widget with keep_colors = True is left alone (the Tracker's map colours itself). ttk sends <<ThemeChanged>> after a switch.
  Windows draws its own file pickers and message boxes: those stay light.
"""
import contextlib
import ctypes
import json
import math
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

BACK, FIELD, RAISED, HOVER, LINE = "#202124", "#2a2b2f", "#36383d", "#44464d", "#55585f"
TEXT, FAINT, ACCENT, ON_ACCENT = "#e6e6e6", "#85888f", "#4f9cf0", "#10151c"
# What is coloured by hand: {name: (light, dark)}
COLORS = {"link": ("#0a5bb5", "#7ab8ff"), "link off": ("#a0a0a0", "#6b6e75"), "warning": ("#c4562f", "#ff9a73"),
          "tip": ("#ffffe0", "#3a3b30"), "tip text": ("#000000", "#f0efe0")}
# The older widgets' dark colours; light is what each has by itself.
CLASSIC = {"Text": {"background": FIELD, "foreground": TEXT, "insertbackground": TEXT, "selectbackground": ACCENT,
                    "selectforeground": ON_ACCENT, "highlightbackground": LINE, "relief": "flat"},
           "Scale": {"background": HOVER, "foreground": TEXT, "troughcolor": FIELD, "activebackground": ACCENT,
                     "highlightbackground": BACK},
           "Canvas": {"background": BACK}, "Toplevel": {"background": BACK}, "Tk": {"background": BACK}}
LIST = {"background": FIELD, "foreground": TEXT, "selectBackground": ACCENT, "selectForeground": ON_ACCENT}
LIST_LIGHT = {"background": "SystemWindow", "foreground": "SystemWindowText", "selectBackground": "SystemHighlight",
              "selectForeground": "SystemHighlightText"}
TITLE_BAR, TITLE_BAR_OLD = 20, 19       # Windows' DWMWA_USE_IMMERSIVE_DARK_MODE, and its number in older Windows 10
NCACTIVATE = 0x86
TICKS, GAP = "Ticked.indicator", 4      # the dark look's own tick boxes (tick_boxes), and the space after one

dark = False        # how the window looks now
usual = None        # the look Tk starts with
scale = 1           # how much larger than at 100% Windows shows everything (real_pixels)


def real_pixels():
    """Call before the first window: this program draws at the screen's own scaling. Otherwise Windows has it draw at 100% and
    stretches the picture, which blurs the words. Tk makes the letters larger by itself; every size in pixels needs px()."""
    global scale
    if sys.platform != "win32":
        return
    user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    user32.GetDC.restype, user32.GetDC.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.GetDeviceCaps.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetProcessDPIAware()
    screen = user32.GetDC(None)
    scale = gdi32.GetDeviceCaps(screen, 88) / 96        # LOGPIXELSX: 96 a inch is 100%
    user32.ReleaseDC(None, screen)


def px(size):
    """A size in pixels at 100% (or several), at the screen's scaling."""
    return tuple(map(px, size)) if isinstance(size, tuple) else round(size * scale)


def color(name):
    return COLORS[name][dark]


def windows_is_dark():
    """Whether Windows is set to show programs dark."""
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def load(path):
    """What was picked before, else what Windows is set to."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))["dark"] is True
    except (OSError, ValueError, KeyError, TypeError):
        return windows_is_dark()


def save(path, on):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"dark": bool(on)}), encoding="utf-8")


def apply(root, on):
    """Switch the window, and every window open in it."""
    global dark, usual
    style = ttk.Style(root)
    usual = usual or style.theme_use()
    dark = bool(on)
    style.theme_use("clam" if dark else usual)
    if dark:
        dark_styles(style)
    style.configure("Main.TButton", font=("Segoe UI", 11, "bold"), padding=px((24, 6)))
    style.configure("Treeview", rowheight=px(20))
    style.configure("Link.TLabel", foreground=color("link"))
    style.map("Link.TLabel", foreground=[("disabled", color("link off"))])
    style.configure("Warning.TLabel", foreground=color("warning"))
    for option, value in (LIST if dark else LIST_LIGHT).items():        # the lists of drop-downs not opened yet
        root.option_add(f"*TCombobox*Listbox.{option}", value)
    dress(root)


def dark_styles(style):
    style.configure(".", background=BACK, foreground=TEXT, fieldbackground=FIELD, troughcolor=FIELD, bordercolor=LINE,
                    lightcolor=BACK, darkcolor=BACK, insertcolor=TEXT, selectbackground=ACCENT, selectforeground=ON_ACCENT,
                    focuscolor=ACCENT, arrowcolor=TEXT)
    style.map(".", foreground=[("disabled", FAINT)], background=[("disabled", BACK)])
    style.configure("TButton", background=RAISED, lightcolor=RAISED, darkcolor=RAISED, padding=px((5, 2)))
    pressed = [("disabled", BACK), ("pressed", LINE), ("active", HOVER)]
    style.map("TButton", background=pressed, lightcolor=pressed, darkcolor=pressed)
    tick_boxes(style)
    for kind in ("TCheckbutton", "TRadiobutton"):
        style.configure(kind, indicatorbackground=FIELD, indicatorforeground=ACCENT, upperbordercolor=FAINT, lowerbordercolor=FAINT)
        style.map(kind, background=[("active", BACK)], indicatorbackground=[("disabled", BACK), ("active", HOVER)],
                  indicatorforeground=[("disabled", FAINT)])
    style.configure("TEntry", lightcolor=FIELD, darkcolor=FIELD)
    style.configure("TCombobox", arrowsize=px(14), background=RAISED, lightcolor=FIELD, darkcolor=FIELD)
    style.map("TCombobox", fieldbackground=[("disabled", BACK), ("readonly", FIELD)], foreground=[("disabled", FAINT), ("readonly", TEXT)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("disabled", FAINT), ("readonly", TEXT)],
              background=[("disabled", BACK), ("active", HOVER)], arrowcolor=[("disabled", FAINT)])
    style.configure("TLabelframe", labelmargins=(0, 0, 0, 0))       # no taller than in the light look: the main tab just fits
    style.configure("TNotebook", background=BACK)
    style.configure("TNotebook.Tab", background=BACK, foreground=FAINT, padding=px((6, 1)))
    style.map("TNotebook.Tab", background=[("selected", RAISED), ("active", HOVER)], foreground=[("selected", TEXT), ("active", TEXT)],
              lightcolor=[("selected", RAISED)])
    style.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT)
    style.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", ON_ACCENT)])
    style.configure("Treeview.Heading", background=RAISED, foreground=TEXT, lightcolor=RAISED, darkcolor=RAISED)
    style.map("Treeview.Heading", background=[("active", HOVER)])
    for kind in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(kind, arrowsize=px(14), background=RAISED, lightcolor=RAISED, darkcolor=RAISED, troughcolor=BACK)
        style.map(kind, background=[("disabled", BACK), ("active", HOVER)])
    style.configure("Horizontal.TProgressbar", background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)


def tick_boxes(style):
    """Tick marks: "clam" itself crosses its boxes with an X. Its other looks are of no use here, so the boxes are pictures."""
    if TICKS in style.element_names():
        return
    size, corners = px(13), [(x * scale, y * scale) for x, y in ((3, 6.5), (5.5, 9), (10, 3.5))]      # the tick's three points
    mix = lambda under, over, part: "#" + "".join(f"{round(int(under[i:i + 2], 16) * (1 - part) + int(over[i:i + 2], 16) * part):02x}"
                                                  for i in (1, 3, 5))

    def far(x, y, a, b):
        """How far a point is from the line between a and b."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = min(1, max(0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
        return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)

    def box(back, line, tick=None):
        image = tk.PhotoImage(master=style.master, width=size + px(GAP), height=size)
        for y in range(size):
            for x in range(size):
                edge = x in (0, size - 1) or y in (0, size - 1)
                near = min(far(x, y, *corners[i:i + 2]) for i in (0, 1)) if tick else 9
                image.put(line if edge else mix(back, tick, min(1, max(0, 1.4 * scale - near))) if tick else back, (x, y))
        return image
    images = [box(FIELD, FAINT), box(BACK, LINE, FAINT), box(BACK, LINE), box(HOVER, FAINT, ACCENT), box(FIELD, FAINT, ACCENT),
              box(HOVER, FAINT)]
    style.master.tick_images = images       # else Python drops them
    plain, off_ticked, off, over_ticked, ticked, over = images
    style.element_create(TICKS, "image", plain, ("disabled", "selected", off_ticked), ("disabled", off),
                         ("active", "selected", over_ticked), ("selected", ticked), ("active", over), sticky="w")
    style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        (TICKS, {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])


def dress(window):
    """What ttk doesn't colour by itself: the older widgets in a window, the lists of its drop-downs, its title bar."""
    todo = [window]
    while todo:
        widget = todo.pop()
        todo += widget.winfo_children()
        kind = widget.winfo_class()
        if getattr(widget, "keep_colors", False):
            continue
        if isinstance(widget, (tk.Tk, tk.Toplevel)):
            kind = "Toplevel"
            title_bar(widget)
        for option, value in CLASSIC.get(kind, {}).items():
            widget[option] = value if dark else widget.configure(option)[3]        # [3]: what it has by itself
        if kind == "TCombobox":
            with contextlib.suppress(tk.TclError):      # it has no list before it was opened once
                for option, value in (LIST if dark else LIST_LIGHT).items():
                    widget.tk.call(f"{widget}.popdown.f.l", "configure", f"-{option.lower()}", value)


def title_bar(window):
    """Windows' title bar, dark or light. Windows versions that can't leave it light."""
    if sys.platform != "win32" or window.overrideredirect():
        return
    window.update_idletasks()
    user32, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
    user32.GetParent.restype, user32.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    dwm.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    frame, on = user32.GetParent(window.winfo_id()), ctypes.c_int(dark)
    if dwm.DwmSetWindowAttribute(frame, TITLE_BAR, ctypes.byref(on), ctypes.sizeof(on)):        # not 0: this Windows doesn't know it
        dwm.DwmSetWindowAttribute(frame, TITLE_BAR_OLD, ctypes.byref(on), ctypes.sizeof(on))
    if window.winfo_viewable():         # Windows 10 paints an open window's bar again only when it gets or loses the focus
        front = user32.GetForegroundWindow() == frame
        user32.SendMessageW(frame, NCACTIVATE, not front, 0)
        user32.SendMessageW(frame, NCACTIVATE, front, 0)
