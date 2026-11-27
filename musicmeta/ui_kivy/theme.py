"""
主题色板 —— 与桌面版 src/gui/theme_manager.py 的 THEMES 保持一致

这里不导入任何 GUI 库，方便在无 Kivy 环境下单独测试。
"""

THEMES = {
    "dark": {
        "name": "暗黑模式",
        "colors": {
            "primary": "#8B5CF6",
            "secondary": "#EC4899",
            "accent": "#10B981",
            "bg_main": "#1a1b26",
            "bg_card": "#24283b",
            "bg_hover": "#2f3549",
            "text_primary": "#a9b1d6",
            "text_secondary": "#565f89",
            "border": "#414868",
            "success": "#9ece6a",
            "warning": "#e0af68",
            "error": "#f7768e",
        },
    },
    "light": {
        "name": "明亮模式",
        "colors": {
            "primary": "#7C3AED",
            "secondary": "#EC4899",
            "accent": "#059669",
            "bg_main": "#ffffff",
            "bg_card": "#f9fafb",
            "bg_hover": "#f3f4f6",
            "text_primary": "#1f2937",
            "text_secondary": "#6b7280",
            "border": "#e5e7eb",
            "success": "#059669",
            "warning": "#d97706",
            "error": "#dc2626",
        },
    },
    "ocean": {
        "name": "海洋",
        "colors": {
            "primary": "#0077b6",
            "secondary": "#00b4d8",
            "accent": "#90e0ef",
            "bg_main": "#03045e",
            "bg_card": "#0077b6",
            "bg_hover": "#0096c7",
            "text_primary": "#caf0f8",
            "text_secondary": "#48cae4",
            "border": "#023e8a",
            "success": "#00ff88",
            "warning": "#ffd60a",
            "error": "#ff6b6b",
        },
    },
    "sunset": {
        "name": "日落",
        "colors": {
            "primary": "#ff6b6b",
            "secondary": "#feca57",
            "accent": "#ff9ff3",
            "bg_main": "#2c2c54",
            "bg_card": "#474787",
            "bg_hover": "#68689e",
            "text_primary": "#f5f6fa",
            "text_secondary": "#dcdde1",
            "border": "#778beb",
            "success": "#78e08f",
            "warning": "#f9ca24",
            "error": "#eb4d4b",
        },
    },
    "forest": {
        "name": "森林",
        "colors": {
            "primary": "#2d6a4f",
            "secondary": "#52b788",
            "accent": "#95d5b2",
            "bg_main": "#1b4332",
            "bg_card": "#2d6a4f",
            "bg_hover": "#40916c",
            "text_primary": "#d8f3dc",
            "text_secondary": "#b7e4c7",
            "border": "#74c69d",
            "success": "#95d5b2",
            "warning": "#d4e09b",
            "error": "#e63946",
        },
    },
}

DEFAULT_THEME = "dark"


def get_theme(name: str) -> dict:
    """取色板，未知名称回落到默认主题"""
    return THEMES.get(name, THEMES[DEFAULT_THEME])["colors"]


def theme_names():
    return [(key, value["name"]) for key, value in THEMES.items()]
