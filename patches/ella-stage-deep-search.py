#!/usr/bin/env python3
# Ella 搜索深删（补丁10 ella-stage-search-clean.py 之后运行）：
# 主人定版彻底移除、不许残留：Perplexity、百度搜索引擎、显示语音搜索、
# 显示搜索建议、显示热门建议、在隐私浏览中显示（搜索建议子项）。
# 补丁10 已删设置入口+属性强制关+引擎装载过滤+baidu.xml；本补丁深删
# 代码路径与设置引用：语音搜索全链路（工具栏按钮/状态/Reducer/Feature/
# 小部件/清单 Activity/导航参数/AI 控制注册/意图处理器）、搜索建议与
# 热门建议的 provider 构建、状态字段、私人提示卡、自定义引擎建议字段、
# feature/search 的建议/热门客户端与 URL 读写、百度在 list.json/扩展
# 清单/telemetry/已知域名等残留。Perplexity 本地无源码（远程下发），
# 保留补丁10 装载过滤并在此断言其存在——过滤字符串是唯一允许残留。
# awesomebar/domains/merino-manifest 若在树内一并深删（真实取片含之），
# 不在树内则跳过并打印（临时验证树只有 fenix+feature/search 时）。
from pathlib import Path
import json
import re

FENIX = Path("mobile/android/fenix")
MAIN = FENIX / "app/src/main/java/org/mozilla/fenix"
RES = FENIX / "app/src/main/res"
AC_SEARCH = Path("mobile/android/android-components/components/feature/search/src/main")
AC_AWESOME = Path("mobile/android/android-components/components/feature/awesomebar/src/main")
AC_DOMAINS = Path("mobile/android/android-components/components/browser/domains/src/main")
AC_MERINO = Path("mobile/android/android-components/components/service/merino-manifest/src/main")


def patch(path, old, new, label):
    s = path.read_text()
    assert s.count(old) == 1, f"{label} 锚点计数 {s.count(old)} != 1（{path}）"
    path.write_text(s.replace(old, new))
    print(f"深删：{label}")


def patch_n(path, old, new, label, n):
    s = path.read_text()
    assert s.count(old) == n, f"{label} 锚点计数 {s.count(old)} != {n}（{path}）"
    path.write_text(s.replace(old, new))
    print(f"深删：{label}（{n} 处）")


def patch_re(path, pattern, new, label, n=1):
    s = path.read_text()
    s2, c = re.subn(pattern, new, s, count=n, flags=re.S)
    assert c == n, f"{label} 正则删除计数 {c} != {n}（{path}）"
    path.write_text(s2)
    print(f"深删：{label}")


def delete_file(path, label):
    assert path.exists(), f"{label} 文件不存在：{path}"
    path.unlink()
    print(f"深删：删除文件 {path}")


# 补丁10 装载过滤必须已在（Perplexity 远程下发靠它剔除，本地无源码可删）
mw = AC_SEARCH / "java/mozilla/components/feature/search/middleware/SearchMiddleware.kt"
mw_s = mw.read_text()
for token in ['engine.id.contains("perplexity"', 'engine.id.contains("baidu"',
              'engine.name.contains("百度")']:
    assert token in mw_s, f"补丁10 装载过滤缺失：{token}（本补丁须在补丁10 后运行）"
print("深删：补丁10 百度/Perplexity 装载过滤确认存在（Perplexity 本地无源码，靠过滤剔除远程下发）")

# ---------- 百度残留 ----------
list_json = AC_SEARCH / "assets/search/list.json"
patch_n(list_json, '          "baidu",\n', "", "list.json 删 baidu 可见引擎条目", 3)
patch_n(list_json, ', "baidu"', "", "list.json 删 baidu 分发条目", 3)
patch(list_json,
      """      },
      "CN": {
        "searchDefault": "百度"
      }
    },""",
      """      }
    },""",
      "list.json 删 CN 默认百度块")
json.loads(list_json.read_text())  # 删后仍是合法 JSON

for rel in ["assets/extensions/search/manifest.template.json",
            "assets/extensions/ads/manifest.template.json"]:
    p = AC_SEARCH / rel
    patch(p, '        "https://www.baidu.com/*",\n        "https://m.baidu.com/*",\n', "",
          f"{rel} 删百度域名")
    json.loads(p.read_text().replace("{{", '"').replace("}}", '"')) if False else None

patch(AC_SEARCH / "java/mozilla/components/feature/search/telemetry/Utils.kt",
      """        if (code.isNullOrEmpty() && provider.telemetryId == "baidu" && cleanUri.toString().contains("from=")) {
            code = cleanUri.toString().substringAfter("from=", "").substringBefore("/", "")
        }
""",
      "",
      "telemetry Utils 删百度 from= 分支")

patch(MAIN / "ext/SearchEngine.kt", '        "baidu",\n', "",
      "已知搜索域名名单删 baidu")

# ---------- 设置属性与键（补丁10 强制关桩 + 其余引用一并删） ----------
settings = MAIN / "utils/Settings.kt"
for old, label in [
    ("""    // Ella：搜索建议已删除，强制关
    val shouldShowSearchSuggestions: Boolean
        get() = false

""", "删 shouldShowSearchSuggestions 属性"),
    ("""    // Ella：隐私浏览搜索建议已删除，强制关
    var shouldShowSearchSuggestionsInPrivate: Boolean
        get() = false
        set(value) {}

""", "删 shouldShowSearchSuggestionsInPrivate 属性"),
    ("""    // Ella：热门建议已删除，强制关
    internal var trendingSearchSuggestionsEnabled: Boolean
        get() = false
        set(value) {}

""", "删 trendingSearchSuggestionsEnabled 属性"),
    ("""    // Ella：语音搜索已删除，强制关
    var shouldShowVoiceSearch: Boolean
        get() = false
        set(value) {}

""", "删 shouldShowVoiceSearch 属性"),
    ("""    var showSearchSuggestionsInPrivateOnboardingFinished by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_show_search_suggestions_in_private_onboarding),
            default = false,
        )

""", "删隐私建议提示完成标记属性"),
    ("""    /** Whether the voice search entry point is shown in the display-mode browser toolbar. */
    var showVoiceSearchInDisplayToolbar by
        booleanPreference(
            key = appContext.getPreferenceKey(R.string.pref_key_show_voice_search_in_display_toolbar),
            default = { FxNimbus.features.voiceSearchInDisplayMode.value().enabled },
        )

""", "删 showVoiceSearchInDisplayToolbar 属性"),
]:
    patch(settings, old, "", label)

# 搜索设置页：只剩最近搜索的分类壳去掉，开关保留（最近搜索未在删除项内）
patch(RES / "xml/search_settings_preferences.xml",
      """    <PreferenceCategory
        android:title="@string/preferences_search_engines_suggestions"
        android:selectable="false"
        app:iconSpaceReserved="false"
        android:layout="@layout/preference_category_no_icon_style">
        <SwitchPreferenceCompat
            app:iconSpaceReserved="false"
            android:defaultValue="true"
            android:key="@string/pref_key_show_recent_search_suggestions"
            android:title="@string/preferences_show_recent_search_suggestions" />
    </PreferenceCategory>
""",
      """    <SwitchPreferenceCompat
        app:iconSpaceReserved="false"
        android:defaultValue="true"
        android:key="@string/pref_key_show_recent_search_suggestions"
        android:title="@string/preferences_show_recent_search_suggestions" />
""",
      "搜索设置页删搜索引擎建议分类壳（最近搜索开关保留）")

# 秘密设置页语音开关入口 + 代码
patch_re(RES / "xml/secret_settings_preferences.xml",
         r"\n    <SwitchPreferenceCompat\n      android:defaultValue=\"false\"\n"
         r"      android:key=\"@string/pref_key_show_voice_search_in_display_toolbar\"\n"
         r"      android:title=\"@string/preferences_debug_settings_show_voice_search_in_display_toolbar\"\n"
         r"      app:iconSpaceReserved=\"false\" />",
         "",
         "秘密设置删语音工具栏开关入口")
patch(MAIN / "settings/SecretSettingsFragment.kt",
      """
        requirePreference<SwitchPreferenceCompat>(R.string.pref_key_show_voice_search_in_display_toolbar).apply {
            isVisible = Config.channel.isNightlyOrDebug
            isChecked = context.components.settings.showVoiceSearchInDisplayToolbar
            onPreferenceChangeListener = SharedPreferenceUpdater()
        }
""",
      "",
      "秘密设置删语音工具栏开关代码")

# 设置遥测白名单 + 应用指标赋值删四项引用
frag_settings = MAIN / "settings/SettingsFragment.kt"
for key in ["pref_key_show_search_suggestions", "pref_key_show_voice_search",
            "pref_key_show_search_suggestions_in_private",
            "pref_key_show_trending_search_suggestions"]:
    patch(frag_settings, f"                    getString(R.string.{key}),\n", "",
          f"设置白名单删 {key}")
patch(MAIN / "FenixApplication.kt",
      "            searchSuggestionsEnabled.set(settings.shouldShowSearchSuggestions)\n", "",
      "删 searchSuggestionsEnabled 指标赋值")
patch(MAIN / "FenixApplication.kt",
      "            voiceSearchEnabled.set(settings.shouldShowVoiceSearch)\n", "",
      "删 voiceSearchEnabled 指标赋值")

# preference_keys 与字符串（全部语言）删除
PREF_KEYS = [
    "pref_key_show_search_suggestions",
    "pref_key_show_search_suggestions_in_private",
    "pref_key_show_search_suggestions_in_private_onboarding",
    "pref_key_show_trending_search_suggestions",
    "pref_key_show_voice_search",
    "pref_key_show_voice_search_in_display_toolbar",
]
pk = RES / "values/preference_keys.xml"
for key in PREF_KEYS:
    patch_re(pk, r"\n    <string name=\"" + key + r"\"[^>]*>[^<]*</string>", "",
             f"preference_keys 删 {key}")

STRING_NAMES = [
    "preferences_show_voice_search",
    "preferences_show_search_suggestions",
    "preferences_show_search_suggestions_in_private",
    "preferences_show_trending_search_suggestions",
    "preferences_search_engines_suggestions",
    "voice_search_content_description",
    "voice_search_explainer",
    "search_widget_voice",
    "ai_controls_voice_search_title",
    "ai_controls_voice_search_description",
    "trending_searches_header_2",
    "search_suggestions_onboarding_allow_button",
    "search_suggestions_onboarding_do_not_allow_button",
    "search_suggestions_onboarding_title",
    "search_suggestions_onboarding_text",
    "preferences_debug_settings_show_voice_search_in_display_toolbar",
    "search_add_custom_engine_suggest_url_label",
    "search_add_custom_engine_suggest_string_hint",
    "search_add_custom_engine_suggest_string_example_2",
]
# 英文源必须每名恰删一处（可带前置注释行一并删）；其他语言有则删、无则跳过
en_strings = RES / "values/strings.xml"
for name in STRING_NAMES:
    if name == "preferences_debug_settings_show_voice_search_in_display_toolbar":
        continue  # 在 static_strings.xml，下方单独处理
    if name.startswith("ai_controls_") and f'name="{name}"' not in en_strings.read_text():
        continue  # 补丁8b 深删 AI 控制已删
    patch_re(en_strings,
             r"\n(?:[ ]+<!--[^>]*-->\n)?[ ]+<string name=\"" + name + r"\"[^>]*>.*?</string>",
             "",
             f"strings.xml 删 {name}")
