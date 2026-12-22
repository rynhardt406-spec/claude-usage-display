#!/usr/bin/env python3
"""A small borderless always-on-top window showing the usage page. The page says how big to be."""
import json
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, Gtk, WebKit2

URL, MARGIN = "http://localhost:8787/", 12


class Widget(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Claude usage", decorated=False,
                         skip_taskbar_hint=True, skip_pager_hint=True, app_paintable=True)
        self.size, self.expanded, self.up, self.right = None, False, True, False
        self.set_keep_above(True)
        self.stick()
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)  # lets the rounded corners be see-through
        manager = WebKit2.UserContentManager()
        manager.connect("script-message-received::widget", self.on_message)
        manager.register_script_message_handler("widget")
        self.view = WebKit2.WebView(user_content_manager=manager)
        self.view.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        self.view.connect("context-menu", lambda *_: True)
        # Handled here, not in the page: a window drag eats the button release WebKit waits for.
        self.press = None
        self.view.connect("button-press-event", self.on_press)
        self.view.connect("motion-notify-event", self.on_motion)
        self.view.connect("button-release-event", self.on_release)
        self.view.load_uri(URL)
        self.add(self.view)
        self.view.show()

    def on_message(self, _, result):
        msg = json.loads(result.get_js_value().to_string())
        if msg["type"] == "size":
            self.fit(msg["w"], msg["h"], msg["expanded"])
        elif msg["type"] == "close":
            self.hide()
            self.get_application().quit()

    def on_press(self, _, event):
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.press = (event.x_root, event.y_root)
        return True

    def on_motion(self, _, event):
        if not self.press:
            return False
        x, y = self.press
        if abs(event.x_root - x) + abs(event.y_root - y) > 5:
            self.press = None
            self.begin_move_drag(1, int(x), int(y), event.time)
        return True

    def on_release(self, _, event):
        if event.button == 1 and self.press:
            self.press = None
            self.view.evaluate_javascript(
                f"document.elementFromPoint({event.x}, {event.y})?.click()", -1, None, None, None, None)
        return True

    def fit(self, w, h, expanded):
        display = self.get_display()
        if self.size is None:  # first size: bottom-left of the primary monitor
            area = (display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
            x, y = area.x + MARGIN, area.y + area.height - h - MARGIN
        else:
            (x, y), (old_w, old_h) = self.get_position(), self.size
            area = display.get_monitor_at_point(x + old_w // 2, y + old_h // 2).get_workarea()
            if expanded and not self.expanded:  # grow away from the nearest screen edges
                self.up = y + old_h / 2 > area.y + area.height / 2
                self.right = x + old_w / 2 > area.x + area.width / 2
            x += old_w - w if self.right else 0
            y += old_h - h if self.up else 0
        self.size, self.expanded = (w, h), expanded
        # Pin the exact size. (resizable=False wouldn't shrink: WebKit asks for its current size.)
        hints = Gdk.Geometry()
        hints.min_width = hints.max_width = w
        hints.min_height = hints.max_height = h
        flags = Gdk.WindowHints.MIN_SIZE | Gdk.WindowHints.MAX_SIZE
        self.set_geometry_hints(None, hints, flags)
        self.resize(w, h)
        if self.get_visible():  # in one step, or the window manager keeps the old size on screen
            self.get_window().set_geometry_hints(hints, flags)  # GTK would send these too late
            self.get_window().move_resize(x, y, w, h)
        else:
            self.move(x, y)
            self.show()


def activate(app):
    windows = app.get_windows()
    if windows:
        windows[0].present()
    else:
        app.window = Widget(app)


app = Gtk.Application(application_id="local.claude.usage")
app.connect("activate", activate)
app.run()
