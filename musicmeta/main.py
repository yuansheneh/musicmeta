#!/usr/bin/env python3
"""
MusicMeta —— Kivy / Android 入口

python-for-android 要求应用根目录存在 main.py，这就是那个入口。
桌面版入口仍然是 run.py / src/main.py（CustomTkinter），两者互不影响。
"""

import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)


def main():
    from ui_kivy.app import MusicMetaApp
    MusicMetaApp().run()


if __name__ == '__main__':
    main()