patch_re(RES / "values/static_strings.xml",
         r"\n    <!--  Voice Search in Display Mode toolbar strings  -->"
         r"\n    <!-- Label for toggling voice search visibility in the display-mode toolbar -->"
         r"\n    <string name=\"preferences_debug_settings_show_voice_search_in_display_toolbar\"[^>]*>[^<]*</string>",
         "",
         "static_strings 删语音调试开关标题")
locale_count = 0
for strings_file in sorted(RES.glob("values-*/strings.xml")):
    s = strings_file.read_text()
    orig = s
    for name in STRING_NAMES:
        s = re.sub(r"\n(?:[ ]+<!--[^>]*-->\n)?[ ]+<string name=\"" + name + r"\"[^>]*>.*?</string>",
                   "", s, flags=re.S)
    if s != orig:
        strings_file.write_text(s)
        locale_count += 1
print(f"深删：各语言 strings.xml 同步删上述字符串（改动 {locale_count} 个文件）")

# ---------- 语音搜索深删（Fenix 全链路） ----------
for rel in [
    "widget/VoiceSearchActivity.kt",
    "components/VoiceSearchFeature.kt",
    "components/appstate/VoiceSearchState.kt",
    "components/appstate/VoiceSearchAction.kt",
    "search/VoiceSearchReducer.kt",
    "search/VoiceSearchAIControlFeature.kt",
    "home/intent/SpeechProcessingIntentProcessor.kt",
]:
    delete_file(MAIN / rel, rel)

# 四个 Fragment 的 VoiceSearchFeature 注册接线
for rel in ["home/HomeFragment.kt", "browser/BrowserFragment.kt",
            "library/history/HistoryFragment.kt", "bookmarks/BookmarkFragment.kt"]:
    p = MAIN / rel
    patch(p, "import org.mozilla.fenix.components.VoiceSearchFeature\n", "",
          f"{rel} 删 VoiceSearchFeature 导入")
    patch_re(p,
             r"    private var voiceSearchFeature: ViewBoundFeatureWrapper<VoiceSearchFeature>\? ="
             r"(?: ViewBoundFeatureWrapper\(\)|\n        ViewBoundFeatureWrapper<VoiceSearchFeature>\(\))\n"
             r"    private val voiceSearchLauncher: ActivityResultLauncher<Intent> =\n"
             r"        registerForActivityResult\(ActivityResultContracts\.StartActivityForResult\(\)\) \{ result ->\n"
             r"            voiceSearchFeature\?\.get\(\)\?\.handleVoiceSearchResult\(result\.resultCode, result\.data\)\n"
             r"        \}\n",
             "",
             f"{rel} 删语音 Feature 字段与启动器")
    patch(p, "        voiceSearchFeature = VoiceSearchFeature.register(this, voiceSearchLauncher)\n", "",
          f"{rel} 删语音 Feature 注册")

# AppState / AppStoreReducer 语音状态
patch(MAIN / "components/appstate/AppState.kt",
      " * @property voiceSearchState The [VoiceSearchState] representing the current state of voice search functionality.\n",
      "", "AppState 删 voiceSearchState 文档")
patch(MAIN / "components/appstate/AppState.kt",
      "    val voiceSearchState: VoiceSearchState = VoiceSearchState(),\n", "",
      "AppState 删 voiceSearchState 字段")
patch(MAIN / "components/appstate/AppStoreReducer.kt",
      "import org.mozilla.fenix.search.VoiceSearchReducer\n", "",
      "AppStoreReducer 删 VoiceSearchReducer 导入")
patch_re(MAIN / "components/appstate/AppStoreReducer.kt",
         r"import org\.mozilla\.fenix\.components\.appstate\.VoiceSearchAction\n", "",
         "AppStoreReducer 删 VoiceSearchAction 导入（如有）", n=0) if False else None
patch(MAIN / "components/appstate/AppStoreReducer.kt",
      """
            is VoiceSearchAction ->
                state.copy(voiceSearchState = VoiceSearchReducer.reduce(state.voiceSearchState, action))
""",
      "", "AppStoreReducer 删语音 Action 分支")
# VoiceSearchAction 的导入形态核对：同包无需导入，若残留引用最终断言会抓

# AI 控制注册与排序删语音
patch(MAIN / "components/Components.kt",
      "import org.mozilla.fenix.search.VoiceSearchAIControlFeature\n", "",
      "Components 删 VoiceSearchAIControlFeature 导入")
patch(MAIN / "components/Components.kt",
      """            it.register(
                VoiceSearchAIControlFeature(
                    settings = settings,
                    onUpdateWidget = { SearchWidgetProvider.updateAllWidgets(context) },
                )
            )
""",
      "", "Components 删语音 AI 控制注册")
patch(MAIN / "settings/ai/AIFeatureOrdering.kt",
      "import org.mozilla.fenix.search.VoiceSearchAIControlFeature\n", "",
      "AIFeatureOrdering 删语音导入")
patch(MAIN / "settings/ai/AIFeatureOrdering.kt",
      "        VoiceSearchAIControlFeature.id,\n", "",
      "AIFeatureOrdering 删语音排序项")

# 意图处理器：删 SpeechProcessing 注册；Assist 只开主页搜索不再启动语音
patch(MAIN / "HomeActivity.kt",
      "import org.mozilla.fenix.home.intent.SpeechProcessingIntentProcessor\n", "",
      "HomeActivity 删 SpeechProcessing 导入")
patch(MAIN / "HomeActivity.kt",
      "            SpeechProcessingIntentProcessor(this, components.core.store),\n", "",
      "HomeActivity 删 SpeechProcessing 注册")
patch(MAIN / "home/intent/AssistIntentProcessor.kt",
      "/** Using Firefox as a digital assistant application should start a voice search. */",
      "/** Using Firefox as a digital assistant application should open the home search. */",
      "AssistIntentProcessor 文档改主页搜索")
patch(MAIN / "home/intent/AssistIntentProcessor.kt",
      "                    startVoiceSearch = settings.shouldShowVoiceSearch,\n", "",
      "AssistIntentProcessor 删 startVoiceSearch 参数")
patch_re(MAIN / "home/intent/LensResultIntentProcessor.kt",
         r"Unlike \[SpeechProcessingIntentProcessor\], the\n \* ",
         "The ",
         "LensResultIntentProcessor 删语音处理器引用注释")

# 导航参数 + HomeFragment 传参
patch_re(RES / "navigation/nav_graph.xml",
         r"\n        <argument\n            android:name=\"startVoiceSearch\"\n"
         r"            android:defaultValue=\"false\"\n"
         r"            app:argType=\"boolean\" />",
         "", "nav_graph 删 startVoiceSearch 参数")
patch(MAIN / "home/HomeFragment.kt",
      "                    startVoiceSearch = bundleArgs.getBoolean(START_VOICE_SEARCH),\n", "",
      "HomeFragment 删 startVoiceSearch 传参")
patch(MAIN / "home/HomeFragment.kt",
      '        const val START_VOICE_SEARCH = "startVoiceSearch"\n', "",
      "HomeFragment 删 START_VOICE_SEARCH 常量")

# HomeToolbarComposable 语音启动链路
htc = MAIN / "home/toolbar/HomeToolbarComposable.kt"
patch(htc, "import android.speech.RecognizerIntent\n", "", "HomeToolbar 删 RecognizerIntent 导入")
patch(htc, "import org.mozilla.fenix.components.appstate.VoiceSearchAction.VoiceInputRequested\n", "",
      "HomeToolbar 删 VoiceInputRequested 导入")
patch(htc,
      """// Speculative delay for putting the toolbar in edit mode after an initial voice search request.
@VisibleForTesting internal const val EDIT_TOOLBAR_DELAY_AFTER_VOICE_REQUEST = 1_000L

""", "", "HomeToolbar 删语音延迟常量")
patch(htc,
      """        // Tint the browser action icons outside the address bar (tab counter, menu) with the
        // wallpaper's text color. The page actions inside the address bar (e.g. voice search) keep
        // the default color so they stay legible on the address bar background.""",
      """        // Tint the browser action icons outside the address bar (tab counter, menu) with the
        // wallpaper's text color. The page actions inside the address bar keep the default color
        // so they stay legible on the address bar background.""",
      "HomeToolbar 注释删语音举例")
patch(htc,
      """    private fun configureStartingInSearchMode() {
        if (shouldStartToVoiceSearch()) {
            handleVoiceSearchRequest()
        } else if (directToSearchConfig.startSearch) {
            handleTypedSearchRequest()
        }
    }

    private fun handleVoiceSearchRequest() {
        appStore.dispatch(VoiceInputRequested)

        if (directToSearchConfig.startSearch) {
            coroutineScope.launch {
                // We need to ensure the toolbar is in edit mode to handle the result of the voice search
                // but this might start showing the keyboard while the voice prompt is showing.
                // Add a speculative delay to putting the toolbar in edit mode to ensure the voice prompt
                // gets shown first which would prevent the keyboard also showing.
                // Alternative approaches to be investigated in bug 2025269.
                delay(EDIT_TOOLBAR_DELAY_AFTER_VOICE_REQUEST)

                handleStartingSearch(directToSearchConfig)
            }
        }
    }
""",
      """    private fun configureStartingInSearchMode() {
        if (directToSearchConfig.startSearch) {
            handleTypedSearchRequest()
        }
    }
""",
      "HomeToolbar 删语音启动处理")
patch(htc,
      """
    private fun shouldStartToVoiceSearch() = directToSearchConfig.startVoiceSearch && isSpeechRecognitionAvailable()

    private fun isSpeechRecognitionAvailable() =
        Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).resolveActivity(context.packageManager) != null
""",
      "", "HomeToolbar 删语音可用性判断")
patch(htc,
      """         * @property startSearch Whether to start in search mode. Defaults to `false`.
         * @property startVoiceSearch Whether to start in voice search mode. Defaults to `false`.
""",
      """         * @property startSearch Whether to start in search mode. Defaults to `false`.
""",
      "DirectToSearchConfig 删 startVoiceSearch 文档")
patch(htc, "            val startVoiceSearch: Boolean = false,\n", "",
      "DirectToSearchConfig 删 startVoiceSearch 字段")

# 显示工具栏语音按钮（BrowserToolbarMiddleware）
btm = MAIN / "home/toolbar/BrowserToolbarMiddleware.kt"
patch(btm, "import android.speech.RecognizerIntent\n", "", "显示工具栏删 RecognizerIntent 导入")
patch(btm, "import org.mozilla.fenix.components.appstate.VoiceSearchAction.VoiceInputRequested\n", "",
      "显示工具栏删 VoiceInputRequested 导入")
patch(btm, "import org.mozilla.fenix.home.toolbar.DisplayActions.VoiceSearchClicked\n", "",
      "显示工具栏删 VoiceSearchClicked 导入")
