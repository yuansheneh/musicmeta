# MusicMeta Android 版

把 MusicMeta 打包成 APK。**这不是给桌面版换个壳，界面层是重写的。**

## 为什么必须重写

桌面版的界面用的是 CustomTkinter（Tkinter 系），而 Android 上不存在 Tk：

- `python-for-android` 没有 tkinter recipe，也无法交叉编译 Tk
- CustomTkinter 作者明确说明这两者为桌面构建，无法产出 APK
- p4a 维护者也确认 tkinter 在 Android 上不可用

真正能搬到 Android 的只有核心逻辑。因此这里新增了一套并行的界面：

| 目录 | 作用 | 平台 |
|---|---|---|
| `src/core/`、`src/utils/` | 音频标签读写、批量处理 | 通用，**未改动** |
| `src/gui/` | CustomTkinter 桌面界面 | 桌面（保留） |
| `ui_kivy/` | Kivy 界面（本目录新增） | Android + 桌面 |
| `main.py` | Kivy 入口，p4a 要求 | Android |
| `run.py` / `src/main.py` | 桌面入口 | 桌面 |

两个界面共用同一份 `src/core`，桌面版不受影响。

## 打包

CI 在 `.github/workflows/android-apk.yml` 中完成，用 buildozer + Ubuntu runner：

```bash
gh workflow run "Build Android APK"
# 或者直接推到 android-apk 分支，会自动触发
```

产物在 Actions 页面的 `musicmeta-apk` artifact 里，文件名是 `musicmeta-1.0.0-arm64-v8a-debug.apk`（约 22.6 MB）。

## 已验证内容（构建产物层面）

- APK 结构合法：`AndroidManifest.xml`、5 个 dex、14 个 arm64 原生库
- 原生库含 SDL2 / SDL2_ttf / freetype / libpython3.14 / libpybundle
- 依赖已打包：Kivy 2.3.1、mutagen 1.48.1、Pillow 11.3.0
- 应用代码已打包：`main.py`、`ui_kivy/`、`src/core/`
- `MANAGE_EXTERNAL_STORAGE` 权限确实写进了 manifest

**未验证**：没有在真实 Android 设备上运行过，界面渲染、中文字体、权限流程需要你装机确认。


本机构建：buildozer 只能在 Linux 跑，Windows 请用 WSL 或 Docker。

```bash
pip install buildozer cython==0.29.36
buildozer android debug
```

## 存储权限（重要）

Android 11 起，应用不能直接读写共享存储里别人创建的文件。因此：

1. 首次启动会弹窗提示授权
2. 点「授权」→ 跳到系统设置 → 找到 MusicMeta → 开启 **允许访问所有文件**
3. 授权后即可正常读写 `/storage/emulated/0/Music` 等目录

没授权时：应用能列出目录名，但打开文件和保存标签会报权限错误。

## 功能对照

| 桌面版功能 | Android 版 |
|---|---|
| 打开文件 | ✅ 内置文件浏览器（系统 SAF 未接入） |
| 打开文件夹（递归扫描） | ✅ 扫描后在弹窗里选文件 |
| 编辑 22 个标签字段 | ✅ 字段一致 |
| 封面查看 / 替换 / 删除 | ✅ |
| 保存 / 另存为 | ✅ |
| 5 套主题 | ✅ |
| 批量编辑 | ❌ 桌面版自身也只是「开发中」占位 |

## 已知限制

- **签名**：产出的是 debug APK，可直接安装，但上架需要自己签 release。
- **架构**：只构建 `arm64-v8a`。要给老设备用，可在 `buildozer.spec` 的 `android.archs` 加上 `armeabi-v7a`。
- **另存为**：`AudioLoader.save()` 要求目标文件已存在，所以是「复制原文件 → 写入标签」，不支持转码格式。
- **wav / aiff / ape**：可读不可写，桌面版同样如此。
- **SAF**：没有接入 Android 官方文档选择器，用的是应用内目录浏览 + 所有文件访问权限。想上架 Google Play 的话这条路会被拒，需要改成 SAF。
- **中文字体**：运行时从 `/system/fonts/NotoSansCJK-Regular.ttc` 等路径加载系统字体；找不到时会打印警告并回退，中文会显示成方块。
