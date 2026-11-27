"""
Android 平台适配层。

设计原则：所有函数在桌面端都必须安全返回，不允许抛异常，
这样同一份代码既能打包成 APK，也能在本机跑起来调试界面。
"""

import os
import sys

IS_ANDROID = bool(os.environ.get('ANDROID_ARGUMENT')) or sys.platform.startswith('android')


def log(*args):
    """统一日志前缀，方便用 adb logcat 过滤"""
    try:
        print('[musicmeta]', *args)
    except Exception:
        pass


# --------------------------------------------------------------------------
# Activity / Intent
# --------------------------------------------------------------------------

def get_activity():
    """取当前 Activity，兼容新旧 python-for-android"""
    if not IS_ANDROID:
        return None
    try:
        from android import mActivity  # p4a 2021+
        if mActivity is not None:
            return mActivity
    except Exception:
        pass
    try:
        from jnius import autoclass
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        return getattr(PythonActivity, 'mActivity', PythonActivity)
    except Exception as exc:
        log('get_activity 失败:', exc)
        return None


# --------------------------------------------------------------------------
# 权限
# --------------------------------------------------------------------------

def request_legacy_permissions():
    """
    请求传统存储权限（Android 9 及以下必需）。

    在 Android 11+ 上这些权限对共享存储基本失效，需要“所有文件访问”，
    见 has_all_files_access / request_all_files_access。
    """
    if not IS_ANDROID:
        return
    try:
        from android.permissions import request_permissions, Permission
    except Exception as exc:
        log('android.permissions 不可用:', exc)
        return

    wanted = []
    for name in ('READ_EXTERNAL_STORAGE', 'WRITE_EXTERNAL_STORAGE'):
        perm = getattr(Permission, name, None)
        if perm is not None:
            wanted.append(perm)
    if not wanted:
        return
    try:
        request_permissions(wanted)
        log('已请求存储权限:', [str(p) for p in wanted])
    except Exception as exc:
        log('请求存储权限失败:', exc)


def has_all_files_access() -> bool:
    """Android 11+ 的“所有文件访问”（MANAGE_EXTERNAL_STORAGE）是否已授予"""
    if not IS_ANDROID:
        return True
    try:
        from jnius import autoclass
        Environment = autoclass('android.os.Environment')
        return bool(Environment.isExternalStorageManager())
    except Exception as exc:
        log('查询所有文件访问权限失败:', exc)
        return False


def request_all_files_access() -> bool:
    """跳转到系统设置里的“所有文件访问”授权页"""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass
        Intent = autoclass('android.content.Intent')
        Settings = autoclass('android.provider.Settings')
        Uri = autoclass('android.net.Uri')

        activity = get_activity()
        if activity is None:
            return False

        package_name = activity.getPackageName()
        intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
        intent.setData(Uri.parse('package:' + package_name))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try:
            activity.startActivity(intent)
        except Exception:
            # 部分 ROM 没有应用级页面，退回到全局列表
            fallback = Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)
            fallback.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            activity.startActivity(fallback)
        log('已跳转所有文件访问授权页')
        return True
    except Exception as exc:
        log('跳转授权页失败:', exc)
        return False


# --------------------------------------------------------------------------
# 路径
# --------------------------------------------------------------------------

def storage_roots():
    """可用于浏览的根目录列表"""
    if IS_ANDROID:
        candidates = ['/storage/emulated/0', '/sdcard']
        found = [path for path in candidates if os.path.isdir(path)]
        return found or ['/']
    home = os.path.expanduser('~')
    return [home] if os.path.isdir(home) else [os.getcwd()]


def temp_dir() -> str:
    """放封面预览图等临时文件的目录（一定可写）"""
    if IS_ANDROID:
        base = os.environ.get('ANDROID_PRIVATE') or '/data/local/tmp'
        path = os.path.join(base, 'cache')
    else:
        import tempfile
        path = os.path.join(tempfile.gettempdir(), 'musicmeta')
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as exc:
        log('创建临时目录失败:', exc)
        return '/tmp'
    return path


def pretty_path(path: str) -> str:
    """把 /storage/emulated/0 显示成 内部存储"""
    if not path:
        return ''
    for prefix in ('/storage/emulated/0', '/sdcard'):
        if path == prefix:
            return '内部存储'
        if path.startswith(prefix + '/'):
            return '内部存储/' + path[len(prefix) + 1:]
    return path