patch(btm,
      """// Speculative delay for putting the toolbar in edit mode after an initial voice search request.
private const val DISPLAY_TOOLBAR_DELAY_AFTER_VOICE_REQUEST = 1_000L

""", "", "显示工具栏删语音延迟常量")
patch(btm, "\n    data object VoiceSearchClicked : DisplayActions()\n", "",
      "显示工具栏删 VoiceSearchClicked 事件")
patch(btm,
      """            is VoiceSearchClicked -> {
                scope.launch {
                    appStore.dispatch(VoiceInputRequested)
                    delay(DISPLAY_TOOLBAR_DELAY_AFTER_VOICE_REQUEST)
                    appStore.dispatch(SearchStarted())
                }
                next(action)
            }
""", "", "显示工具栏删语音点击处理")
patch(btm,
      """                    hint =
                        if (isVoiceSearchEnabledForDisplayToolbar()) {
                            R.string.search_hint_short
                        } else {
                            R.string.search_hint
                        },""",
      """                    hint = R.string.search_hint,""",
      "显示工具栏提示文案去语音分支")
patch(btm,
      """    private fun buildEndPageActions(): List<Action> = buildList {
        if (isVoiceSearchEnabledForDisplayToolbar() && isSpeechRecognitionAvailable()) {
            add(
                ActionButtonRes(
                    drawableResId = iconsR.drawable.mozac_ic_microphone_24,
                    contentDescription = R.string.voice_search_content_description,
                    onClick = VoiceSearchClicked,
                )
            )
        }
    }

    private fun isVoiceSearchEnabledForDisplayToolbar() =
        settings.shouldShowVoiceSearch && settings.showVoiceSearchInDisplayToolbar

    private fun isSpeechRecognitionAvailable() =
        Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).resolveActivity(uiContext.packageManager) != null
""",
      """    private fun buildEndPageActions(): List<Action> = emptyList()
""",
      "显示工具栏删语音按钮构建")

# 编辑工具栏语音按钮与结果观察（BrowserToolbarSearchMiddleware）
bts = MAIN / "search/BrowserToolbarSearchMiddleware.kt"
patch(bts, "import android.speech.RecognizerIntent\n", "", "编辑工具栏删 RecognizerIntent 导入")
patch(bts, "import org.mozilla.fenix.components.appstate.VoiceSearchAction.VoiceInputRequestCleared\n", "",
      "编辑工具栏删 VoiceInputRequestCleared 导入")
patch(bts, "import org.mozilla.fenix.components.appstate.VoiceSearchAction.VoiceInputRequested\n", "",
      "编辑工具栏删 VoiceInputRequested 导入")
patch(bts, "import org.mozilla.fenix.search.EditPageEndActionsInteractions.VoiceSearchButtonClicked\n", "",
      "编辑工具栏删 VoiceSearchButtonClicked 导入")
patch(bts, "import org.mozilla.fenix.telemetry.ACTION_MICROPHONE_CLICKED\n", "",
      "编辑工具栏删 ACTION_MICROPHONE_CLICKED 导入")
patch(bts, "\n    data object VoiceSearchButtonClicked : SearchSelectorEvents()\n", "",
      "编辑工具栏删 VoiceSearchButtonClicked 事件")
patch(bts, "    private var observeVoiceInputJob: Job? = null\n", "",
      "编辑工具栏删语音观察 Job")
patch(bts, "                observeVoiceInputResults(store)\n", "",
      "编辑工具栏删语音结果观察启动")
patch(bts, "                observeVoiceInputJob?.cancel()\n", "",
      "编辑工具栏删语音观察取消")
patch(bts,
      """            is VoiceSearchButtonClicked -> {
                recordAddressBarButtonTapped(
                    ACTION_MICROPHONE_CLICKED,
                    appStore.state.searchState.sourceTabId,
                )
                appStore.dispatch(VoiceInputRequested)
            }

""", "", "编辑工具栏删语音点击处理")
patch(bts,
      """        if (settings.shouldShowVoiceSearch && isSpeechRecognitionAvailable()) {
            add(
                ActionButtonRes(
                    drawableResId = iconsR.drawable.mozac_ic_microphone_24,
                    contentDescription = R.string.voice_search_content_description,
                    onClick = VoiceSearchButtonClicked,
                )
            )
        }
""", "", "编辑工具栏删语音按钮")
patch_re(bts,
         r"\n    private fun observeVoiceInputResults\(store: Store<BrowserToolbarState, BrowserToolbarAction>\) \{.*?\n    \}\n",
         "\n", "编辑工具栏删语音结果观察函数")
patch(bts,
      """
    @VisibleForTesting
    internal fun isSpeechRecognitionAvailable() =
        Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).resolveActivity(uiContext.packageManager) != null
""", "", "编辑工具栏删语音可用性判断")
patch(MAIN / "telemetry/ToolbarTelemetryConstants.kt",
      'const val ACTION_MICROPHONE_CLICKED = "microphone"\n', "",
      "删 ACTION_MICROPHONE_CLICKED 常量")
# 预览用假工具栏的麦克风占位按钮
patch(MAIN / "home/toolbar/BrowserSimpleToolbar.kt",
      """        ActionButtonRes(
            drawableResId = iconsR.drawable.mozac_ic_microphone_24,
            contentDescription = android.R.string.untitled,
            onClick = object : BrowserToolbarEvent {},
        ),
""", "", "预览工具栏删麦克风占位按钮")

# 小部件意图：删 maybeVoiceSearch
swi = MAIN / "widget/SearchWidgetIntents.kt"
patch(swi, "import android.speech.RecognizerIntent\n", "", "小部件意图删 RecognizerIntent 导入")
patch(swi, "import org.mozilla.fenix.widget.VoiceSearchActivity.Companion.SPEECH_PROCESSING\n", "",
      "小部件意图删 SPEECH_PROCESSING 导入")
patch_re(swi,
         r"\n    /\*\*\n     \* Intent that starts a new voice search.*?\n    \}\n",
         "\n", "小部件意图删 maybeVoiceSearch")

# 旧版搜索小部件语音按钮
legacy = FENIX / "app/src/main/java/org/mozilla/gecko/search/SearchWidgetProvider.kt"
patch_n(legacy, "        val voiceSearchIntent = createVoiceSearchIntent(context)\n", "",
        "旧小部件删语音意图创建", 2)
patch_re(legacy, r" *val showMic = \(voiceSearchIntent != null\)\n", "",
         "旧小部件删 showMic", n=2)
patch_re(legacy, r"( *)val layout = getLayout\(layoutSize, showMic\)\n",
         r"\1val layout = getLayout(layoutSize)\n", "旧小部件布局去 showMic", n=2)
patch_re(legacy, r" *voiceSearchIntent,\n", "", "旧小部件删语音意图传参", n=2)
patch_re(legacy,
         r"\n    /\*\* Builds pending intent that starts a new voice search\. \*/\n"
         r"    @VisibleForTesting\n    internal fun createVoiceSearchIntent\(context: Context\): PendingIntent\? =\n"
         r"        SearchWidgetIntents\.maybeVoiceSearch\(context, SearchWidgets\.LEGACY_WIDGET_TYPE\)\?\.let \{ intent ->\n"
         r"            PendingIntent\.getActivity\(\n"
         r"                context,\n                REQUEST_CODE_VOICE,\n                intent,\n"
         r"                IntentUtils\.DEFAULT_PENDING_INTENT_FLAGS,\n            \)\n        \}\n",
         "\n", "旧小部件删 createVoiceSearchIntent")
patch(legacy, "        voiceSearchIntent: PendingIntent?,\n", "",
      "旧小部件 createRemoteViews 删语音参数")
patch(legacy,
      """                R.layout.search_widget_extra_small_v1,
                R.layout.search_widget_extra_small_v2,
                R.layout.search_widget_small_no_mic -> {
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab, textSearchIntent)
                }
                R.layout.search_widget_small -> {
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab_icon, textSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_voice, voiceSearchIntent)
                }
                R.layout.search_widget_medium,
                R.layout.search_widget_large -> {
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab, textSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_voice, voiceSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab_icon, textSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_lens, lensSearchIntent)
                    setTextViewText(R.id.button_search_widget_new_tab, text)
                    // Unlike "small" widget, "medium" and "large" sizes do not have separate layouts
                    // that exclude the microphone and lens icons, which is why we must hide them
                    // accordingly here.
                    setViewVisibility(
                        R.id.button_search_widget_voice,
                        if (voiceSearchIntent == null) View.GONE else View.VISIBLE,
                    )
                    setViewVisibility(""",
      """                R.layout.search_widget_extra_small_v1,
                R.layout.search_widget_extra_small_v2,
                R.layout.search_widget_small_no_mic -> {
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab, textSearchIntent)
                }
                R.layout.search_widget_medium,
                R.layout.search_widget_large -> {
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab, textSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_new_tab_icon, textSearchIntent)
                    setOnClickPendingIntent(R.id.button_search_widget_lens, lensSearchIntent)
                    setTextViewText(R.id.button_search_widget_new_tab, text)
                    // Unlike "small" widget, "medium" and "large" sizes do not have a separate layout
                    // that excludes the lens icon, which is why we must hide it accordingly here.
                    setViewVisibility(""",
      "旧小部件删语音按钮接线")
patch(legacy,
      """            // It's not enough to just hide the microphone on the "small" sized widget due to its design.
            // The "small" widget needs a complete redesign, meaning it needs a new layout file.
""", "", "旧小部件删麦克风注释", )
patch_n(legacy,
        """            // It's not enough to just hide the microphone on the "small" sized widget due to its design.
            // The "small" widget needs a complete redesign, meaning it needs a new layout file.
""", "", "旧小部件删麦克风注释（第二处）", 1) if legacy.read_text().count("hide the microphone") else None
patch(legacy, "        private const val REQUEST_CODE_VOICE = 1\n", "",
      "旧小部件删语音请求码")
patch(legacy,
      """         * Updates all instances of the search widget.
         *
         * This function is used to refresh the widget when its appearance or behavior needs to be changed, for example,
         * when the voice search setting is toggled.
         *""",
      """         * Updates all instances of the search widget.
         *
         * This function is used to refresh the widget when its appearance or behavior needs to be changed.
         *""",
      "旧小部件注释删语音设置举例")
patch(legacy,
      """        internal fun getLayout(size: SearchWidgetProviderSize, showMic: Boolean) =
            when (size) {
                SearchWidgetProviderSize.LARGE -> R.layout.search_widget_large
                SearchWidgetProviderSize.MEDIUM -> R.layout.search_widget_medium
                SearchWidgetProviderSize.SMALL -> {
                    if (showMic) {
                        R.layout.search_widget_small
                    } else {
                        R.layout.search_widget_small_no_mic
                    }
                }""",
      """        internal fun getLayout(size: SearchWidgetProviderSize) =
            when (size) {
                SearchWidgetProviderSize.LARGE -> R.layout.search_widget_large
                SearchWidgetProviderSize.MEDIUM -> R.layout.search_widget_medium
                SearchWidgetProviderSize.SMALL -> R.layout.search_widget_small_no_mic""",
      "旧小部件 getLayout 去语音布局")

