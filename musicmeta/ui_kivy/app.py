"""
MusicMeta Kivy 主程序

界面按手机竖屏设计：顶部工具栏 + 可滚动元数据编辑区 + 底部状态栏。
文件选择走内置浏览器（picker.py），不依赖任何桌面 GUI 库。
"""

import os
import sys
import shutil
import tempfile
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

# 让 src.core / src.utils 可导入（无论当前工作目录是什么）
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

from src.core.audio_loader import AudioLoader  # noqa: E402
from src.core.metadata import MetadataField  # noqa: E402

from ui_kivy import androidenv  # noqa: E402
from ui_kivy import theme as theme_module  # noqa: E402
from ui_kivy.picker import PathPickerPopup, ChoicePopup, show_message  # noqa: E402
from ui_kivy.ui import (  # noqa: E402
    CoverView, FieldRow, StatusBar, ThemedBox, make_button, make_header,
    make_label, hex_to_rgba,
)

IMAGE_EXTS = ['.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif']

INT_FIELDS = {'year', 'track_number', 'disc_number', 'disc_total'}
FLOAT_FIELDS = {'bpm'}

FIELD_SPEC = [
    ('header', '基本信息', None),
    ('text', 'title', '标题'),
    ('text', 'artist', '艺术家'),
    ('text', 'album', '专辑'),
    ('text', 'album_artist', '专辑艺术家'),

    ('header', '编号信息', None),
    ('int', 'year', '年份'),
    ('int', 'track_number', '曲目编号'),
    ('int', 'disc_number', '光盘编号'),
    ('int', 'disc_total', '总光盘数'),

    ('header', '分类信息', None),
    ('text', 'genre', '流派'),
    ('text', 'comment', '注释'),

    ('header', '高级信息', None),
    ('text', 'composer', '作曲家'),
    ('text', 'conductor', '指挥家'),
    ('text', 'remixer', '混音师'),
    ('text', 'publisher', '出版商'),
    ('text', 'copyright', '版权'),
    ('text', 'encoded_by', '编码者'),

    ('header', '媒体信息', None),
    ('number', 'bpm', 'BPM'),
    ('text', 'mood', '情绪'),
    ('multi', 'lyrics', '歌词'),

    ('header', '技术信息（只读）', None),
    ('ro', '_duration', '时长'),
    ('ro', '_bitrate', '比特率'),
    ('ro', '_sample_rate', '采样率'),
    ('ro', '_channels', '声道数'),
    ('ro', '_codec', '编解码器'),
    ('ro', '_tags_type', '标签类型'),

    ('header', '文件信息（只读）', None),
    ('ro', '_file_path', '文件路径'),
    ('ro', '_file_size', '文件大小'),
]

# 中文字体候选：Android 系统自带 Noto CJK，桌面端用系统中文字体兜底
FONT_CANDIDATES = [
    os.path.join(APP_ROOT, 'data', 'NotoSansCJKsc-Regular.otf'),
    '/system/fonts/NotoSansCJK-Regular.ttc',
    '/system/fonts/NotoSansCJKsc-Regular.otf',
    '/system/fonts/NotoSansSC-Regular.otf',
    '/system/fonts/DroidSansFallbackFull.ttf',
    '/system/fonts/DroidSansFallback.ttf',
    'C:/Windows/Fonts/msyh.ttc',
    'C:/Windows/Fonts/simhei.ttf',
    '/System/Library/Fonts/PingFang.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
]


