#!/usr/bin/env python3
"""补丁7：图标全局换 Firefox Focus 紫狐狸。

资源取同上游树 focus-android 官方矢量（前景/背景/单色）。全局覆盖：
默认与全部备选图标前景、定制页预览前景 ic_firefox（此前漏替换，
定制页默认仍显示正式版火狐）、AppIcon 默认背景、release 旧 webp 删除。
"""
import shutil
from pathlib import Path

focus = Path("mobile/android/focus-android/app/src/main/res")
fenix = Path("mobile/android/fenix/app/src")
foreground = focus / "drawable/ic_launcher_foreground.xml"
background = focus / "drawable/ic_launcher_background.xml"
monochrome = focus / "drawable/ic_launcher_monochrome.xml"
for src in [foreground, background, monochrome]:
    assert src.exists(), f"Focus 图标资源缺失：{src}"

# 默认三件套 main/release
for name, src in [("ic_launcher_foreground.xml", foreground),
                  ("ic_launcher_background.xml", background),
                  ("ic_launcher_monochrome.xml", monochrome)]:
    for flavor in ["main", "release"]:
        dst = fenix / flavor / "res/drawable" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

# 全部备选图标前景 + 定制页预览前景 ic_firefox 全局覆盖为紫狐狸
main_drawable = fenix / "main/res/drawable"
targets = sorted(main_drawable.glob("ic_launcher_foreground*.xml"))
assert targets, "备选图标前景未找到"
targets.append(main_drawable / "ic_firefox.xml")
for name in ["ic_retro_2004.xml", "ic_pixelated.xml", "ic_cuddling.xml",
             "ic_pride.xml", "ic_flaming.xml", "ic_minimal.xml",
             "ic_momo.xml", "ic_cool.xml"]:
    p = main_drawable / name
    if p.exists():
        targets.append(p)
for dst in targets:
    shutil.copyfile(foreground, dst)
print(f"紫狐狸前景全局覆盖 {len(targets)} 处（含 ic_firefox 预览前景）")

# 定制页 AppIcon 默认背景改紫狐狸背景 drawable（原为正式版底色）
app_icon = fenix / "main/java/org/mozilla/fenix/iconpicker/AppIcon.kt"
s = app_icon.read_text()
old = "iconBackground = IconBackground.Color(colorResId = R.color.ic_launcher_background),"
new = "iconBackground = IconBackground.Drawable(R.drawable.ic_launcher_background),"
assert s.count(old) == 1, "AppIcon 默认背景锚点计数异常"
app_icon.write_text(s.replace(old, new))
print("定制页默认图标背景已换紫狐狸背景")

# 自适应图标 XML main/release 默认与圆形
icon_xml = (focus / "mipmap-anydpi/ic_launcher.xml").read_text()
assert "ic_launcher_foreground" in icon_xml
for flavor in ["main", "release"]:
    for name in ["ic_launcher.xml", "ic_launcher_round.xml"]:
        dst = fenix / flavor / "res/mipmap-anydpi" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(icon_xml)

# release 旧版 webp 启动图标删除，避免旧设备/通知回退正式版图标
removed = 0
for webp in (fenix / "release/res").glob("mipmap-*/ic_launcher*.webp"):
    webp.unlink()
    removed += 1
print(f"紫狐狸图标全局替换完成，删除 release 旧 webp {removed} 个")