# 旧小部件布局删语音按钮，Lens 按钮改贴右端；small 语音布局整删
for rel in ["layout/search_widget_medium.xml", "layout/search_widget_large.xml"]:
    p = RES / rel
    patch_re(p,
             r"\n    <ImageButton\n        android:id=\"@\+id/button_search_widget_voice\".*?/>\n",
             "\n", f"{rel} 删语音按钮")
    patch(p,
          """        android:layout_toStartOf="@id/button_search_widget_voice"
        android:layout_alignWithParentIfMissing="true\"""",
          """        android:layout_alignParentEnd="true\"""",
          f"{rel} Lens 按钮改贴右端")
delete_file(RES / "layout/search_widget_small.xml", "search_widget_small.xml")

# Glance 小部件语音按钮
glance = MAIN / "widget/glance/SearchBarWidgets.kt"
patch(glance,
      "    /** Full width bar with private and voice search buttons separated by a divider. */",
      "    /** Full width bar with a private search button separated by a divider. */",
      "Glance 样式文档删语音（FULL_WIDTH）")
patch(glance,
      "    /** Full width bar with circular image, private and voice search buttons. */",
      "    /** Full width bar with circular image and private search buttons. */",
      "Glance 样式文档删语音（FULL_WIDTH_WITH_LENS）")
patch(glance,
      "    /** Compact bar with a search pill followed by circular private, voice and image search buttons. */",
      "    /** Compact bar with a search pill followed by circular private and image search buttons. */",
      "Glance 样式文档删语音（COMPACT）")
patch(glance,
      """ * @property voiceSearch Intent launched by the voice search button, or null if it is not clickable.
 * @property lensSearch Intent launched by the image search button, or null if it is not clickable.
 * @property showVoice Whether the voice search button is shown, by default when [voiceSearch] is not null.
 * @property showLens Whether the image search button is shown, by default when [lensSearch] is not null.
 */
private class SearchBarState(
    val voiceSearch: Intent?,
    val lensSearch: Intent?,
    val showVoice: Boolean = voiceSearch != null,
    val showLens: Boolean = lensSearch != null,
) {
    companion object {
        fun live(context: Context, widgetType: String): SearchBarState {
            return SearchBarState(
                voiceSearch = SearchWidgetIntents.maybeVoiceSearch(context, widgetType),
                lensSearch = SearchWidgetIntents.maybeLensSearch(context, widgetType),
            )
        }

        /** State for the widget picker preview, which shows every button. */
        val preview =
            SearchBarState(
                voiceSearch = null,
                lensSearch = null,
                showVoice = true,
                showLens = true,
            )
    }
}""",
      """ * @property lensSearch Intent launched by the image search button, or null if it is not clickable.
 * @property showLens Whether the image search button is shown, by default when [lensSearch] is not null.
 */
private class SearchBarState(
    val lensSearch: Intent?,
    val showLens: Boolean = lensSearch != null,
) {
    companion object {
        fun live(context: Context, widgetType: String): SearchBarState {
            return SearchBarState(
                lensSearch = SearchWidgetIntents.maybeLensSearch(context, widgetType),
            )
        }

        /** State for the widget picker preview, which shows every button. */
        val preview =
            SearchBarState(
                lensSearch = null,
                showLens = true,
            )
    }
}""",
      "Glance 状态删语音字段")
patch(glance,
      """        IconButton(privateButton(LocalContext.current, widgetType), filled = false)
        if (state.showVoice) {
            Box(
                modifier =
                    GlanceModifier.width(dividerWidth)
                        .height(dividerHeight)
                        .background(R.color.search_bar_widget_divider),
                content = {},
            )
            IconButton(voiceButton(state), filled = false)
        }
""",
      """        IconButton(privateButton(LocalContext.current, widgetType), filled = false)
""",
      "Glance 全宽栏删语音按钮")
patch_n(glance, "            voiceButton(state).takeIf { state.showVoice },\n", "",
        "Glance 按钮列表删语音", 2)
patch(glance,
      """private fun voiceButton(state: SearchBarState) =
    ActionButtonState(iconsR.drawable.mozac_ic_microphone_24, R.string.search_widget_voice, state.voiceSearch)

""", "", "Glance 删 voiceButton")

# 清单删 VoiceSearchActivity
patch(FENIX / "app/src/main/AndroidManifest.xml",
      """
        <activity android:name=".widget.VoiceSearchActivity"
            android:theme="@style/Theme.AppCompat.Translucent"
            android:taskAffinity=""
            android:excludeFromRecents="true"
            />
""", "", "清单删 VoiceSearchActivity")

# 无用导入清理（语音链路删除后）
patch(MAIN / "home/toolbar/HomeToolbarComposable.kt", "import android.content.Intent\n", "",
      "HomeToolbar 删 Intent 导入")
patch(MAIN / "home/toolbar/HomeToolbarComposable.kt", "import androidx.annotation.VisibleForTesting\n", "",
      "HomeToolbar 删 VisibleForTesting 导入")
patch(MAIN / "home/toolbar/HomeToolbarComposable.kt", "import kotlinx.coroutines.delay\n", "",
      "HomeToolbar 删 delay 导入")
patch(MAIN / "home/toolbar/HomeToolbarComposable.kt", "import kotlinx.coroutines.launch\n", "",
      "HomeToolbar 删 launch 导入")
patch(MAIN / "home/toolbar/BrowserToolbarMiddleware.kt", "import kotlinx.coroutines.delay\n", "",
      "显示工具栏删 delay 导入")
patch(MAIN / "widget/glance/SearchBarWidgets.kt",
      "private val dividerWidth = 1.dp\nprivate val dividerHeight = 24.dp\n", "",
      "Glance 删分隔线尺寸")
patch(MAIN / "widget/glance/SearchBarWidgets.kt", "import androidx.glance.layout.width\n", "",
      "Glance 删 width 导入")


patch(MAIN / "search/BrowserToolbarSearchMiddleware.kt", "import android.content.Intent\n", "",
      "编辑工具栏删 Intent 导入")
patch(MAIN / "home/toolbar/BrowserToolbarMiddleware.kt", "import android.content.Intent\n", "",
      "显示工具栏删 Intent 导入")
patch(MAIN / "components/Components.kt",
      "import org.mozilla.gecko.search.SearchWidgetProvider\n", "",
      "Components 删 SearchWidgetProvider 导入")

# ---------- 搜索建议 / 热门建议深删（Fenix 状态与构建） ----------
delete_file(MAIN / "search/awesomebar/PrivateSuggestionsCard.kt", "PrivateSuggestionsCard.kt")

# SearchFragmentStore：删字段/动作/reducer 分支/判断函数
store = MAIN / "search/SearchFragmentStore.kt"
for old, label in [
    (""" * @property showSearchSuggestionsFromCurrentEngine Whether or not to show search suggestions from the search engine in
 *   the AwesomeBar.
 * @property showSearchSuggestionsHint Whether or not to show search suggestions in private hint panel.
""", "状态文档删建议字段"),
    (" * @property showTrendingSearches Whether the setting for showing trending searches is enabled or disabled.\n",
     "状态文档删热门字段"),
    ("    val showSearchSuggestionsFromCurrentEngine: Boolean,\n", "状态删 showSearchSuggestionsFromCurrentEngine"),
    ("    val showSearchSuggestionsHint: Boolean,\n", "状态删 showSearchSuggestionsHint"),
    ("    val showTrendingSearches: Boolean,\n", "状态删 showTrendingSearches"),
    ("                showSearchSuggestionsHint = false,\n", "EMPTY 删提示字段"),
]:
    patch(store, old, "", label)
patch_n(store, "                showSearchSuggestionsFromCurrentEngine = false,\n", "",
        "EMPTY/reducer 删建议字段关赋值", 4)
patch_n(store, "                showTrendingSearches = false,\n", "",
        "EMPTY/reducer 删热门字段关赋值", 4)
patch(store,
      """        showSearchSuggestionsFromCurrentEngine =
            shouldShowSearchSuggestions(
                browsingMode = browsingMode,
                settings = settings,
            ),
        showSearchSuggestionsHint = false,
""", "", "初始状态删建议/提示字段")
patch(store,
      """        showTrendingSearches =
            shouldShowTrendingSearchSuggestions(
                browsingMode = browsingMode,
                settings = settings,
                isTrendingSuggestionSupported =
                    components.core.store.state.search
                        .selectedOrDefaultSearchEngine(private = browsingMode.isPrivate)
                        ?.trendingUrl != null,
            ),
""", "", "初始状态删热门字段")
patch(store,
      """
    /** Action to enable or disable search suggestions. */
    data class SetShowSearchSuggestions(val show: Boolean) : SearchFragmentAction()
""", "", "删 SetShowSearchSuggestions 动作")
patch(store,
      """
    /** Action when allow search suggestion in private mode hint is tapped. */
    data class AllowSearchSuggestionsInPrivateModePrompt(val show: Boolean) : SearchFragmentAction()
""", "", "删 AllowSearchSuggestionsInPrivateModePrompt 动作")
patch(store,
      """
    /** Action indicating the user allowed to show suggestions in private mode. */
    data object PrivateSuggestionsCardAccepted : SearchFragmentAction()
""", "", "删 PrivateSuggestionsCardAccepted 动作")
patch_n(store,
        """                showSearchSuggestionsFromCurrentEngine =
                    shouldShowSearchSuggestions(action.browsingMode, action.settings),
""", "", "reducer 删建议字段赋值", 2)
patch_n(store,
        """                showTrendingSearches =
                    shouldShowTrendingSearchSuggestions(
                        browsingMode = action.browsingMode,
                        settings = action.settings,
                        isTrendingSuggestionSupported = action.engine.trendingUrl != null,
                    ),
""", "", "reducer 删热门字段赋值", 2)
patch(store,
      """        is SearchFragmentAction.AllowSearchSuggestionsInPrivateModePrompt ->
            state.copy(showSearchSuggestionsHint = action.show)
        is SearchFragmentAction.SetShowSearchSuggestions ->
            state.copy(showSearchSuggestionsFromCurrentEngine = action.show)
""", "", "reducer 删提示/建议动作分支")
patch(store, "        is SearchFragmentAction.PrivateSuggestionsCardAccepted,\n", "",
      "reducer 删私人提示卡动作分支")
patch_re(store,
         r"\n/\*\*\n \* Check whether search suggestions should be shown in the AwesomeBar\..*?\n/\*\*\n \* Check whether search optimization cards",
         "\n/**\n * Check whether search optimization cards",
         "删 shouldShowSearchSuggestions/shouldShowTrendingSearchSuggestions 函数")

# FenixSearchMiddleware：删私人提示与建议开关判断，热门只剩最近搜索
mid = MAIN / "search/FenixSearchMiddleware.kt"
patch(mid, "import org.mozilla.fenix.search.SearchFragmentAction.PrivateSuggestionsCardAccepted\n", "",
      "中间件删 PrivateSuggestionsCardAccepted 导入")