def format_duration(seconds):
    if not seconds:
        return ''
    total = int(seconds)
    return '%d:%02d' % (total // 60, total % 60)


def format_size(size):
    if not size:
        return ''
    value = float(size)
    for unit in ('B', 'KB', 'MB', 'GB'):
        if value < 1024:
            return '%.1f %s' % (value, unit)
        value /= 1024
    return '%.1f TB' % value


class MusicMetaApp(App):
    """Kivy 版 MusicMeta"""

    title = 'MusicMeta'

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def build(self):
        self._register_cjk_font()

        self._theme_name = theme_module.DEFAULT_THEME
        self.colors = theme_module.get_theme(self._theme_name)

        self.loader = AudioLoader()
        self.current_path = None
        self.current_metadata = None
        self.fields = {}
        self.readonly_rows = {}
        self._popups = []
        self._dirty = False
        self._cover_cache = None

        try:
            Window.clearcolor = hex_to_rgba(self.colors['bg_main'])
            Window.softinput_mode = 'below_target'
        except Exception as exc:
            androidenv.log('窗口配置失败:', exc)

        Window.bind(on_keyboard=self._on_keyboard)

        self._shell = BoxLayout(orientation='vertical')
        self._rebuild()
        return self._shell

    def on_start(self):
        Clock.schedule_once(self._startup_permissions, 0.6)

    def _startup_permissions(self, *_args):
        if not androidenv.IS_ANDROID:
            return
        androidenv.request_legacy_permissions()
        if not androidenv.has_all_files_access():
            content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(12))
            content.add_widget(make_label(
                'Android 11 及以上需要「所有文件访问」权限，\n'
                '否则无法读写音乐文件的标签。\n\n'
                '点下方按钮，在系统设置里为本应用开启。',
                colors=self.colors,
                font_size=14,
                height=dp(110),
                halign='center',
            ))

            from kivy.uix.popup import Popup

            popup = Popup(
                title='需要存储权限',
                title_color=hex_to_rgba(self.colors['text_primary']),
                separator_color=hex_to_rgba(self.colors['primary']),
                content=content,
                size_hint=(0.9, 0.45),
                background_color=hex_to_rgba(self.colors['bg_card']),
            )
            popup.bind(on_dismiss=lambda *_a: self._untrack(popup))

            row = BoxLayout(orientation='horizontal', size_hint_y=None,
                            height=dp(46), spacing=dp(8))
            row.add_widget(make_button(
                '去授权', colors=self.colors,
                on_release=lambda: androidenv.request_all_files_access(),
            ))
            row.add_widget(make_button(
                '稍后', colors=self.colors, bg=self.colors['border'],
                on_release=popup.dismiss,
            ))
            content.add_widget(row)

            self._track(popup)
            popup.open()

    # ------------------------------------------------------------------
    # 字体 / 主题
    # ------------------------------------------------------------------

    def _register_cjk_font(self):
        """把中文字体注册成 Kivy 默认字体，否则中文会显示成方块"""
        for path in FONT_CANDIDATES:
            if not path or not os.path.exists(path):
                continue
            try:
                LabelBase.register(name='Roboto', fn_regular=path)
                androidenv.log('已注册中文字体:', path)
                return True
            except Exception as exc:
                androidenv.log('字体注册失败 %s: %s' % (path, exc))
        androidenv.log('警告：没有找到可用的中文字体，中文可能显示为方块')
        return False

    def _choose_theme(self):
        popup = ChoicePopup(
            '选择主题',
            theme_module.theme_names(),
            self._apply_theme,
            colors=self.colors,
        )
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    def _apply_theme(self, name):
        if name == self._theme_name:
            return
        self._collect_metadata()
        self._theme_name = name
        self.colors = theme_module.get_theme(name)
        self._rebuild()
        if self.current_metadata is not None:
            self._fill_fields(self.current_metadata)
        self.status.show('已切换主题：%s' % theme_module.THEMES[name]['name'])

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------

    def _rebuild(self):
        """（重新）搭建整个界面，主题切换时复用"""
        self.fields = {}
        self.readonly_rows = {}
        self._shell.clear_widgets()

        Window.clearcolor = hex_to_rgba(self.colors['bg_main'])

        self._shell.add_widget(self._build_toolbar())
        self._shell.add_widget(self._build_action_bar())
        self._shell.add_widget(self._build_body())

        self.status = StatusBar(colors=self.colors)
        self._shell.add_widget(self.status)

    def _build_toolbar(self):
        bar = ThemedBox(
            bg=self.colors['bg_card'],
            radius=0,
            orientation='horizontal',
            size_hint_y=None,
            height=dp(48),
            padding=[dp(12), dp(6)],
            spacing=dp(8),
        )
        bar.add_widget(make_label(
            'MusicMeta', colors=self.colors, font_size=18,
            color_key='primary', height=dp(36),
        ))
        bar.add_widget(make_button(
            '主题', on_release=self._choose_theme, colors=self.colors,
            width=dp(64), height=dp(36), font_size=13,
        ))
        return bar

    def _build_action_bar(self):
        bar = BoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=dp(52),
            padding=[dp(8), dp(4)],
            spacing=dp(6),
        )
        root = self

        def add(text, callback):
            btn = make_button(text, colors=root.colors, height=dp(44), font_size=13)
            btn.size_hint_x = 1
            btn.bind(on_release=lambda *_a: callback())
            bar.add_widget(btn)
            return btn

        add('打开', self._open_audio)
        add('目录', self._open_folder)
        self._save_btn = add('保存', self._save)
        self._save_btn.disabled = True
        add('另存', self._save_as)
        if androidenv.IS_ANDROID:
            add('授权', lambda: androidenv.request_all_files_access())
        return bar

    def _build_body(self):
        colors = self.colors

        content = BoxLayout(
            orientation='vertical',
            size_hint_y=None,
            spacing=dp(8),
            padding=dp(10),
        )
        content.bind(minimum_height=content.setter('height'))

        # ---- 文件信息 ----
        info = ThemedBox(
            bg=colors['bg_card'], orientation='vertical',
            size_hint_y=None, height=dp(62),
            padding=[dp(10), dp(8)],
        )
        self.path_label = make_label(
            '未选择文件', colors=colors, font_size=12,
            height=dp(24), shorten=True, shorten_from='left',
        )
        self.format_label = make_label(
            '', colors=colors, font_size=11,
            color_key='text_secondary', height=dp(20),
        )
        info.add_widget(self.path_label)
        info.add_widget(self.format_label)
        content.add_widget(info)

        # ---- 封面 ----
        cover_card = ThemedBox(
            bg=colors['bg_card'], orientation='vertical',
            size_hint_y=None, height=dp(244),
            padding=[dp(10), dp(8)], spacing=dp(6),
        )
        self.cover_view = CoverView(
            colors=colors, on_tap=self._pick_cover, height=dp(176),
        )
        cover_card.add_widget(self.cover_view)

        cover_buttons = BoxLayout(
            orientation='horizontal', size_hint_y=None,
            height=dp(44), spacing=dp(8),
        )
        cover_buttons.add_widget(make_button(
            '选择封面', on_release=self._pick_cover,
            colors=colors, height=dp(44),
        ))
        cover_buttons.add_widget(make_button(
            '删除封面', on_release=self._remove_cover,
            colors=colors, bg=colors['border'], height=dp(44),
        ))
        cover_card.add_widget(cover_buttons)
        content.add_widget(cover_card)

        # ---- 字段 ----
        for kind, key, label in FIELD_SPEC:
            if kind == 'header':
                content.add_widget(make_header(key, colors))
                continue

            readonly = kind == 'ro'
            multiline = kind == 'multi'
            input_type = 'number' if kind in ('int', 'number') else 'text'

            row = FieldRow(
                label,
                readonly=readonly,
                multiline=multiline,
                colors=colors,
                input_type=input_type,
                on_change=self._mark_dirty,
            )
            if readonly:
                self.readonly_rows[key] = row
            else:
                self.fields[key] = row
            content.add_widget(row)

        scroll = ScrollView(size_hint=(1, 1), bar_width=dp(5))
        scroll.add_widget(content)
        return scroll

    # ------------------------------------------------------------------
    # 状态 / 变更标记
    # ------------------------------------------------------------------

    def _mark_dirty(self):
        if self._dirty:
            return
        self._dirty = True
        if getattr(self, '_save_btn', None) is not None:
            self._save_btn.text = '● 保存'

    def _clear_dirty(self):
        self._dirty = False
        if getattr(self, '_save_btn', None) is not None:
            self._save_btn.text = '保存'

    def _ui(self, func, *args):
        """从后台线程安全地更新 UI"""
        Clock.schedule_once(lambda _dt: func(*args), 0)

    # ------------------------------------------------------------------
    # 弹窗管理（Android 返回键）
    # ------------------------------------------------------------------

    def _track(self, popup):
        self._popups.append(popup)

    def _untrack(self, popup):
        if popup in self._popups:
            self._popups.remove(popup)
        self._refresh_access_hint()

    def _refresh_access_hint(self):
        if not androidenv.IS_ANDROID:
            return
        if androidenv.has_all_files_access():
            if getattr(self, 'status', None):
                self.status.show_success('已获得存储访问权限')

    def _on_keyboard(self, _window, key, *_args):
        if key == 27:  # Android 返回键 / 桌面 ESC
            from kivy.uix.popup import Popup
            opened = [
                child for child in Window.children
                if isinstance(child, Popup) and getattr(child, '_window', None) is not None
            ]
            if opened:
                opened[-1].dismiss()
                return True
        return False

    # ------------------------------------------------------------------
    # 打开文件 / 文件夹
    # ------------------------------------------------------------------

    def _default_start_dir(self):
        if self.current_path:
            return os.path.dirname(self.current_path)
        return androidenv.storage_roots()[0]

    def _open_audio(self):
        popup = PathPickerPopup(
            start_dir=self._default_start_dir(),
            mode='file',
            exts=list(AudioLoader.get_supported_formats().keys()),
            callback=self._load_file,
            colors=self.colors,
        )
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    def _open_folder(self):
        popup = PathPickerPopup(
            start_dir=self._default_start_dir(),
            mode='dir',
            callback=self._scan_folder,
            colors=self.colors,
        )
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    def _scan_folder(self, folder):
        self.status.show_loading('正在扫描 %s ...' % androidenv.pretty_path(folder))

        def worker():
            exts = set(AudioLoader.get_supported_formats().keys())
            found = []
            try:
                for root, _dirs, files in os.walk(folder):
                    for name in files:
                        if os.path.splitext(name)[1].lower() in exts:
                            found.append(os.path.join(root, name))
                    if len(found) > 2000:
                        break
            except Exception as exc:
                self._ui(self.status.show_error, '扫描失败：%s' % exc)
                return
            found.sort()
            self._ui(self._after_scan, folder, found)

        threading.Thread(target=worker, daemon=True).start()

    def _after_scan(self, folder, found):
        if not found:
            self.status.show_warning('未找到音频文件')
            show_message('提示', '这个文件夹里没有找到支持的音频文件。',
                         colors=self.colors)
            return
        self.status.show_success('找到 %d 个音频文件' % len(found))
        if len(found) == 1:
            self._load_file(found[0])
            return

        options = []
        for path in found[:200]:
            options.append((path, os.path.relpath(path, folder)))
        popup = ChoicePopup('选择要编辑的文件', options, self._load_file,
                            colors=self.colors)
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    # ------------------------------------------------------------------
    # 加载 / 填充
    # ------------------------------------------------------------------

    def _load_file(self, path):
        self.status.show_loading('正在加载 %s ...' % os.path.basename(path))

        def worker():
            try:
                metadata = AudioLoader().load(path)
            except Exception as exc:
                self._ui(self._load_failed, str(exc))
                return
            self._ui(self._apply_metadata, metadata, path)

        threading.Thread(target=worker, daemon=True).start()

    def _load_failed(self, message):
        self.status.show_error('加载失败')
        show_message('加载失败', message, colors=self.colors)

    def _apply_metadata(self, metadata, path):
        self.current_metadata = metadata
        self.current_path = path
        self._fill_fields(metadata)
        if getattr(self, '_save_btn', None) is not None:
            self._save_btn.disabled = False
        self._clear_dirty()
        self.status.show_success('已加载：%s' % os.path.basename(path))

    def _fill_fields(self, metadata):
        for key, row in self.fields.items():
            value = getattr(metadata, key, None)
            row.set_text('' if value is None else value)

        readonly_values = {
            '_duration': format_duration(metadata.duration),
            '_bitrate': ('%d kbps' % (metadata.bit_rate // 1000)) if metadata.bit_rate else '',
            '_sample_rate': ('%d Hz' % metadata.sample_rate) if metadata.sample_rate else '',
            '_channels': str(metadata.channels) if metadata.channels else '',
            '_codec': metadata.codec or '',
            '_tags_type': metadata.tags_type or '',
            '_file_path': metadata.file_path or '',
            '_file_size': format_size(metadata.file_size),
        }
        for key, row in self.readonly_rows.items():
            row.set_text(readonly_values.get(key, ''))

        if getattr(self, 'path_label', None) is not None:
            self.path_label.text = metadata.file_path or ''

        format_text = metadata.codec or '未知格式'
        if metadata.duration:
            format_text += ' | ' + format_duration(metadata.duration)
        if metadata.bit_rate:
            format_text += ' | %d kbps' % (metadata.bit_rate // 1000)
        if metadata.file_size:
            format_text += ' | ' + format_size(metadata.file_size)
        if getattr(self, 'format_label', None) is not None:
            self.format_label.text = format_text

        self._refresh_cover(metadata)

    def _refresh_cover(self, metadata):
        if getattr(self, 'cover_view', None) is None:
            return
        if metadata.has_cover():
            preview = self._pil_to_file(metadata.cover_art)
            if preview:
                self.cover_view.show_cover(preview)
                return
        self.cover_view.clear()

    def _pil_to_file(self, pil_image):
        """PIL 图片落盘成 PNG，供 Kivy Image 加载"""
        if pil_image is None:
            return None
        try:
            target = os.path.join(
                androidenv.temp_dir(),
                'cover_%d.png' % id(pil_image),
            )
            pil_image.save(target, format='PNG')
            return target
        except Exception as exc:
            androidenv.log('封面预览生成失败:', exc)
            try:
                handle, target = tempfile.mkstemp(suffix='.png', dir=androidenv.temp_dir())
                os.close(handle)
                pil_image.convert('RGB').save(target, format='PNG')
                return target
            except Exception as exc2:
                androidenv.log('封面预览兜底也失败:', exc2)
                return None

    # ------------------------------------------------------------------
    # 封面
    # ------------------------------------------------------------------

    def _pick_cover(self):
        if self.current_metadata is None:
            show_message('提示', '请先打开一个音频文件。', colors=self.colors)
            return
        popup = PathPickerPopup(
            start_dir=self._default_start_dir(),
            mode='file',
            exts=IMAGE_EXTS,
            callback=self._on_cover_picked,
            title='选择封面图片',
            colors=self.colors,
        )
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    def _on_cover_picked(self, path):
        try:
            from PIL import Image
            image = Image.open(path)
            image.load()
        except Exception as exc:
            show_message('无法读取图片', str(exc), colors=self.colors)
            return
        self.current_metadata.cover_art = image
        self.current_metadata.cover_art_mime = 'image/jpeg'
        self._refresh_cover(self.current_metadata)
        self._mark_dirty()
        self.status.show_success('封面已更新（记得保存）')

    def _remove_cover(self):
        if self.current_metadata is None:
            return
        self.current_metadata.cover_art = None
        self.current_metadata.cover_art_mime = None
        if getattr(self, 'cover_view', None) is not None:
            self.cover_view.clear()
        self._mark_dirty()
        self.status.show('封面已移除（记得保存）')

    # ------------------------------------------------------------------
    # 保存
    # ------------------------------------------------------------------

    def _collect_metadata(self):
        metadata = self.current_metadata
        if metadata is None:
            return
        for key, row in self.fields.items():
            if key in INT_FIELDS:
                setattr(metadata, key, row.get_int())
            elif key in FLOAT_FIELDS:
                setattr(metadata, key, row.get_float())
            else:
                setattr(metadata, key, row.get_text())

    def _save(self):
        metadata = self.current_metadata
        if metadata is None:
            show_message('提示', '请先打开一个音频文件。', colors=self.colors)
            return
        self._collect_metadata()
        self.status.show_loading('正在保存...')

        def worker():
            try:
                AudioLoader().save(metadata)
            except Exception as exc:
                self._ui(self._save_failed, str(exc))
                return
            self._ui(self._save_done)

        threading.Thread(target=worker, daemon=True).start()

    def _save_done(self):
        self._clear_dirty()
        self.status.show_success('保存成功！')

    def _save_failed(self, message):
        self.status.show_error('保存失败')
        hint = message
        if 'Permission' in message or 'EACCES' in message:
            hint += '\n\n提示：需要在系统设置里为本应用开启「所有文件访问」权限。'
        show_message('保存失败', hint, colors=self.colors)

    def _save_as(self):
        metadata = self.current_metadata
        if metadata is None:
            show_message('提示', '请先打开一个音频文件。', colors=self.colors)
            return
        default_name = os.path.basename(self.current_path or 'output.mp3')
        popup = PathPickerPopup(
            start_dir=self._default_start_dir(),
            mode='save',
            callback=self._do_save_as,
            default_name=default_name,
            colors=self.colors,
        )
        popup.bind(on_dismiss=lambda *_a: self._untrack(popup))
        self._track(popup)
        popup.open()

    def _do_save_as(self, target):
        metadata = self.current_metadata
        source = self.current_path
        if metadata is None or not source:
            return
        self._collect_metadata()

        ext = os.path.splitext(target)[1].lower()
        if ext not in AudioLoader.get_supported_formats():
            show_message('格式不支持', '请使用 mp3 / flac / ogg / m4a 等支持的扩展名。',
                         colors=self.colors)
            return

        self.status.show_loading('正在另存为...')

        def worker():
            try:
                # 原实现要求目标文件必须已存在，所以先复制再写标签
                shutil.copy2(source, target)
                AudioLoader().save(metadata, target)
                loaded = AudioLoader().load(target)
            except Exception as exc:
                self._ui(self._save_failed, str(exc))
                return
            self._ui(self._apply_metadata, loaded, target)
            self._ui(self.status.show_success, '已保存到：%s' % os.path.basename(target))

        threading.Thread(target=worker, daemon=True).start()


if __name__ == '__main__':
    MusicMetaApp().run()
