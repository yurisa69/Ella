#!/usr/bin/env python3
# Ella 搜索清理：删 Perplexity、百度搜索引擎、显示语音搜索、
# 显示搜索建议、显示热门建议、在隐私浏览中显示（属搜索建议，一并删）。
# 引擎本地清单无 Perplexity（远程配置下发），在装载过滤层按 id/名字剔除
# 百度与 Perplexity，本地百度插件文件同步删除；设置入口删 + 属性强制关，
# 存量已开值也不生效。
from pathlib import Path
import re

FENIX = Path("mobile/android/fenix")
MAIN = FENIX / "app/src/main/java/org/mozilla/fenix"
AC = Path("mobile/android/android-components/components/feature/search/src/main")

def remove_pref(rel, key):
    p = FENIX / rel
    s = p.read_text()
    pat = re.compile(
        r"\n[ ]+<(?:androidx\.preference\.)?(?:Preference|CheckBoxPreference|SwitchPreferenceCompat)\b"
        r"[^>]*?android:key=\"@string/" + key + r"\"[^>]*?/>\n",
        re.S,
    )
    s2, n = pat.subn("\n", s, count=1)
    assert n == 1, f"{rel} {key} 删除计数 {n} != 1"
    assert f'@string/{key}"' not in s2, f"{key} 残留"
    p.write_text(s2)
    print(f"搜索清理：{rel} 移除 {key}")

for key in [
    "pref_key_show_search_suggestions_in_private", # 在隐私浏览中显示（搜索建议子项，先删依赖项）
    "pref_key_show_trending_search_suggestions",   # 显示热门建议
    "pref_key_show_search_suggestions",            # 显示搜索建议
    "pref_key_show_voice_search",                  # 显示语音搜索
]:
    remove_pref("app/src/main/res/xml/search_settings_preferences.xml", key)

def patch(path, old, new, label):
    s = path.read_text()
    assert s.count(old) == 1, f"{label} 锚点计数 {s.count(old)} != 1"
    path.write_text(s.replace(old, new))
    print(f"搜索清理：{label}")

# 设置属性强制关（存量值不生效，赋值为空操作防编译引用断裂）
settings = MAIN / "utils/Settings.kt"
for old, new, label in [
    ("""    val shouldShowSearchSuggestions by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_show_search_suggestions),
            default = true,
        )""",
     """    // Ella：搜索建议已删除，强制关
    val shouldShowSearchSuggestions: Boolean
        get() = false""",
     "搜索建议强制关"),
    ("""    var shouldShowSearchSuggestionsInPrivate by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_show_search_suggestions_in_private),
            default = false,
        )""",
     """    // Ella：隐私浏览搜索建议已删除，强制关
    var shouldShowSearchSuggestionsInPrivate: Boolean
        get() = false
        set(value) {}""",
     "隐私搜索建议强制关"),
    ("""    internal var trendingSearchSuggestionsEnabled by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_show_trending_search_suggestions),
            default = true,
        )""",
     """    // Ella：热门建议已删除，强制关
    internal var trendingSearchSuggestionsEnabled: Boolean
        get() = false
        set(value) {}""",
     "热门建议强制关"),
    ("""    var shouldShowVoiceSearch by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_show_voice_search),
            default = true,
        )""",
     """    // Ella：语音搜索已删除，强制关
    var shouldShowVoiceSearch: Boolean
        get() = false
        set(value) {}""",
     "语音搜索强制关"),
]:
    patch(settings, old, new, label)