patch(mid,
      """            is PrivateSuggestionsCardAccepted -> {
                updateSearchProviders(store)
            }

""", "", "中间件删私人提示卡处理")
patch(mid,
      """        val shouldShowTrendingSearches =
            store.state.run {
                (showTrendingSearches || showRecentSearches) &&
                    (searchStartedForCurrentUrl || settings.enableHomepageTrendingRecentSearch)
            }""",
      """        val shouldShowRecentSearches =
            store.state.run {
                showRecentSearches &&
                    (searchStartedForCurrentUrl || settings.enableHomepageTrendingRecentSearch)
            }""",
      "中间件热门判断改只剩最近搜索")
patch(mid,
      """        val shouldShowSearchSuggestions =
            with(store.state) {
                !isCurrentUrl(query, currentTabData?.url) && query.isNotBlank()
            }""",
      """        val shouldShowQuerySuggestions =
            with(store.state) {
                !isCurrentUrl(query, currentTabData?.url) && query.isNotBlank()
            }""",
      "中间件局部变量改名避撞")
patch(mid,
      "            shouldShowTrendingSearches || shouldShowSearchSuggestions || shouldShowCurrentWebsiteDetails",
      "            shouldShowRecentSearches || shouldShowQuerySuggestions || shouldShowCurrentWebsiteDetails",
      "中间件可见性判断去热门")
patch(mid,
      """
        val showPrivatePrompt =
            with(store.state) {
                !settings.showSearchSuggestionsInPrivateOnboardingFinished &&
                    browsingModeManager.mode.isPrivate &&
                    !isSearchSuggestionsFeatureEnabled() &&
                    query.isNotBlank() &&
                    !isCurrentUrl(query, currentTabData?.url)
            }

        store.dispatch(SearchFragmentAction.AllowSearchSuggestionsInPrivateModePrompt(showPrivatePrompt))
""", "", "中间件删隐私建议提示派发")
patch_re(mid,
         r"\n    /\*\*\n     \* Check whether search suggestions should be shown in the AwesomeBar\..*?\n    \}\n",
         "\n", "中间件删 isSearchSuggestionsFeatureEnabled")

# AwesomeBarComposable：删私人提示卡块
abc = MAIN / "search/awesomebar/AwesomeBarComposable.kt"
patch_re(abc,
         r"            if \(state\.showSearchSuggestionsHint\) \{.*?\n            \}\n            if \(state\.shouldShowSearchSuggestions\) \{",
         "            if (state.shouldShowSearchSuggestions) {",
         "AwesomeBar 删私人提示卡块")

# 状态映射删建议/热门
mapper = MAIN / "search/awesomebar/SearchFragmentStateMapper.kt"
patch(mapper, "        showSearchSuggestions = showSearchSuggestionsFromCurrentEngine,\n", "",
      "映射删 showSearchSuggestions")
patch(mapper, "        showTrendingSearches = showTrendingSearches,\n", "",
      "映射删 showTrendingSearches")

# Provider 构建器：删搜索引擎建议/热门 provider，快捷引擎只留搜索动作
builder = MAIN / "search/awesomebar/SearchSuggestionsProvidersBuilder.kt"
patch(builder, "import mozilla.components.feature.awesomebar.provider.SearchSuggestionProvider\n", "",
      "构建器删 SearchSuggestionProvider 导入")
patch(builder, "import mozilla.components.feature.awesomebar.provider.TrendingSearchProvider\n", "",
      "构建器删 TrendingSearchProvider 导入")
patch(builder, "import org.mozilla.fenix.components.Core.Companion.METADATA_SHORTCUT_SUGGESTION_LIMIT\n", "",
      "构建器删快捷建议上限导入")
patch(builder, "    val defaultSearchSuggestionProvider: SearchSuggestionProvider\n", "",
      "构建器删默认建议 provider 字段")
patch(builder, "    val defaultTrendingSearchProvider: TrendingSearchProvider\n", "",
      "构建器删默认热门 provider 字段")
patch(builder,
      "    val searchSuggestionProviderMap: MutableMap<SearchEngine, List<AwesomeBar.SuggestionProvider>>\n",
      "    val searchActionProviderMap: MutableMap<SearchEngine, List<AwesomeBar.SuggestionProvider>>\n",
      "构建器 provider 缓存改搜索动作")
patch(builder, "        val trendingSearchBitmap = suggestionIconProvider.getTrendingSearchIconBitmap()\n\n", "",
      "构建器删热门图标")
patch_re(builder,
         r"        defaultSearchSuggestionProvider =\n            SearchSuggestionProvider\(.*?\n            \)\n\n",
         "", "构建器删默认建议 provider 构建")
patch_re(builder,
         r"        defaultTrendingSearchProvider =\n            TrendingSearchProvider\(.*?\n            \)\n\n",
         "", "构建器删默认热门 provider 构建")
patch(builder, "        searchSuggestionProviderMap = HashMap()\n",
      "        searchActionProviderMap = HashMap()\n", "构建器缓存初始化改名")
patch(builder,
      """        if (state.showSearchSuggestions) {
            providersToAdd.addAll(getSelectedSearchSuggestionProvider(state))
        }

""",
      """        if (state.searchEngineSource is SearchEngineSource.Shortcut) {
            providersToAdd.addAll(getSearchActionProviderForEngine(state.searchEngineSource.searchEngine))
        }

""",
      "构建器快捷引擎只加搜索动作")
patch_re(builder,
         r"\n        if \(state\.showTrendingSearches\) \{.*?\n        \}\n\n        return providersToAdd",
         "\n\n        return providersToAdd",
         "构建器删热门 provider 添加")
patch_re(builder,
         r"\n    private fun getSelectedSearchSuggestionProvider\(state: SearchProviderState\): List<AwesomeBar\.SuggestionProvider> \{.*?\n    \}\n",
         "\n", "构建器删 getSelectedSearchSuggestionProvider")
patch(builder,
      """    private fun getSuggestionProviderForEngine(engine: SearchEngine): List<AwesomeBar.SuggestionProvider> {
        return searchSuggestionProviderMap.getOrPut(engine) {
            val searchBitmap = suggestionIconProvider.getSearchIconBitmap()

            val engineForSpeculativeConnects =
                when (browsingModeManager.mode.isPrivate) {
                    true -> null
                    else -> components.core.engine
                }

            listOf(
                SearchActionProvider(
                    searchEngine = engine,
                    store = components.core.store,
                    searchUseCase = searchUseCase,
                    icon = searchBitmap,
                ),
                SearchSuggestionProvider(
                    engine,
                    searchUseCase,
                    components.core.client,
                    limit = METADATA_SHORTCUT_SUGGESTION_LIMIT,
                    mode = SearchSuggestionProvider.Mode.MULTIPLE_SUGGESTIONS,
                    icon = searchBitmap,
                    engine = engineForSpeculativeConnects,
                    filterExactMatch = true,
                    private = browsingModeManager.mode.isPrivate,
                ),
            )
        }
    }""",
      """    private fun getSearchActionProviderForEngine(engine: SearchEngine): List<AwesomeBar.SuggestionProvider> {
        return searchActionProviderMap.getOrPut(engine) {
            listOf(
                SearchActionProvider(
                    searchEngine = engine,
                    store = components.core.store,
                    searchUseCase = searchUseCase,
                    icon = suggestionIconProvider.getSearchIconBitmap(),
                )
            )
        }
    }""",
      "构建器快捷引擎 provider 改只搜索动作")
patch(builder, "     * @property showSearchSuggestions Whether to show search suggestions.\n", "",
      "构建器状态文档删建议")
patch(builder, "     * @property showTrendingSearches Whether to show trending searches.\n", "",
      "构建器状态文档删热门")
patch(builder, "        val showSearchSuggestions: Boolean,\n", "",
      "构建器状态删 showSearchSuggestions")
patch(builder, "        val showTrendingSearches: Boolean,\n", "",
      "构建器状态删 showTrendingSearches")

# 字符串/图标 provider 删热门
ssp = MAIN / "search/awesomebar/SuggestionsStringsProvider.kt"
patch_re(ssp,
         r"\n    /\*\*\n     \* Returns a String for the \"Trending searches\" header\..*?\n    fun forTrendingSearches\(engine: SearchEngine\?\): String\?\n",
         "\n", "字符串 provider 删 forTrendingSearches 接口")
patch_re(ssp,
         r"\n    /\*\*\n     \* Provides a string that serves as a header for trending searches\..*?\n    \}\n",
         "\n", "字符串 provider 删 forTrendingSearches 实现")
sip = MAIN / "search/awesomebar/SuggestionIconProvider.kt"
patch_re(sip,
         r"\n    /\*\*\n     \* Provides a trending search icon.*?\n    fun getTrendingSearchIconBitmap\(\): Bitmap\?\n",
         "\n", "图标 provider 删热门图标接口")
patch_re(sip,
         r"\n    private val trendingSearchIconBitmapInstance: Bitmap\? by lazy \{.*?\n    \}\n",
         "\n", "图标 provider 删热门图标实例")
patch(sip,
      """
    override fun getTrendingSearchIconBitmap(): Bitmap? {
        return trendingSearchIconBitmapInstance
    }
""", "", "图标 provider 删热门图标实现")

# Fx 建议评分注释/导入去 SearchSuggestionProvider
patch(MAIN / "search/awesomebar/FxSuggestionExperimentScorer.kt",
      "import mozilla.components.feature.awesomebar.provider.SearchSuggestionProvider\n", "",
      "Fx 评分删 SearchSuggestionProvider 导入")
patch(MAIN / "search/awesomebar/FxSuggestionExperimentScorer.kt",
      """ * The score is set to guarantee the suggestions are scored lower than that of [SearchSuggestionProvider], which is
 * intended to have the lowest priority among the search providers. This also guarantees that the suggestions will be
 * put at the top of its group.""",
      """ * The score is set to guarantee the suggestions are scored lower than the search term suggestions. This also
 * guarantees that the suggestions will be put at the top of its group.""",
      "Fx 评分注释去搜索引擎建议")

# MetricController 删建议/热门 facts 分支
mc = MAIN / "components/metrics/MetricController.kt"
patch(mc, "import mozilla.components.feature.awesomebar.provider.SearchSuggestionProvider\n", "",
      "MetricController 删 SearchSuggestionProvider 导入")
patch(mc,
      """            Component.FEATURE_AWESOMEBAR to AwesomeBarFacts.Items.SEARCH_SUGGESTION_CLICKED -> {
                Awesomebar.searchSuggestionClicked.record(NoExtras())
            }
            Component.FEATURE_AWESOMEBAR to AwesomeBarFacts.Items.TRENDING_SEARCH_SUGGESTION_CLICKED -> {
                Awesomebar.trendingSearchSuggestionClicked.record(
                    Awesomebar.TrendingSearchSuggestionClickedExtra(position = value?.toInt() ?: 0)
                )
            }
""", "", "MetricController 删建议/热门点击分支")
patch(mc,
      """            Component.FEATURE_AWESOMEBAR to AwesomeBarFacts.Items.TRENDING_SEARCH_SUGGESTIONS_DISPLAYED -> {
                Awesomebar.trendingSearchSuggestionsDisplayed.record(
                    Awesomebar.TrendingSearchSuggestionsDisplayedExtra(count = value?.toInt() ?: 0)
                )
            }
""", "", "MetricController 删热门展示分支")
patch(mc, "                        is SearchSuggestionProvider -> PerfAwesomebar.searchEngineSuggestions\n", "",
      "MetricController 删建议 provider 性能分支")

