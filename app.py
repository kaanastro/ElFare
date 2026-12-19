#!/usr/bin/env python3
"""ElFare — a local, single-hand mouse for GNOME/X11."""
import argparse
from pathlib import Path
import signal
import time
import traceback

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, GLib

from gestures import classify
from pointer import Controller, XPointer
from vision import Stream
from visuals import Preview, icon

ROOT = Path(__file__).resolve().parent


def styled(widget, name):
    widget.get_style_context().add_class(name)
    return widget


def label(s, style):
    return styled(Gtk.Label(label=s, xalign=0), style)


def box(vertical=False, gap=0):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=gap)


def add(parent, item, grow=False):
    parent.pack_start(item, grow, grow, 0)
    return item


def set_class(widget, name, enabled):
    style = widget.get_style_context()
    if enabled:
        style.add_class(name)
    else:
        style.remove_class(name)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, index):
        super().__init__(application=app, title="ElFare")
        self.index = index
        self.stream = None
        self.ready = False
        self.closing = False
        self.last_toggle = -10.
        self.activated_at = 0.
        self.pointer_error = ""
        try:
            ptr = XPointer()
        except (OSError, RuntimeError) as e:
            ptr = None
            self.pointer_error = str(e)
        self.ctrl = Controller(ptr)
        self.set_default_size(1040, 690)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_from_file(str(ROOT / "elfare.svg"))
        self.connect("destroy", self.shutdown)
        self.connect("key-press-event", self.keyboard)
        self.build()
        self.start()
        self.timer = GLib.timeout_add(12, self.tick)

    def build(self):
        styled(self, "elfare")
        layout = box(True, 20)
        layout.set_margin_start(26)
        layout.set_margin_end(26)
        layout.set_margin_top(21)
        layout.set_margin_bottom(24)
        self.add(layout)
        top = add(layout, box(gap=12))
        add(top, icon("brand", 39))
        add(top, label("ElFare", "brand"))
        add(top, label("Yerel el takibi", "sub"), True)
        self.fixed = add(top, Gtk.CheckButton(label="Sabit kare hızı"))
        self.fixed.set_active(True)
        self.fixed.set_tooltip_text("30 FPS hedefler. Görüntü karanlıksa kapatıp daha fazla ışık almayı dene.")
        self.fixed.connect("toggled", self.update_fps)
        self.power = add(top, Gtk.Button(label="Kamerayı kapat"))
        self.power.connect("clicked", self.power_clicked)
        body = add(layout, box(gap=25), True)
        left = add(body, box(True, 12), True)
        ratio = add(left, Gtk.AspectFrame(xalign=.5, yalign=.5, ratio=4/3, obey_child=False), True)
        ratio.set_shadow_type(Gtk.ShadowType.NONE)
        self.preview = Preview(self.ctrl)
        ratio.add(self.preview)
        tuning = add(left, box(gap=26))
        self.speed = self.slider(add(tuning, box(True, 4), True), "İmleç hızı", 0.4, 2., 1., .1,
                                 lambda n: f"{n:.1f}×".replace(".", ","))
        self.threshold = self.slider(add(tuning, box(True, 4), True), "Bükme hassasiyeti", .34, .62, .48, .02,
                                     lambda n: f"%{round((n-.34)/.28*100)}")
        tuning.set_homogeneous(True)
        self.threshold.set_tooltip_text("Daha küçük bir parmak hareketinin sayılması için artır.")
        foot = add(left, box(True, 3))
        foot.set_size_request(-1, 50)
        foot.set_valign(Gtk.Align.CENTER)
        self.mode = add(foot, label("", "hot"))
        self.hint = add(foot, label("", "tip"))
        self.hint.set_line_wrap(True)
        self.hint.set_max_width_chars(56)
        right = add(body, box(True, 5))
        right.set_size_request(319, -1)
        add(right, label("HAREKETLER", "caption"))
        self.rows = {}
        for key, title, hint in (
            ("move", "İmleci taşı", "Beş parmağını açıp elini\nhareket ettir."),
            ("drag", "Tut ve sürükle", "Başparmak ve işaret parmağının\nuçlarını birleştir. Ayırınca bırakır."),
            ("click", "Sol tık", "İşaret parmağını hızla iki kez\nöne büküp düzelt."),
            ("right", "Sağ tık", "Sadece başparmağını yukarı\nkaldırıp 0,4 saniye sabit tut."),
            ("scroll", "Sayfayı kaydır", "Dört parmak açık, başparmak\niçeride. Elini yukarı veya aşağı taşı."),
            ("pause", "Duraklat / devam et", "Yumruğunu 1 saniye sabit tut.\nDevam etmek için açıp tekrarla.")):
            row = add(right, styled(box(gap=12), "row"), True)
            self.rows[key] = row
            add(row, icon(key, 40))
            lines = add(row, box(True, 2), True)
            lines.set_valign(Gtk.Align.CENTER)
            add(lines, label(title, "title"))
            add(lines, label(hint, "tip"))
        self.enable = add(right, styled(Gtk.Button(), "primary"))
        self.enable.set_margin_top(8)
        self.enable.connect("clicked", self.toggle)
        self.selection = None

    def slider(self, parent, title, lo, hi, initial, step, format_value):
        line = add(parent, box(gap=10))
        add(line, label(title, "title"), True)
        val = add(line, label(format_value(initial), "value"))
        slider = add(parent, Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step))
        slider.set_value(initial)
        slider.set_draw_value(False)
        slider.connect("value-changed", lambda x: val.set_text(format_value(x.get_value())))
        return slider

    def update_fps(self, widget):
        if self.stream:
            self.stream.fixed_fps = widget.get_active()

    def start(self):
        if self.stream and self.stream.is_alive():
            return
        self.stream = Stream(self.index)
        self.stream.fixed_fps = self.fixed.get_active()
        self.stream.start()
        self.preview.clear("Kamera başlatılıyor…")
        self.power.set_label("Kamerayı kapat")
        self.power.set_sensitive(True)
        self.fixed.set_sensitive(False)
        self.started = self.last_hand = time.monotonic()
        self.ready = False
        self.refresh()

    def stop(self, message="Kamera kapalı", reason=""):
        self.ctrl.switch()
        self.ready = False
        self.stream.stop.set()
        self.preview.clear(message)
        self.power.set_label("Kamerayı aç")
        self.power.set_sensitive(not self.stream.is_alive())
        self.fixed.set_sensitive(False)
        self.highlight(None)
        self.refresh(reason)

    def power_clicked(self, *_):
        if self.stream.stop.is_set():
            self.start()
        else:
            self.stop()

    def refresh(self, note=""):
        active = self.ctrl.live
        self.enable.set_label("Durdur     Esc" if active else "Fareyi etkinleştir     F8")
        self.enable.set_sensitive(bool(self.ctrl.pointer and self.ready))
        set_class(self.enable, "stop", active)
        if self.stream.stop.is_set():
            self.mode.set_text("Fare kontrolü kapalı")
            default = "Yeniden denemek için kamerayı aç."
        elif self.ctrl.paused:
            self.mode.set_text("Kontrol duraklatıldı" if active else "Deneme duraklatıldı")
            default = "Elini aç. Devam etmek için yeniden 1 saniye yumruk yap."
        elif active:
            self.mode.set_text("Masaüstü kontrolü açık")
            default = "Başka bir penceredeyken de Esc ile durdurabilirsin."
        else:
            self.mode.set_text("Deneme modu")
            default = "Beyaz imleçle hareketleri dene. Masaüstü faren etkilenmez."
        self.hint.set_text(note or self.pointer_error or default)

    def keyboard(self, _widget, event):
        if event.keyval == Gdk.KEY_F8:
            if time.monotonic()-self.last_toggle > .45:
                self.toggle()
            return True
        if event.keyval == Gdk.KEY_Escape and self.ctrl.live:
            self.toggle()
            return True
        return False

    def toggle(self, *_):
        if not self.ready or not self.ctrl.pointer:
            return
        self.activated_at = self.last_toggle = time.monotonic()
        self.ctrl.switch(not self.ctrl.live)
        self.refresh()
        self.highlight(None)
        self.preview.queue_draw()

    def highlight(self, key):
        if self.selection == key:
            return
        self.selection = key
        for row_key, row in self.rows.items():
            set_class(row, "selected", row_key == key)
            row.queue_draw()

    def tick(self):
        if self.closing:
            return False
        try:
            self._tick()
        except Exception as exc:
            traceback.print_exc()
            self.stop("Kontrol durdu", str(exc) if isinstance(exc, RuntimeError)
                      else "Beklenmeyen bir hata oluştu. Kamerayı yeniden aç.")
        return True

    def _tick(self):
        s = self.stream
        if s.stop.is_set():
            if not s.is_alive() and not self.power.get_sensitive():
                self.power.set_sensitive(True)
            return
        if s.error:
            self.stop("Kamera kullanılamıyor", s.error)
            return
        now = time.monotonic()
        reason = self.ctrl.check(now)
        if reason:
            self.refresh("Kamera gecikti. Fare kontrolü durdu." if reason == "timeout" else "")
            self.highlight(None)
            self.preview.queue_draw()
        if now-self.last_hand > 180:
            self.stop("Kamera uykuya alındı", "Üç dakika el algılanmadığı için kamera kapandı.")
            return
        frame = s.read()
        if frame is None or now-frame.at > .23 or frame.at < self.activated_at:
            if now-self.started > 8:
                self.stop("Görüntü alınamıyor", "Kamerayı kontrol edip yeniden aç.")
            return
        self.started = now
        if not self.ready:
            self.ready = True
            self.fixed.set_sensitive(s.can_adjust)
            self.refresh()
        self.ctrl.speed = self.speed.get_value()
        h, w = frame.rgb.shape[:2]
        pose = classify(frame.points, w/h, self.threshold.get_value())
        if pose:
            self.last_hand = now
        action = self.ctrl.feed(pose, frame.at)
        if action.pause:
            self.refresh()
        state = self.ctrl.status(now)
        key = {"first": "click", "second": "click", "release": "drag",
               "up": "scroll", "down": "scroll", "resumed": "pause",
               "paused": "pause"}.get(state, state.removeprefix("ready_").removesuffix("_done"))
        self.highlight(key if key in self.rows else None)
        self.preview.update(frame, frame.points if pose else ())

    def shutdown(self, *_):
        if self.closing:
            return
        self.closing = True
        GLib.source_remove(self.timer)
        self.stream.stop.set()
        try:
            if self.ctrl.pointer:
                self.ctrl.pointer.close()
        finally:
            self.stream.join(timeout=2.)


class ElFare(Gtk.Application):
    def __init__(self, index):
        super().__init__(application_id='local.elfare.GestureMouse')
        self.index = index
        self.window = None

    def do_activate(self):
        if not self.window:
            Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', True)
            css = Gtk.CssProvider()
            css.load_from_path(str(ROOT / "style.css"))
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.window = Window(self, self.index)
            self.window.show_all()
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, self.window.destroy)
        self.window.present()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ElFare • Yerel el takibi")
    parser.add_argument("--kamera", type=int, default=0, help="Kamera numarası (varsayılan 0)")
    args = parser.parse_args()
    raise SystemExit(ElFare(args.kamera).run([]))
