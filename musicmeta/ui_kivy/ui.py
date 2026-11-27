"""
Kivy 控件封装 —— 圆角容器、按钮、字段行、封面视图、状态栏
"""

from kivy.metrics import dp, sp
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image as KivyImage

from . import theme as theme_module


def hex_to_rgba(hex_color, alpha=1.0):
    """#RRGGBB / #RGB -> (r, g, b, a)"""
    value = (hex_color or '#000000').lstrip('#')
    if len(value) == 3:
        value = ''.join(ch * 2 for ch in value)
    try:
        red = int(value[0:2], 16) / 255.0
        green = int(value[2:4], 16) / 255.0
        blue = int(value[4:6], 16) / 255.0
    except (ValueError, IndexError):
        red = green = blue = 0.0
    return (red, green, blue, alpha)


def default_colors():
    return theme_module.get_theme(theme_module.DEFAULT_THEME)


# --------------------------------------------------------------------------
# 容器
# --------------------------------------------------------------------------

class ThemedBox(BoxLayout):
    """带纯色圆角背景的 BoxLayout"""

    def __init__(self, bg='#24283b', radius=None, **kwargs):
        self._radius = radius if radius is not None else dp(10)
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bg_color = Color(*hex_to_rgba(bg))
            self._bg_rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[self._radius] * 4,
            )
        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

    def _sync_canvas(self, *_args):
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size

    def set_bg(self, hex_color):
        self._bg_color.rgba = hex_to_rgba(hex_color)


# --------------------------------------------------------------------------
# 基础控件
# --------------------------------------------------------------------------

def make_label(text, colors=None, font_size=15, color_key='text_primary',
               height=None, halign='left', **kwargs):
    """支持自动换行的标签"""
    colors = colors or default_colors()
    label = Label(
        text=text,
        size_hint_y=None,
        height=height or dp(22),
        font_size=sp(font_size),
        color=hex_to_rgba(colors.get(color_key, colors['text_primary'])),
        halign=halign,
        valign='middle',
        **kwargs
    )
    label.bind(size=lambda widget, size: setattr(widget, 'text_size', (size[0], None)))
    return label


def make_button(text, on_release=None, bg=None, fg='#ffffff', height=None,
                colors=None, font_size=15, width=None, **kwargs):
    """统一样式的按钮"""
    colors = colors or default_colors()
    btn = Button(
        text=text,
        size_hint_y=None,
        height=height or dp(44),
        background_normal='',
        background_down='',
        background_color=hex_to_rgba(bg or colors['primary']),
        color=hex_to_rgba(fg),
        font_size=sp(font_size),
        **kwargs
    )
    if width is not None:
        btn.size_hint_x = None
        btn.width = width
    if on_release is not None:
        btn.bind(on_release=lambda *_a: on_release())
    return btn


def make_header(text, colors=None):
    """分组标题"""
    colors = colors or default_colors()
    return make_label(
        text,
        colors=colors,
        font_size=16,
        color_key='primary',
        height=dp(34),
    )


# --------------------------------------------------------------------------
# 字段行
# --------------------------------------------------------------------------

class FieldRow(BoxLayout):
    """标签 + 输入框，一行"""

    def __init__(self, label_text, value='', readonly=False, multiline=False,
                 colors=None, input_type='text', on_change=None, **kwargs):
        colors = colors or default_colors()
        super().__init__(
            orientation='vertical',
            size_hint_y=None,
            spacing=dp(3),
            **kwargs
        )

        self._label = make_label(
            label_text,
            colors=colors,
            font_size=13,
            color_key='text_secondary',
            height=dp(20),
        )

        self.input = TextInput(
            text='' if value is None else str(value),
            multiline=multiline,
            readonly=readonly,
            input_type=input_type,
            size_hint_y=None,
            height=dp(110) if multiline else dp(46),
            font_size=sp(15),
            padding=[dp(10), dp(10)],
            background_color=hex_to_rgba(colors['bg_card']),
            foreground_color=hex_to_rgba(colors['text_primary']),
            cursor_color=hex_to_rgba(colors['primary']),
            selection_color=hex_to_rgba(colors['primary'], 0.4),
            disabled_foreground_color=hex_to_rgba(colors['text_secondary']),
        )

        self.add_widget(self._label)
        self.add_widget(self.input)

        self.height = self._label.height + self.input.height + self.spacing

        if on_change is not None and not readonly:
            self.input.bind(text=lambda *_a: on_change())

    # ---- 便捷读写 ----

    def get_text(self):
        text = (self.input.text or '').strip()
        return text or None

    def get_int(self):
        text = self.get_text()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    def get_float(self):
        text = self.get_text()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None

    def set_text(self, value):
        self.input.text = '' if value is None else str(value)


# --------------------------------------------------------------------------
# 封面视图
# --------------------------------------------------------------------------

class CoverView(ButtonBehavior, FloatLayout):
    """点击可更换封面的展示区"""

    def __init__(self, colors=None, on_tap=None, height=None, **kwargs):
        colors = colors or default_colors()
        super().__init__(size_hint_y=None, height=height or dp(200), **kwargs)
        self._colors = colors
        self._on_tap = on_tap
        self._has_cover = False

        self.image = KivyImage(
            fit_mode='contain',
            allow_stretch=True,
            keep_ratio=True,
            size_hint=(1, 1),
            pos_hint={'x': 0, 'y': 0},
            opacity=0,
        )
        self.placeholder = Label(
            text='无封面\n点击选择图片',
            font_size=sp(14),
            color=hex_to_rgba(colors['text_secondary']),
            halign='center',
            valign='middle',
        )
        self.placeholder.bind(
            size=lambda widget, size: setattr(widget, 'text_size', (size[0], None))
        )

        self.add_widget(self.image)
        self.add_widget(self.placeholder)

        if on_tap is not None:
            self.bind(on_release=lambda *_a: self._on_tap())

    def show_cover(self, source):
        """source 为空表示清除"""
        if not source:
            self.clear()
            return
        try:
            self.image.source = source
            self.image.reload()
            self.image.opacity = 1
            self.placeholder.opacity = 0
            self._has_cover = True
        except Exception:
            self.clear()

    def clear(self):
        self.image.source = ''
        self.image.opacity = 0
        self.placeholder.opacity = 1
        self._has_cover = False

    def has_cover(self):
        return self._has_cover


# --------------------------------------------------------------------------
# 状态栏
# --------------------------------------------------------------------------

class StatusBar(Label):
    """底部状态提示"""

    def __init__(self, colors=None, **kwargs):
        colors = colors or default_colors()
        super().__init__(
            text='就绪',
            font_size=sp(13),
            height=dp(30),
            size_hint_y=None,
            halign='left',
            valign='middle',
            color=hex_to_rgba(colors['text_secondary']),
            **kwargs
        )
        self._colors = colors
        self.bind(size=lambda widget, size: setattr(widget, 'text_size', (size[0], None)))

    def _show(self, message, color_key):
        self.text = message
        self.color = hex_to_rgba(self._colors.get(color_key, self._colors['text_primary']))

    def show(self, message):
        self._show(message, 'text_primary')

    def show_success(self, message):
        self._show(message, 'success')

    def show_error(self, message):
        self._show(message, 'error')

    def show_warning(self, message):
        self._show(message, 'warning')

    def show_loading(self, message):
        self._show(message, 'accent')