# SupportUtils 删搜索建议 SUMO 主题（仅私人提示卡在用）
patch(MAIN / "settings/SupportUtils.kt",
      '        SEARCH_SUGGESTION("how-search-firefox-preview"),\n', "",
      "SupportUtils 删 SEARCH_SUGGESTION 主题")

# 搜索设置页残留函数（补丁10 后 initialiseVoiceSearchPreference/getSelectedSearchEngine 还在）
sef = MAIN / "settings/search/SearchEngineFragment.kt"
patch(sef, "import androidx.core.content.edit\n", "", "搜索设置页删 edit 导入")
patch(sef, "import mozilla.components.browser.state.search.SearchEngine\n", "",
      "搜索设置页删 SearchEngine 导入")
patch(sef,
      """    /**
     * Updates all search widgets. This is necessary when the visibility of the voice search button changes, as the
     * widget needs to be redrawn.
     *""",
      """    /**
     * Updates all search widgets. This is necessary when a setting changes what the widget shows, as the widget
     * needs to be redrawn.
     *""",
      "搜索设置页小部件注释去语音")
patch_re(sef,
         r"\n    /\*\*\n     \* Gets the currently selected search engine.*?\n    \}\n",
         "\n", "搜索设置页删 getSelectedSearchEngine")
patch_re(sef,
         r"\n    /\*\*\n     \* Initialises the \"Show voice search\" preference\..*?\n    \}\n",
         "\n", "搜索设置页删 initialiseVoiceSearchPreference")

# 自定义搜索引擎表单删建议 API 字段
save_frag = MAIN / "settings/search/SaveSearchEngineFragment.kt"
patch(save_frag,
      """            val url = it.resultUrls[0]
            val suggestUrl = it.suggestUrl ?: ""
            binding.editEngineName.setText(it.name)
            binding.editSearchString.setText(url.toEditableUrl())
            binding.editSuggestString.setText(suggestUrl.toEditableUrl())""",
      """            val url = it.resultUrls[0]
            binding.editEngineName.setText(it.name)
            binding.editSearchString.setText(url.toEditableUrl())""",
      "自定义引擎表单删建议回填")
patch(save_frag, "        binding.customSearchSuggestionsLearnMoreWrapper.setOnClickListener(learnMoreListener)\n",
      "", "自定义引擎表单删建议了解更多接线")
patch(save_frag, "        binding.customSearchEngineSuggestStringField.error = \"\"\n", "",
      "自定义引擎表单删建议错误清理")
patch(save_frag,
      """        val suggestString = binding.editSuggestString.text?.toString() ?: ""

        if (checkForErrors(name, searchString, suggestString)) {""",
      """
        if (checkForErrors(name, searchString)) {""",
      "自定义引擎表单删建议取值")
patch(save_frag,
      """                    icon = requireComponents.core.icons.loadIcon(IconRequest(searchString)).await().bitmap,
                    suggestUrl = suggestString.toSearchUrl(),
                )""",
      """                    icon = requireComponents.core.icons.loadIcon(IconRequest(searchString)).await().bitmap,
                    suggestUrl = null,
                    trendingUrl = null,
                )""",
      "自定义引擎更新清建议/热门 URL")
patch(save_frag,
      """                            requireComponents.core.icons.loadIcon(IconRequest(searchString)).await().bitmap,
                            suggestUrl = suggestString.toSearchUrl(),
                            isGeneral = true,""",
      """                            requireComponents.core.icons.loadIcon(IconRequest(searchString)).await().bitmap,
                            isGeneral = true,""",
      "自定义引擎新建去建议 URL")
patch(save_frag,
      "    private fun checkForErrors(name: String, searchString: String, suggestString: String): Boolean {",
      "    private fun checkForErrors(name: String, searchString: String): Boolean {",
      "自定义引擎校验删建议参数")
patch(save_frag,
      """            suggestString.isNotBlank() && !suggestString.contains("%s") -> {
                binding.customSearchEngineSuggestStringField.error =
                    resources.getString(R.string.search_add_custom_engine_error_missing_template)
                true
            }
""", "", "自定义引擎校验删建议分支")
patch_re(RES / "layout/fragment_save_search_engine.xml",
         r"\n        <TextView\n            android:layout_width=\"wrap_content\"\n"
         r"            android:layout_height=\"wrap_content\"\n"
         r"            android:layout_marginStart=\"4dp\"\n"
         r"            android:text=\"@string/search_add_custom_engine_suggest_url_label\".*?"
         r"        </LinearLayout>\n",
         "\n", "自定义引擎布局删建议字段块")

patch(MAIN / "search/awesomebar/AwesomeBarComposable.kt",
      "import org.mozilla.fenix.settings.SupportUtils\n", "", "AwesomeBar 删 SupportUtils 导入")
patch(MAIN / "search/awesomebar/AwesomeBarComposable.kt", "import org.mozilla.fenix.R\n", "",
      "AwesomeBar 删 R 导入")
patch(MAIN / "search/FenixSearchMiddleware.kt",
      "import org.mozilla.fenix.browser.browsingmode.BrowsingMode\n", "",
      "中间件删 BrowsingMode 导入")
patch(MAIN / "search/SearchFragmentStore.kt", "import androidx.annotation.VisibleForTesting\n", "",
      "状态存储删 VisibleForTesting 导入")

# ---------- feature/search 深删 ----------
AC_JAVA = AC_SEARCH / "java/mozilla/components/feature/search"
for rel in [
    "suggestions/SearchSuggestionClient.kt",
    "suggestions/Parser.kt",
    "trendingsearches/TrendingSearchClient.kt",
    "widget/BaseVoiceSearchActivity.kt",
]:
    delete_file(AC_JAVA / rel, rel)

# ext/SearchEngine：删建议/热门 URL 构建与参数
ext = AC_JAVA / "ext/SearchEngine.kt"
patch_n(ext, "    suggestUrl: String? = null,\n    trendingUrl: String? = null,\n", "",
        "ext 删 suggest/trending 参数", 2)
patch_n(ext, "        suggestUrl = suggestUrl,\n        trendingUrl = trendingUrl,\n", "",
        "ext 删 suggest/trending 赋值", 2)
patch_re(ext,
         r"\n/\*\* Whether this \[SearchEngine\] has a \[SearchEngine\.suggestUrl\].*?\n/\*\* Builds a URL to search",
         "\n/** Builds a URL to search",
         "ext 删 canProvide/buildSuggestionsURL/buildTrendingURL")
patch_re(ext,
         r"\n/\*\*\n \* Creates an URL to retrieve search suggestions.*?\n/\*\*\n \* Returns this engine",
         "\n/**\n * Returns this engine",
         "ext 删 buildSuggestionsURL(accessPoint)")
patch(ext,
      """        copy(
            resultUrls = it.resultUrls,
            suggestUrl = it.suggestUrl,
            trendingUrl = it.trendingUrl,
        )""",
      """        copy(
            resultUrls = it.resultUrls,
        )""",
      "ext atAccessPoint 只换结果 URL")

# SearchUrlBuilder 删建议/热门构建
sub = AC_JAVA / "internal/SearchUrlBuilder.kt"
patch(sub,
      """
    fun buildSuggestionUrl(searchTerms: String): String? {
        val template = searchEngine.suggestUrl ?: return null
        return buildUrl(template, searchTerms)
    }

    fun buildTrendingUrl(): String? {
        val template = searchEngine.trendingUrl ?: return null
        return buildUrl(template, "")
    }
""", "", "SearchUrlBuilder 删建议/热门 URL 构建")

# Reader：不解析建议/热门 URL
reader = AC_JAVA / "storage/SearchEngineReader.kt"
patch(reader,
      'internal const val URL_TYPE_SUGGEST_JSON = "application/x-suggestions+json"\n'
      'internal const val URL_TYPE_TRENDING_JSON = "application/x-trending+json"\n',
      "", "Reader 删建议/热门 URL 类型常量")
patch(reader, "        var suggestUrl: String? = null\n        var trendingUrl: String? = null\n", "",
      "Reader 删 builder 建议/热门字段")
patch(reader, "                suggestUrl = suggestUrl,\n                trendingUrl = trendingUrl,\n", "",
      "Reader 删建议/热门赋值")
patch(reader,
      """            URL_TYPE_SUGGEST_JSON -> builder.suggestUrl = url
            URL_TYPE_TRENDING_JSON -> builder.trendingUrl = url
""", "", "Reader 删建议/热门 Url 解析分支")
patch(reader,
      "        // SearchEngine's own resultUrls, suggestUrl and trendingUrl are the default access point's, so reuse that\n",
      "        // SearchEngine's own resultUrls are the default access point's, so reuse that\n",
      "Reader 注释去建议/热门")
patch(reader,
      """        builder.resultsUrls.addAll(accessPoint.resultUrls)
        builder.suggestUrl = accessPoint.suggestUrl
        builder.trendingUrl = accessPoint.trendingUrl
""",
      """        builder.resultsUrls.addAll(accessPoint.resultUrls)
""",
      "Reader applyUrls 只结果 URL")
patch_re(reader,
         r"            suggestUrl =\n                urls\.suggestions\?\.let \{ suggestions ->.*?\n                \},\n"
         r"            trendingUrl =\n                urls\.trending\?\.let \{ trending ->.*?\n                \},\n",
         "", "Reader 远程配置不读建议/热门 URL")

# Writer：不写建议/热门 URL
writer = AC_JAVA / "storage/SearchEngineWriter.kt"
patch_re(writer,
         r"\n        searchEngine\.suggestUrl\?\.let \{ url ->.*?\n        \}\n\n        searchEngine\.trendingUrl\?\.let \{ url ->.*?\n        \}\n",
         "\n", "Writer 删建议/热门 URL 写出")

# 内置引擎插件 XML 剥建议/热门 Url 元素
plugin_count = 0
plugin_elems = 0
for xml in sorted((AC_SEARCH / "assets/searchplugins").glob("*.xml")):
    s = xml.read_text()
    s2, c = re.subn(
        r"[ ]*<Url type=\"application/x-(?:suggestions|trending)\+json\"[^>]*(?:/>|>.*?</Url>)\n",
        "", s, flags=re.S)
    if c:
        assert "x-suggestions" not in s2 and "x-trending" not in s2, f"{xml} 建议/热门 Url 残留"
        xml.write_text(s2)
        plugin_count += 1
        plugin_elems += c
assert plugin_elems > 0, "searchplugins 未剥到任何建议/热门 Url"
print(f"深删：searchplugins 剥建议/热门 Url 元素 {plugin_elems} 个（{plugin_count} 个文件）")

