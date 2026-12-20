"""
display.py: тот же класс Display, но вместо tkinter внизу работает Qt (PySide6).

Класс Display ниже не изменён ни на строчку. Вместо `from tkinter import *` здесь маленький слой
совместимости: Tk, Canvas, PhotoImage, TclError, CENTER, NW с теми же методами, что вызывает остальной код.
Установка: pip install PySide6
"""
import re
import sys
from types import SimpleNamespace

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

import config

CENTER = "center"
NW = "nw"


class TclError(Exception):
    pass


# ======================================================================================
#   СЛОЙ СОВМЕСТИМОСТИ (Tk-подобный API поверх Qt)
# ======================================================================================
_app = None


def _get_app():
    global _app
    if _app is None:
        _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    return _app


def _color(c):
    if c is None or c == "":
        return None
    col = QtGui.QColor(c)
    if not col.isValid():
        raise TclError(f'unknown color name "{c}"')
    return col


def _font(f):
    qf = QtGui.QFont()
    if f is None:
        return qf
    if isinstance(f, str):
        f = f.split()
    f = list(f)
    if f:
        qf.setFamily(str(f[0]).replace("{", "").replace("}", ""))
    if len(f) > 1:
        try:
            size = int(f[1])
            qf.setPointSize(size) if size > 0 else qf.setPixelSize(-size)
        except ValueError:
            pass
    for style in f[2:]:
        if style == "bold": qf.setBold(True)
        elif style == "italic": qf.setItalic(True)
        elif style == "underline": qf.setUnderline(True)
    return qf


class PhotoImage:
    def __init__(self, file=None, **kw):
        _get_app()
        self.pixmap = QtGui.QPixmap(file) if file else QtGui.QPixmap()
        if self.pixmap.isNull():  # как у Tk: отсутствующий файл -> исключение (на это рассчитаны try/except в меню)
            raise TclError(f'couldn\'t open "{file}": no such file or directory')

    def width(self): return self.pixmap.width()
    def height(self): return self.pixmap.height()


class _Item:
    __slots__ = ("id", "kind", "q", "tags", "cx", "cy", "anchor", "outline", "width")


def _taglist(tags):
    if tags is None: return []
    if isinstance(tags, str): return [tags]  # имя с пробелом остаётся ОДНИМ тегом
    return [str(t) for t in tags]


def _flat(args):
    out = []
    for a in args:
        if isinstance(a, (list, tuple)): out.extend(_flat(a))
        else: out.append(float(a))
    return out


