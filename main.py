import json
import math
import os
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_BIDI = True
except Exception:
    HAS_BIDI = False

try:
    from hijridate import Gregorian
    HAS_HIJRI = True
except Exception:
    HAS_HIJRI = False

try:
    from plyer import notification as plyer_notification
    HAS_PLYER_NOTIF = True
except Exception:
    plyer_notification = None
    HAS_PLYER_NOTIF = False

try:
    from plyer import gps as plyer_gps
    HAS_PLYER_GPS = True
except Exception:
    plyer_gps = None
    HAS_PLYER_GPS = False

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, PopMatrix, PushMatrix, Rectangle, Rotate, RoundedRectangle, Scale, Triangle
from kivy.metrics import dp
from kivy.storage.jsonstore import JsonStore
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.widget import Widget

try:
    from qibla import Compass
    HAS_COMPASS = True
except Exception:
    Compass = None
    HAS_COMPASS = False

SYRIA_TZ = timezone(timedelta(hours=3))
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
ICONS_DIR = os.path.join(BASE_DIR, "assets", "icons")
ADHAN_DIR = os.path.join(BASE_DIR, "assets", "adhan")

_FONT_CANDIDATES = [
    os.path.join(BASE_DIR, "font.ttf"),
    os.path.join(BASE_DIR, "assets", "font.ttf"),
    "/system/fonts/NotoNaskhArabic-Regular.ttf",
    "/system/fonts/DroidSansArabic.ttf",
    "Roboto",
]
FONT = next((p for p in _FONT_CANDIDATES if p == "Roboto" or os.path.exists(p)), "Roboto")

CREDIT_TEXT = "اعداد وبرمجة الأستاذ خالد عبد المعين النجار"

BG_CREAM = (0.945, 0.929, 0.902, 1)
BURGUNDY_TOP = (0.215, 0.055, 0.110, 1)
BURGUNDY_MED = (0.285, 0.082, 0.145, 1)
BURGUNDY_PILL = (0.195, 0.062, 0.115, 1)
BURGUNDY_ACTIVE = (0.360, 0.105, 0.175, 1)
GOLD = (0.922, 0.753, 0.400, 1)
GOLD_DARK = (0.647, 0.494, 0.243, 1)
TEXT_LIGHT = (0.985, 0.968, 0.935, 1)
TEXT_GOLD = (0.950, 0.810, 0.480, 1)

DEFAULT_MUEZZINS = {
    "makkah": "أذان مكة المكرمة",
    "madinah": "أذان المدينة المنورة",
    "damascus": "أذان دمشق",
    "egypt": "أذان مصر",
    "chime": "تنبيه هادئ",
}
MUEZZINS = dict(DEFAULT_MUEZZINS)

CITIES = {
    "دمشق": (33.5138, 36.2765),
    "ريف دمشق": (33.5167, 36.3000),
    "حمص": (34.7324, 36.7137),
    "حماة": (35.1318, 36.7578),
    "حلب": (36.2021, 37.1343),
    "اللاذقية": (35.5167, 35.7833),
    "طرطوس": (34.8890, 35.8866),
    "إدلب": (35.9306, 36.6339),
    "درعا": (32.6189, 36.1021),
    "السويداء": (32.7089, 36.5695),
    "القنيطرة": (33.1264, 35.8246),
    "دير الزور": (35.3333, 40.1500),
    "الرقة": (35.9500, 39.0167),
    "الحسكة": (36.5024, 40.7477),
}

PRAYER_ORDER = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
COUNTDOWN_PRAYERS = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]
PRAYER_NAMES_AR = {
    "Fajr": "الفجر",
    "Sunrise": "الشروق",
    "Dhuhr": "الظهر",
    "Asr": "العصر",
    "Maghrib": "المغرب",
    "Isha": "العشاء",
}
AR_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
AR_MONTHS_GREG = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]


def ar(text: str) -> str:
    if not text:
        return ""
    s = str(text)
    s = s.replace("(", "-").replace(")", "-").replace("|", "-").replace("/", "-").replace("•", "-")
    s = "".join(ch for ch in s if ord(ch) != 0xFFFD)
    if not any(ord(ch) > 127 for ch in s):
        return s
    if HAS_BIDI:
        try:
            return get_display(arabic_reshaper.reshape(s))
        except Exception:
            return s
    return s


def format_hm(total_min: int, use_12h: bool = False) -> str:
    m = total_min % 1440
    h24 = m // 60
    mm = m % 60
    if not use_12h:
        return f"{h24:02d}:{mm:02d}"
    suffix = "ص" if h24 < 12 else "م"
    h12 = h24 % 12 or 12
    return f"{h12}:{mm:02d} {suffix}"


def _clean_track_display_name(fname: str) -> str:
    stem, _ext = os.path.splitext(fname)
    stem_low = stem.lower().strip()
    if stem_low in DEFAULT_MUEZZINS:
        return DEFAULT_MUEZZINS[stem_low]
    cleaned = stem.replace("_", " ").replace("-", " ").strip()
    # Keep safe ASCII/digit label to avoid RTL/bidi boxes on arbitrary audio filenames
    ascii_only = "".join(ch for ch in cleaned if ch.isalnum() or ch in " .").strip()
    return ascii_only if ascii_only else "adhan audio"


def discover_adhan_tracks() -> dict:
    """Scan assets/adhan (and assets root) for all audio tracks so every file appears in the dropdown."""
    tracks = {}
    search_dirs = [ADHAN_DIR, os.path.join(BASE_DIR, "assets")]
    exts = (".mp3", ".ogg", ".wav")
    for sdir in search_dirs:
        if not os.path.isdir(sdir):
            continue
        for fname in sorted(os.listdir(sdir)):
            low = fname.lower()
            if not low.endswith(exts):
                continue
            full_path = os.path.join(sdir, fname)
            stem = os.path.splitext(fname)[0]
            key = f"file:{fname}"
            label = _clean_track_display_name(fname)
            # Ensure unique label if two files share the same stem
            if any(lbl == label for lbl, _ in tracks.values()):
                label = f"{stem} ({low.lstrip('.')})"
            if not any(existing_path.endswith(os.sep + fname) or existing_path.endswith("/" + fname) for _, existing_path in tracks.values() if existing_path):
                tracks[key] = (label, full_path)
    for k, lbl in DEFAULT_MUEZZINS.items():
        if not any(os.path.splitext(os.path.basename(p))[0].lower() == k for _, p in tracks.values()):
            tracks[f"default:{k}"] = (lbl, "")
    return tracks


def find_muezzin_audio(key: str) -> str:
    tracks = discover_adhan_tracks()
    if key in tracks and tracks[key][1] and os.path.exists(tracks[key][1]):
        return tracks[key][1]
    # Legacy key support (e.g. "makkah" saved in older prayer_prefs.json)
    stem_target = key.split(":", 1)[-1].lower()
    for _, path in tracks.values():
        if path and os.path.splitext(os.path.basename(path))[0].lower() == stem_target:
            return path
    return ""


def icon_path(name: str) -> str:
    p = os.path.join(ICONS_DIR, f"{name}.png")
    return p if os.path.exists(p) else ""


def _hours_angle(altitude_deg: float, lat_deg: float, decl_rad: float) -> float:
    phi = math.radians(lat_deg)
    cos_h = (math.sin(math.radians(altitude_deg)) - math.sin(phi) * math.sin(decl_rad)) / (math.cos(phi) * math.cos(decl_rad))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_h)))) / 15.0


def prayer_times_minutes(day_dt: datetime, lat: float, lng: float, tz_offset_hours: float = 3.0, offset_min: int = 0):
    d = day_dt.date()
    n = (datetime(d.year, d.month, d.day) - datetime(2000, 1, 1)).days
    g = math.radians((357.529 + 0.98560028 * n) % 360.0)
    q = (280.459 + 0.98564736 * n) % 360.0
    L = math.radians(q + 1.915 * math.sin(g) + 0.020 * math.sin(2.0 * g))
    e = math.radians(23.439 - 0.00000036 * n)
    ra = math.degrees(math.atan2(math.cos(e) * math.sin(L), math.cos(L))) / 15.0
    decl = math.asin(math.sin(e) * math.sin(L))
    eqt = ((q / 15.0 - ra) % 24.0)
    if eqt > 12.0:
        eqt -= 24.0
    noon = 12.0 + tz_offset_hours - (lng / 15.0) - eqt
    phi = math.radians(lat)
    asr_alt = math.degrees(math.atan(1.0 / (1.0 + math.tan(abs(phi - decl)))))
    raw = {
        "Fajr": noon - _hours_angle(-18.0, lat, decl),
        "Sunrise": noon - _hours_angle(-0.833, lat, decl),
        "Dhuhr": noon + (2.0 / 60.0),
        "Asr": noon + _hours_angle(asr_alt, lat, decl),
        "Maghrib": noon + _hours_angle(-0.833, lat, decl),
        "Isha": noon + _hours_angle(-0.833, lat, decl) + 1.5,
    }
    minutes_map, display_map = {}, {}
    for k, val in raw.items():
        total_min = (int(round((val % 24.0) * 60.0)) + offset_min) % 1440
        minutes_map[k] = total_min
        display_map[k] = f"{total_min // 60:02d}:{total_min % 60:02d}"
    imsak_min = (minutes_map["Fajr"] - 10) % 1440
    display_map["Imsak"] = f"{imsak_min // 60:02d}:{imsak_min % 60:02d}"
    return minutes_map, display_map


