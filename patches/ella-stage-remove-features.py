#!/usr/bin/env python3
# Ella 删功能（Fenix）：AI 控制、数据收集、Firefox 实验室、远程改进、
# 赞助商网站、Google Play 评分、自带翻译。
# 入口从设置 XML 删除；功能开关强制关；深层代码残留（导航图/片段类）保留
# 以免误删初始化与编译引用，入口不可达即不运行。
from pathlib import Path
import re

FENIX = Path("mobile/android/fenix")
MAIN = FENIX / "app/src/main/java/org/mozilla/fenix"

def remove_pref(rel, key):
    p = FENIX / rel
    s = p.read_text()
    pat = re.compile(
        r"\n[ ]+<androidx\.preference\.(?:Preference|CheckBoxPreference|SwitchPreferenceCompat)\b"
        r"[^>]*?android:key=\"@string/" + key + r"\"[^>]*?/>\n",
        re.S,
    )
    s2, n = pat.subn("\n", s, count=1)
    assert n == 1, f"{rel} {key} 删除计数 {n} != 1"
    assert f'@string/{key}"' not in s2, f"{key} 残留"
    p.write_text(s2)
    print(f"删功能：{rel} 移除 {key}")

# 设置主页六个入口
for key in [
    "pref_key_ai_controls",        # AI 控制
    "pref_key_data_choices",       # 数据收集
    "pref_key_firefox_labs",       # Firefox 实验室
    "pref_key_remote_improvements",# 远程改进
    "pref_key_rate",               # Google Play 评分
    "pref_key_translation",        # 自带翻译
]:
    remove_pref("app/src/main/res/xml/preferences.xml", key)

# 主页赞助商开关（Contile 赞助商网站 + Pocket 赞助故事）
for key in ["pref_key_enable_contile", "pref_key_pocket_sponsored_stories"]:
    remove_pref("app/src/main/res/xml/home_preferences.xml", key)

def patch(rel, old, new, label):
    p = MAIN / rel
    s = p.read_text()
    assert s.count(old) == 1, f"{label} 锚点计数 {s.count(old)} != 1"
    p.write_text(s.replace(old, new))
    print(f"删功能：{label}")

# HomeSettingsFragment 同步删两个 requirePreference 块，否则打开主页设置崩溃
p = MAIN / "settings/HomeSettingsFragment.kt"
s = p.read_text()
for key in ["pref_key_enable_contile", "pref_key_pocket_sponsored_stories"]:
    pat = re.compile(
        r"\n        requirePreference<CheckBoxPreference>\(R\.string\." + key + r"\)\.apply \{.*?\n        \}\n",
        re.S,
    )
    s2, n = pat.subn("\n", s, count=1)
    assert n == 1, f"HomeSettings {key} 块删除计数 {n}"
    s = s2
p.write_text(s)
print("删功能：主页设置同步删赞助商开关代码")

# AI 控制开关默认关
patch("utils/Settings.kt",
      """    var aiControlsFeatureFlagEnabled by
        booleanPreference(
            key = appContext.getPreferenceKey(R.string.pref_key_enable_ai_controls),
            default = true,
        )""",
      """    var aiControlsFeatureFlagEnabled by
        booleanPreference(
            key = appContext.getPreferenceKey(R.string.pref_key_enable_ai_controls),
            default = false, // Ella：AI 控制已删除
        )""",
      "AI 控制默认关")

# 远程改进（rollouts）默认关
patch("utils/Settings.kt",
      "            default = { appContext.components.nimbus.sdk.rolloutParticipation },",
      "            default = false, // Ella：远程改进已删除",
      "远程改进默认关")

# 赞助商网站：设置默认关 + 配置层强制不展示（存量 true 也不展示）
patch("utils/Settings.kt",
      """    var showContileFeature by
        booleanPreference(
            key = appContext.getPreferenceKey(R.string.pref_key_enable_contile),
            default = true,
        )""",
      """    var showContileFeature by
        booleanPreference(
            key = appContext.getPreferenceKey(R.string.pref_key_enable_contile),
            default = false, // Ella：赞助商网站已删除
        )""",
      "赞助商网站默认关")
patch("home/topsites/TopSitesConfigCreator.kt",
      "                    showProviderTopSites = settings.showContileFeature,",
      "                    showProviderTopSites = false, // Ella：赞助商网站已删除",
      "赞助商网站配置层强制关")

# 自带翻译：引擎永不启用 + 不再主动提供翻译
patch("components/Core.kt",
      """                    isTranslationsEnabled = {
                        TranslationsEnabledSettings.dataStore(context).isEnabled.first()
                    },""",
      "                    isTranslationsEnabled = { false }, // Ella：自带翻译已删除",
      "翻译引擎强制关")
patch("utils/Settings.kt",
      """    var offerTranslation: Boolean by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_translations_offer),
            default = true,
        )""",
      """    var offerTranslation: Boolean by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_translations_offer),
            default = false, // Ella：自带翻译已删除
        )""",
      "翻译提示默认关")

# 清理因此无用的导入（防 -Werror）
patch("components/Core.kt",
      "import org.mozilla.fenix.translations.TranslationsEnabledSettings\n",
      "",
      "删翻译无用导入")
patch("settings/HomeSettingsFragment.kt",
      "import androidx.preference.CheckBoxPreference\n",
      "",
      "删赞助商无用导入")

print("删功能完成")