class Canvas:
    def __init__(self, master, width=300, height=300, bg="#f0f0f0", **kw):
        _get_app()
        self.master = master
        self.w, self.h = int(width), int(height)
        self.scene = QtWidgets.QGraphicsScene(0, 0, self.w, self.h)
        self.scene.setItemIndexMethod(QtWidgets.QGraphicsScene.ItemIndexMethod.NoIndex)
        self._items, self._tags, self._next, self._z = {}, {}, 1, 0
        self._after, self._after_n = {}, 0
        self._bg = self.scene.addRect(0, 0, self.w, self.h, QtGui.QPen(Qt.PenStyle.NoPen),
                                      QtGui.QBrush(_color(bg) or QtGui.QColor("#f0f0f0")))
        self._bg.setZValue(-1e9)
        self.view = _View(self, master)
        master._attach(self)

    # ---- вспомогательное ----
    def _new(self, kind, q, tags, cx=0.0, cy=0.0, anchor="center", outline=None, width=1.0):
        it = _Item(); it.id = self._next; self._next += 1
        it.kind, it.q, it.tags, it.cx, it.cy, it.anchor, it.outline, it.width = kind, q, _taglist(tags), cx, cy, anchor, outline, width
        self.scene.addItem(q)
        self._items[it.id] = it
        for t in it.tags: self._tags.setdefault(t, {})[it.id] = it
        return it.id

    def _find(self, t):
        if isinstance(t, int): return [self._items[t]] if t in self._items else []
        s = str(t)
        if s == "all": return list(self._items.values())
        d = self._tags.get(s)
        if d: return list(d.values())
        if s.isdigit() and int(s) in self._items: return [self._items[int(s)]]
        return []

    @staticmethod
    def _pen(it):
        c = it.outline
        if c is None: return QtGui.QPen(Qt.PenStyle.NoPen)
        p = QtGui.QPen(c, it.width); p.setJoinStyle(Qt.PenJoinStyle.MiterJoin); return p

    def _place_text(self, it):
        br = it.q.boundingRect(); w, h = br.width(), br.height(); a = it.anchor
        fx = fy = 0.5
        if a != "center":
            fx = 0.0 if "w" in a else 1.0 if "e" in a else 0.5
            fy = 0.0 if "n" in a else 1.0 if "s" in a else 0.5
        it.q.setPos(it.cx - w * fx, it.cy - h * fy)

    def _opts(self, it, kw):
        for k, v in kw.items():
            if k == "fill":
                c = _color(v)
                if it.kind == "line": p = QtGui.QPen(c or QtGui.QColor(0, 0, 0)); p.setWidthF(it.width); it.q.setPen(p)
                elif it.kind != "image": it.q.setBrush(QtGui.QBrush(c) if c else QtGui.QBrush(Qt.BrushStyle.NoBrush))
            elif k == "outline" and it.kind in ("rect", "oval", "polygon"):
                it.outline = _color(v); it.q.setPen(self._pen(it))
            elif k == "width":
                it.width = float(v)
                if it.kind in ("rect", "oval", "polygon"): it.q.setPen(self._pen(it))
                elif it.kind == "line":
                    p = it.q.pen(); p.setWidthF(it.width); it.q.setPen(p)
            elif k == "state": it.q.setVisible(v != "hidden")
            elif k == "text" and it.kind == "text": it.q.setText(str(v)); self._place_text(it)
            elif k == "font" and it.kind == "text": it.q.setFont(_font(v)); self._place_text(it)
            elif k == "image" and it.kind == "image": it.q.setPixmap(v.pixmap)
            elif k == "tags":
                for t in it.tags: self._tags.get(t, {}).pop(it.id, None)
                it.tags = _taglist(v)
                for t in it.tags: self._tags.setdefault(t, {})[it.id] = it

    # ---- создание ----
    def create_rectangle(self, x1, y1, x2, y2, **kw):
        q = QtWidgets.QGraphicsRectItem(QtCore.QRectF(x1, y1, x2 - x1, y2 - y1).normalized())
        iid = self._new("rect", q, kw.get("tags"), outline=QtGui.QColor("black"), width=float(kw.get("width", 1)))
        it = self._items[iid]; q.setPen(self._pen(it)); q.setBrush(QtGui.QBrush(Qt.BrushStyle.NoBrush))
        self._opts(it, {k: v for k, v in kw.items() if k in ("fill", "outline", "state")}); return iid

    def create_oval(self, x1, y1, x2, y2, **kw):
        q = QtWidgets.QGraphicsEllipseItem(QtCore.QRectF(x1, y1, x2 - x1, y2 - y1).normalized())
        iid = self._new("oval", q, kw.get("tags"), outline=QtGui.QColor("black"), width=float(kw.get("width", 1)))
        it = self._items[iid]; q.setPen(self._pen(it)); q.setBrush(QtGui.QBrush(Qt.BrushStyle.NoBrush))
        self._opts(it, {k: v for k, v in kw.items() if k in ("fill", "outline", "state")}); return iid

    def create_line(self, *args, **kw):
        c = _flat(args)
        q = QtWidgets.QGraphicsLineItem(c[0], c[1], c[2], c[3])
        iid = self._new("line", q, kw.get("tags"), width=float(kw.get("width", 1)))
        it = self._items[iid]; self._opts(it, {"fill": kw.get("fill", "black")})
        if "state" in kw: self._opts(it, {"state": kw["state"]})
        return iid

    def create_polygon(self, *args, **kw):
        c = _flat(args)
        q = QtWidgets.QGraphicsPolygonItem(QtGui.QPolygonF([QtCore.QPointF(c[i], c[i + 1]) for i in range(0, len(c) - 1, 2)]))
        iid = self._new("polygon", q, kw.get("tags"), outline=_color(kw.get("outline", "black")), width=float(kw.get("width", 1)))
        it = self._items[iid]; q.setPen(self._pen(it))
        q.setBrush(QtGui.QBrush(_color(kw["fill"])) if _color(kw.get("fill")) else QtGui.QBrush(Qt.BrushStyle.NoBrush))
        if "state" in kw: self._opts(it, {"state": kw["state"]})
        return iid

    def create_text(self, x, y, **kw):
        q = QtWidgets.QGraphicsSimpleTextItem(str(kw.get("text", "")))
        q.setFont(_font(kw.get("font"))); q.setPen(QtGui.QPen(Qt.PenStyle.NoPen))
        q.setBrush(QtGui.QBrush(_color(kw.get("fill", "black")) or QtGui.QColor("black")))
        iid = self._new("text", q, kw.get("tags"), float(x), float(y), kw.get("anchor", "center"))
        self._place_text(self._items[iid])
        if "state" in kw: self._opts(self._items[iid], {"state": kw["state"]})
        return iid

    def create_image(self, x, y, **kw):
        img = kw["image"]
        q = QtWidgets.QGraphicsPixmapItem(img.pixmap); q.setPos(float(x), float(y))
        return self._new("image", q, kw.get("tags"), float(x), float(y))

    # ---- изменение ----
    def delete(self, *tags):
        for t in tags:
            for it in self._find(t):
                self.scene.removeItem(it.q)
                self._items.pop(it.id, None)
                for tg in it.tags:
                    d = self._tags.get(tg)
                    if d is not None:
                        d.pop(it.id, None)
                        if not d: del self._tags[tg]

    def itemconfig(self, tagOrId, cnf=None, **kw):
        if cnf: kw = {**cnf, **kw}
        for it in self._find(tagOrId): self._opts(it, kw)
    itemconfigure = itemconfig

    def itemcget(self, tagOrId, option):
        its = self._find(tagOrId)
        if not its: return ""
        it = its[0]
        if option == "state": return "normal" if it.q.isVisible() else "hidden"
        if option == "text" and it.kind == "text": return it.q.text()
        if option == "fill":
            b = it.q.pen().color() if it.kind == "line" else it.q.brush().color()
            return b.name() if (it.kind == "line" or it.q.brush().style() != Qt.BrushStyle.NoBrush) else ""
        if option == "outline": return it.outline.name() if it.outline else ""
        if option == "width": return str(it.width)
        return ""

    def coords(self, tagOrId, *args):
        its = self._find(tagOrId)
        if not its: return [] if not args else None
        if not args:
            it = its[0]; q = it.q; off = q.pos()
            if it.kind in ("rect", "oval"):
                r = q.rect(); return [r.left() + off.x(), r.top() + off.y(), r.right() + off.x(), r.bottom() + off.y()]
            if it.kind == "line":
                l = q.line(); return [l.x1() + off.x(), l.y1() + off.y(), l.x2() + off.x(), l.y2() + off.y()]
            if it.kind == "polygon":
                return [v for p in q.polygon() for v in (p.x() + off.x(), p.y() + off.y())]
            return [it.cx, it.cy]
        c = _flat(args)
        for it in its:
            q = it.q
            if it.kind in ("text", "image"):
                it.cx, it.cy = c[0], c[1]
                if it.kind == "text": self._place_text(it)
                else: q.setPos(c[0], c[1])
                continue
            q.setPos(0, 0)
            if it.kind in ("rect", "oval"): q.setRect(QtCore.QRectF(c[0], c[1], c[2] - c[0], c[3] - c[1]).normalized())
            elif it.kind == "line": q.setLine(c[0], c[1], c[2], c[3])
            elif it.kind == "polygon": q.setPolygon(QtGui.QPolygonF([QtCore.QPointF(c[i], c[i + 1]) for i in range(0, len(c) - 1, 2)]))

    def move(self, tagOrId, dx, dy):
        for it in self._find(tagOrId):
            if it.kind == "text":
                it.cx += dx; it.cy += dy; self._place_text(it)
            else:
                it.q.moveBy(dx, dy)
                if it.kind == "image": it.cx += dx; it.cy += dy

    def bbox(self, *tags):
        rect = None
        for t in (tags or ("all",)):
            for it in self._find(t):
                if not it.q.isVisible(): continue
                r = it.q.sceneBoundingRect()
                rect = r if rect is None else rect.united(r)
        if rect is None: return None
        import math
        return (math.floor(rect.left()), math.floor(rect.top()), math.ceil(rect.right()), math.ceil(rect.bottom()))

    def find_withtag(self, tag): return tuple(it.id for it in self._find(tag))
    def find_all(self): return tuple(self._items)
    def gettags(self, tagOrId):
        its = self._find(tagOrId); return tuple(its[0].tags) if its else ()
    def type(self, tagOrId):
        its = self._find(tagOrId); return {"rect": "rectangle", "oval": "oval"}.get(its[0].kind, its[0].kind) if its else None

    def tag_raise(self, tagOrId, aboveThis=None):
        for it in self._find(tagOrId): self._z += 1; it.q.setZValue(self._z)
    def tag_lower(self, tagOrId, belowThis=None):
        for it in self._find(tagOrId): self._z -= 1; it.q.setZValue(self._z)
    tkraise = lift = tag_raise

    # ---- таймеры, события, прочее ----
    def after(self, ms, func=None, *args):
        if func is None: return None
        self._after_n += 1; aid = f"after#{self._after_n}"
        t = QtCore.QTimer(); t.setSingleShot(True)
        def fire():
            self._after.pop(aid, None)
            func(*args)
        t.timeout.connect(fire); self._after[aid] = t; t.start(max(0, int(ms)))
        return aid
    def after_idle(self, func, *args): return self.after(0, func, *args)
    def after_cancel(self, aid):
        t = self._after.pop(aid, None)
        if t is not None: t.stop()

    def pack(self, *a, **k): pass
    def grid(self, *a, **k): pass
    def place(self, *a, **k): pass
    def bind(self, seq, func, add=None): return self.master.bind(seq, func, add)
    def focus_set(self): self.master.focus_force()
    def update(self): _get_app().processEvents()
    update_idletasks = update
    def winfo_width(self): return self.w
    def winfo_height(self): return self.h
    def winfo_toplevel(self): return self.master
    def canvasx(self, x, gridspacing=None): return x
    def canvasy(self, y, gridspacing=None): return y
    def configure(self, **kw):
        if "bg" in kw or "background" in kw:
            self._bg.setBrush(QtGui.QBrush(_color(kw.get("bg", kw.get("background"))) or QtGui.QColor("black")))
    config = configure