def hijri_date_str(now_dt: datetime):
    if HAS_HIJRI:
        try:
            h = Gregorian(now_dt.year, now_dt.month, now_dt.day).to_hijri()
            months = [
                "محرم", "صفر", "ربيع الأول", "ربيع الآخر",
                "جمادى الأولى", "جمادى الآخرة", "رجب", "شعبان",
                "رمضان", "شوال", "ذو القعدة", "ذو الحجة",
            ]
            return f"{h.day} {months[h.month - 1]} {h.year}", h.month == 9
        except Exception:
            pass
    return now_dt.strftime("%Y/%m/%d"), False


class HeroBanner(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *args):
        self.canvas.before.clear()
        x, y, w, h = self.x, self.y, self.width, self.height
        if w <= 0 or h <= 0:
            return
        arch_h = dp(24)
        cx, cy = x + w * 0.5, y + h * 0.44
        r = min(w * 0.22, h * 0.26)
        with self.canvas.before:
            Color(*BURGUNDY_TOP)
            Rectangle(pos=(x, y + arch_h * 0.45), size=(w, max(0, h - arch_h * 0.45)))
            Color(*BG_CREAM)
            Rectangle(pos=(x, y), size=(w, arch_h * 0.55))
            Color(*GOLD_DARK)
            Line(points=[x, y + arch_h * 0.55, cx - dp(54), y + arch_h * 0.55, cx, y + arch_h * 1.05, cx + dp(54), y + arch_h * 0.55, x + w, y + arch_h * 0.55], width=1.6)
            Color(*BURGUNDY_TOP)
            Triangle(points=[cx - dp(54), y + arch_h * 0.55, cx + dp(54), y + arch_h * 0.55, cx, y + arch_h * 1.05])
            if r > dp(22):
                Color(*BURGUNDY_MED)
                Ellipse(pos=(cx - r * 1.08, cy - r * 1.08), size=(r * 2.16, r * 2.16))
                Color(*GOLD)
                Line(circle=(cx, cy, r * 1.08), width=2.0)
                Color(*BURGUNDY_TOP)
                Ellipse(pos=(cx - r * 0.94, cy - r * 0.94), size=(r * 1.88, r * 1.88))


class PrayerPillRow(BoxLayout):
    def __init__(self, fill_color=BURGUNDY_PILL, border_color=GOLD_DARK, **kwargs):
        super().__init__(orientation="horizontal", padding=[dp(12), dp(5)], spacing=dp(8), **kwargs)
        self._fill = fill_color
        self._border = border_color
        self.bind(pos=self._redraw, size=self._redraw)

    def set_colors(self, fill_color=None, border_color=None):
        if fill_color is not None:
            self._fill = fill_color
        if border_color is not None:
            self._border = border_color
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        rad = min(self.height * 0.48, dp(26))
        with self.canvas.before:
            Color(*self._fill)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[rad])
            Color(*self._border)
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, rad), width=1.5)


class CircleIconButton(Button):
    def __init__(self, icon_name="", active=False, label_text="", **kwargs):
        super().__init__(text=label_text, **kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self._active = active
        self._icon_name = icon_name
        self._img = Image(allow_stretch=True, keep_ratio=True, size_hint=(None, None), opacity=0)
        self.add_widget(self._img)
        self.set_icon(icon_name)
        self.bind(pos=self._redraw, size=self._redraw, state=self._redraw)

    def set_icon(self, icon_name: str):
        self._icon_name = icon_name
        p = icon_path(icon_name) if icon_name else ""
        if p and not self.text:
            self._img.source = p
            self._img.opacity = 1
        else:
            self._img.opacity = 0
        self._redraw()

    def set_active(self, active: bool):
        self._active = active
        self._redraw()

    def _draw_vector_icon(self, cx, cy, r):
        Color(*GOLD)
        if self._icon_name in ("bell", "bell_mute"):
            Ellipse(pos=(cx - r * 0.42, cy - r * 0.25), size=(r * 0.84, r * 0.72))
            Rectangle(pos=(cx - r * 0.52, cy - r * 0.28), size=(r * 1.04, r * 0.16))
            Ellipse(pos=(cx - r * 0.14, cy + r * 0.46), size=(r * 0.28, r * 0.22))
            if self._icon_name == "bell_mute":
                Color(0.95, 0.35, 0.35, 1)
                Line(points=[cx - r * 0.58, cy - r * 0.58, cx + r * 0.58, cy + r * 0.58], width=2.4)
        elif self._icon_name == "mosque":
            Ellipse(pos=(cx - r * 0.45, cy - r * 0.35), size=(r * 0.90, r * 0.70))
            Rectangle(pos=(cx - r * 0.55, cy - r * 0.55), size=(r * 1.10, r * 0.24))
            Line(points=[cx, cy + r * 0.35, cx, cy + r * 0.70], width=2.0)
        elif self._icon_name == "sunrise":
            Line(circle=(cx, cy - r * 0.12, r * 0.36), width=2.2)
            Line(points=[cx - r * 0.65, cy - r * 0.14, cx + r * 0.65, cy - r * 0.14], width=2.2)
            Line(points=[cx, cy + r * 0.34, cx, cy + r * 0.66], width=2.0)
        elif self._icon_name == "compass":
            Line(circle=(cx, cy, r * 0.62), width=2.0)
            Triangle(points=[cx, cy + r * 0.48, cx - r * 0.16, cy - r * 0.10, cx + r * 0.16, cy - r * 0.10])
        elif self._icon_name == "sync":
            Line(circle=(cx, cy, r * 0.52), width=2.0)
            Triangle(points=[cx + r * 0.48, cy + r * 0.18, cx + r * 0.22, cy + r * 0.45, cx + r * 0.68, cy + r * 0.45])
        elif self._icon_name == "gear":
            Line(circle=(cx, cy, r * 0.46), width=2.6)
            Ellipse(pos=(cx - r * 0.16, cy - r * 0.16), size=(r * 0.32, r * 0.32))
        elif self._icon_name == "gps":
            Line(circle=(cx, cy, r * 0.44), width=2.0)
            Ellipse(pos=(cx - r * 0.14, cy - r * 0.14), size=(r * 0.28, r * 0.28))
        elif self._icon_name == "quran":
            # Open Quran book silhouette in gold
            Line(points=[cx, cy - r * 0.44, cx, cy + r * 0.44], width=2.0)
            Line(points=[cx - r * 0.58, cy - r * 0.36, cx - r * 0.08, cy - r * 0.44, cx - r * 0.08, cy + r * 0.44, cx - r * 0.58, cy + r * 0.52, cx - r * 0.58, cy - r * 0.36], width=1.8)
            Line(points=[cx + r * 0.58, cy - r * 0.36, cx + r * 0.08, cy - r * 0.44, cx + r * 0.08, cy + r * 0.44, cx + r * 0.58, cy + r * 0.52, cx + r * 0.58, cy - r * 0.36], width=1.8)

    def _redraw(self, *args):
        self.canvas.before.clear()
        cx, cy = self.center
        r = min(self.width, self.height) * 0.48
        if r <= 0:
            return
        with self.canvas.before:
            Color(*GOLD_DARK)
            Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))
            Color(*(BURGUNDY_ACTIVE if self._active else BURGUNDY_PILL))
            Ellipse(pos=(cx - r * 0.88, cy - r * 0.88), size=(r * 1.76, r * 1.76))
            Color(*GOLD)
            Line(circle=(cx, cy, r * 0.88), width=1.5)
            if self._icon_name and not self.text and self._img.opacity == 0:
                self._draw_vector_icon(cx, cy, r)
        if self._img.opacity:
            side = r * 1.15
            self._img.size = (side, side)
            self._img.center = self.center


