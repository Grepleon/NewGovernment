from tkinter import *
import re
import config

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

    @staticmethod
    def _t(tag) -> str:
        # Tk делит тег по пробелам на несколько тегов и воспринимает &, |, !, ^, ( ) как выражение.
        # Поэтому «Малый Брод» нельзя использовать как тег: заменяем такие символы одним и тем же образом везде.
        return re.sub(r"[\s&|!^()]", "_", str(tag))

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
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=outline, tags=self._t(tag))
        return str(tag)

    def create_circle(self, x1, y1, x2, y2, color, outline, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_oval(x1, y1, x2, y2, fill=color, outline=outline,
                                    tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_oval(x1, y1, x2, y2, fill=color, outline=outline, tags=self._t(tag))
        return str(tag)

    def create_line(self, x1, y1, x2, y2, color, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_line(x1, y1, x2, y2, fill=color,
                                    tags=self.pref_tag + str(self.id_objects))
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_line(x1, y1, x2, y2, fill=color, tags=self._t(tag))
        return str(tag)

    def create_text(self, x1, y1, text, color, tag=None) -> int | str:
        if tag is None:
            self.id_objects += 1
            self.canvas.create_text(x1, y1, text=text, fill=color,
                                    tags=self.pref_tag + str(self.id_objects), font=self.font)
            return self.pref_tag + str(self.id_objects)
        self.canvas.create_text(x1, y1, text=text, fill=color, tags=self._t(tag), font=self.font)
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
                                 tags=self._t(self.pref_tag + str(tag)))
        return str(tag)

    def create_polygon(self, points, color, outline="black", tag=None):
        coordinates = [coordinate for point in points for coordinate in point]
        id_object = str(tag)
        if tag is None:
            self.id_objects += 1
            id_object = self.pref_tag + str(self.id_objects)
        self.canvas.create_polygon(*coordinates, fill=color, outline=outline, tags=self._t(id_object))

        return id_object

    def add_id(self) -> str:
        self.id_objects += 1
        return self.pref_tag + str(self.id_objects)

    def delete(self, tag):
        self.canvas.delete(self._t(tag))

    def recolor(self, color, tag):
        self.canvas.itemconfig(self._t(tag), fill=color)

    def recolor_outline(self, color, tag):
        self.canvas.itemconfig(self._t(tag), outline=color)

    def rewrite_text(self, text, tag):
        self.canvas.itemconfig(self._t(tag), text=text)

    def update_fun(self, fun, sec):
        self.canvas.after(sec, fun)

    def show(self, tag):
        self.canvas.itemconfig(self._t(tag), state='normal')

    def hide(self, tag):
        self.canvas.itemconfig(self._t(tag), state='hidden')

    def move_to_coord(self, tag, new_x1, new_y1, new_x2, new_y2):
        self.canvas.coords(self._t(tag), new_x1, new_y1, new_x2, new_y2)

    def move_to_coord2(self, tag, new_x1, new_y1):
        self.canvas.coords(self._t(tag), new_x1, new_y1)

    def move(self, tag, dx, dy):
        self.canvas.move(self._t(tag), dx, dy)

    def get_bbox(self, tag):
        return self.canvas.bbox(self._t(tag))