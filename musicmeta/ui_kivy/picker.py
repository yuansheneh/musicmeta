"""
文件 / 文件夹选择器与通用对话框（纯 Kivy，不依赖 Tkinter）

Android 上没有系统级 Python 文件对话框，这里用内置浏览器替代，
直接用 os.listdir 遍历，因此必须拿到存储读取权限。
"""

import os
from pathlib import Path

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup

from . import androidenv
from .ui import (make_button, make_label, hex_to_rgba, default_colors,
                 ThemedBox)


# --------------------------------------------------------------------------
# 通用消息框
# --------------------------------------------------------------------------

def show_message(title, text, colors=None, on_close=None):
    colors = colors or default_colors()

    content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(12))
    message = make_label(text, colors=colors, font_size=14)
    message.size_hint_y = None
    message.height = dp(20) * max(2, len(str(text)) // 22 + 1)
    content.add_widget(message)

    popup = Popup(
        title=title,
        title_color=hex_to_rgba(colors['text_primary']),
        separator_color=hex_to_rgba(colors['primary']),
        content=content,
        size_hint=(0.9, 0.4),
        auto_dismiss=True,
        background_color=hex_to_rgba(colors['bg_card']),
    )

    ok = make_button('确定', on_release=popup.dismiss, colors=colors)
    content.add_widget(ok)

    if on_close is not None:
        popup.bind(on_dismiss=lambda *_a: on_close())
    popup.open()
    return popup


# --------------------------------------------------------------------------
# 选项弹窗（主题切换等）
# --------------------------------------------------------------------------

class ChoicePopup(Popup):
    def __init__(self, title, options, callback, colors=None, **kwargs):
        colors = colors or default_colors()
        self._callback = callback

        scroll = ScrollView(size_hint=(1, 1))
        grid = GridLayout(cols=1, size_hint_y=None, spacing=dp(4))
        grid.bind(minimum_height=grid.setter('height'))

        for key, label_text in options:
            grid.add_widget(make_button(
                label_text,
                on_release=lambda k=key: self._choose(k),
                colors=colors,
                bg=colors['bg_hover'],
                fg=colors['text_primary'],
            ))
        scroll.add_widget(grid)

        super().__init__(
            title=title,
            title_color=hex_to_rgba(colors['text_primary']),
            separator_color=hex_to_rgba(colors['primary']),
            content=scroll,
            size_hint=(0.85, 0.7),
            background_color=hex_to_rgba(colors['bg_card']),
            **kwargs
        )

    def _choose(self, key):
        self.dismiss()
        if self._callback:
            self._callback(key)


# --------------------------------------------------------------------------
# 路径选择器
# --------------------------------------------------------------------------

class PathPickerPopup(Popup):
    """
    mode:
      'file' —— 选一个文件（exts 过滤扩展名）
      'dir'  —— 选一个文件夹
      'save' —— 输入文件名并选择保存目录
    """

    def __init__(self, start_dir=None, mode='file', exts=None,
                 callback=None, title=None, colors=None,
                 default_name='', **kwargs):
        colors = colors or default_colors()
        self._mode = mode
        self._exts = {ext.lower() for ext in (exts or [])}
        self._callback = callback
        self._current_dir = None

        roots = androidenv.storage_roots()
        self._roots = roots
        initial = start_dir or roots[0]

        # ---- 顶部：当前路径 + 导航按钮 ----
        nav = BoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=dp(42),
            spacing=dp(6),
        )
        self._path_label = make_label(
            androidenv.pretty_path(initial),
            colors=colors,
            font_size=12,
            color_key='text_secondary',
            height=dp(42),
        )
        nav.add_widget(self._path_label)
        nav.add_widget(make_button(
            '上级', on_release=self._go_up, colors=colors,
            width=dp(62), font_size=13,
        ))
        nav.add_widget(make_button(
            '根目录', on_release=self._go_root, colors=colors,
            width=dp(72), font_size=13,
        ))

        # ---- 中间：条目列表 ----
        self._list_grid = GridLayout(cols=1, size_hint_y=None, spacing=dp(2))
        self._list_grid.bind(minimum_height=self._list_grid.setter('height'))

        self._scroll = ScrollView(size_hint=(1, 1), bar_width=dp(4))
        self._scroll.add_widget(self._list_grid)

        # ---- 底部：按模式不同 ----
        footer = BoxLayout(
            orientation='vertical',
            size_hint_y=None,
            spacing=dp(6),
        )
        footer.bind(minimum_height=footer.setter('height'))

        if mode == 'save':
            self._filename_input = self._make_filename_input(colors)
            if default_name:
                self._filename_input.text = default_name
            footer.add_widget(self._filename_input)
            footer.add_widget(make_button(
                '保存到此处', on_release=self._confirm_save, colors=colors,
            ))
        elif mode == 'dir':
            footer.add_widget(make_button(
                '选择当前文件夹', on_release=self._confirm_dir, colors=colors,
            ))
        footer.add_widget(make_button(
            '取消', on_release=self.dismiss, colors=colors,
            bg=colors['border'], font_size=14,
        ))

        body = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        body.add_widget(nav)
        body.add_widget(self._scroll)
        body.add_widget(footer)

        if title is None:
            title = {'file': '选择音频文件', 'dir': '选择文件夹',
                     'save': '另存为'}.get(mode, '选择')
        self._colors = colors

        super().__init__(
            title=title,
            title_color=hex_to_rgba(colors['text_primary']),
            separator_color=hex_to_rgba(colors['primary']),
            content=body,
            size_hint=(0.96, 0.94),
            auto_dismiss=False,
            background_color=hex_to_rgba(colors['bg_card']),
            **kwargs
        )

        self._open_dir(initial)

    # ---- 底部控件 ----

    def _make_filename_input(self, colors):
        from kivy.uix.textinput import TextInput
        return TextInput(
            hint_text='文件名（例如 song.mp3）',
            multiline=False,
            size_hint_y=None,
            height=dp(46),
            font_size=sp(15),
            padding=[dp(10), dp(10)],
            background_color=hex_to_rgba(colors['bg_card']),
            foreground_color=hex_to_rgba(colors['text_primary']),
            hint_text_color=hex_to_rgba(colors['text_secondary']),
            cursor_color=hex_to_rgba(colors['primary']),
        )

    # ---- 目录遍历 ----

    def _open_dir(self, path):
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            path = os.path.dirname(path) or path

        self._current_dir = path
        self._path_label.text = androidenv.pretty_path(path)
        self._list_grid.clear_widgets()

        try:
            entries = sorted(
                os.listdir(path),
                key=lambda name: (not os.path.isdir(os.path.join(path, name)),
                                  name.lower())
            )
        except PermissionError:
            self._list_grid.add_widget(self._hint(
                '没有权限读取此目录\n请点工具栏的「授权」开启所有文件访问'))
            return
        except Exception as exc:
            self._list_grid.add_widget(self._hint('无法读取此目录\n%s' % exc))
            return

        shown = 0
        for name in entries:
            if name.startswith('.'):
                continue
            full = os.path.join(path, name)
            if os.path.isdir(full):
                self._list_grid.add_widget(make_button(
                    '[目录] ' + name,
                    on_release=lambda p=full: self._open_dir(p),
                    colors=self._colors,
                    bg=self._colors['bg_hover'],
                    fg=self._colors['text_primary'],
                    font_size=14,
                ))
                shown += 1
            elif self._mode != 'dir' and self._matches(name):
                self._list_grid.add_widget(make_button(
                    name,
                    on_release=lambda p=full: self._choose_file(p),
                    colors=self._colors,
                    bg=self._colors['bg_card'],
                    fg=self._colors['text_primary'],
                    font_size=14,
                ))
                shown += 1

        if shown == 0:
            self._list_grid.add_widget(self._hint('此目录下没有可选项'))

    def _matches(self, name):
        if not self._exts:
            return True
        return Path(name).suffix.lower() in self._exts

    def _hint(self, text):
        return make_label(
            text,
            colors=self._colors,
            font_size=13,
            color_key='text_secondary',
            height=dp(60),
            halign='center',
        )

    def _go_up(self):
        parent = os.path.dirname(self._current_dir.rstrip('/'))
        if not parent or parent == self._current_dir:
            return
        self._open_dir(parent)

    def _go_root(self):
        self._open_dir(self._roots[0])

    # ---- 确认动作 ----

    def _choose_file(self, path):
        self.dismiss()
        if self._callback:
            self._callback(path)

    def _confirm_dir(self):
        path = self._current_dir
        self.dismiss()
        if self._callback:
            self._callback(path)

    def _confirm_save(self):
        name = (self._filename_input.text or '').strip()
        if not name:
            self._filename_input.hint_text = '请先填写文件名'
            return
        target = os.path.join(self._current_dir, name)
        self.dismiss()
        if self._callback:
            self._callback(target)