# SearchEngineFragment 同步删四个 requirePreference 块及引用
frag = MAIN / "settings/search/SearchEngineFragment.kt"
s = frag.read_text()
blocks = [
    r"\n        val showVoiceSearchPreference =\n            requirePreference<SwitchPreferenceCompat>\(R\.string\.pref_key_show_voice_search\)\.apply \{\n                isChecked = context\.components\.settings\.shouldShowVoiceSearch\n            \}\n\n        initialiseVoiceSearchPreference\(showVoiceSearchPreference\)\n",
    r"\n        val searchSuggestionsPreference =\n            requirePreference<SwitchPreferenceCompat>\(R\.string\.pref_key_show_search_suggestions\)\.apply \{\n                isChecked = context\.components\.settings\.shouldShowSearchSuggestions\n            \}\n",
    r"\n        val trendingSearchSuggestionsPreference =\n            requirePreference<CheckBoxPreference>\(R\.string\.pref_key_show_trending_search_suggestions\)\.apply \{.*?\n            \}\n",
    r"\n        val searchSuggestionsInPrivatePreference =\n            requirePreference<CheckBoxPreference>\(R\.string\.pref_key_show_search_suggestions_in_private\)\.apply \{.*?\n            \}\n",
    r"\n        searchSuggestionsPreference\.onPreferenceChangeListener = SharedPreferenceUpdater\(\)\n",
    r"\n        searchSuggestionsInPrivatePreference\.onPreferenceChangeListener = SharedPreferenceUpdater\(\)\n",
    r"\n        trendingSearchSuggestionsPreference\.onPreferenceChangeListener = SharedPreferenceUpdater\(\)\n",
    r"\n        searchSuggestionsPreference\.setOnPreferenceClickListener \{.*?\n        \}\n",
]
for pat in blocks:
    s2, n = re.subn(pat, "\n", s, count=1, flags=re.S)
    assert n == 1, f"SearchEngineFragment 块删除计数 {n}: {pat[:60]}"
    s = s2
for token in ["pref_key_show_voice_search", "pref_key_show_search_suggestions",
              "pref_key_show_trending_search_suggestions",
              "pref_key_show_search_suggestions_in_private"]:
    assert token not in s, f"SearchEngineFragment {token} 残留"
frag.write_text(s)
print("搜索清理：搜索设置页同步删四项代码")

# 搜索引擎装载过滤：百度、Perplexity（本地+远程下发都剔除）
mw = AC / "java/mozilla/components/feature/search/middleware/SearchMiddleware.kt"
patch(mw,
      """    ): FilteredEngines {
        val hiddenSearchEngines = mutableListOf<SearchEngine>()""",
      """    ): FilteredEngines {
        // Ella：百度、Perplexity 搜索引擎已删除，装载层剔除
        fun isRemovedEngine(engine: SearchEngine): Boolean =
            engine.id.contains("baidu", ignoreCase = true) ||
                engine.id.contains("perplexity", ignoreCase = true) ||
                engine.name.contains("baidu", ignoreCase = true) ||
                engine.name.contains("perplexity", ignoreCase = true) ||
                engine.name.contains("百度")
        val regionList = regionBundle.list.filterNot(::isRemovedEngine)
        val additionalList = allAdditionalSearchEngines.filterNot(::isRemovedEngine)
        val hiddenSearchEngines = mutableListOf<SearchEngine>()""",
      "引擎装载过滤百度/Perplexity")
s = mw.read_text()
for old, new in [
    ("            regionBundle.list.filter { searchEngine ->",
     "            regionList.filter { searchEngine ->"),
    ("        val regionSearchEngineIds = regionBundle.list.map { searchEngine -> searchEngine.id }",
     "        val regionSearchEngineIds = regionList.map { searchEngine -> searchEngine.id }"),
    ("        val additionalSearchEngines = allAdditionalSearchEngines.filter { searchEngine ->",
     "        val additionalSearchEngines = additionalList.filter { searchEngine ->"),
    ("        val additionalAvailableSearchEngines = allAdditionalSearchEngines.filter { searchEngine ->",
     "        val additionalAvailableSearchEngines = additionalList.filter { searchEngine ->"),
]:
    assert s.count(old) == 1, f"过滤引用锚点 {old[:50]} 计数 {s.count(old)}"
    s = s.replace(old, new)
mw.write_text(s)
print("搜索清理：过滤引用切换完成")

# 本地百度插件文件删除 + 通用引擎名单删 baidu
baidu_xml = AC / "assets/searchplugins/baidu.xml"
assert baidu_xml.exists(), "baidu.xml 不存在"
baidu_xml.unlink()
print("搜索清理：删除本地 baidu.xml")
reader = AC / "java/mozilla/components/feature/search/storage/SearchEngineReader.kt"
s = reader.read_text()
assert s.count('        "baidu",\n') == 2
reader.write_text(s.replace('        "baidu",\n', ""))
print("搜索清理：通用引擎名单删 baidu")

print("搜索清理完成")