# AppSearchWidgetProvider 删语音 API 与接线
asp = AC_JAVA / "widget/AppSearchWidgetProvider.kt"
patch(asp, "import mozilla.components.feature.search.widget.BaseVoiceSearchActivity.Companion.SPEECH_PROCESSING\n",
      "", "小部件基类删 SPEECH_PROCESSING 导入")
patch_n(asp,
        """        val textSearchIntent = createTextSearchIntent(context)
        val voiceSearchIntent = createVoiceSearchIntent(context)
""",
        """        val textSearchIntent = createTextSearchIntent(context)
""",
        "小部件基类删语音意图创建", 2)
patch_re(asp, r" *voiceSearchIntent = voiceSearchIntent,\n", "",
         "小部件基类删语音意图传参", n=2)
patch(asp,
      """
    /** If the microphone will appear on the Search Widget and the user can perform a voice search. */
    abstract fun shouldShowVoiceSearch(context: Context): Boolean

    /** Activity that extends BaseVoiceSearchActivity. */
    abstract fun voiceSearchActivity(): Class<out BaseVoiceSearchActivity>
""", "", "小部件基类删语音抽象 API")
patch_re(asp,
         r"\n    /\*\* Builds pending intent that starts a new voice search\. \*/\n"
         r"    @VisibleForTesting\n    internal fun createVoiceSearchIntent\(context: Context\): PendingIntent\? \{.*?\n    \}\n",
         "\n", "小部件基类删 createVoiceSearchIntent")
patch(asp,
      """    private fun updateWidgetLayout(
        context: Context,
        appWidgetId: Int,
        appWidgetManager: AppWidgetManager,
        voiceSearchIntent: PendingIntent?,
        textSearchIntent: PendingIntent,
    ) {
        val currentWidth = appWidgetManager.getAppWidgetOptions(appWidgetId).getInt(OPTION_APPWIDGET_MIN_WIDTH)
        val layoutSize = getLayoutSize(currentWidth)
        // It's not enough to just hide the microphone on the "small" sized widget due to its design.
        // The "small" widget needs a complete redesign, meaning it needs a new layout file.
        val showMic = (voiceSearchIntent != null)
        val layout = getLayout(layoutSize, showMic)
        val text = getText(layoutSize, context)

        val views = createRemoteViews(context, layout, textSearchIntent, voiceSearchIntent, text)""",
      """    private fun updateWidgetLayout(
        context: Context,
        appWidgetId: Int,
        appWidgetManager: AppWidgetManager,
        textSearchIntent: PendingIntent,
    ) {
        val currentWidth = appWidgetManager.getAppWidgetOptions(appWidgetId).getInt(OPTION_APPWIDGET_MIN_WIDTH)
        val layoutSize = getLayoutSize(currentWidth)
        val layout = getLayout(layoutSize)
        val text = getText(layoutSize, context)

        val views = createRemoteViews(context, layout, textSearchIntent, text)""",
      "小部件基类布局去语音")
patch(asp,
      """    private fun createRemoteViews(
        context: Context,
        layout: Int,
        textSearchIntent: PendingIntent,
        voiceSearchIntent: PendingIntent?,
        text: String?,
    ): RemoteViews {
        return RemoteViews(context.packageName, layout).apply {
            setSearchWidgetIcon(context)
            setMicrophoneIcon()
            when (layout) {
                R.layout.mozac_search_widget_extra_small_v1,
                R.layout.mozac_search_widget_extra_small_v2,
                R.layout.mozac_search_widget_small_no_mic -> {
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab,
                        textSearchIntent,
                    )
                }
                R.layout.mozac_search_widget_small -> {
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab,
                        textSearchIntent,
                    )
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_voice,
                        voiceSearchIntent,
                    )
                }
                R.layout.mozac_search_widget_medium,
                R.layout.mozac_search_widget_large -> {
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab,
                        textSearchIntent,
                    )
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_voice,
                        voiceSearchIntent,
                    )
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab_icon,
                        textSearchIntent,
                    )
                    setTextViewText(R.id.mozac_button_search_widget_new_tab, text)

                    // Unlike "small" widget, "medium" and "large" sizes do not have separate layouts
                    // that exclude the microphone icon, which is why we must hide it accordingly here.
                    if (voiceSearchIntent == null) {
                        setViewVisibility(R.id.mozac_button_search_widget_voice, View.GONE)
                    }
                }
            }
        }
    }

    private fun RemoteViews.setMicrophoneIcon() {
        setImageView(
            R.id.mozac_button_search_widget_voice,
            config.searchWidgetMicrophoneResource,
        )
    }
""",
      """    private fun createRemoteViews(
        context: Context,
        layout: Int,
        textSearchIntent: PendingIntent,
        text: String?,
    ): RemoteViews {
        return RemoteViews(context.packageName, layout).apply {
            setSearchWidgetIcon(context)
            when (layout) {
                R.layout.mozac_search_widget_extra_small_v1,
                R.layout.mozac_search_widget_extra_small_v2,
                R.layout.mozac_search_widget_small_no_mic -> {
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab,
                        textSearchIntent,
                    )
                }
                R.layout.mozac_search_widget_medium,
                R.layout.mozac_search_widget_large -> {
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab,
                        textSearchIntent,
                    )
                    setOnClickPendingIntent(
                        R.id.mozac_button_search_widget_new_tab_icon,
                        textSearchIntent,
                    )
                    setTextViewText(R.id.mozac_button_search_widget_new_tab, text)
                }
            }
        }
    }
""",
      "小部件基类删语音按钮接线")
patch(asp, "        private const val REQUEST_CODE_VOICE = 1\n", "",
      "小部件基类删语音请求码")
patch(asp,
      "        /** It updates AppSearchWidgetProvider size and microphone icon visibility. */",
      "        /** It updates AppSearchWidgetProvider size. */",
      "小部件基类注释去麦克风")
patch(asp,
      """        internal fun getLayout(size: SearchWidgetProviderSize, showMic: Boolean) =
            when (size) {
                SearchWidgetProviderSize.LARGE -> R.layout.mozac_search_widget_large
                SearchWidgetProviderSize.MEDIUM -> R.layout.mozac_search_widget_medium
                SearchWidgetProviderSize.SMALL -> {
                    if (showMic) {
                        R.layout.mozac_search_widget_small
                    } else {
                        R.layout.mozac_search_widget_small_no_mic
                    }
                }""",
      """        internal fun getLayout(size: SearchWidgetProviderSize) =
            when (size) {
                SearchWidgetProviderSize.LARGE -> R.layout.mozac_search_widget_large
                SearchWidgetProviderSize.MEDIUM -> R.layout.mozac_search_widget_medium
                SearchWidgetProviderSize.SMALL -> R.layout.mozac_search_widget_small_no_mic""",
      "小部件基类 getLayout 去语音布局")
patch(asp,
      """data class SearchWidgetConfig(
    val searchWidgetIconResource: Int,
    val searchWidgetMicrophoneResource: Int,
    val appName: Int,
)""",
      """data class SearchWidgetConfig(
    val searchWidgetIconResource: Int,
    val appName: Int,
)""",
      "小部件配置删麦克风图标字段")
# View 导入若已无用则删（断言其余 View. 引用为零后才删）
asp_s = asp.read_text()
if "View." not in asp_s:
    patch(asp, "import android.view.View\n", "", "小部件基类删 View 导入")

# feature/search 小部件布局删语音按钮 + small 语音布局整删 + 字符串
for rel in ["res/layout/mozac_search_widget_medium.xml", "res/layout/mozac_search_widget_large.xml"]:
    p = AC_SEARCH / rel
    patch_re(p,
             r"\n    <ImageButton\n        android:id=\"@\+id/mozac_button_search_widget_voice\".*?/>\n",
             "\n", f"{rel} 删语音按钮")
    s = p.read_text()
    if "mozac_button_search_widget_voice" in s:
        # 文本框对齐引用语音按钮的改贴右端
        s2 = s.replace('android:layout_alignEnd="@id/mozac_button_search_widget_voice"',
                       'android:layout_alignParentEnd="true"')
        s2 = s2.replace('android:layout_toStartOf="@id/mozac_button_search_widget_voice"',
                        'android:layout_alignParentEnd="true"')
        assert "mozac_button_search_widget_voice" not in s2, f"{rel} 语音按钮引用残留"
        p.write_text(s2)
        print(f"深删：{rel} 文本对齐去语音按钮引用")
delete_file(AC_SEARCH / "res/layout/mozac_search_widget_small.xml", "mozac_search_widget_small.xml")
ac_locale = 0
for strings_file in sorted((AC_SEARCH / "res").glob("values*/strings.xml")):
    s = strings_file.read_text()
    s2 = re.sub(r"\n(?:[ ]+<!--[^>]*-->\n)?[ ]+<string name=\"search_widget_voice\"[^>]*>.*?</string>", "", s, flags=re.S)
    if s2 != s:
        strings_file.write_text(s2)
        ac_locale += 1
assert ac_locale > 0, "feature/search search_widget_voice 字符串未删"
print(f"深删：feature/search 各语言删 search_widget_voice（{ac_locale} 个文件）")

# ---------- 可选树深删（真实取片含之；临时验证树缺席则跳过并打印） ----------
if AC_AWESOME.exists():
    for rel in ["java/mozilla/components/feature/awesomebar/provider/SearchSuggestionProvider.kt",
                "java/mozilla/components/feature/awesomebar/provider/TrendingSearchProvider.kt"]:
        delete_file(AC_AWESOME / rel, rel)
    abf = AC_AWESOME / "java/mozilla/components/feature/awesomebar/AwesomeBarFeature.kt"
    patch(abf, "import mozilla.components.feature.awesomebar.provider.SearchSuggestionProvider\n", "",
          "AwesomeBarFeature 删 SearchSuggestionProvider 导入")
    patch(abf, "import mozilla.components.concept.fetch.Client\n", "",
          "AwesomeBarFeature 删 Client 导入")
    patch(abf, "import mozilla.components.browser.state.search.SearchEngine\n", "",
          "AwesomeBarFeature 删 SearchEngine 导入")
    patch_re(abf,
             r"\n    /\*\*\n     \* Adds a \[AwesomeBar\.SuggestionProvider\] for search engine suggestions to the \[AwesomeBar\]\.\n"
             r"     \*\n     \* @param searchEngine.*?\n    \}\n",
             "\n", "AwesomeBarFeature 删 addSearchProvider(引擎)")
    patch_re(abf,
             r"\n    /\*\*\n     \* Adds a \[AwesomeBar\.SuggestionProvider\] for search engine suggestions to the \[AwesomeBar\]\. If the default search\n"
             r".*?\n    \}\n",
             "\n", "AwesomeBarFeature 删 addSearchProvider(store)")
    facts = AC_AWESOME / "java/mozilla/components/feature/awesomebar/facts/AwesomeBarFacts.kt"
    for const in ["SEARCH_SUGGESTION_CLICKED", "TRENDING_SEARCH_SUGGESTION_CLICKED",
                  "TRENDING_SEARCH_SUGGESTIONS_DISPLAYED"]:
        patch_re(facts, r"\n        const val " + const + r" = \"[^\"]*\"", "",
                 f"AwesomeBarFacts 删 {const}")
    for fn in ["emitSearchSuggestionClickedFact", "emitTrendingSearchSuggestionClickedFact",
               "emitTrendingSearchSuggestionsDisplayedFact"]:
        patch_re(facts,
                 r"\ninternal fun " + fn + r"\([^)]*\) \{.*?\n\}\n",
                 "\n", f"AwesomeBarFacts 删 {fn}")
    patch_re(AC_AWESOME / "java/mozilla/components/feature/awesomebar/provider/SearchTermSuggestionsProvider.kt",
             r"SearchSuggestionProvider' suggestions",
             "search action suggestion",
             "SearchTerm 注释去搜索引擎建议")
