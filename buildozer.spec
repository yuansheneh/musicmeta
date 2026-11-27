[app]

# 应用显示名称
title = MusicMeta

# 包名：org.musicmeta.musicmeta
package.name = musicmeta
package.domain = org.musicmeta

# 源码目录（相对本文件）。python-for-android 要求该目录下存在 main.py
source.dir = musicmeta

# 需要打包的文件类型
source.include_exts = py,png,jpg,jpeg,atlas,json,ttf,otf,ttc

# 不打包的目录 / 文件
source.exclude_dirs = tests,__pycache__,.idea,musicmeta.egg-info
source.exclude_patterns = *.pyc,*.pyo,*.pyd

version = 1.0.0

# 依赖：kivy 提供界面，mutagen 处理音频标签，pillow 处理封面图
requirements = python3,kivy,mutagen,pillow

# 竖屏更适合手机上的表单编辑
orientation = portrait

fullscreen = 0

# ---------------------------------------------------------------------------
# Android 打包参数
# ---------------------------------------------------------------------------

# 传统存储权限（Android 10 及以下）
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# Android 11+ 的“所有文件访问”和 Android 13+ 的媒体读取权限
android.extra_manifest_xml = ./musicmeta/android_manifest_extra.xml

android.api = 33
android.minapi = 21
android.ndk_api = 21

# 只构建 arm64，能显著缩短 CI 时间；如需支持老设备可加 armeabi-v7a
android.archs = arm64-v8a

android.accept_sdk_license = True
android.allow_backup = True

# 没有自定义图标，使用 Kivy 默认图标
# android.icon.filename = %(source.dir)s/data/icon.png

[buildozer]

log_level = 2
warn_on_root = 0
