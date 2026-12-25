#!/usr/bin/env python3
"""补丁7：默认图标换 Firefox Focus 紫狐狸自适应图标。

资源直接取同上游树 focus-android 的官方矢量（前景/背景/单色），
覆盖 Fenix main 与 release 的默认 ic_launcher；备选图标不动。
"""
import shutil
from pathlib import Path

focus = Path("mobile/android/focus-android/app/src/main/res")
fenix = Path("mobile/android/fenix/app/src")
names = ["ic_launcher_foreground.xml", "ic_launcher_background.xml",
         "ic_launcher_monochrome.xml"]
for name in names:
    src = focus / "drawable" / name
    assert src.exists(), f"Focus 图标资源缺失：{src}"
    for flavor in ["main", "release"]:
        dst = fenix / flavor / "res/drawable" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

icon_xml = (focus / "mipmap-anydpi/ic_launcher.xml").read_text()
assert "ic_launcher_foreground" in icon_xml
for flavor in ["main", "release"]:
    for name in ["ic_launcher.xml", "ic_launcher_round.xml"]:
        dst = fenix / flavor / "res/mipmap-anydpi" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(icon_xml)
print("紫狐狸图标已替换 Fenix 默认图标（main/release）")