class SyriaOption(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = FONT
        self.font_size = "15sp"
        self.background_normal = ""
        self.background_color = BURGUNDY_PILL
        self.color = TEXT_GOLD
        self.height = dp(48)
        self.padding = [dp(12), dp(6)]


class FallbackCompass(Widget):
    def __init__(self, lat=34.7324, lng=36.7137, **kwargs):
        super().__init__(**kwargs)
        self.lat, self.lng = lat, lng
        self.qibla_deg = self._bearing(lat, lng)
        self.manual_offset = 0.0
        self.aligned = False
        self.bind(pos=self._draw, size=self._draw)

    @staticmethod
    def _bearing(lat, lng):
        a, b = math.radians(lat), math.radians(21.4225)
        d = math.radians(39.8262 - lng)
        y = math.sin(d) * math.cos(b)
        x = math.cos(a) * math.sin(b) - math.sin(a) * math.cos(b) * math.cos(d)
        return math.degrees(math.atan2(y, x)) % 360.0

    def set_location(self, lat, lng):
        self.lat, self.lng = lat, lng
        self.qibla_deg = self._bearing(lat, lng)
        self._draw()

    def rotate_manual(self, delta_deg: float):
        self.manual_offset = (self.manual_offset + delta_deg) % 360.0
        self._draw()

    def _draw(self, *args):
        self.canvas.clear()
        cx, cy = self.center
        r = min(self.width, self.height) * 0.36
        if r <= 0:
            return
        angle = (self.qibla_deg + self.manual_offset) % 360.0
        with self.canvas:
            Color(*GOLD_DARK)
            Line(circle=(cx, cy, r), width=2.4)
            Color(*GOLD)
            PushMatrix()
            Rotate(angle=-angle, origin=(cx, cy))
            Line(points=[cx, cy - r * 0.58, cx, cy + r * 0.62], width=4.0)
            Triangle(points=[cx, cy + r * 0.85, cx - r * 0.13, cy + r * 0.46, cx + r * 0.13, cy + r * 0.46])
            PopMatrix()


class QuranBookCover(FloatLayout):
    """Interactive Quran cover that opens like a book with spine, gold frame, and page-reveal animation."""
    def __init__(self, on_open_done=None, **kwargs):
        super().__init__(**kwargs)
        self._on_open_done = on_open_done
        self._opened = False
        self.size_hint = (1, 1)

        with self.canvas.before:
            # Cream pages edge behind cover
            Color(0.96, 0.93, 0.87, 1)
            self._pages_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            # Deep burgundy leather cover
            Color(0.18, 0.035, 0.085, 1)
            self._cover_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            # Gold double border
            Color(*GOLD)
            self._outer_line = Line(rounded_rectangle=(self.x + dp(10), self.y + dp(10), max(1, self.width - dp(20)), max(1, self.height - dp(20)), dp(10)), width=2.0)
            Color(*GOLD_DARK)
            self._inner_line = Line(rounded_rectangle=(self.x + dp(18), self.y + dp(18), max(1, self.width - dp(36)), max(1, self.height - dp(36)), dp(8)), width=1.2)
            # Book spine on the right side (Arabic reading direction)
            Color(0.11, 0.018, 0.050, 1)
            self._spine_rect = Rectangle(pos=(self.right - dp(28), self.y), size=(dp(28), self.height))
            Color(*GOLD)
            self._spine_line = Line(points=[self.right - dp(28), self.y + dp(6), self.right - dp(28), self.top - dp(6)], width=1.6)

        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

        center_box = BoxLayout(
            orientation="vertical",
            spacing=dp(10),
            size_hint=(0.82, 0.62),
            pos_hint={"center_x": 0.5, "center_y": 0.52},
        )
        self.ornament_lbl = Label(
            text=ar("بسم الله الرحمن الرحيم"),
            font_name=FONT, font_size="18sp", bold=True, color=TEXT_GOLD, size_hint_y=None, height=dp(36),
        )
        self.title_lbl = Label(
            text=ar("القرآن الكريم"),
            font_name=FONT, font_size="30sp", bold=True, color=TEXT_LIGHT, size_hint_y=None, height=dp(58),
        )
        self.sub_lbl = Label(
            text=ar("مصحف القراءة السريعة"),
            font_name=FONT, font_size="14sp", color=TEXT_GOLD, size_hint_y=None, height=dp(28),
        )
        self.open_btn = Button(
            text=ar("افتح المصحف"),
            font_name=FONT, font_size="16sp", bold=True,
            background_normal="", background_color=BURGUNDY_ACTIVE, color=TEXT_GOLD,
            size_hint=(None, None), size=(dp(180), dp(48)),
            pos_hint={"center_x": 0.5},
        )
        self.open_btn.bind(on_press=lambda *_: self.open_book())

        center_box.add_widget(Widget(size_hint_y=0.15))
        center_box.add_widget(self.ornament_lbl)
        center_box.add_widget(self.title_lbl)
        center_box.add_widget(self.sub_lbl)
        center_box.add_widget(self.open_btn)
        center_box.add_widget(Widget(size_hint_y=0.15))
        self.add_widget(center_box)

    def _sync_canvas(self, *args):
        x, y, w, h = self.x, self.y, self.width, self.height
        if w <= 0 or h <= 0:
            return
        self._pages_rect.pos = (x + dp(6), y)
        self._pages_rect.size = (max(1, w - dp(6)), h)
        self._cover_rect.pos = (x, y)
        self._cover_rect.size = (max(1, w - dp(6)), h)
        self._outer_line.rounded_rectangle = (x + dp(10), y + dp(10), max(1, w - dp(20)), max(1, h - dp(20)), dp(10))
        self._inner_line.rounded_rectangle = (x + dp(18), y + dp(18), max(1, w - dp(36)), max(1, h - dp(36)), dp(8))
        self._spine_rect.pos = (x + w - dp(28), y)
        self._spine_rect.size = (dp(28), h)
        self._spine_line.points = [x + w - dp(28), y + dp(6), x + w - dp(28), y + h - dp(6)]

    def open_book(self):
        if self._opened:
            return
        self._opened = True
        anim = Animation(pos_hint={"x": 1.05, "y": 0}, opacity=0.0, d=0.48, t="out_cubic")
        anim.bind(on_complete=lambda *_: self._finish_open())
        anim.start(self)

    def _finish_open(self):
        if callable(self._on_open_done):
            self._on_open_done()

    def reset_cover(self):
        self._opened = False
        self.pos_hint = {"x": 0, "y": 0}
        self.opacity = 1.0

class SplashOverlay(FloatLayout):
    def __init__(self, splash_path: str, on_done=None, **kwargs):
        super().__init__(**kwargs)
        self._on_done = on_done
        self.size_hint = (1, 1)
        self.pos_hint = {"x": 0, "y": 0}
        with self.canvas.before:
            Color(0.14, 0.025, 0.065, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        self.logo_wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint=(1, 1))
        self.logo_img = Image(
            source=splash_path if (splash_path and os.path.exists(splash_path)) else "",
            allow_stretch=True,
            keep_ratio=True,
            size_hint=(0.76, 0.56),
            opacity=0.0,
        )
        # Scale animation via canvas PushMatrix/Scale around center
        with self.logo_img.canvas.before:
            PushMatrix()
            self._scale = Scale(0.72, 0.72, 1)
        with self.logo_img.canvas.after:
            PopMatrix()
        self.logo_img.bind(pos=self._update_scale_origin, size=self._update_scale_origin)
        self.logo_wrap.add_widget(self.logo_img)
        self.add_widget(self.logo_wrap)

        label_box = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            height=dp(72),
            pos_hint={"x": 0, "y": 0.07},
            padding=[dp(16), 0],
        )
        self.dev_lbl = Label(
            text=ar("تطوير وبرمجة شركة مسار"),
            font_name=FONT,
            font_size="18sp",
            bold=True,
            color=TEXT_GOLD,
            opacity=0.0,
        )
        self.sub_lbl = Label(
            text=ar(CREDIT_TEXT),
            font_name=FONT,
            font_size="12sp",
            color=TEXT_LIGHT,
            opacity=0.0,
        )
        label_box.add_widget(self.dev_lbl)
        label_box.add_widget(self.sub_lbl)
        self.add_widget(label_box)

        Clock.schedule_once(self._start_anim, 0.08)

    def _sync_bg(self, *args):
        self._bg.pos = self.pos
        self._bg.size = self.size

    def _update_scale_origin(self, *args):
        self._scale.origin = self.logo_img.center

    def _start_anim(self, *_):
        # Expand & fade in smoothly
        anim_img = Animation(opacity=1.0, d=0.85, t="out_cubic")
        anim_scale = Animation(x=1.06, y=1.06, d=1.45, t="out_cubic")
        anim_dev = Animation(opacity=1.0, d=0.75, t="out_quad")
        anim_sub = Animation(opacity=0.92, d=0.9, t="out_quad")

        anim_img.start(self.logo_img)
        anim_scale.start(self._scale)
        anim_dev.start(self.dev_lbl)
        anim_sub.start(self.sub_lbl)

        # Hold briefly, then fade out and remove splash
        Clock.schedule_once(self._fade_out, 2.05)

    def _fade_out(self, *_):
        fade_all = Animation(opacity=0.0, d=0.55, t="in_out_quad")
        fade_all.bind(on_complete=lambda *_: self._finish())
        fade_all.start(self)

    def _finish(self):
        if self.parent:
            self.parent.remove_widget(self)
        if callable(self._on_done):
            self._on_done()