else:
    print("深删：awesomebar 不在树内，跳过（真实取片含之时会删 SearchSuggestion/Trending provider）")

if AC_DOMAINS.exists():
    for name in ["global", "hk", "sg", "tw"]:
        p = AC_DOMAINS / "assets/domains" / name
        patch(p, "baidu.com\n", "", f"domains/{name} 删 baidu.com")
else:
    print("深删：browser/domains 不在树内，跳过（真实取片含之时会删 baidu.com）")

if AC_MERINO.exists():
    manifest = AC_MERINO / "assets/manifest/manifest.json"
    patch_re(manifest,
             r"    \{\n      \"rank\": 26,\n      \"domain\": \"baidu\",.*?\n    \},\n",
             "", "merino-manifest 删百度条目")
    json.loads(manifest.read_text())
else:
    print("深删：merino-manifest 不在树内，跳过（真实取片含之时会删百度条目）")

# ---------- 指标 / Nimbus 定义删除 ----------
def delete_yaml_block(path, indent, key, label):
    lines = path.read_text().splitlines(keepends=True)
    prefix = " " * indent + key + ":"
    starts = [i for i, ln in enumerate(lines) if ln.rstrip("\n") == prefix]
    assert len(starts) == 1, f"{label} YAML 块计数 {len(starts)} != 1（{path}）"
    start = starts[0]
    end = start + 1
    while end < len(lines):
        ln = lines[end]
        if ln.strip() and (len(ln) - len(ln.lstrip(" "))) <= indent:
            break
        end += 1
    del lines[start:end]
    path.write_text("".join(lines))
    print(f"深删：{label}")


metrics = FENIX / "app/metrics.yaml"
delete_yaml_block(metrics, 0, "voice_search", "metrics 删 voice_search 类别")
for key in ["search_suggestions_enabled", "voice_search_enabled", "voice_button",
            "search_suggestion_clicked", "trending_search_suggestion_clicked",
            "trending_search_suggestions_displayed", "search_engine_suggestions",
            "open_baidu_search_attribution", "baidu_top_site_removed"]:
    delete_yaml_block(metrics, 2, key, f"metrics 删 {key}")
patch(metrics,
      """          We currently track: show_search_suggestions, remote_debugging, telemetry,
          tracking_protection, search_bookmarks, search_browsing_history, show_clipboard_suggestions,
          open_links_in_a_private_tab, pref_key_sync_logins,
          pref_key_sync_bookmarks, pref_key_sync_history, pref_key_show_voice_search,
          pref_key_show_search_suggestions_in_private, pref_key_show_trending_search_suggestions,
          pref_key_show_recent_search_suggestions, privacy_report.""",
      """          We currently track: remote_debugging, telemetry,
          tracking_protection, search_bookmarks, search_browsing_history, show_clipboard_suggestions,
          open_links_in_a_private_tab, pref_key_sync_logins,
          pref_key_sync_bookmarks, pref_key_sync_history,
          pref_key_show_recent_search_suggestions, privacy_report.""",
      "metrics 偏好跟踪说明去四项")
patch(metrics,
      """      A user pressed anywhere from the Firefox logo until the start of the
      microphone icon, opening a new tab search screen.""",
      """      A user pressed the search bar, opening a new tab search screen.""",
      "metrics 小部件说明去麦克风")
patch(metrics, "          home, reader_mode, microphone, open_in_fenix,",
      "          home, reader_mode, open_in_fenix,",
      "metrics 工具栏按钮枚举去 microphone")

delete_yaml_block(FENIX / "app/nimbus.fml.yaml", 2, "voice-search-in-display-mode",
                  "nimbus 删 voice-search-in-display-mode 特性")
experiments = RES / "raw/initial_experiments.json"
data = json.loads(experiments.read_text())
before = len(data["data"])
data["data"] = [e for e in data["data"]
                if "voice-search-in-display-mode" not in e.get("featureIds", [])]
assert before - len(data["data"]) == 1, "initial_experiments 语音实验删除计数 != 1"
experiments.write_text(json.dumps(data, indent=2) + "\n")
print("深删：initial_experiments 删语音实验")

# ---------- 通用 awesomebar 标识改名（组件被历史/书签/最近搜索共用，只改名不删） ----------
def rename_in_main(old, new):
    total = 0
    for kt in MAIN.rglob("*.kt"):
        s = kt.read_text()
        c = s.count(old)
        if c:
            kt.write_text(s.replace(old, new))
            total += c
    assert total > 0, f"改名 {old} 未找到"
    print(f"深删：改名 {old} -> {new}（{total} 处）")


rename_in_main("SearchSuggestionsProvidersBuilder", "SuggestionProvidersBuilder")
rename_in_main("searchSuggestionsProviders", "suggestionProviders")
rename_in_main("searchSuggestionsOrientedAtBottom", "suggestionsOrientedAtBottom")
rename_in_main("SearchSuggestionsVisibilityUpdated", "SuggestionsVisibilityUpdated")
rename_in_main("maybeShowSearchSuggestions", "maybeShowSuggestions")
rename_in_main("buildSearchSuggestionsProvider", "buildSuggestionsProvider")
rename_in_main("searchSuggestionsContent", "suggestionsContent")
rename_in_main("shouldShowSearchSuggestions", "shouldShowSuggestions")
rename_in_main("fun SearchSuggestions()", "fun Suggestions()")
rename_in_main(".SearchSuggestions()", ".Suggestions()")
old_builder = MAIN / "search/awesomebar/SearchSuggestionsProvidersBuilder.kt"
new_builder = MAIN / "search/awesomebar/SuggestionProvidersBuilder.kt"
assert old_builder.exists() and not new_builder.exists(), "构建器文件改名状态异常"
old_builder.rename(new_builder)
print("深删：构建器文件改名 SuggestionProvidersBuilder.kt")


# 残留文案清理：小部件描述、短提示、过时注释
patch(settings,
      "    /** Indicates if the user have enabled trending search in search suggestions. */\n",
      "", "Settings 删热门注释残留")
patch(settings,
      "    /** Indicates if trending and recent searches are shown on the Homepage Search. */",
      "    /** Indicates if recent searches are shown on the Homepage Search. */",
      "Settings 主页最近搜索注释去热门")
patch_re(en_strings,
         r"\n(?:[ ]+<!--[^>]*-->\n)?[ ]+<string name=\"search_hint_short\"[^>]*>.*?</string>",
         "", "strings.xml 删 search_hint_short")
patch(en_strings,
      """    <!-- Widget description in the widget picker screen for the search bar widget that includes buttons for private search and for voice search -->
    <string name="search_bar_widget_description">Search bar with private and voice search</string>
    <!-- Widget description in the widget picker screen for the search bar widget that includes buttons for image search, private search and voice search -->
    <string name="search_bar_with_lens_widget_description">Search bar with image, private and voice search</string>""",
      """    <!-- Widget description in the widget picker screen for the search bar widget that includes a button for private search -->
    <string name="search_bar_widget_description">Search bar with private search</string>
    <!-- Widget description in the widget picker screen for the search bar widget that includes buttons for image search and private search -->
    <string name="search_bar_with_lens_widget_description">Search bar with image and private search</string>""",
      "小部件描述去语音搜索")
locale_count2 = 0
for strings_file in sorted(RES.glob("values-*/strings.xml")):
    s = strings_file.read_text()
    orig = s
    for name in ["search_hint_short", "search_bar_widget_description",
                 "search_bar_with_lens_widget_description"]:
        s = re.sub(r"\n(?:[ ]+<!--[^>]*-->\n)?[ ]+<string name=\"" + name + r"\"[^>]*>.*?</string>",
                   "", s, flags=re.S)
    if s != orig:
        strings_file.write_text(s)
        locale_count2 += 1
print(f"深删：各语言删 search_hint_short/小部件描述旧译文（改动 {locale_count2} 个文件）")
patch(MAIN / "onboarding/Onboarding-state-migration-and-reconciliation.md",
      """remaining onboarding steps, closing Firefox, and then performing a voice search through the Firefox
home-screen widget.""",
      """remaining onboarding steps, closing Firefox, and then opening a tab through the Firefox
home-screen widget.""",
      "引导文档去语音搜索举例")
rename_in_main("search suggestions", "suggestions")

# ---------- 零残留断言（fenix main + feature/search main） ----------
FORBIDDEN = [
    "VoiceSearch", "voiceSearch", "shouldShowVoiceSearch", "showVoiceSearch",
    "pref_key_show_voice", "preferences_show_voice", "voice_search",
    "SPEECH_PROCESSING", "RecognizerIntent", "startVoiceSearch",
    "SearchSuggestionProvider", "TrendingSearchProvider",
    "SearchSuggestionClient", "TrendingSearchClient",
    "shouldShowSearchSuggestions", "trendingSearchSuggestionsEnabled",
    "pref_key_show_search_suggestions", "pref_key_show_trending",
    "preferences_show_search_suggestions", "preferences_show_trending",
    "trending_searches_header", "forTrendingSearches", "getTrendingSearchIcon",
    "showTrendingSearches", "showSearchSuggestionsFromCurrentEngine",
    "showSearchSuggestionsHint", "PrivateSuggestionsCard",
    "x-suggestions+json", "x-trending+json", "voice search", "Voice search",
    "search_hint_short",
]
# 允许残留：补丁10 装载过滤字符串（百度/Perplexity 远程下发剔除）
ALLOWED_FILE = mw.resolve()
hits = []
for root in [FENIX / "app/src/main", AC_SEARCH]:
    for f in root.rglob("*"):
        if not f.is_file() or f.suffix in {".png", ".jpg", ".webp", ".jar", ".so"}:
            continue
        try:
            text = f.read_text()
        except (UnicodeDecodeError, ValueError):
            continue
        for token in FORBIDDEN:
            if token in text:
                hits.append(f"{f}: {token}")
        if f.resolve() != ALLOWED_FILE:
            for token in ["baidu", "Baidu", "百度", "perplexity", "Perplexity"]:
                # 补丁9 扩展介绍文案「支持 Google、Bing、Yandex、百度…以图搜图」
                # 是第三方扩展功能说明，非内置搜索引擎，豁免百度二字
                if token == "百度" and f.name == "EllaAddonsProvider.kt":
                    continue
                if token in text:
                    hits.append(f"{f}: {token}")
assert not hits, "深删残留：\n" + "\n".join(hits[:50])
print("深删：零残留断言通过（仅补丁10 装载过滤含 baidu/perplexity/百度字符串）")
print("搜索深删完成")