_BTN = {Qt.MouseButton.LeftButton: 1, Qt.MouseButton.MiddleButton: 2, Qt.MouseButton.RightButton: 3}
_SPECIAL = {"Key_Escape": "Escape", "Key_Return": "Return", "Key_Enter": "Return", "Key_Space": "space", "Key_Tab": "Tab",
            "Key_Backspace": "BackSpace", "Key_Delete": "Delete", "Key_Left": "Left", "Key_Right": "Right", "Key_Up": "Up",
            "Key_Down": "Down", "Key_Shift": "Shift_L", "Key_Control": "Control_L", "Key_Alt": "Alt_L", "Key_Home": "Home",
            "Key_End": "End", "Key_PageUp": "Prior", "Key_PageDown": "Next", "Key_Insert": "Insert", "Key_CapsLock": "Caps_Lock",
            **{f"Key_F{i}": f"F{i}" for i in range(1, 13)}}
_KEYMAP = {int(getattr(Qt.Key, n)): v for n, v in _SPECIAL.items() if hasattr(Qt.Key, n)}


class _View(QtWidgets.QGraphicsView):
    def __init__(self, canvas, owner):
        super().__init__(canvas.scene)
        self.owner = owner
        self.setMouseTracking(True); self.viewport().setMouseTracking(True)
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, False)
        self.setViewportUpdateMode(QtWidgets.QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.setOptimizationFlags(QtWidgets.QGraphicsView.OptimizationFlag.DontSavePainterState)
        self.setBackgroundBrush(QtGui.QBrush(QtGui.QColor("#f0f0f0")))

    def mousePressEvent(self, e): self.owner._mouse("press", e, self)
    def mouseDoubleClickEvent(self, e): self.owner._mouse("press", e, self, double=True)
    def mouseReleaseEvent(self, e): self.owner._mouse("release", e, self)
    def mouseMoveEvent(self, e): self.owner._mouse("move", e, self)
    def wheelEvent(self, e): self.owner._wheel(e, self)


class _Window(QtWidgets.QMainWindow):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def keyPressEvent(self, e): self.owner._key(True, e)
    def keyReleaseEvent(self, e): self.owner._key(False, e)
    def closeEvent(self, e): self.owner._closing(e)
    def resizeEvent(self, e):
        super().resizeEvent(e); self.owner._fire(["<Configure>"], SimpleNamespace(width=e.size().width(), height=e.size().height(), x=0, y=0, num=0, keysym="", char="", delta=0))


class Tk:
    _main = None

    def __init__(self, *a, **k):
        _get_app()
        self.win = _Window(self)
        self._binds, self._protocols, self._destroyed = {}, {}, False
        self._mx = self._my = 0
        self._down = {}      # физическая клавиша -> keysym, выданный при нажатии (чтобы не залипало)
        self._canvas = None
        if Tk._main is None: Tk._main = self

    def _attach(self, canvas):
        self._canvas = canvas
        self.win.setCentralWidget(canvas.view)
        self.win.resize(canvas.w, canvas.h)
        self.win.show()

    # ---- окно ----
    def title(self, t=None):
        if t is None: return self.win.windowTitle()
        self.win.setWindowTitle(str(t))
    def geometry(self, spec=None):
        if spec is None:
            g = self.win.geometry(); return f"{g.width()}x{g.height()}+{g.x()}+{g.y()}"
        m = re.match(r"^(?:(\d+)x(\d+))?(?:([+-]\d+)([+-]\d+))?$", spec.strip())
        if m:
            if m.group(1): self.win.resize(int(m.group(1)), int(m.group(2)))
            if m.group(3): self.win.move(int(m.group(3)), int(m.group(4)))
    def resizable(self, w=None, h=None): pass
    def attributes(self, *a, **k): pass
    def protocol(self, name=None, func=None):
        if func is not None: self._protocols[name] = func
    def iconbitmap(self, *a, **k): pass
    def iconphoto(self, *a, **k): pass
    def option_add(self, *a, **k): pass
    def configure(self, **kw): pass
    config = configure
    def destroy(self):
        if self._destroyed: return
        self._destroyed = True
        self.win.hide(); self.win.deleteLater()
        if Tk._main is self: _get_app().quit()
    def quit(self): _get_app().quit()
    def winfo_exists(self): return 0 if self._destroyed else 1
    def winfo_toplevel(self): return self
    def winfo_x(self): return self.win.x()
    def winfo_y(self): return self.win.y()
    def winfo_rootx(self): return self.win.geometry().x()
    def winfo_rooty(self): return self.win.geometry().y()
    def winfo_width(self): return self.win.width()
    def winfo_height(self): return self.win.height()
    def winfo_screenwidth(self): return QtGui.QGuiApplication.primaryScreen().size().width()
    def winfo_screenheight(self): return QtGui.QGuiApplication.primaryScreen().size().height()
    def deiconify(self): self.win.showNormal()
    def iconify(self): self.win.showMinimized()
    def withdraw(self): self.win.hide()
    def lift(self, *a): self.win.raise_()
    def focus_force(self): self.win.raise_(); self.win.activateWindow()
    def focus_displayof(self): return self if (not self._destroyed and self.win.isActiveWindow()) else None
    def after(self, ms, func=None, *args): return self._canvas.after(ms, func, *args) if self._canvas else None
    def update(self): _get_app().processEvents()
    update_idletasks = update
    def mainloop(self, n=0): _get_app().exec()

    # ---- события ----
    def bind(self, seq, func, add=None):
        lst = self._binds.setdefault(seq, [])
        if add not in ("+", True): lst.clear()
        lst.append(func)
    def unbind(self, seq, funcid=None): self._binds.pop(seq, None)

    def _fire(self, seqs, ev):
        for s in seqs:
            for f in list(self._binds.get(s, ())): f(ev)

    def _ev(self, view, e, num=0):
        p = view.mapToScene(e.position().toPoint()); g = e.globalPosition().toPoint()
        self._mx, self._my = int(p.x()), int(p.y())
        return SimpleNamespace(num=num, x=self._mx, y=self._my, x_root=g.x(), y_root=g.y(), keysym="", char="", delta=0, widget=self._canvas)

    def _mouse(self, kind, e, view, double=False):
        n = _BTN.get(e.button(), 0); ev = self._ev(view, e, n)
        if kind == "press":
            seqs = [f"<Button-{n}>", f"<ButtonPress-{n}>", "<Button>", "<ButtonPress>"]
            if double: seqs.insert(0, f"<Double-Button-{n}>")
        elif kind == "release": seqs = [f"<ButtonRelease-{n}>", "<ButtonRelease>"]
        else:
            seqs = ["<Motion>"]
            for b, i in _BTN.items():
                if e.buttons() & b: seqs.append(f"<B{i}-Motion>")
        self._fire(seqs, ev)

    def _wheel(self, e, view):
        ev = self._ev(view, e); ev.delta = e.angleDelta().y(); self._fire(["<MouseWheel>"], ev)

    def _keysym(self, e):
        k = int(e.key()); vk = int(e.nativeVirtualKey()); shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if k in _KEYMAP: return _KEYMAP[k]
        letter = chr(k) if 0x41 <= k <= 0x5A else (chr(vk) if 0x41 <= vk <= 0x5A and not (0x20 <= k < 0x7F) else None)
        if letter: return letter if shift else letter.lower()   # не зависит от раскладки (как «r» в игре)
        if 0x20 <= k < 0x7F: return chr(k)
        return e.text() or str(k)

    def _key(self, press, e):
        code = int(e.nativeScanCode()) or int(e.key())
        if press:
            sym = self._down[code] = self._keysym(e)
        else:
            if e.isAutoRepeat(): return
            sym = self._down.pop(code, None) or self._keysym(e)
        ev = SimpleNamespace(num=0, x=self._mx, y=self._my, x_root=0, y_root=0, keysym=sym, char=e.text(), delta=0, widget=self._canvas)
        if press: self._fire(["<KeyPress>", "<Key>", f"<KeyPress-{sym}>", f"<Key-{sym}>"], ev)
        else: self._fire(["<KeyRelease>", f"<KeyRelease-{sym}>"], ev)

    def _closing(self, e):
        if "WM_DELETE_WINDOW" in self._protocols:
            e.ignore(); self._protocols["WM_DELETE_WINDOW"](); return
        self._destroyed = True; e.accept()
        if Tk._main is self: _get_app().quit()


# ======================================================================================
#   КЛАСС Display (БЕЗ ИЗМЕНЕНИЙ)
# ======================================================================================
class Display:
    def __init__(self, x, y):
        self.root = Tk()
        self.selected_root = self.root
        self.font = ("Courier New", 9)
        self.root.title(config.name_project)
        self.canvas = Canvas(self.root, width=x, height=y, bg=config.bg_color)
        self.canvas.pack(anchor=CENTER, expand=1)
        self.id_objects = 1

        self.main_window = "<MAIN-WINDOW>"
        self.canvases = {
            self.main_window: self.canvas
        }
        self.roots = {
            self.main_window: self.root
        }
        self.activity_windows = {
            self.main_window: True
        }
        self.info_windows = {
            self.main_window: None
        }
        self.id_windows = 0
        self.pref_window_tag = "Window:"

        self.pref_tag = "Object:"
        self.images = []

        self.left_button_pressed = False
        self.fast_left_button_pressed = False
        self.right_button_pressed = False
        self.mouse_x = 0
        self.mouse_y = 0
        self.mouse_x_root = 0
        self.mouse_y_root = 0
        self.pressed_keys = set()  # Множество для хранения всех нажатых клавиш

        self.info_root: list[Tk] = []

        self.buttons_roots(self.root)

        self.tact = 0

    def buttons_roots(self, root):
        root.bind('<Button-1>', self.on_press)
        root.bind('<ButtonRelease-1>', self.on_release)
        root.bind('<Button-3>', self.right_on_press)
        root.bind('<ButtonRelease-3>', self.right_on_release)
        root.bind('<Motion>', self.on_motion)
        root.bind('<KeyPress>', self.on_key_press)
        root.bind('<KeyRelease>', self.on_key_release)

    def create_window(self, name, x, y, id_tag=None):
        self.destroy_window(name)

        root = Tk()
        root.title(name)
        canvas = Canvas(root, width=x, height=y, bg=config.bg_color)
        canvas.pack(anchor=CENTER, expand=1)

        if id_tag is None:
            self.id_windows += 1
            id_tag = self.pref_window_tag + str(self.id_windows)

        self.canvases[id_tag] = canvas
        self.roots[id_tag] = root
        self.activity_windows[id_tag] = True
        self.info_windows[id_tag] = None
        self.buttons_roots(root)

        return id_tag

    def is_window_active(self, window_tag):
        root = self.roots.get(window_tag)
        if root is None:
            return False

        try:
            if not root.winfo_exists():
                return False

            focused_widget = root.focus_displayof()
            return (focused_widget is not None and
                    focused_widget.winfo_toplevel() == root)
        except TclError:
            return False

    def activate_window(self, window_tag: str) -> bool:
        root = self.roots.get(window_tag)
        if root is None:
            return False

        try:
            if not root.winfo_exists():
                return False

            root.deiconify()
            root.lift()
            root.focus_force()
            return True
        except TclError:
            # The window may be closed while it is being activated.
            return False

    def switch_window(self, name):
        self.canvas = self.canvases[name]
        self.selected_root = self.roots[name]

    def destroy_window(self, name):
        if name in self. activity_windows and self.activity_windows[name]:
            if name in self.roots: self.roots[name].destroy()
            if name in self.canvases: del self.canvases[name]
            if name in self.roots: del self.roots[name]
            if name in self.activity_windows: del self.activity_windows[name]
            if name in self.info_windows: del self.info_windows[name]

    def right_on_press(self, event):
        if event.num == 3:
            self.right_button_pressed = True

    def right_on_release(self, event):
        if event.num == 3:
            self.right_button_pressed = True

    def on_motion(self, event):
        self.mouse_x = event.x
        self.mouse_y = event.y
        self.mouse_x_root = event.x_root
        self.mouse_y_root = event.y_root

    def on_press(self, event):
        if event.num == 1:
            self.left_button_pressed = True
            self.mouse_x = event.x
            self.mouse_y = event.y
            self.mouse_x_root = event.x_root
            self.mouse_y_root = event.y_root

    def on_release(self, event):
        if event.num == 1:
            self.left_button_pressed = False
            self.fast_left_button_pressed = True
            self.mouse_x = event.x
            self.mouse_y = event.y
            self.mouse_x_root = event.x_root
            self.mouse_y_root = event.y_root

    def on_key_press(self, event):
        self.pressed_keys.add(event.keysym)  # Добавляем клавишу в множество

    def on_key_release(self, event):
        self.pressed_keys.discard(event.keysym)  # Удаляем клавишу из множества

    def end(self):
        self.root.mainloop()

    def create_rectangle(self, x1, y1, x2, y2, color, outline, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=outline,
                                         tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=outline, tags=str(tag))
        return str(tag)

    def create_circle(self, x1, y1, x2, y2, color, outline, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_oval(x1, y1, x2, y2, fill=color, outline=outline,
                                    tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_oval(x1, y1, x2, y2, fill=color, outline=outline, tags=str(tag))
        return str(tag)

    def create_line(self, x1, y1, x2, y2, color, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_line(x1, y1, x2, y2, fill=color,
                                    tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_line(x1, y1, x2, y2, fill=color, tags=str(tag))
        return str(tag)

    def create_text(self, x1, y1, text, color, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_text(x1, y1, text=text, fill=color,
                                    tags=self.pref_tag + str(self.id_objects), font=self.font)
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_text(x1, y1, text=text, fill=color, tags=str(tag), font=self.font)
        return str(tag)

    def create_image(self, x1, y1, path, tag=None) -> int | str:
        image = PhotoImage(file=path)
        self.images.append(image)

        if tag is None:
            self.id_objects += 1
            self.canvas.create_image(x1, y1, anchor=NW, image=image,
                                     tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_image(x1, y1, anchor=NW, image=image,
                                 tags=self.pref_tag + str(tag))
        return str(tag)

    def create_polygon(self, points, color, outline="black", tag=None):
        coordinates = [coordinate for point in points for coordinate in point]
        id_object = str(tag)
        if tag is None:
            self.id_objects += 1
            id_object = self.pref_tag + str(self.id_objects)
        self.canvas.create_polygon(*coordinates, fill=color, outline=outline, tags=id_object)

        return id_object

    def add_id(self) -> str:
        self.id_objects += 1
        return self.pref_tag + str(self.id_objects)

    def delete(self, tag):
        self.canvas.delete(str(tag))

    def recolor(self, color, tag):
        self.canvas.itemconfig(str(tag), fill=color)

    def recolor_outline(self, color, tag):
        self.canvas.itemconfig(str(tag), outline=color)

    def rewrite_text(self, text, tag):
        self.canvas.itemconfig(str(tag), text=text)

    def update_fun(self, fun, sec):
        self.canvas.after(sec, fun)

    def show(self, tag):
        self.canvas.itemconfig(tag, state='normal')

    def hide(self, tag):
        self.canvas.itemconfig(tag, state='hidden')

    def move_to_coord(self, tag, new_x1, new_y1, new_x2, new_y2):
        self.canvas.coords(tag, new_x1, new_y1, new_x2, new_y2)

    def move_to_coord2(self, tag, new_x1, new_y1):
        self.canvas.coords(tag, new_x1, new_y1)

    def move(self, tag, dx, dy):
        self.canvas.move(tag, dx, dy)

    def get_bbox(self, tag):
        return self.canvas.bbox(tag)