class PrayerApp(App):
    def build(self):
        Window.clearcolor = BG_CREAM
        self.store_path = os.path.join(BASE_DIR, "prayer_prefs.json")
        try:
            self.store = JsonStore(self.store_path)
        except Exception:
            self.store = None

        saved_city = "حمص"
        saved_gps = False
        saved_alerts = {k: True for k in COUNTDOWN_PRAYERS}
        saved_mode = "adhan"
        saved_muezzin = "makkah"
        saved_12h = False
        saved_pre_min = 10
        saved_iqamah_min = 15
        saved_friday_mode = True
        saved_source = "حساب فلكي محلي"
        last_sync = "لم تتم بعد"

        if self.store and self.store.exists("prefs"):
            p = self.store.get("prefs")
            if p.get("city") in CITIES:
                saved_city = p.get("city")
            saved_gps = bool(p.get("use_gps", False))
            saved_mode = p.get("alert_mode", "adhan")
            if p.get("muezzin"):
                saved_muezzin = str(p.get("muezzin"))
            saved_12h = bool(p.get("use_12h", False))
            saved_pre_min = int(p.get("pre_alert_min", 10))
            saved_iqamah_min = int(p.get("iqamah_min", 15))
            saved_friday_mode = bool(p.get("friday_mode", True))
            saved_source = str(p.get("timing_source", saved_source))
            last_sync = p.get("last_sync", last_sync)
            for k in COUNTDOWN_PRAYERS:
                if k in p.get("prayer_alerts", {}):
                    saved_alerts[k] = bool(p["prayer_alerts"][k])

        self.city, self.use_gps = saved_city, saved_gps
        self.alert_mode, self.muezzin, self.use_12h = saved_mode, saved_muezzin, saved_12h
        self.pre_alert_min = saved_pre_min
        self.iqamah_min = saved_iqamah_min
        self.friday_mode = saved_friday_mode
        self.timing_source = saved_source
        self.prayer_alerts, self.last_sync = saved_alerts, last_sync
        self._sound = None
        self.gps_coords = None
        self.notified_today = set()
        self.names = list(CITIES.keys())
        self.minutes_map = {}
        self.sync_status = "حساب فلكي محلي"

        root = BoxLayout(orientation="vertical")
        with root.canvas.before:
            Color(*BG_CREAM)
            self._root_bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda w, *_: setattr(self._root_bg, "pos", w.pos), size=lambda w, *_: setattr(self._root_bg, "size", w.size))

        city_bar = BoxLayout(orientation="horizontal", padding=[dp(14), dp(8), dp(14), dp(6)], spacing=dp(10), size_hint_y=None, height=dp(54))
        with city_bar.canvas.before:
            Color(*BURGUNDY_TOP)
            self._city_bar_bg = Rectangle(pos=city_bar.pos, size=city_bar.size)
        city_bar.bind(
            pos=lambda w, *_: setattr(self._city_bar_bg, "pos", w.pos),
            size=lambda w, *_: setattr(self._city_bar_bg, "size", w.size),
        )
        city_bar.add_widget(Widget(size_hint_x=1))
        self.spinner = Spinner(
            text=ar(self.city),
            values=[ar(n) for n in self.names],
            font_name=FONT, font_size="16sp", bold=True,
            option_cls=SyriaOption, background_normal="", background_color=BURGUNDY_ACTIVE, color=TEXT_GOLD,
            size_hint=(None, None), size=(dp(185), dp(40)),
        )
        self.spinner.bind(text=self._on_city_change)
        self.gps_btn = CircleIconButton(icon_name="gps", active=self.use_gps, size_hint=(None, None), size=(dp(40), dp(40)))
        self.gps_btn.bind(on_press=lambda *_: self._toggle_gps())
        city_bar.add_widget(self.spinner)
        city_bar.add_widget(self.gps_btn)
        city_bar.add_widget(Widget(size_hint_x=1))
        root.add_widget(city_bar)

        hero = HeroBanner(padding=[dp(14), dp(8), dp(14), dp(30)], spacing=dp(3), size_hint_y=None, height=dp(238))
        dates_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(24))
        self.hijri_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_LIGHT)
        self.day_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_GOLD)
        self.greg_lbl = Label(font_name=FONT, font_size="13sp", color=TEXT_LIGHT)
        dates_row.add_widget(self.hijri_lbl)
        dates_row.add_widget(self.day_lbl)
        dates_row.add_widget(self.greg_lbl)
        hero.add_widget(dates_row)

        self.clock_lbl = Label(font_name=FONT, font_size="32sp", bold=True, color=TEXT_LIGHT, size_hint_y=None, height=dp(52))
        self.next_title_lbl = Label(text=ar("الصلاة القادمة بعد"), font_name=FONT, font_size="12sp", color=TEXT_GOLD, size_hint_y=None, height=dp(22))
        self.rem_lbl = Label(font_name=FONT, font_size="19sp", bold=True, color=TEXT_LIGHT, size_hint_y=None, height=dp(30))
        hero.add_widget(self.clock_lbl)
        hero.add_widget(self.next_title_lbl)
        hero.add_widget(self.rem_lbl)
        root.add_widget(hero)

        self.mid_stack = BoxLayout(orientation="vertical", padding=[dp(14), dp(6), dp(14), dp(4)], size_hint_y=1)

        self.prayers_scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.prayers_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.prayers_box.bind(minimum_height=self.prayers_box.setter("height"))
        self.rows, self.name_lbls, self.time_lbls, self.bell_btns = {}, {}, {}, {}
        for key in PRAYER_ORDER:
            row = PrayerPillRow(size_hint_y=None, height=dp(62))
            bell_wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint_x=None, width=dp(50))
            if key in COUNTDOWN_PRAYERS:
                en = self.prayer_alerts.get(key, True)
                bell = CircleIconButton(icon_name="bell" if en else "bell_mute", active=en, size_hint=(None, None), size=(dp(44), dp(44)))
                bell.bind(on_press=lambda _btn, k=key: self._toggle_prayer_alert(k))
                bell_wrap.add_widget(bell)
                self.bell_btns[key] = bell
            time_lbl = Label(font_name=FONT, font_size="19sp", bold=True, color=TEXT_LIGHT, size_hint_x=0.28)
            name_lbl = Label(text=ar(PRAYER_NAMES_AR[key]), font_name=FONT, font_size="18sp", bold=True, color=TEXT_LIGHT, size_hint_x=0.44)
            badge_wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint_x=None, width=dp(50))
            badge = CircleIconButton(icon_name="sunrise" if key == "Sunrise" else "mosque", active=True, size_hint=(None, None), size=(dp(44), dp(44)))
            badge_wrap.add_widget(badge)
            row.add_widget(bell_wrap)
            row.add_widget(time_lbl)
            row.add_widget(name_lbl)
            row.add_widget(badge_wrap)
            self.prayers_box.add_widget(row)
            self.rows[key], self.name_lbls[key], self.time_lbls[key] = row, name_lbl, time_lbl

        self.imsak_row = PrayerPillRow(fill_color=BURGUNDY_MED, border_color=GOLD_DARK, size_hint_y=None, height=dp(52))
        self.imsak_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_GOLD)
        self.imsak_row.add_widget(self.imsak_lbl)
        self.prayers_box.add_widget(self.imsak_row)

        self.friday_row = PrayerPillRow(fill_color=BURGUNDY_ACTIVE, border_color=GOLD, size_hint_y=None, height=dp(44))
        self.friday_lbl = Label(text=ar("يوم الجمعة: لا تنسَ قراءة سورة الكهف والإكثار من الصلاة على النبي"), font_name=FONT, font_size="12sp", bold=True, color=TEXT_GOLD)
        self.friday_row.add_widget(self.friday_lbl)
        self.prayers_box.add_widget(self.friday_row)
        self.prayers_scroll.add_widget(self.prayers_box)

        self.qibla_box = BoxLayout(orientation="vertical", spacing=dp(8))
        self.q_note_lbl = Label(
            text=ar("ملاحظة: حرّك الهاتف بعيداً عن المغناطيس وقارن بالشمال المغناطيسي"),
            font_name=FONT, font_size="12sp", color=BURGUNDY_MED, size_hint_y=None, height=dp(26),
        )
        self.qibla_box.add_widget(self.q_note_lbl)
        lat, lng = self._active_coords()
        self.compass = Compass(lat=lat, lng=lng) if (HAS_COMPASS and Compass is not None) else FallbackCompass(lat=lat, lng=lng)
        self.qibla_box.add_widget(self.compass)
        q_btns = BoxLayout(orientation="horizontal", spacing=dp(12), size_hint_y=None, height=dp(54))
        b_l = CircleIconButton(label_text=ar("يسار"), font_name=FONT, font_size="13sp", color=TEXT_GOLD, size_hint_x=None, width=dp(64))
        b_l.bind(on_press=lambda *_: self._rotate_compass(-15))
        self.q_info = Label(font_name=FONT, font_size="15sp", bold=True, color=BURGUNDY_TOP)
        b_r = CircleIconButton(label_text=ar("يمين"), font_name=FONT, font_size="13sp", color=TEXT_GOLD, size_hint_x=None, width=dp(64))
        b_r.bind(on_press=lambda *_: self._rotate_compass(15))
        q_btns.add_widget(b_l)
        q_btns.add_widget(self.q_info)
        q_btns.add_widget(b_r)
        self.qibla_box.add_widget(q_btns)

        self.settings_scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.settings_box = BoxLayout(orientation="vertical", spacing=dp(9), padding=[dp(2), dp(12), dp(2), dp(16)], size_hint_y=None)
        self.settings_box.bind(minimum_height=self.settings_box.setter("height"))

        mode_row = PrayerPillRow(size_hint_y=None, height=dp(56))
        self.mode_btn = CircleIconButton(icon_name="bell", active=True, size_hint=(None, None), size=(dp(46), dp(46)))
        self.mode_btn.bind(on_press=lambda *_: self._cycle_alert_mode())
        self.mode_lbl = Label(font_name=FONT, font_size="14sp", bold=True, color=TEXT_LIGHT)
        mode_row.add_widget(self.mode_btn)
        mode_row.add_widget(self.mode_lbl)
        self.settings_box.add_widget(mode_row)

        muezzin_row = PrayerPillRow(size_hint_y=None, height=dp(58))
        self.adhan_tracks = discover_adhan_tracks()
        self._muezzin_label_to_key = {}
        muezzin_labels = self._rebuild_muezzin_options()
        current_label = self._current_muezzin_label()
        self.muezzin_spinner = Spinner(
            text=ar(current_label),
            values=[ar(x) for x in muezzin_labels],
            font_name=FONT, font_size="13sp", bold=True,
            option_cls=SyriaOption, background_normal="", background_color=BURGUNDY_ACTIVE, color=TEXT_GOLD,
            shorten=True,
        )
        self.muezzin_spinner.bind(text=self._on_muezzin_change)
        reload_audio_btn = CircleIconButton(label_text=ar("تحديث"), font_name=FONT, font_size="11sp", color=TEXT_GOLD, size_hint=(None, None), size=(dp(52), dp(42)))
        reload_audio_btn.bind(on_press=lambda *_: self._refresh_adhan_tracks())
        muezzin_row.add_widget(Label(text=ar("المؤذن"), font_name=FONT, font_size="14sp", bold=True, color=TEXT_LIGHT, size_hint_x=0.28))
        muezzin_row.add_widget(self.muezzin_spinner)
        muezzin_row.add_widget(reload_audio_btn)
        self.settings_box.add_widget(muezzin_row)

        audio_row = PrayerPillRow(size_hint_y=None, height=dp(60))
        test_btn = CircleIconButton(label_text=ar("اختبار"), font_name=FONT, font_size="12sp", color=TEXT_GOLD, size_hint=(None, None), size=(dp(56), dp(46)))
        test_btn.bind(on_press=lambda *_: self._test_adhan_now())
        stop_btn = CircleIconButton(label_text=ar("إيقاف"), font_name=FONT, font_size="12sp", color=TEXT_GOLD, size_hint=(None, None), size=(dp(56), dp(46)))
        stop_btn.bind(on_press=lambda *_: self._stop_adhan_audio())
        self.audio_status_lbl = Label(font_name=FONT, font_size="12sp", color=TEXT_GOLD)
        audio_row.add_widget(test_btn)
        audio_row.add_widget(stop_btn)
        audio_row.add_widget(self.audio_status_lbl)
        self.settings_box.add_widget(audio_row)

        fmt_row = PrayerPillRow(size_hint_y=None, height=dp(56))
        self.fmt_btn = CircleIconButton(icon_name="gear", active=self.use_12h, size_hint=(None, None), size=(dp(46), dp(46)))
        self.fmt_btn.bind(on_press=lambda *_: self._toggle_time_format())
        self.fmt_lbl = Label(font_name=FONT, font_size="14sp", bold=True, color=TEXT_LIGHT)
        fmt_row.add_widget(self.fmt_btn)
        fmt_row.add_widget(self.fmt_lbl)
        self.settings_box.add_widget(fmt_row)



        pre_row = PrayerPillRow(size_hint_y=None, height=dp(54))
        b_pre_m = CircleIconButton(label_text="-5", font_name="Roboto", font_size="12sp", bold=True, color=TEXT_GOLD, size_hint=(None, None), size=(dp(42), dp(42)))
        b_pre_m.bind(on_press=lambda *_: self._change_pre_alert(-5))
        self.pre_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_LIGHT)
        b_pre_p = CircleIconButton(label_text="+5", font_name="Roboto", font_size="12sp", bold=True, color=TEXT_GOLD, size_hint=(None, None), size=(dp(42), dp(42)))
        b_pre_p.bind(on_press=lambda *_: self._change_pre_alert(5))
        pre_row.add_widget(b_pre_m)
        pre_row.add_widget(self.pre_lbl)
        pre_row.add_widget(b_pre_p)
        self.settings_box.add_widget(pre_row)

        iq_row = PrayerPillRow(size_hint_y=None, height=dp(54))
        b_iq_m = CircleIconButton(label_text="-5", font_name="Roboto", font_size="12sp", bold=True, color=TEXT_GOLD, size_hint=(None, None), size=(dp(42), dp(42)))
        b_iq_m.bind(on_press=lambda *_: self._change_iqamah(-5))
        self.iq_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_LIGHT)
        b_iq_p = CircleIconButton(label_text="+5", font_name="Roboto", font_size="12sp", bold=True, color=TEXT_GOLD, size_hint=(None, None), size=(dp(42), dp(42)))
        b_iq_p.bind(on_press=lambda *_: self._change_iqamah(5))
        iq_row.add_widget(b_iq_m)
        iq_row.add_widget(self.iq_lbl)
        iq_row.add_widget(b_iq_p)
        self.settings_box.add_widget(iq_row)

        fri_row = PrayerPillRow(size_hint_y=None, height=dp(54))
        self.fri_btn = CircleIconButton(icon_name="mosque", active=self.friday_mode, size_hint=(None, None), size=(dp(44), dp(44)))
        self.fri_btn.bind(on_press=lambda *_: self._toggle_friday_mode())
        self.fri_lbl = Label(font_name=FONT, font_size="13sp", bold=True, color=TEXT_LIGHT)
        fri_row.add_widget(self.fri_btn)
        fri_row.add_widget(self.fri_lbl)
        self.settings_box.add_widget(fri_row)

        src_row = PrayerPillRow(fill_color=BURGUNDY_MED, border_color=GOLD_DARK, size_hint_y=None, height=dp(50))
        self.src_lbl = Label(font_name=FONT, font_size="12sp", bold=True, color=TEXT_GOLD)
        src_row.add_widget(self.src_lbl)
        self.settings_box.add_widget(src_row)

        self._adhkar_open = False
        adhkar_hdr = PrayerPillRow(size_hint_y=None, height=dp(52))
        adhkar_btn = CircleIconButton(label_text=ar("أذكار"), font_name=FONT, font_size="11sp", color=TEXT_GOLD, size_hint=(None, None), size=(dp(56), dp(42)))
        adhkar_btn.bind(on_press=lambda *_: self._toggle_adhkar())
        adhkar_hdr.add_widget(adhkar_btn)
        adhkar_hdr.add_widget(Label(text=ar("أذكار بعد الصلاة ودعاء القنوت"), font_name=FONT, font_size="13sp", bold=True, color=TEXT_LIGHT))
        self.settings_box.add_widget(adhkar_hdr)

        self.adhkar_card = PrayerPillRow(fill_color=BURGUNDY_MED, border_color=GOLD_DARK, size_hint_y=None, height=0, opacity=0)
        adhkar_col = BoxLayout(orientation="vertical", spacing=dp(4), padding=[dp(4), dp(4)])
        self.adhkar_lbl_1 = Label(
            text=ar("أستغفر الله ثلاثا - اللهم أنت السلام ومنك السلام"),
            font_name=FONT, font_size="12sp", bold=True, color=TEXT_GOLD, halign="right", valign="middle",
        )
        self.adhkar_lbl_2 = Label(
            text=ar("دعاء القنوت: اللهم اهدنا فيمن هديت وعافنا فيمن عافيت"),
            font_name=FONT, font_size="12sp", color=TEXT_LIGHT, halign="right", valign="middle",
        )
        self.adhkar_lbl_1.bind(size=lambda w, *_: setattr(w, "text_size", (w.width, None)))
        self.adhkar_lbl_2.bind(size=lambda w, *_: setattr(w, "text_size", (w.width, None)))
        adhkar_col.add_widget(self.adhkar_lbl_1)
        adhkar_col.add_widget(self.adhkar_lbl_2)
        self.adhkar_card.add_widget(adhkar_col)

        self.credit_card = PrayerPillRow(fill_color=BURGUNDY_ACTIVE, border_color=GOLD, size_hint_y=None, height=dp(76))
        credit_card = self.credit_card
        c_box = BoxLayout(orientation="vertical")
        c_box.add_widget(Label(text=ar("توقيع المطور"), font_name=FONT, font_size="12sp", color=TEXT_GOLD))
        c_box.add_widget(Label(text=ar(CREDIT_TEXT), font_name=FONT, font_size="15sp", bold=True, color=TEXT_LIGHT))
        credit_card.add_widget(c_box)
        self.settings_box.add_widget(credit_card)
        self.settings_scroll.add_widget(self.settings_box)

        self.quran_box = FloatLayout()
        quran_page = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(4), dp(6), dp(4), dp(6)], size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        q_top = PrayerPillRow(fill_color=BURGUNDY_MED, border_color=GOLD_DARK, size_hint_y=None, height=dp(54))
        quran_file = os.path.join(BASE_DIR, "assets", "quran_ar.json")
        self._quran_surahs = {}
        if os.path.exists(quran_file):
            try:
                with open(quran_file, "r", encoding="utf-8") as qf:
                    loaded_q = json.load(qf)
                    if isinstance(loaded_q, dict) and loaded_q:
                        self._quran_surahs = loaded_q
            except Exception:
                self._quran_surahs = {}
        if not self._quran_surahs:
            self._quran_surahs = {
                "1. الفاتحة": [
                    "1. بسم الله الرحمن الرحيم",
                    "2. الحمد لله رب العالمين",
                    "3. الرحمن الرحيم",
                    "4. مالك يوم الدين",
                    "5. إياك نعبد وإياك نستعين",
                    "6. اهدنا الصراط المستقيم",
                    "7. صراط الذين أنعمت عليهم غير المغضوب عليهم ولا الضالين",
                ],
            }
        self._quran_keys = list(self._quran_surahs.keys())
        first_key = self._quran_keys[0]
        self._quran_label_to_key = {ar(k): k for k in self._quran_surahs}
        self.quran_spinner = Spinner(
            text=ar(first_key),
            values=[ar(k) for k in self._quran_keys],
            font_name=FONT, font_size="14sp", bold=True,
            option_cls=SyriaOption, background_normal="", background_color=BURGUNDY_ACTIVE, color=TEXT_GOLD,
        )
        self.quran_spinner.bind(text=self._on_quran_change)
        close_cover_btn = CircleIconButton(label_text=ar("غلاف"), font_name=FONT, font_size="11sp", color=TEXT_GOLD, size_hint=(None, None), size=(dp(52), dp(42)))
        close_cover_btn.bind(on_press=lambda *_: self._show_quran_cover())
        q_top.add_widget(close_cover_btn)
        q_top.add_widget(Label(text=ar("السورة"), font_name=FONT, font_size="14sp", bold=True, color=TEXT_LIGHT, size_hint_x=0.24))
        q_top.add_widget(self.quran_spinner)
        quran_page.add_widget(q_top)
        q_nav = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(40))
        prev_s_btn = CircleIconButton(label_text=ar("السابقة"), font_name=FONT, font_size="12sp", color=TEXT_GOLD, size_hint_x=0.35)
        prev_s_btn.bind(on_press=lambda *_: self._step_quran_surah(-1))
        self.quran_counter_lbl = Label(text=ar(f"1 / {len(self._quran_keys)}"), font_name=FONT, font_size="13sp", bold=True, color=BURGUNDY_TOP, size_hint_x=0.3)
        next_s_btn = CircleIconButton(label_text=ar("التالية"), font_name=FONT, font_size="12sp", color=TEXT_GOLD, size_hint_x=0.35)
        next_s_btn.bind(on_press=lambda *_: self._step_quran_surah(1))
        q_nav.add_widget(prev_s_btn)
        q_nav.add_widget(self.quran_counter_lbl)
        q_nav.add_widget(next_s_btn)
        quran_page.add_widget(q_nav)

        self.quran_scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.quran_card = PrayerPillRow(fill_color=(0.975, 0.955, 0.910, 1), border_color=GOLD_DARK, size_hint_y=None, height=dp(260))
        self.quran_verses_lbl = Label(
            text="",
            font_name=FONT, font_size="17sp", bold=True, color=BURGUNDY_TOP,
            halign="right", valign="top",
        )
        self.quran_verses_lbl.bind(size=lambda w, *_: setattr(w, "text_size", (w.width - dp(14), None)))
        self.quran_verses_lbl.bind(texture_size=lambda w, sz: setattr(self.quran_card, "height", max(dp(180), sz[1] + dp(36))))
        self.quran_card.add_widget(self.quran_verses_lbl)
        self.quran_scroll.add_widget(self.quran_card)
        quran_page.add_widget(self.quran_scroll)
        self.quran_box.add_widget(quran_page)

        self.quran_cover = QuranBookCover(on_open_done=lambda: None)
        self.quran_box.add_widget(self.quran_cover)
        self._set_quran_surah(first_key)

        self.mid_stack.add_widget(self.prayers_scroll)
        root.add_widget(self.mid_stack)

        global_footer = PrayerPillRow(fill_color=BURGUNDY_PILL, border_color=GOLD_DARK, size_hint_y=None, height=dp(38))
        global_footer.padding = [dp(10), dp(2)]
        global_footer.add_widget(Label(text=ar(CREDIT_TEXT), font_name=FONT, font_size="13sp", bold=True, color=TEXT_GOLD))
        footer_wrap = AnchorLayout(anchor_x="center", anchor_y="center", padding=[dp(14), dp(2), dp(14), dp(2)], size_hint_y=None, height=dp(42))
        footer_wrap.add_widget(global_footer)
        root.add_widget(footer_wrap)

        nav = BoxLayout(orientation="horizontal", padding=[dp(10), dp(4), dp(10), dp(8)], spacing=dp(6), size_hint_y=None, height=dp(78))
        nav_specs = [
            ("settings", "gear", "الإعدادات"),
            ("quran", "quran", "القرآن الكريم"),
            ("qibla", "compass", "القبلة"),
            ("home", "mosque", "المواقيت"),
        ]
        self.nav_btns = []
        for tab_key, ic, lbl_ar in nav_specs:
            col = BoxLayout(orientation="vertical", spacing=dp(2))
            wrap = AnchorLayout(anchor_x="center", anchor_y="center", size_hint_y=None, height=dp(52))
            btn = CircleIconButton(icon_name=ic, active=(tab_key == "home"), size_hint=(None, None), size=(dp(50), dp(50)))
            btn.bind(on_press=lambda _btn, t=tab_key: self._show_tab(t))
            wrap.add_widget(btn)
            col.add_widget(wrap)
            col.add_widget(Label(text=ar(lbl_ar), font_name=FONT, font_size="10sp", bold=True, color=BURGUNDY_TOP, size_hint_y=None, height=dp(16)))
            nav.add_widget(col)
            self.nav_btns.append((tab_key, btn))
        root.add_widget(nav)

        self._refresh_all()
        self._start_background_sync()
        if self.use_gps:
            self._start_gps()
        self._sync_in_progress = False
        self.mid_stack.bind(size=self._layout_prayer_rows)
        Clock.schedule_once(lambda *_: self._layout_prayer_rows(), 0)
        Clock.schedule_interval(self._tick, 1)
        Clock.schedule_interval(lambda *_: self._start_background_sync(silent=True), 1800)

        container = FloatLayout()
        container.add_widget(root)
        splash_path = os.path.join(BASE_DIR, "assets", "masar_splash.jpg")
        overlay = SplashOverlay(splash_path=splash_path)
        container.add_widget(overlay)
        return container

    def _layout_prayer_rows(self, *args):
        avail_h = self.mid_stack.height
        if avail_h <= 0:
            return
        n_rows = len(PRAYER_ORDER)
        spacing = dp(6)
        friday_h = dp(44) if (getattr(self, "friday_row", None) and self.friday_row.opacity > 0.5) else 0
        imsak_h = max(dp(52), min(dp(72), avail_h * 0.085))
        total_gaps = spacing * n_rows
        rem_h = max(n_rows * dp(54), avail_h - imsak_h - friday_h - total_gaps)
        row_h = max(dp(54), min(dp(106), rem_h / n_rows))
        for key in PRAYER_ORDER:
            if key in self.rows:
                self.rows[key].height = row_h
        if hasattr(self, "imsak_row"):
            self.imsak_row.height = imsak_h
        total_needed = n_rows * row_h + imsak_h + friday_h + total_gaps
        self.prayers_box.height = max(total_needed, avail_h)

    def _active_coords(self):
        return self.gps_coords if (self.use_gps and self.gps_coords) else CITIES[self.city]

    def _start_gps(self):
        if not HAS_PLYER_GPS or plyer_gps is None:
            self._set_status("GPS غير متوفر - استخدام المحافظة")
            return
        try:
            plyer_gps.configure(on_location=self._on_gps_location, on_status=lambda *_: None)
            plyer_gps.start(minTime=10000, minDistance=500)
        except Exception:
            self._set_status("تعذر تشغيل GPS - استخدام المحافظة")

    def _on_gps_location(self, **kwargs):
        if kwargs.get("lat") is not None and kwargs.get("lon") is not None:
            self.gps_coords = (float(kwargs["lat"]), float(kwargs["lon"]))
            Clock.schedule_once(lambda *_: (self._refresh_all(), self._start_background_sync()))

    def _toggle_gps(self):
        self.use_gps = not self.use_gps
        self.gps_btn.set_active(self.use_gps)
        if self.use_gps:
            self._start_gps()
        elif HAS_PLYER_GPS and plyer_gps is not None:
            try:
                plyer_gps.stop()
            except Exception:
                pass
        self._save_prefs()
        self._refresh_all()

    def _rebuild_muezzin_options(self):
        self.adhan_tracks = discover_adhan_tracks()
        self._muezzin_label_to_key = {}
        labels = []
        for k, (lbl, _) in self.adhan_tracks.items():
            self._muezzin_label_to_key[ar(lbl)] = k
            labels.append(lbl)
        if self.muezzin not in self.adhan_tracks:
            # Map legacy key like "makkah" to "file:makkah.wav" if present
            matched = next((k for k in self.adhan_tracks if k.endswith(f":{self.muezzin}.wav") or k.endswith(f":{self.muezzin}.mp3") or k.endswith(f":{self.muezzin}.ogg") or k == f"default:{self.muezzin}"), None)
            if matched:
                self.muezzin = matched
            elif labels:
                self.muezzin = next(iter(self.adhan_tracks.keys()))
        return labels

    def _current_muezzin_label(self) -> str:
        if self.muezzin in self.adhan_tracks:
            return self.adhan_tracks[self.muezzin][0]
        return next(iter(self.adhan_tracks.values()))[0] if self.adhan_tracks else "أذان مكة المكرمة"

    def _refresh_adhan_tracks(self):
        labels = self._rebuild_muezzin_options()
        if hasattr(self, "muezzin_spinner"):
            self.muezzin_spinner.values = [ar(x) for x in labels]
            self.muezzin_spinner.text = ar(self._current_muezzin_label())
        self._save_prefs()
        self._update_audio_status()

    def _on_muezzin_change(self, spinner, display_text):
        chosen = self._muezzin_label_to_key.get(display_text)
        if chosen:
            self.muezzin = chosen
        else:
            for k, (label_ar, _) in self.adhan_tracks.items():
                if ar(label_ar) == display_text:
                    self.muezzin = k
                    break
        self._save_prefs()
        self._update_audio_status()

    def _update_audio_status(self):
        path = find_muezzin_audio(self.muezzin)
        if path:
            self.audio_status_lbl.text = ar(f"الصوت جاهز للتشغيل")
        else:
            self.audio_status_lbl.text = ar("أضف ملفات الأذان في مجلد الصوت")

    def _toggle_time_format(self):
        self.use_12h = not self.use_12h
        self._update_fmt_ui()
        self._save_prefs()
        self._refresh_all()

    def _update_fmt_ui(self):
        self.fmt_lbl.text = ar("صيغة الوقت: 12 ساعة" if self.use_12h else "صيغة الوقت: 24 ساعة")
        self.fmt_btn.set_active(self.use_12h)

    def _stop_adhan_audio(self):
        if self._sound is not None:
            try:
                self._sound.stop()
                self._sound.unload()
            except Exception:
                pass
            self._sound = None
        self.audio_status_lbl.text = ar("تم إيقاف الصوت")

    def _play_adhan_audio(self, preview: bool = False):
        if not preview and self.alert_mode == "silent":
            return
        path = find_muezzin_audio(self.muezzin)
        if not path:
            self._update_audio_status()
            return
        self._stop_adhan_audio()
        try:
            snd = SoundLoader.load(path)
            if snd:
                self._sound = snd
                snd.play()
                self.audio_status_lbl.text = ar(f"جاري تشغيل الأذان")
        except Exception:
            self.audio_status_lbl.text = ar("تعذر تشغيل الملف الصوتي")

    def _test_adhan_now(self):
        self._show_tab("settings")
        if self.alert_mode == "silent":
            self.audio_status_lbl.text = ar("الوضع صامت - غيّره لتجربة الأذان")
            return
        if HAS_PLYER_NOTIF and plyer_notification is not None:
            try:
                plyer_notification.notify(
                    title="اختبار موعد الصلاة",
                    message=f"المدينة: {self.city} — {CREDIT_TEXT}",
                    app_name="مواقيت سوريا",
                )
            except Exception:
                pass
        self._play_adhan_audio(preview=True)

    def _cycle_alert_mode(self):
        order = ["adhan", "chime", "silent"]
        self.alert_mode = order[(order.index(self.alert_mode) + 1) % len(order)]
        self._update_mode_ui()
        self._save_prefs()

    def _update_mode_ui(self):
        labels = {"adhan": "وضع الأذان والإشعار", "chime": "تنبيه هادئ", "silent": "صامت"}
        self.mode_lbl.text = ar(labels.get(self.alert_mode, "وضع الأذان والإشعار"))
        self.mode_btn.set_icon("bell_mute" if self.alert_mode == "silent" else "bell")
        self.mode_btn.set_active(self.alert_mode != "silent")

    def _toggle_prayer_alert(self, key: str):
        self.prayer_alerts[key] = not self.prayer_alerts.get(key, True)
        btn = self.bell_btns.get(key)
        if btn:
            btn.set_icon("bell" if self.prayer_alerts[key] else "bell_mute")
            btn.set_active(self.prayer_alerts[key])
        self._save_prefs()

    def _show_tab(self, tab: str):
        self.mid_stack.clear_widgets()
        for t_key, btn in self.nav_btns:
            btn.set_active(t_key == tab)
        if tab == "qibla":
            self.mid_stack.add_widget(self.qibla_box)
        elif tab == "quran":
            if hasattr(self, "quran_cover"):
                self.quran_cover.reset_cover()
            self.mid_stack.add_widget(self.quran_box)
        elif tab == "settings":
            self.mid_stack.add_widget(self.settings_scroll)
        else:
            self.mid_stack.add_widget(self.prayers_scroll)

    def _show_quran_cover(self):
        if hasattr(self, "quran_cover"):
            self.quran_cover.reset_cover()

    def _on_quran_change(self, spinner, display_text):
        key = self._quran_label_to_key.get(display_text, self._quran_keys[0] if getattr(self, "_quran_keys", None) else "1. الفاتحة")
        self._set_quran_surah(key)

    def _step_quran_surah(self, delta: int):
        keys = getattr(self, "_quran_keys", [])
        if not keys:
            return
        cur = self._quran_label_to_key.get(self.quran_spinner.text, keys[0])
        try:
            idx = keys.index(cur)
        except ValueError:
            idx = 0
        new_idx = (idx + delta) % len(keys)
        new_key = keys[new_idx]
        self.quran_spinner.text = ar(new_key)
        self._set_quran_surah(new_key)

    def _set_quran_surah(self, surah_name: str):
        verses = self._quran_surahs.get(surah_name, [])
        joined = "  ﴿۝﴾  ".join(verses)
        self.quran_verses_lbl.text = ar(joined)
        if hasattr(self, "quran_scroll"):
            self.quran_scroll.scroll_y = 1.0
        if hasattr(self, "quran_counter_lbl") and getattr(self, "_quran_keys", None):
            try:
                idx = self._quran_keys.index(surah_name) + 1
            except ValueError:
                idx = 1
            self.quran_counter_lbl.text = ar(f"{idx} / {len(self._quran_keys)}")

    def _rotate_compass(self, delta: float):
        if hasattr(self.compass, "rotate_manual"):
            self.compass.rotate_manual(delta)
        self._update_qibla_info()

    def _save_prefs(self):
        if self.store is not None:
            try:
                self.store.put(
                    "prefs", city=self.city, use_gps=self.use_gps,
                    alert_mode=self.alert_mode, muezzin=self.muezzin, prayer_alerts=self.prayer_alerts,
                    last_sync=self.last_sync, use_12h=self.use_12h,
                    pre_alert_min=self.pre_alert_min, iqamah_min=self.iqamah_min,
                    friday_mode=self.friday_mode, timing_source=self.timing_source,
                )
            except Exception:
                pass

    def _change_pre_alert(self, delta: int):
        self.pre_alert_min = max(0, min(30, self.pre_alert_min + delta))
        self._update_extra_ui()
        self._save_prefs()

    def _change_iqamah(self, delta: int):
        self.iqamah_min = max(0, min(45, self.iqamah_min + delta))
        self._update_extra_ui()
        self._save_prefs()

    def _toggle_friday_mode(self):
        self.friday_mode = not self.friday_mode
        self._update_extra_ui()
        self._save_prefs()
        self._refresh_all()

    def _toggle_adhkar(self):
        self._adhkar_open = not self._adhkar_open
        if self._adhkar_open:
            self.adhkar_card.opacity = 1
            self.adhkar_card.height = dp(104)
            if self.adhkar_card.parent is None:
                idx = self.settings_box.children.index(self.credit_card) if hasattr(self, "credit_card") else 0
                self.settings_box.add_widget(self.adhkar_card, index=idx + 1)
        else:
            self.adhkar_card.opacity = 0
            self.adhkar_card.height = 0
            if self.adhkar_card.parent is not None:
                self.settings_box.remove_widget(self.adhkar_card)

    def _update_extra_ui(self):
        if hasattr(self, "pre_lbl"):
            self.pre_lbl.text = ar(f"تنبيه قبل الصلاة: {self.pre_alert_min} د" if self.pre_alert_min else "تنبيه قبل الصلاة: متوقف")
        if hasattr(self, "iq_lbl"):
            self.iq_lbl.text = ar(f"تنبيه الإقامة بعد الأذان: {self.iqamah_min} د" if self.iqamah_min else "تنبيه الإقامة: متوقف")
        if hasattr(self, "fri_lbl"):
            self.fri_lbl.text = ar("وضع الجمعة المخصّص: مفعّل" if self.friday_mode else "وضع الجمعة المخصّص: متوقف")
            self.fri_btn.set_active(self.friday_mode)
        if hasattr(self, "src_lbl"):
            self.src_lbl.text = ar(f"المصدر: {self.timing_source} - آخر مزامنة: {self.last_sync}")

    def _on_city_change(self, spinner, display_text):
        for name in self.names:
            if ar(name) == display_text:
                self.city = name
                break
        self.use_gps = False
        self.gps_btn.set_active(False)
        self._save_prefs()
        self._refresh_all()
        self._start_background_sync()

    def _cache_key(self, date_str: str) -> str:
        lat, lng = self._active_coords()
        return f"{self.city}_{lat:.2f}_{lng:.2f}_{date_str}"

    def _start_background_sync(self, silent: bool = True):
        if getattr(self, "_sync_in_progress", False):
            return
        self._sync_in_progress = True
        now = datetime.now(SYRIA_TZ)
        date_str = now.strftime("%d-%m-%Y")
        lat, lng = self._active_coords()
        city_key = self._cache_key(date_str)

        def worker():
            try:
                params = urllib.parse.urlencode({"latitude": lat, "longitude": lng, "method": 3})
                url = f"https://api.aladhan.com/v1/timings/{date_str}?{params}"
                req = urllib.request.Request(url, headers={"User-Agent": "SyriaPrayerApp/1.8"})
                with urllib.request.urlopen(req, timeout=6) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                timings = payload.get("data", {}).get("timings", {})
                fetched = {k: timings[k] for k in PRAYER_ORDER if k in timings}
                if "Imsak" in timings:
                    fetched["Imsak"] = timings["Imsak"]
                if len(fetched) >= len(COUNTDOWN_PRAYERS):
                    stamp = now.strftime("%H:%M")
                    if self.store is not None:
                        try:
                            self.store.put(city_key, timings=fetched, synced_at=now.isoformat())
                        except Exception:
                            pass
                    setattr(self, "timing_source", "مزامنة الإنترنت"); Clock.schedule_once(lambda *_: self._apply_synced_timings(fetched, "تمت المزامنة", stamp))
            except Exception:
                if not silent:
                    Clock.schedule_once(lambda *_: self._set_status("تعذرت المزامنة - حساب فلكي محلي"))
            finally:
                Clock.schedule_once(lambda *_: setattr(self, "_sync_in_progress", False))

        threading.Thread(target=worker, daemon=True).start()

    def _set_status(self, msg: str):
        self.sync_status = msg
        if hasattr(self, "status_lbl"):
            self.status_lbl.text = ar(msg)
        if hasattr(self, "last_sync_lbl"):
            self.last_sync_lbl.text = ar(f"آخر مزامنة: {self.last_sync}")

    def _apply_synced_timings(self, fetched: dict, status_msg: str, stamp: str = None):
        if stamp:
            self.last_sync = stamp
            self._save_prefs()
        minutes_map, display_map = {}, {}
        for k in PRAYER_ORDER:
            if k not in fetched:
                continue
            h, m = map(int, fetched[k].split(" ")[0].split(":")[:2])
            total = (h * 60 + m) % 1440
            minutes_map[k] = total
            display_map[k] = format_hm(total, self.use_12h)
        if "Imsak" in fetched:
            h, m = map(int, fetched["Imsak"].split(" ")[0].split(":")[:2])
            display_map["Imsak"] = format_hm((h * 60 + m) % 1440, self.use_12h)
        elif "Fajr" in minutes_map:
            display_map["Imsak"] = format_hm((minutes_map["Fajr"] - 10) % 1440, self.use_12h)
        self.minutes_map = minutes_map
        for k, v in display_map.items():
            if k in self.time_lbls:
                self.time_lbls[k].text = ar(v)
        self.imsak_lbl.text = ar(f"الإمساك: {display_map.get('Imsak', '--:--')} - تنبيه مرجعي")
        self._set_status(status_msg)
        self._update_countdown(datetime.now(SYRIA_TZ))

    def _update_qibla_info(self):
        deg = int(round(getattr(self.compass, "qibla_deg", 0.0)))
        state = "محاذاة صحيحة" if getattr(self.compass, "aligned", False) else "زاوية القبلة"
        self.q_info.text = ar(f"{state}: {deg}°")

    def _refresh_all(self):
        now = datetime.now(SYRIA_TZ)
        lat, lng = self._active_coords()
        city_key = self._cache_key(now.strftime("%d-%m-%Y"))
        hijri_str, is_ramadan = hijri_date_str(now)
        self.spinner.text = ar(self.city if not (self.use_gps and self.gps_coords) else "الموقع الحالي")
        self.hijri_lbl.text = ar(hijri_str)
        self.day_lbl.text = ar(AR_DAYS[now.weekday()])
        self.greg_lbl.text = ar(f"{now.day} {AR_MONTHS_GREG[now.month - 1]} {now.year}")
        self._update_mode_ui()
        self._update_fmt_ui()
        self._update_audio_status()

        used_cache = False
        if self.store is not None and self.store.exists(city_key):
            cached = self.store.get(city_key).get("timings")
            if cached and all(k in cached for k in COUNTDOWN_PRAYERS):
                self.timing_source = "كاش محلي"; self._apply_synced_timings(cached, "مواقيت محفوظة محلياً")
                used_cache = True
        if not used_cache:
            minutes_map, display_map = prayer_times_minutes(now, lat, lng, 3.0, 0)
            self.minutes_map = minutes_map
            for k in PRAYER_ORDER:
                self.time_lbls[k].text = ar(display_map[k])
            self.imsak_lbl.text = ar(f"الإمساك - مرجع رمضان: {display_map['Imsak']}")
            self.timing_source = "حساب فلكي محلي"; self._set_status("حساب فلكي محلي")
        self.imsak_row.opacity = 1.0 if is_ramadan else 0.78
        if hasattr(self.compass, "set_location"):
            try:
                self.compass.set_location(lat, lng)
            except Exception:
                pass
        is_friday = (now.weekday() == 4) and self.friday_mode
        if hasattr(self, "friday_row"):
            self.friday_row.height = dp(44) if is_friday else dp(0)
            self.friday_row.opacity = 1.0 if is_friday else 0.0
        if "Dhuhr" in self.name_lbls:
            self.name_lbls["Dhuhr"].text = ar("الجمعة" if is_friday else PRAYER_NAMES_AR["Dhuhr"])
        self._update_extra_ui()
        self._update_qibla_info()
        self._update_countdown(now)

    def _trigger_prayer_notification(self, key: str, date_str: str):
        tag = f"{date_str}_{key}"
        if tag in self.notified_today:
            return
        self.notified_today.add(tag)
        if self.alert_mode == "silent" or not self.prayer_alerts.get(key, True):
            return
        if HAS_PLYER_NOTIF and plyer_notification is not None:
            try:
                plyer_notification.notify(
                    title=f"حان الآن موعد {PRAYER_NAMES_AR[key]}",
                    message=f"المدينة: {self.city} — {CREDIT_TEXT}",
                    app_name="مواقيت سوريا",
                )
            except Exception:
                pass
        self._play_adhan_audio(preview=False)

    def _update_countdown(self, now: datetime):
        if not self.minutes_map:
            return
        now_sec = now.hour * 3600 + now.minute * 60 + now.second
        date_str = now.strftime("%Y-%m-%d")
        for k in COUNTDOWN_PRAYERS:
            if k in self.minutes_map:
                p_sec = self.minutes_map[k] * 60
                if abs(now_sec - p_sec) <= 5:
                    self._trigger_prayer_notification(k, date_str)
                if self.pre_alert_min > 0 and abs(now_sec - (p_sec - self.pre_alert_min * 60)) <= 5:
                    tag_pre = f"{date_str}_{k}_pre"
                    if tag_pre not in self.notified_today and self.alert_mode != "silent" and self.prayer_alerts.get(k, True):
                        self.notified_today.add(tag_pre)
                        if HAS_PLYER_NOTIF and plyer_notification is not None:
                            try:
                                plyer_notification.notify(
                                    title=f"تنبيه قبل {PRAYER_NAMES_AR[k]}",
                                    message=f"متبقي {self.pre_alert_min} دقائق على الأذان",
                                    app_name="مواقيت سوريا",
                                )
                            except Exception:
                                pass
                if self.iqamah_min > 0 and abs(now_sec - (p_sec + self.iqamah_min * 60)) <= 5:
                    tag_iq = f"{date_str}_{k}_iqamah"
                    if tag_iq not in self.notified_today and self.alert_mode != "silent" and self.prayer_alerts.get(k, True):
                        self.notified_today.add(tag_iq)
                        if HAS_PLYER_NOTIF and plyer_notification is not None:
                            try:
                                plyer_notification.notify(
                                    title=f"إقامة {PRAYER_NAMES_AR[k]}",
                                    message=f"مضت {self.iqamah_min} دقائق على الأذان",
                                    app_name="مواقيت سوريا",
                                )
                            except Exception:
                                pass
        next_key, next_sec = None, None
        for k in COUNTDOWN_PRAYERS:
            if k in self.minutes_map and self.minutes_map[k] * 60 > now_sec:
                next_key, next_sec = k, self.minutes_map[k] * 60
                break
        if next_key is None:
            next_key = "Fajr"
            next_sec = self.minutes_map.get("Fajr", 360) * 60 + 86400
        rem = max(0, next_sec - now_sec)
        self.next_title_lbl.text = ar(f"{PRAYER_NAMES_AR[next_key]} القادمة بعد")
        self.rem_lbl.text = ar(f"{rem // 3600:02d}:{(rem % 3600) // 60:02d}")
        for k in PRAYER_ORDER:
            is_next = k == next_key
            self.rows[k].set_colors(
                fill_color=BURGUNDY_ACTIVE if is_next else (BURGUNDY_MED if k == "Sunrise" else BURGUNDY_PILL),
                border_color=GOLD if is_next else GOLD_DARK,
            )
            self.name_lbls[k].color = TEXT_GOLD if (is_next or k == "Sunrise") else TEXT_LIGHT
            self.time_lbls[k].color = TEXT_GOLD if (is_next or k == "Sunrise") else TEXT_LIGHT

    def _tick(self, *_):
        now = datetime.now(SYRIA_TZ)
        clk_hm = format_hm(now.hour * 60 + now.minute, self.use_12h)
        if self.use_12h:
            hm_part, suf = clk_hm.split()
            self.clock_lbl.text = ar(f"{hm_part}:{now.second:02d} {suf}")
        else:
            self.clock_lbl.text = ar(f"{clk_hm}:{now.second:02d}")
        self._update_qibla_info()
        self._update_countdown(now)


if __name__ == "__main__":
    PrayerApp().run()
