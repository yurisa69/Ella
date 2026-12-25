#!/usr/bin/env python3
# Ella 深删七项（在补丁8 ella-stage-remove-features.py 之后运行）：
# AI 控制、数据收集、Firefox 实验室、远程改进、赞助商网站（含赞助故事）、
# Google Play 评分、自带翻译。
# 补丁8 只删设置入口并关开关；本补丁删片段类/整包、导航图节点、设置与
# 搜索索引引用、接线调用、设置字段、偏好键与专用资源，并做零残留断言。
# 做不到彻底的（底层共用库，见文件末尾说明与零残留清单外）：
# - Gecko 内核翻译引擎在 omni 包内、AC 的 TranslationsMiddleware/状态类与
#   Nimbus/Glean 的功能定义（nimbus.fml.yaml、metrics.yaml）在 fenix 主源码外，
#   本补丁只摘除 Fenix 侧全部接线，并保留 translationsOfferPopup(false) 与
#   rolloutParticipation=false 两处强制关闭调用（删掉反而可能恢复默认开启）。
# - 数据收集页删净，但 isTelemetryEnabled 等底层开关字段被崩溃/实验/引导共用，
#   且补丁6 已默认关、Glean 永不上报，故保留字段不删。
# - contileContextId 被 Firefox Suggest 赞助建议（不在七项内）共用，保留。
# - 各语言 values-* 翻译字符串残留不删（删默认字符串后翻译条目成孤儿，
#   需本地化流程清理；不影响功能与入口）。
from pathlib import Path
import re
import shutil

FENIX = Path("mobile/android/fenix")
MAIN = FENIX / "app/src/main"
JAVA = MAIN / "java/org/mozilla/fenix"


def read(rel):
    return (MAIN / rel).read_text()


def write(rel, s):
    (MAIN / rel).write_text(s)


def sub(rel, old, new, label, count=1):
    s = read(rel)
    assert s.count(old) == count, f"{label} 锚点计数 {s.count(old)} != {count}（{rel}）"
    write(rel, s.replace(old, new))
    print(f"深删：{label}")


def sub_re(rel, pattern, new, label, count=1):
    s = read(rel)
    s2, n = re.subn(pattern, new, s, count=0, flags=re.S)
    assert n == count, f"{label} 正则删除计数 {n} != {count}（{rel}）"
    write(rel, s2)
    print(f"深删：{label}")


def del_lines(rel, lines, label):
    s = read(rel)
    for line in lines:
        if line.startswith("import ") and s.count(line + "\n") == 0:
            continue  # 前序深删已删该导入
        assert s.count(line + "\n") == 1, f"{label} 行锚点计数 {s.count(line + chr(10))} != 1：{line}（{rel}）"
        s = s.replace(line + "\n", "", 1)
    write(rel, s)
    print(f"深删：{label}")


def del_block(rel, marker, label, include_doc=False):
    """删除从 marker 所在行起、到其首个 { 配平 } 为止的整块。"""
    s = read(rel)
    assert s.count(marker) == 1, f"{label} 块锚点计数 {s.count(marker)} != 1（{rel}）"
    start = s.rfind("\n", 0, s.index(marker)) + 1
    if include_doc:
        # 向上吞掉紧邻的 KDoc/行注释/注解行
        while start > 0:
            prev_end = start - 1
            prev_start = s.rfind("\n", 0, prev_end) + 1
            prev = s[prev_start:prev_end].strip()
            if prev.startswith(("/**", "*", "//", "@")):
                start = prev_start
            else:
                break
    # 首个 { 必须出现在 marker 后首个空行之前，否则是无体声明（data class 一行式等），删到空行止
    seg_end = s.find("\n\n", s.index(marker))
    brace = s.find("{", s.index(marker), seg_end if seg_end != -1 else len(s))
    if brace == -1:
        assert seg_end != -1, f"{label} 无体声明结尾未找到（{rel}）"
        write(rel, s[:start] + s[seg_end + 1:])
        print(f"深删：{label}")
        return
    depth = 0
    i = brace
    while i < len(s):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    assert depth == 0, f"{label} 大括号未配平（{rel}）"
    end = i + 1
    if end < len(s) and s[end] == "\n":
        end += 1
    write(rel, s[:start] + s[end:])
    print(f"深删：{label}")


def del_path(rel, label):
    p = MAIN / rel
    if not p.exists() and rel.endswith("VoiceSearchAIControlFeature.kt"):
        print(f"深删：{label}（补丁10b 已删）")
        return
    assert p.exists(), f"{label} 路径不存在：{rel}"
    if p.is_dir():
        n = sum(1 for f in p.rglob("*") if f.is_file())
        shutil.rmtree(p)
    else:
        n = 1
        p.unlink()
    print(f"深删：{label}（{n} 个文件）")


def del_xml_element(rel, element_id, label):
    """按 android:id 删除 XML 元素（含嵌套子元素），自闭合与配对均可。"""
    s = read(rel)
    m = re.search(
        r"[ ]*<(\w+)\b[^>]*?android:id=\"@\+id/" + re.escape(element_id) + r"\"[^>]*?(/?)>",
        s,
        re.S,
    )
    assert m, f"{label} XML 元素未找到：{element_id}（{rel}）"
    assert s.count(f'android:id="@+id/{element_id}"') == 1, f"{label} XML id 不唯一：{element_id}"
    if m.group(2) == "/":
        end = m.end()
    else:
        tag = m.group(1)
        depth = 1
        pos = m.end()
        end = None
        for t in re.finditer(r"<(/?)" + tag + r"\b[^>]*?(/?)>", s[pos:], re.S):
            if t.group(1) == "/":
                depth -= 1
                if depth == 0:
                    end = pos + t.end()
                    break
            elif t.group(2) != "/":
                depth += 1
        assert end is not None, f"{label} XML 元素未闭合：{element_id}"
    if end < len(s) and s[end] == "\n":
        end += 1
    write(rel, s[: m.start()] + s[end:])
    print(f"深删：{label}")


# ---------------------------------------------------------------- 整包/整文件
for rel, label in [
    ("java/org/mozilla/fenix/settings/ai", "AI 控制设置整包"),
    ("java/org/mozilla/fenix/settings/datachoices", "数据收集设置整包"),
    ("java/org/mozilla/fenix/settings/labs", "Firefox 实验室整包"),
    ("java/org/mozilla/fenix/reviewprompt", "评分提示整包"),
    ("java/org/mozilla/fenix/translations", "自带翻译整包"),
    ("java/org/mozilla/fenix/settings/RemoteImprovementsFragment.kt", "远程改进片段"),
    ("res/xml/remote_improvements_preferences.xml", "远程改进偏好 XML"),
    ("java/org/mozilla/fenix/components/PlayStoreReviewPromptController.kt", "Play 评分控制器"),
    ("java/org/mozilla/fenix/listentopage/ListenToPageAIControlFeature.kt", "朗读 AI 控制注册类"),
    ("java/org/mozilla/fenix/search/VoiceSearchAIControlFeature.kt", "语音搜索 AI 控制注册类"),
    ("java/org/mozilla/fenix/browser/PageTranslationStatus.kt", "页面翻译状态类"),
    ("java/org/mozilla/fenix/browser/TranslationsBinding.kt", "翻译绑定"),
    ("java/org/mozilla/fenix/browser/TranslationsBannerIntegration.kt", "翻译横幅集成"),
    ("java/org/mozilla/fenix/browser/TranslationsBannerBehavior.kt", "翻译横幅行为"),
    ("res/layout/translations_banner.xml", "翻译横幅布局"),
    ("java/org/mozilla/fenix/home/TopSitesRefresher.kt", "赞助快捷方式刷新器"),
    ("java/org/mozilla/fenix/home/mars", "MARS 赞助回调整包"),
    ("java/org/mozilla/fenix/components/Ads.kt", "Mozilla Ads 客户端组件"),
    ("java/org/mozilla/fenix/termsofuse/experimentation/utils/Locales.kt", "赞助地区名单"),
    ("res/drawable/review_prompt_positive_button.xml", "评分提示按钮图"),
    ("res/drawable/review_prompt_negative_button.xml", "评分提示按钮图"),
]:
    del_path(rel, label)

# ---------------------------------------------------------------- 导航图
for eid, label in [
    ("action_global_aiControlsFragment", "导航 AI 控制全局动作"),
    ("aiControlsFragment", "导航 AI 控制片段"),
    ("dataChoicesFragment", "导航数据收集片段"),
    ("firefoxLabsFragment", "导航实验室片段"),
    ("remoteImprovementsFragment", "导航远程改进片段"),
    ("translationsDialogFragment", "导航翻译对话框"),
    ("translations_settings_graph", "导航翻译设置子图"),
    ("action_browserFragment_to_translationsDialogFragment", "导航浏览器到翻译动作"),
    ("action_settingsFragment_to_dataChoicesFragment", "导航设置到数据收集动作"),
    ("action_settingsFragment_to_translationsSettingsFragment", "导航设置到翻译动作"),
    ("action_settingsFragment_to_aiControlsFragment", "导航设置到 AI 控制动作"),
    ("action_settingsFragment_to_firefoxLabsFragment", "导航设置到实验室动作"),
    ("action_settingsFragment_to_remoteImprovementsFragment", "导航设置到远程改进动作"),
    ("action_nimbusBranchesFragment_to_dataChoicesFragment", "导航实验分支到数据收集动作"),
    ("action_menuFragment_to_translationsDialogFragment", "导航菜单到翻译动作"),
]:
    del_xml_element("res/navigation/nav_graph.xml", eid, label)

# 翻译横幅 ViewStub
del_xml_element("res/layout/fragment_browser.xml", "translationsBannerStub", "浏览器布局翻译横幅 stub")
del_lines(
    "java/org/mozilla/fenix/components/SnackbarBehavior.kt",
    ["        add(R.id.translationsBanner)"],
    "Snackbar 锚点删翻译横幅",
)

# ---------------------------------------------------------------- 设置主页分支与可见性
SF = "java/org/mozilla/fenix/settings/SettingsFragment.kt"
del_lines(SF, ["import org.mozilla.fenix.GleanMetrics.Translations"], "设置页删翻译遥测导入")
sub_re(
    SF,
    r"\n        findPreference<Preference>\(getPreferenceKey\(R\.string\.pref_key_translation\)\)\?\.isVisible =\n"
    r"            FxNimbus\.features\.translations\.value\(\)\.globalSettingsEnabled &&\n"
    r"                components\.core\.store\.state\.translationEngine\.isEngineSupported == true\n",
    "\n",
    "设置页删翻译入口可见性",
)
sub_re(
    SF,
    r"\n        findPreference<Preference>\(getPreferenceKey\(R\.string\.pref_key_ai_controls\)\)\?\.isVisible =\n"
    r"            requireComponents\.settings\.aiControlsFeatureFlagEnabled\n",
    "\n",
    "设置页删 AI 控制入口可见性",
)
for key, label in [
    ("pref_key_translation", "设置页删翻译分支"),
    ("pref_key_ai_controls", "设置页删 AI 控制分支"),
    ("pref_key_data_choices", "设置页删数据收集分支"),
    ("pref_key_remote_improvements", "设置页删远程改进分支"),
    ("pref_key_firefox_labs", "设置页删实验室分支"),
    ("pref_key_rate", "设置页删评分分支"),
]:
    sub_re(
        SF,
        r"\n                resources\.getString\(R\.string\." + key + r"\) -> \{.*?\n                \}\n",
        "\n",
        label,
    )

# 设置搜索：提供者与偏好文件信息
SSP = "java/org/mozilla/fenix/components/SettingsSearchProviders.kt"
del_lines(
    SSP,
    [
        "import org.mozilla.fenix.settings.ai.AIControlsSearchProvider",
        "import org.mozilla.fenix.settings.datachoices.DataChoicesSearchProvider",
        "import org.mozilla.fenix.settings.labs.FirefoxLabsSettingsSearchProvider",
        "        DataChoicesSearchProvider,",
        "        AIControlsSearchProvider,",
        "        FirefoxLabsSettingsSearchProvider(),",
    ],
    "设置搜索删三提供者",
)
PFI = "java/org/mozilla/fenix/settings/settingssearch/PreferenceFileInformation.kt"
for obj, label in [
    ("DataChoicesPreferences", "设置搜索删数据收集文件信息"),
    ("AIControlsPreferences", "设置搜索删 AI 控制文件信息"),
    ("FirefoxLabsPreferences", "设置搜索删实验室文件信息"),
]:
    sub_re(
        PFI,
        r"\n    /\*\*.*?\*/\n    object " + obj + r" :\n        PreferenceFileInformation\(.*?\n        \)\n",
        "\n",
        label,
    )

# AI 控制深链：GlobalDirections、深链处理、清单 host
sub_re(
    "java/org/mozilla/fenix/GlobalDirections.kt",
    r"\n    SettingsAIControls\(\n"
    r"        NavGraphDirections\.actionGlobalAiControlsFragment\(\),\n"
    r"        R\.id\.aiControlsFragment,\n"
    r"    \),",
    "",
    "全局方向删 AI 控制",
)
del_lines(
    "java/org/mozilla/fenix/home/intent/HomeDeepLinkIntentProcessor.kt",
    ['                "settings_ai_controls" -> GlobalDirections.SettingsAIControls'],
    "深链删 AI 控制",
)
del_lines(
    "AndroidManifest.xml",
    ['                <data android:host="settings_ai_controls"/>'],
    "清单删 AI 控制深链 host",
)

# 支持页主题枚举
del_lines(
    "java/org/mozilla/fenix/settings/SupportUtils.kt",
    [
        '        REMOTE_IMPROVEMENTS("remote-improvements"),',
        '        SPONSOR_PRIVACY("sponsor-privacy"),',
        '        TRANSLATIONS("android-translation"),',
        '        AI_CONTROLS("android-ai-controls"),',
    ],
    "支持主题删四项",
)

# 实验分支页：Snackbar 不再跳数据收集页
NB = "java/org/mozilla/fenix/nimbus/NimbusBranchesFragment.kt"
sub_re(
    NB,
    r"    /\*\*\n     \* Shows a snackbar to inform the user that experiments are disabled and provides an action to navigate to the data\n"
    r"     \* choices fragment to enable them\.\n     \*\n     \* @param parentView The \[View\] to embed the Snackbar in\.\n"
    r"     \* @return A lambda function that, when invoked, will display the snackbar\.\n     \*/\n"
    r"    private fun showSnackbarToEnableExperiments\(parentView: View\): \(\) -> Unit = \{\n"
    r"        val message = getString\(R\.string\.experiments_snackbar\)\n"
    r"        val actionLabel = getString\(R\.string\.experiments_snackbar_button\)\n\n"
    r"        FenixSnackbarDelegate\(parentView\)\n"
    r"            \.show\(\n"
    r"                text = message,\n"
    r"                action = actionLabel,\n"
    r"                listener = \{\n.*?\n                \},\n"
    r"            \)\n"
    r"    \}\n",
    "    private fun showSnackbarToEnableExperiments(parentView: View): () -> Unit = {\n"
    "        FenixSnackbarDelegate(parentView).show(text = getString(R.string.experiments_snackbar))\n"
    "    }\n",
    "实验分支 Snackbar 删数据收集跳转",
)
del_lines(NB, ["import org.mozilla.fenix.ext.navigateWithBreadcrumb"], "实验分支删导航导入")

# 远程改进：Nimbus 初始化时强制不参与 rollouts（底层库与功能开关共用，不能删库）
sub(
    "java/org/mozilla/fenix/experiments/NimbusSetup.kt",
    "        .also { nimbusApi ->\n            nimbusApi.recordIsReady(FxNimbus.features.nimbusIsReady.value().eventCount)\n        }",
    "        .also { nimbusApi ->\n"
    "            nimbusApi.rolloutParticipation = false // Ella：远程改进已删除，永不参与\n"
    "            nimbusApi.recordIsReady(FxNimbus.features.nimbusIsReady.value().eventCount)\n"
    "        }",
    "远程改进强制不参与",
)

# ---------------------------------------------------------------- Settings 字段
def del_pref_property(rel, marker, label):
    """删除 var/val x by xxxPreference( ... ) 属性（含紧邻 KDoc）。"""
    s = read(rel)
    assert s.count(marker) == 1, f"{label} 属性锚点计数 {s.count(marker)} != 1（{rel}）"
    start = s.rfind("\n", 0, s.index(marker)) + 1
    while start > 0:
        prev_end = start - 1
        prev_start = s.rfind("\n", 0, prev_end) + 1
        prev = s[prev_start:prev_end].strip()
        if prev.startswith(("/**", "*", "//", "@")):
            start = prev_start
        else:
            break
    lines = s[start:].split("\n")
    indent = re.match(r"[ ]*", lines[0]).group(0)
    end_line = None
    for i, line in enumerate(lines):
        if i > 1 and line.strip() == ")" and len(line) - len(line.lstrip()) <= len(indent) + 4:
            end_line = i
            break
    assert end_line is not None, f"{label} 属性结尾未找到（{rel}）"
    removed = "\n".join(lines[: end_line + 1]) + "\n"
    write(rel, s[:start] + s[start + len(removed):])
    print(f"深删：{label}")


SET = "java/org/mozilla/fenix/utils/Settings.kt"
for marker, label in [
    ("val showPocketSponsoredStories by", "设置删赞助故事字段"),
    ("var customReviewPromptUiEnabled by", "设置删自定义评分字段"),
    ("var isRolloutsEnabled by", "设置删远程改进字段"),
    ("var showFirstTimeTranslation: Boolean by", "设置删首次翻译字段"),
    ("var offerTranslation: Boolean by", "设置删翻译提示字段"),
    ("var showContileFeature by", "设置删赞助快捷方式字段"),
    ("var enableAdsClientForStories by", "设置删故事 Ads 字段"),
    ("var aiControlsFeatureFlagEnabled by", "设置删 AI 控制字段"),
    ("var suppressSponsoredTopSitesEnabled by", "设置删赞助瓷砖抑制字段"),
]:
    del_pref_property(SET, marker, label)
del_block(SET, "fun migrateLastReviewPromptTimePrefIfNeeded", "设置删评分迁移函数", include_doc=True)
del_lines(
    SET,
    [
        "import org.mozilla.experiments.nimbus.NimbusEventStore",
        "import java.util.concurrent.TimeUnit.MILLISECONDS",
    ],
    "设置删评分无用导入",
)

# ---------------------------------------------------------------- Components：AI 注册表/评分/Ads
COMP = "java/org/mozilla/fenix/components/Components.kt"
del_lines(
    COMP,
    [
        "import com.google.android.play.core.review.ReviewManagerFactory",
        "import mozilla.components.concept.ai.controls.AIFeatureBlock",
        "import mozilla.components.concept.ai.controls.AIFeatureRegistry",
        "import mozilla.components.feature.summarize.PageSummaryFeature",
        "import mozilla.components.lib.ai.controls.AIFeatureBlockStorage",
        "import mozilla.components.lib.ai.controls.dataStore",
        "import mozilla.components.lib.ai.controls.default",
        "import org.mozilla.fenix.listentopage.ListenToPageAIControlFeature",
        "import org.mozilla.fenix.reviewprompt.ReviewPromptMiddleware",
        "import org.mozilla.fenix.search.VoiceSearchAIControlFeature",
    ],
    "Components 删 AI/评分导入",
)
del_block(COMP, "val playStoreReviewPromptController by lazy", "Components 删评分控制器")
del_block(COMP, "val aiFeatureBlockStorage by lazy", "Components 删 AI 封锁存储")
del_block(COMP, "val aiFeatureRegistry by lazy", "Components 删 AI 功能注册表")
del_block(COMP, "val aiControlsFeatureBlock by lazy", "Components 删 AI 封锁", include_doc=True)
sub_re(
    COMP,
    r"\n                        ReviewPromptMiddleware\(.*?\.also \{\n"
    r"                                settings\.migrateLastReviewPromptTimePrefIfNeeded\(nimbus\.events\)\n"
    r"                            \},\n",
    "\n",
    "Components 删评分中间件",
)
# Ads 组件与 UseCases 传参
sub_re(COMP, r"\n    val ads by lazy \{\n        Ads\(context = context\)\n    \}\n", "\n", "Components 删 Ads 组件")
del_lines(COMP, ["            adsClientProvider = ads.lazyAdsClientProvider,"], "Components 删 Ads 传参")

UC = "java/org/mozilla/fenix/components/UseCases.kt"
del_lines(
    UC,
    [
        "import mozilla.components.service.mars.MozAdsUseCases",
        "import org.mozilla.fenix.home.mars.MARSUseCases",
    ],
    "UseCases 删赞助导入",
)
sub_re(UC, r"\n    val marsUseCases by lazy \{ MARSUseCases\(client\.value\) \}\n", "\n", "UseCases 删 MARS")
del_block(UC, "val mozAdsUseCases by lazy", "UseCases 删 MozAds")
# 构造参数 adsClientProvider（声明与类型行）
sub_re(UC, r"\n    adsClientProvider: Lazy<MozAdsClientProvider>,\n", "\n", "UseCases 删 Ads 参数")
del_lines(UC, ["import mozilla.components.service.mars.MozAdsClientProvider"], "UseCases 删 Ads 类型导入")

# FenixApplication：AI 封锁遥测与赞助分区指标
FA = "java/org/mozilla/fenix/FenixApplication.kt"
del_lines(
    FA,
    [
        "import org.mozilla.fenix.GleanMetrics.GenaiAiControls",
        "        CustomizeHome.sponsoredPocket.set(settings.showPocketSponsoredStories)",
        "        CustomizeHome.contile.set(settings.showContileFeature)",
    ],
    "应用删 AI/赞助指标导入与分区指标",
)
sub_re(
    FA,
    r"\n        Browser\.globalAiControlIsBlocking\.set\(components\.aiControlsFeatureBlock\.isBlocked\.first\(\)\)\n"
    r"        components\.aiFeatureRegistry\.getFeatures\(\)\.forEach \{ feature ->\n"
    r"            GenaiAiControls\.featuresBlocked\[feature\.id\.value\]\.set\(!feature\.isEnabled\.first\(\)\)\n"
    r"        \}\n\n"
    r"        // Read the summarize preferences only after the registry above, which is what seeds them on a fresh install\.\n"
    r"        // Reading them any earlier reports the feature as disabled for the whole first session\.\n",
    "\n",
    "应用删 AI 封锁遥测",
)

# Core：翻译中间件、赞助服务、摘要 AI 封锁传参
CORE = "java/org/mozilla/fenix/components/Core.kt"
del_lines(
    CORE,
    [
        "import kotlinx.coroutines.MainScope",
        "import mozilla.components.browser.state.engine.middleware.TranslationsMiddleware",
        "import mozilla.components.lib.ai.controls.AIFeatureBlockStorage",
        "import mozilla.components.lib.ai.controls.dataStore",
        "import mozilla.components.service.mars.MacTopSitesProvider",
        "import mozilla.components.service.mars.MacTopSitesRequestConfig",
        "import mozilla.components.service.mars.MacTopSitesUpdater",
        "import mozilla.components.service.mars.NEW_TAB_TILE_1_PLACEMENT_KEY",
        "import mozilla.components.service.mars.NEW_TAB_TILE_2_PLACEMENT_KEY",
        "import mozilla.components.service.pocket.mars.api.MarsSpocsRequestConfig",
        "import mozilla.components.service.pocket.mars.api.Placement as MarsSpocsPlacement",
        "import mozilla.components.service.pocket.mars.api.NEW_TAB_SPOCS_PLACEMENT_KEY",
    ],
    "Core 删翻译/赞助导入",
)
sub_re(
    CORE,
    r"\n                // We are disabling automatically initializing translations so that we can control when\n"
    r"                // we start this process\. For details, see:\n"
    r"                // https://bugzilla\.mozilla\.org/show_bug\.cgi\?id=1958042\n"
    r"                TranslationsMiddleware\(\n"
    r"                    engine = engine,\n"
    r"                    scope = MainScope\(\),\n"
    r"                    automaticallyInitialize = false,\n"
    r"                    isTranslationsEnabled = \{ false \}, // Ella：自带翻译已删除\n"
    r"                \),\n",
    "\n",
    "Core 删翻译中间件",
)
sub_re(
    CORE,
    r",\n            marsSponsoredContentsParams =\n"
    r"                MarsSpocsRequestConfig\(\n"
    r"                    contextId = context\.components\.settings\.contileContextId,\n"
    r"                    userAgent = engine\.settings\.userAgentString,\n"
    r"                    placements =\n"
    r"                        listOf\(\n"
    r"                            MarsSpocsPlacement\(\n"
    r"                                placement = NEW_TAB_SPOCS_PLACEMENT_KEY,\n"
    r"                                count = 10,\n"
    r"                            \)\n"
    r"                        \),\n"
    r"                \)",
    "",
    "Core 删赞助故事请求参数",
)
del_block(CORE, "val macTopSitesProvider by lazy", "Core 删赞助快捷方式提供者")
del_block(CORE, "val macTopSitesUpdater by lazy", "Core 删赞助快捷方式更新器", include_doc=True)
del_lines(CORE, ["            topSitesProvider = macTopSitesProvider,"], "Core 快捷方式存储删赞助提供者")
del_lines(
    CORE,
    ["            aiFeatureBlockStorage = AIFeatureBlockStorage.dataStore(context),"],
    "Core 摘要绑定删 AI 封锁传参",
)

# 摘要绑定：去掉 AI 封锁默认逻辑（未设置时默认开启，与未封锁时一致）
SB = "java/org/mozilla/fenix/summarization/FenixSummarizationSettingsBinding.kt"
del_lines(
    SB,
    [
        "import mozilla.components.lib.ai.controls.AIFeatureBlockStorage",
        "    private val aiFeatureBlockStorage: AIFeatureBlockStorage,",
        "            val isBlocked = aiFeatureBlockStorage.isBlocked.first()",
    ],
    "摘要绑定删 AI 封锁",
)
sub(SB, "                            it ?: !isBlocked", "                            it ?: true", "摘要默认开启")
# first 导入若已无用则删（有其他 first() 时保留）
if read(SB).count(".first()") == 0:
    del_lines(SB, ["import kotlinx.coroutines.flow.first"], "摘要绑定删 first 导入")

# RecordedNimbusContext：AI 封锁与赞助退出字段（Glean 字段名保留，值固定）
RNC = "java/org/mozilla/fenix/experiments/RecordedNimbusContext.kt"
del_lines(
    RNC,
    [
        "import org.mozilla.fenix.home.pocket.ContentRecommendationsFeatureHelper",
        "            val isAiBlocked = runBlockingIncrement { context.components.aiFeatureBlockStorage.isBlocked.first() }",
    ],
    "记录上下文删 AI 封锁读取",
)
sub(RNC, "                userDisabledAi = isAiBlocked,", "                userDisabledAi = false,", "记录上下文 AI 字段固定")
sub(
    RNC,
    "                noShortcutsOrStoriesOptOuts = settings.noShortcutsOrStoriesOptOuts(context),",
    "                noShortcutsOrStoriesOptOuts = false,",
    "记录上下文赞助字段固定",
)
for marker, label in [
    ("private fun Settings.noShortcutsOrStoriesOptOuts", "记录上下文删赞助退出计算"),
    ("private fun Settings.optedOutOfSponsoredTopSites", "记录上下文删赞助快捷方式退出"),
    ("private fun Settings.optedOutOfSponsoredStories", "记录上下文删赞助故事退出"),
    ("private fun isEligibleForStories", "记录上下文删故事资格"),
]:
    # 表达式函数无大括号或单行，用正则删到空行
    sub_re(RNC, r"\n        (?:/\*\*.*?\*/\n        )?" + re.escape(marker) + r".*?(?=\n\n)", "", label)

# ---------------------------------------------------------------- 评分：状态层与主页
AA = "java/org/mozilla/fenix/components/appstate/AppAction.kt"
del_block(AA, "sealed class ReviewPromptAction", "AppAction 删评分动作", include_doc=True)
del_lines(AA, ["import mozilla.components.service.pocket.PocketStory.SponsoredContent"], "AppAction 删赞助导入")
sub_re(
    AA,
    r"\n        /\*\*\n         \* Replaces the current list of \[SponsoredContent\]s\.\n"
    r"         \*\n         \* @property sponsoredContents THe new list of \[SponsoredContent\] that was fetched\.\n"
    r"         \*/\n"
    r"        data class SponsoredContentsChange\(val sponsoredContents: List<SponsoredContent>\) :\n"
    r"            ContentRecommendationsAction\(\)\n",
    "\n",
    "AppAction 删赞助内容动作",
)
sub_re(
    AA,
    r"\n    /\*\* \[AppAction\]s related to translations\. \*/\n"
    r"    sealed class TranslationsAction : AppAction\(\) \{.*?\n    \}\n",
    "\n",
    "AppAction 删翻译动作",
)

AS = "java/org/mozilla/fenix/components/appstate/AppState.kt"
del_lines(
    AS,
    [
        "import org.mozilla.fenix.reviewprompt.ReviewPromptState",
        "import org.mozilla.fenix.reviewprompt.ReviewPromptState.Unknown",
        " * @property reviewPrompt Whether we should show a review prompt and whether we ran the eligibility check at all",
        "    val reviewPrompt: ReviewPromptState = Unknown,",
    ],
    "AppState 删评分状态",
)

AR = "java/org/mozilla/fenix/components/appstate/AppStoreReducer.kt"
del_lines(
    AR,
    [
        "import org.mozilla.fenix.reviewprompt.ReviewPromptReducer",
        "            is AppAction.ReviewPromptAction -> ReviewPromptReducer.reduce(state, action)",
    ],
    "AppReducer 删评分",
)
sub_re(
    AR,
    r"\n            is AppAction\.TranslationsAction\.TranslationStarted ->\n"
    r"                state\.copy\(snackbarState = SnackbarState\.TranslationInProgress\(sessionId = action\.sessionId\)\)\n",
    "\n",
    "AppReducer 删翻译 Snackbar",
)

HF = "java/org/mozilla/fenix/home/HomeFragment.kt"
del_lines(
    HF,
    [
        "import org.mozilla.fenix.components.appstate.AppAction.ReviewPromptAction.CheckIfEligibleForReviewPrompt",
        "import org.mozilla.fenix.reviewprompt.CustomReviewPromptBottomSheetFragment",
        "import org.mozilla.fenix.reviewprompt.ShowReviewPromptBinding",
        "    private val showReviewPromptBinding = ViewBoundFeatureWrapper<ShowReviewPromptBinding>()",
        "        initReviewPromptBinding(view = view)",
        "        // Trigger review prompt logic and show the appropriate prompt variation if applicable",
        "        requireComponents.appStore.dispatch(CheckIfEligibleForReviewPrompt)",
        "                        marsUseCases = requireComponents.useCases.marsUseCases,",
        "            mozAdsUseCases = requireComponents.useCases.mozAdsUseCases,",
    ],
    "主页删评分/赞助接线行",
)
del_block(HF, "private fun initReviewPromptBinding", "主页删评分绑定函数")
sub(
    HF,
    "                                    DefaultTopSitesView(\n"
    "                                        appStore = requireComponents.appStore,\n"
    "                                        settings = requireComponents.settings,\n"
    "                                    ),",
    "                                    DefaultTopSitesView(appStore = requireComponents.appStore),",
    "主页快捷方式视图删设置传参",
)
# initStoriesState 去赞助分支
sub_re(
    HF,
    r"\n            val showSponsoredStories = showStories && settings\.showPocketSponsoredStories\n",
    "\n",
    "主页故事删赞助开关读取",
)
sub_re(
    HF,
    r"\n            if \(showSponsoredStories\) \{\n"
    r"                components\.appStore\.dispatch\(\n"
    r"                    ContentRecommendationsAction\.SponsoredContentsChange\(\n"
    r"                        sponsoredContents = components\.core\.pocketStoriesService\.getSponsoredContents\(\)\n"
    r"                    \)\n"
    r"                \)\n"
    r"            \}\n",
    "\n",
    "主页故事删赞助拉取",
)

# Play 评分依赖（fenix/app/build.gradle，在主源码外但属深删范围）
bg = FENIX / "app/build.gradle"
s = bg.read_text()
for line in ["    implementation libs.play.review\n", "    implementation libs.play.review.ktx\n"]:
    assert s.count(line) == 1, f"评分依赖行计数异常：{line}"
    s = s.replace(line, "", 1)
bg.write_text(s)
print("深删：Play 评分依赖")

# Snackbar 翻译状态
del_block(
    "java/org/mozilla/fenix/components/appstate/snackbar/SnackbarState.kt",
    "data class TranslationInProgress",
    "Snackbar 状态删翻译进行中",
    include_doc=True,
)
sub_re(
    "java/org/mozilla/fenix/snackbar/SnackbarBinding.kt",
    r"\n                    is SnackbarState\.TranslationInProgress -> \{.*?\n                    \}\n",
    "\n",
    "Snackbar 绑定删翻译进行中",
)

# ---------------------------------------------------------------- 赞助故事
PM = "java/org/mozilla/fenix/home/PocketMiddleware.kt"
del_lines(
    PM,
    [
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        "    val showPocketSponsoredStories: Boolean",
    ],
    "Pocket 中间件删赞助声明",
)
sub_re(
    PM,
    r"\n    override val showPocketSponsoredStories\n        get\(\) = settings\.showPocketSponsoredStories\n",
    "\n",
    "Pocket 中间件删赞助设置实现",
)
sub_re(
    PM,
    r"\n                        if \(settings\.showPocketSponsoredStories\) \{\n"
    r"                            pocketStoriesService\.value\.startPeriodicSponsoredContentsRefresh\(\)\n"
    r"                        \}\n",
    "\n",
    "Pocket 中间件删赞助定期刷新",
)
sub_re(
    PM,
    r"\n        pocketStoriesService\.recordSponsoredContentImpressions\(\n"
    r"            impressions = updatedStories\.filterIsInstance<SponsoredContent>\(\)\.map \{ it\.url \}\n"
    r"        \)\n",
    "\n",
    "Pocket 中间件删赞助曝光记录",
)

CRS = "java/org/mozilla/fenix/components/appstate/recommendations/ContentRecommendationsState.kt"
del_lines(
    CRS,
    [
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        " * @property sponsoredContents The list of [SponsoredContent]s that could be displayed.",
        "    val sponsoredContents: List<SponsoredContent> = emptyList(),",
    ],
    "推荐状态删赞助内容",
)

CRR = "java/org/mozilla/fenix/components/appstate/recommendations/ContentRecommendationsReducer.kt"
del_lines(
    CRR,
    [
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        "import mozilla.components.service.pocket.ext.recordNewImpression",
        "                        sponsoredContents = emptyList(),",
    ],
    "推荐 Reducer 删赞助导入",
)
sub_re(
    CRR,
    r"\n            is ContentRecommendationsAction\.SponsoredContentsChange -> \{.*?\n            \}\n",
    "\n",
    "推荐 Reducer 删赞助动作",
)
sub_re(
    CRR,
    r"\n                val sponsoredContentShown = stories\.filterIsInstance<SponsoredContent>\(\)\n"
    r"                val updatedSponsoredContents =\n"
    r"                    state\.recommendationState\.sponsoredContents\.map \{ spoc ->\n"
    r"                        if \(sponsoredContentShown\.contains\(spoc\)\) \{\n"
    r"                            spoc\.recordNewImpression\(\)\n"
    r"                        \} else \{\n"
    r"                            spoc\n"
    r"                        \}\n"
    r"                    \}\n",
    "\n",
    "推荐 Reducer 删赞助曝光更新",
)
del_lines(CRR, ["                        sponsoredContents = updatedSponsoredContents,"], "推荐 Reducer 删赞助状态写回")

EA = "java/org/mozilla/fenix/ext/AppState.kt"
del_lines(
    EA,
    [
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        "import mozilla.components.service.pocket.ext.hasFlightImpressionsLimitReached",
    ],
    "AppState 扩展删赞助导入",
)
sub_re(
    EA,
    r"\n/\*\* The indexes to add sponsored stories\. \*/\ninternal val SPONSORED_STORIES_INDEXES = listOf\(1, 8\)\n\n"
    r"/\*\*\n \* Total count of all sponsored Pocket stories to show\. This is an optimistic value taking into account that fewer than\n"
    r" \* this stories may actually be available\.\n \*/\n@VisibleForTesting internal val SPONSORED_STORIES_TO_SHOW_COUNT = SPONSORED_STORIES_INDEXES\.size\n",
    "\n",
    "AppState 扩展删赞助常量",
)
sub_re(
    EA,
    r"fun AppState\.getFilteredStories\(\): List<PocketStory> \{\n"
    r"    val recommendedStories = getFilteredRecommendedStories\(\)\n"
    r"    val sponsoredStories =\n"
    r"        getFilteredSponsoredContents\(\n"
    r"            sponsoredContents = recommendationState\.sponsoredContents,\n"
    r"            limit = SPONSORED_STORIES_TO_SHOW_COUNT,\n"
    r"        \)\n\n"
    r"    return combineRecommendationsAndSponsoredContents\(\n"
    r"        recommendations = recommendedStories,\n"
    r"        sponsoredStories = sponsoredStories,\n"
    r"    \)\n"
    r"\}",
    "fun AppState.getFilteredStories(): List<PocketStory> = getFilteredRecommendedStories()",
    "AppState 扩展过滤故事去赞助",
)
sub_re(
    EA,
    r"/\*\*\n \* Get the list of stories to be displayed based on the content recommendations and sponsored stories state\.\n"
    r" \*\n \* @return A list of \[PocketStory\]s containing the content recommendations and sponsored stories to display\.\n \*/\n"
    r"fun AppState\.getStories\(\): List<PocketStory> \{\n"
    r"    val recommendations =\n"
    r"        recommendationState\.contentRecommendations\n"
    r"            \.sortedBy \{ it\.impressions \}\n"
    r"            \.take\(TOTAL_CONTENT_RECOMMENDATIONS_TO_SHOW_COUNT\)\n"
    r"    val sponsoredStories =\n"
    r"        getFilteredSponsoredContents\(\n"
    r"            sponsoredContents = recommendationState\.sponsoredContents,\n"
    r"            limit = SPONSORED_STORIES_TO_SHOW_COUNT,\n"
    r"        \)\n\n"
    r"    return combineRecommendationsAndSponsoredContents\(\n"
    r"        recommendations = recommendations,\n"
    r"        sponsoredStories = sponsoredStories,\n"
    r"    \)\n"
    r"\}",
    "/** Get the list of stories to be displayed based on the content recommendations state. */\n"
    "fun AppState.getStories(): List<PocketStory> =\n"
    "    recommendationState.contentRecommendations\n"
    "        .sortedBy { it.impressions }\n"
    "        .take(TOTAL_CONTENT_RECOMMENDATIONS_TO_SHOW_COUNT)",
    "AppState 扩展故事去赞助",
)
del_block(EA, "internal fun combineRecommendationsAndSponsoredContents", "AppState 扩展删赞助合并", include_doc=True)
del_block(EA, "internal fun getFilteredSponsoredContents", "AppState 扩展删赞助过滤", include_doc=True)
# filterContile 改名：过滤的是赞助建议 URL（不在七项内），保留行为去 Contile 名
for rel, expected in [(EA, 3), ("java/org/mozilla/fenix/home/blocklist/BlocklistMiddleware.kt", 9)]:
    s = read(rel)
    n = s.count(".filterContile()")
    assert n == expected, f"filterContile 调用计数 {n} != {expected}（{rel}）"
    write(rel, s.replace(".filterContile()", ".filterSponsoredUrls()"))
    print(f"深删：{rel} filterContile 改名")

BH = "java/org/mozilla/fenix/home/blocklist/BlocklistHandler.kt"
s = read(BH)
for old, new in [
    ('@JvmName("filterContileRecentTab")', '@JvmName("filterSponsoredUrlsRecentTab")'),
    ('@JvmName("filterContileRecentSyncedTab")', '@JvmName("filterSponsoredUrlsRecentSyncedTab")'),
    ('@JvmName("filterContileRecentlyVisited")', '@JvmName("filterSponsoredUrlsRecentlyVisited")'),
    ("fun List<RecentTab>.filterContile()", "fun List<RecentTab>.filterSponsoredUrls()"),
    ("fun RecentSyncedTabState.filterContile()", "fun RecentSyncedTabState.filterSponsoredUrls()"),
    ("fun List<RecentlyVisitedItem>.filterContile()", "fun List<RecentlyVisitedItem>.filterSponsoredUrls()"),
]:
    assert s.count(old) == 1, f"Blocklist 改名锚点异常：{old}"
    s = s.replace(old, new)
write(BH, s)
print("深删：Blocklist filterContile 改名")

# Pocket 故事控制器与 UI
PSC = "java/org/mozilla/fenix/home/pocket/controller/PocketStoriesController.kt"
del_lines(
    PSC,
    [
        "import kotlinx.coroutines.CoroutineScope",
        "import kotlinx.coroutines.launch",
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        "import mozilla.components.service.pocket.ext.getCurrentFlightImpressions",
        "import org.mozilla.fenix.home.mars.MARSUseCases",
        " * @param marsUseCases [MARSUseCases] used for handling the sponsored content click and impression recording.",
        "    private val marsUseCases: MARSUseCases,",
        "    private val viewLifecycleScope: CoroutineScope,",
    ],
    "故事控制器删赞助参数",
)
sub_re(
    PSC,
    r"\n        when \(storyShown\) \{\n            is SponsoredContent -> \{.*?\n            else -> \{\n"
    r"                // no-op\n"
    r"                // The telemetry for PocketRecommendedStory is sent separately for bulk updates\.\n"
    r"            \}\n        \}\n",
    "\n",
    "故事控制器删赞助曝光",
)
sub_re(
    PSC,
    r"\n            is SponsoredContent -> \{\n"
    r"                Pocket\.homeRecsSpocClicked\.record\(.*?\n"
    r"                viewLifecycleScope\.launch \{\n"
    r"                    marsUseCases\.recordInteraction\(storyClicked\.callbacks\.clickUrl\)\n"
    r"                \}\n"
    r"            \}\n",
    "\n",
    "故事控制器删赞助点击",
)
sub(
    PSC,
    "        // Only report here the impressions for recommended stories.\n"
    "        // Sponsored stories use a different API for more accurate tracking.\n",
    "        // Only report here the impressions for recommended stories.\n",
    "故事控制器删赞助注释",
)
for rel, label in [
    ("java/org/mozilla/fenix/home/pocket/StoriesFragment.kt", "故事页删赞助传参"),
]:
    del_lines(
        rel,
        [
            "                marsUseCases = requireComponents.useCases.marsUseCases,",
            "                viewLifecycleScope = viewLifecycleOwner.lifecycleScope,",
        ],
        label,
    )
# 主页故事控制器同样删 viewLifecycleScope 传参（mars 行已在上文删）
sub_re(
    HF,
    r"(                    DefaultPocketStoriesController\(\n"
    r"                        navControllerRef = WeakReference\(findNavController\(\)\),\n"
    r"                        appStore = requireComponents\.appStore,\n"
    r"                        settings = requireComponents\.settings,\n"
    r"                        fenixBrowserUseCases = requireComponents\.useCases\.fenixBrowserUseCases,\n)"
    r"                        viewLifecycleScope = viewLifecycleOwner\.lifecycleScope,\n",
    r"\1",
    "主页故事控制器删作用域传参",
)

ST = "java/org/mozilla/fenix/home/pocket/ui/Stories.kt"
del_lines(
    ST,
    [
        "import android.graphics.Rect",
        "import androidx.compose.ui.platform.LocalView",
        "import androidx.compose.ui.res.dimensionResource",
        "import mozilla.components.compose.base.modifier.onShown",
        "import mozilla.components.compose.base.utils.inComposePreview",
        "import mozilla.components.service.pocket.PocketStory.PocketSponsoredStory",
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
        "import org.mozilla.fenix.components.components",
        "import org.mozilla.fenix.home.ui.HomepageTestTag.HOMEPAGE_SPONSORED_STORY",
    ],
    "故事 UI 删赞助导入",
)
del_block(ST, "fun SponsoredContentStory", "故事 UI 删赞助卡片", include_doc=True)
sub(
    ST,
    "                        testTag =\n"
    "                            when (story) {\n"
    "                                is PocketRecommendedStory,\n"
    "                                is ContentRecommendation -> HOMEPAGE_STORY\n"
    "\n"
    "                                else -> HOMEPAGE_SPONSORED_STORY\n"
    "                            }",
    "                        testTag = HOMEPAGE_STORY",
    "故事 UI 删赞助测试标签",
)
sub(
    ST,
    "                    is PocketRecommendedStory,\n                    is PocketSponsoredStory -> {",
    "                    is PocketRecommendedStory -> {",
    "故事 UI 删旧赞助类型分支",
)
sub_re(
    ST,
    r"\n                    is SponsoredContent -> \{.*?\n                    \}\n                \}\n",
    "\n                    else -> {\n                        // no-op\n                    }\n                }\n",
    "故事 UI 删赞助分支",
)
s = read(ST)
assert s.count("FakeHomepagePreview.sponsoredContent(),") == 4, "故事预览赞助计数异常"
write(ST, s.replace("                            FakeHomepagePreview.sponsoredContent(),\n", "                            FakeHomepagePreview.contentRecommendation(),\n")
      .replace("                        FakeHomepagePreview.sponsoredContent(),\n", "                        FakeHomepagePreview.contentRecommendation(),\n"))
print("深删：故事预览去赞助")

SC = "java/org/mozilla/fenix/home/pocket/ui/StoryCard.kt"
del_lines(
    SC,
    [
        "import mozilla.components.service.pocket.PocketStory.PocketSponsoredStory",
        "import mozilla.components.service.pocket.PocketStory.SponsoredContent",
    ],
    "故事卡删赞助导入",
)
sub_re(
    SC,
    r"\n                    is SponsoredContent -> \{\n                        subtitle = story\.sponsor\n                    \}\n",
    "\n",
    "故事卡删赞助副标题",
)
sub(
    SC,
    "                    is PocketRecommendedStory,\n                    is PocketSponsoredStory -> {",
    "                    is PocketRecommendedStory -> {",
    "故事卡删旧赞助类型分支",
)
sub_re(
    SC,
    r"(                    is PocketRecommendedStory -> \{\n"
    r"                        // no-op, don't handle these \[PocketStory\] types as they are no longer\n"
    r"                        // supported after the Merino recommendation migration\.\n"
    r"                    \}\n)",
    r"\1\n                    else -> {\n                        // no-op\n                    }\n",
    "故事卡补 else 分支",
)

FHP = "java/org/mozilla/fenix/home/fake/FakeHomepagePreview.kt"
del_lines(FHP, ["import mozilla.components.service.pocket.PocketStory.SponsoredContent"], "假预览删赞助导入")
sub_re(
    FHP,
    r"\n    internal fun sponsoredContent\(index: Int = Random\.nextInt\(until = 5\)\) =\n"
    r"        SponsoredContent\(.*?\n        \)\n",
    "\n",
    "假预览删赞助故事",
)
sub_re(
    FHP,
    r"    internal fun stories\(limit: Int = 5\) =\n"
    r"        \(0 until limit\)\.map \{ index ->\n"
    r"            if \(index % 2 == 0\) \{\n"
    r"                sponsoredContent\(index\)\n"
    r"            \} else \{\n"
    r"                contentRecommendation\(index\)\n"
    r"            \}\n"
    r"        \}",
    "    internal fun stories(limit: Int = 5) = (0 until limit).map { index -> contentRecommendation(index) }",
    "假预览故事去赞助",
)
del_lines(
    "java/org/mozilla/fenix/home/ui/HomepageTestTag.kt",
    ['    const val HOMEPAGE_SPONSORED_STORY = "homepage.sponsored.story"'],
    "主页测试标签删赞助",
)

# 赞助功能开关辅助、条款定向、调试信息、秘密设置
CRFH = "java/org/mozilla/fenix/home/pocket/ContentRecommendationsFeatureHelper.kt"
sub_re(
    CRFH,
    r"\n    /\*\* Show Pocket sponsored stories in between Pocket recommended stories on home\. \*/\n"
    r"    fun isPocketSponsoredStoriesFeatureEnabled\(context: Context\): Boolean \{\n"
    r"        return isContentRecommendationsFeatureEnabled\(context\)\n"
    r"    \}\n",
    "\n",
    "推荐辅助删赞助开关",
)

TOU = "java/org/mozilla/fenix/termsofuse/experimentation/TermsOfUseAdvancedTargetingHelper.kt"
del_lines(
    TOU,
    [
        "import org.mozilla.fenix.termsofuse.experimentation.utils.supportedSponsoredShortcutsLocales",
        "import org.mozilla.fenix.termsofuse.experimentation.utils.supportedSponsoredStoriesLocales",
    ],
    "条款定向删赞助导入",
)
sub(TOU, "    fun getTouPoints() = privacySettingsPoints().plus(sponsoredContentPoints())",
    "    fun getTouPoints() = privacySettingsPoints()", "条款定向删赞助积分")
for marker, label in [
    ("internal fun sponsoredContentPoints", "条款定向删赞助积分函数"),
    ("internal fun hasEligibleUserOptedOutOfSponsoredShortcuts", "条款定向删赞助快捷方式退出"),
    ("internal fun hasEligibleUserOptedOutOfSponsoredStories", "条款定向删赞助故事退出"),
    ("internal fun regionSupportsSponsoredShortcuts", "条款定向删赞助快捷方式地区"),
    ("internal fun regionSupportsSponsoredStories", "条款定向删赞助故事地区"),
]:
    sub_re(TOU, r"\n    (?:@VisibleForTesting\n    )?" + re.escape(marker) + r".*?(?=\n\n|\n\})", "", label)

TOUD = "java/org/mozilla/fenix/termsofuse/experimentation/utils/TermsOfUseDataProvider.kt"
for marker, label in [
    ("val showSponsoredShortcuts: Boolean", "条款数据删赞助快捷方式声明"),
    ("val showShortcutsFeature: Boolean", "条款数据删快捷方式声明"),
    ("val showSponsoredStories: Boolean", "条款数据删赞助故事声明"),
    ("val showStoriesFeature: Boolean", "条款数据删故事声明"),
]:
    sub_re(TOUD, r"\n    /\*\*.*?\*/\n    " + re.escape(marker) + r"\n", "\n", label)
for marker, label in [
    ("override val showSponsoredShortcuts: Boolean", "条款数据删赞助快捷方式实现"),
    ("override val showShortcutsFeature: Boolean", "条款数据删快捷方式实现"),
    ("override val showSponsoredStories: Boolean", "条款数据删赞助故事实现"),
    ("override val showStoriesFeature: Boolean", "条款数据删故事实现"),
]:
    sub_re(TOUD, r"\n    " + re.escape(marker) + r"\n        get\(\) = settings\.\w+\n", "\n", label)

del_lines(
    "java/org/mozilla/fenix/debugsettings/info/DebugInfoRepository.kt",
    ['            statusItem("Sponsored stories", settings.showPocketSponsoredStories)'],
    "调试信息删赞助故事",
)
sub_re(
    "java/org/mozilla/fenix/settings/SecretSettingsFragment.kt",
    r"\n        requirePreference<SwitchPreferenceCompat>\(R\.string\.pref_key_enable_ads_client_for_stories\)\.apply \{\n"
    r"            isChecked = settings\.enableAdsClientForStories\n"
    r"            onPreferenceChangeListener = SharedPreferenceUpdater\(\)\n"
    r"        \}\n",
    "\n",
    "秘密设置删故事 Ads 开关",
)
sub_re(
    "res/xml/secret_settings_preferences.xml",
    r"\n    <SwitchPreferenceCompat\n"
    r"      android:defaultValue=\"false\"\n"
    r"      android:key=\"@string/pref_key_enable_ads_client_for_stories\"\n"
    r"      android:title=\"@string/preferences_debug_settings_ads_client_for_stories\"\n"
    r"      app:iconSpaceReserved=\"false\" />",
    "",
    "秘密设置 XML 删故事 Ads 开关",
)

# ---------------------------------------------------------------- 赞助快捷方式
# 配置：不再生成 providerConfig（赞助提供者已删，存储层也不再传提供者）
TSC = "java/org/mozilla/fenix/home/topsites/TopSitesConfigCreator.kt"
s = read(TSC)
for line in [
    "import androidx.core.net.toUri\n",
    "import mozilla.components.browser.state.state.selectedOrDefaultSearchEngine\n",
    "import mozilla.components.feature.top.sites.TopSitesProviderConfig\n",
    "import org.mozilla.fenix.home.topsites.TopSitesConfigConstants.AMAZON_SEARCH_ENGINE_NAME\n",
    "import org.mozilla.fenix.home.topsites.TopSitesConfigConstants.AMAZON_SPONSORED_TITLE\n",
    "import org.mozilla.fenix.home.topsites.TopSitesConfigConstants.EBAY_SPONSORED_TITLE\n",
    "import org.mozilla.fenix.home.topsites.TopSitesConfigConstants.TOP_SITES_PROVIDER_LIMIT\n",
    "import org.mozilla.fenix.home.topsites.TopSitesConfigConstants.TOP_SITES_PROVIDER_MAX_THRESHOLD\n",
]:
    # toUri/selectedOrDefaultSearchEngine 仍被 frecency 过滤使用时保留
    if "toUri" in line or "selectedOrDefaultSearchEngine" in line:
        continue
    assert s.count(line) == 1, f"快捷方式配置导入锚点异常：{line}"
    s = s.replace(line, "", 1)
write(TSC, s)
print("深删：快捷方式配置删赞助导入")
sub_re(
    TSC,
    r"    return \{\n        val limit = if \(settings\.suppressSponsoredTopSitesEnabled\) 0 else TOP_SITES_PROVIDER_LIMIT\n"
    r"        TopSitesConfig\(\n"
    r"            targetSitesCount = settings\.topSitesMaxLimit,\n"
    r"            frecencyConfig =\n"
    r"                TopSitesFrecencyConfig\(frecencyTresholdOption = FrecencyThresholdOption\.SKIP_ONE_TIME_PAGES\) \{\n"
    r"                    !it\.url\.toUri\(\)\.containsQueryParameters\(settings\.frecencyFilterQuery\)\n"
    r"                \},\n"
    r"            providerConfig =\n"
    r"                TopSitesProviderConfig\(\n"
    r"                    showProviderTopSites = false, // Ella：赞助商网站已删除\n"
    r"                    limit = limit,\n"
    r"                    maxThreshold = TOP_SITES_PROVIDER_MAX_THRESHOLD,\n"
    r"                    providerFilter = \{ topSite ->\n"
    r"                        when \(store\.state\.search\.selectedOrDefaultSearchEngine\?\.name\) \{\n"
    r"                            AMAZON_SEARCH_ENGINE_NAME -> topSite\.title != AMAZON_SPONSORED_TITLE\n"
    r"                            EBAY_SPONSORED_TITLE -> topSite\.title != EBAY_SPONSORED_TITLE\n"
    r"                            else -> true\n"
    r"                        \}\n"
    r"                    \},\n"
    r"                \),\n"
    r"        \)\n"
    r"    \}",
    "    return {\n"
    "        TopSitesConfig(\n"
    "            targetSitesCount = settings.topSitesMaxLimit,\n"
    "            frecencyConfig =\n"
    "                TopSitesFrecencyConfig(frecencyTresholdOption = FrecencyThresholdOption.SKIP_ONE_TIME_PAGES) {\n"
    "                    !it.url.toUri().containsQueryParameters(settings.frecencyFilterQuery)\n"
    "                },\n"
    "        )\n"
    "    }",
    "快捷方式配置删赞助提供者配置",
)
# store 参数若已无用仍保留签名（调用方多处），仅删无用导入
s = read(TSC)
if "selectedOrDefaultSearchEngine" not in s.split("import mozilla.components.browser.state.state.selectedOrDefaultSearchEngine\n", 1)[1]:
    del_lines(TSC, ["import mozilla.components.browser.state.state.selectedOrDefaultSearchEngine"], "快捷方式配置删搜索引擎导入")

# 常量文件只留最大数量
sub_re(
    "java/org/mozilla/fenix/home/topsites/TopSitesConfigConstants.kt",
    r"\n    /\*\*\n     \* Only fetch top sites from the \[mozilla\.components\.feature\.top\.sites\.TopSitesProvider\] when the number of default\n"
    r"     \* and pinned sites are below this maximum threshold\.\n     \*/\n"
    r"    internal const val TOP_SITES_PROVIDER_MAX_THRESHOLD = 8\n\n"
    r"    /\*\* Number of top sites to take from the \[mozilla\.components\.feature\.top\.sites\.TopSitesProvider\]\. \*/\n"
    r"    internal const val TOP_SITES_PROVIDER_LIMIT = 2\n",
    "\n",
    "快捷方式常量删提供者限额",
)
sub_re(
    "java/org/mozilla/fenix/home/topsites/TopSitesConfigConstants.kt",
    r"\n    /\*\* Sponsored top sites titles for Amazon used for filtering \*/\n"
    r"    const val AMAZON_SPONSORED_TITLE = \"Amazon\"\n\n"
    r"    /\*\* Sponsored top sites search engine for Amazon used for filtering \*/\n"
    r"    const val AMAZON_SEARCH_ENGINE_NAME = \"Amazon\.com\"\n\n"
    r"    /\*\* Sponsored top sites titles for eBay used for filtering \*/\n"
    r"    const val EBAY_SPONSORED_TITLE = \"eBay\"\n",
    "\n",
    "快捷方式常量删赞助标题",
)

# 默认视图：不再按赞助开关排序
DTV = "java/org/mozilla/fenix/home/topsites/DefaultTopSitesView.kt"
sub(
    DTV,
    "class DefaultTopSitesView(\n    val appStore: AppStore,\n    val settings: Settings,\n) : TopSitesView {\n\n"
    "    override fun displayTopSites(topSites: List<TopSite>) {\n"
    "        appStore.dispatch(\n"
    "            AppAction.TopSitesChange(\n"
    "                if (!settings.showContileFeature) {\n"
    "                    topSites\n"
    "                } else {\n"
    "                    topSites.sort()\n"
    "                }\n"
    "            )\n"
    "        )\n"
    "    }\n"
    "}",
    "class DefaultTopSitesView(val appStore: AppStore) : TopSitesView {\n\n"
    "    override fun displayTopSites(topSites: List<TopSite>) {\n"
    "        appStore.dispatch(AppAction.TopSitesChange(topSites))\n"
    "    }\n"
    "}",
    "快捷方式默认视图去赞助排序",
)
del_lines(
    DTV,
    [
        "import org.mozilla.fenix.ext.sort",
        "import org.mozilla.fenix.utils.Settings",
    ],
    "快捷方式默认视图删无用导入",
)
sub(
    "java/org/mozilla/fenix/home/topsites/ShortcutsFragment.kt",
    "                                DefaultTopSitesView(\n"
    "                                    appStore = requireComponents.appStore,\n"
    "                                    settings = requireComponents.settings,\n"
    "                                ),",
    "                                DefaultTopSitesView(appStore = requireComponents.appStore),",
    "快捷方式页视图删设置传参",
)
del_lines(
    "java/org/mozilla/fenix/home/topsites/ShortcutsFragment.kt",
    ["                mozAdsUseCases = requireComponents.useCases.mozAdsUseCases,"],
    "快捷方式页删 Ads 传参",
)

# HomeActivity：刷新器、定期更新、赞助故事停止
HA = "java/org/mozilla/fenix/HomeActivity.kt"
del_lines(
    HA,
    [
        "import org.mozilla.fenix.home.TopSitesRefresher",
        "import org.mozilla.fenix.translations.TranslationsAIControllableFeatureRegistrar",
        "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
        "            translationsAIControllableFeatureRegistrar,",
        "        components.core.macTopSitesUpdater.stopPeriodicWork()",
        "        components.core.pocketStoriesService.stopPeriodicSponsoredContentsRefresh()",
    ],
    "主页 Activity 删赞助/翻译行",
)
sub_re(
    HA,
    r"\n            TopSitesRefresher\(\n"
    r"                settings = components\.settings,\n"
    r"                topSitesProvider = components\.core\.macTopSitesProvider,\n"
    r"                startupPathProvider = startupPathProvider,\n"
    r"                visualCompletenessQueue = components\.performance\.visualCompletenessQueue,\n"
    r"            \),\n",
    "\n",
    "主页 Activity 删赞助刷新器",
)
sub_re(
    HA,
    r"\n        if \(components\.settings\.showContileFeature\) \{\n"
    r"            components\.core\.macTopSitesUpdater\.startPeriodicWork\(\)\n"
    r"        \}\n",
    "\n",
    "主页 Activity 删赞助定期更新",
)
del_block(HA, "private val translationsAIControllableFeatureRegistrar by lazy", "主页 Activity 删翻译 AI 注册器")

# 控制器：Provided 分支、曝光/设置/隐私菜单、Ads 回调
TCTRL = "java/org/mozilla/fenix/home/topsites/controller/TopSiteController.kt"
del_lines(
    TCTRL,
    [
        "import mozilla.components.service.mars.MozAdsUseCases",
        "import org.mozilla.fenix.GleanMetrics.Pings",
        "    private val mozAdsUseCases: MozAdsUseCases,",
    ],
    "快捷方式控制器删赞助导入与参数",
)
for marker, label in [
    ("fun handleTopSiteImpression(topSite: TopSite.Provided, position: Int)", "控制器接口删曝光"),
    ("fun handleTopSiteSettingsClicked()", "控制器接口删设置菜单"),
    ("fun handleSponsorPrivacyClicked()", "控制器接口删赞助隐私菜单"),
]:
    sub_re(TCTRL, r"\n    /\*\* @see \[TopSiteInteractor\.\w+\] \*/\n    " + re.escape(marker) + r"\n", "\n", label)
sub(
    TCTRL,
    "    override fun handleOpenInPrivateTabClicked(topSite: TopSite) {\n"
    "        if (topSite is TopSite.Provided) {\n"
    "            TopSites.openContileInPrivateTab.record(TopSites.OpenContileInPrivateTabExtra(source = source.sourceName))\n"
    "        } else {\n"
    "            TopSites.openInPrivateTab.record(TopSites.OpenInPrivateTabExtra(source = source.sourceName))\n"
    "        }\n",
    "    override fun handleOpenInPrivateTabClicked(topSite: TopSite) {\n"
    "        TopSites.openInPrivateTab.record(TopSites.OpenInPrivateTabExtra(source = source.sourceName))\n",
    "控制器私密打开去赞助遥测",
)
sub_re(
    TCTRL,
    r"\n            is TopSite\.Provided -> \{\n"
    r"                sendMozAdsClickInteraction\(clickUrl = topSite\.clickUrl\)\n\n"
    r"                TopSites\.openContileTopSite\.record\(TopSites\.OpenContileTopSiteExtra\(source = source\.sourceName\)\)\.also \{\n"
    r"                    recordTopSitesClickTelemetry\(topSite, position\)\n"
    r"                \}\n"
    r"            \}\n",
    "\n            else -> {\n                // no-op\n            }\n",
    "控制器选择去赞助分支",
)
for marker, label in [
    ("internal fun recordTopSitesClickTelemetry", "控制器删赞助点击遥测"),
    ("override fun handleTopSiteImpression", "控制器删赞助曝光"),
    ("private fun sendMozAdsClickInteraction", "控制器删 Ads 点击回调"),
    ("private fun sendMozAdsImpressionInteraction", "控制器删 Ads 曝光回调"),
    ("override fun handleTopSiteSettingsClicked", "控制器删设置菜单实现"),
    ("override fun handleSponsorPrivacyClicked", "控制器删赞助隐私实现"),
]:
    del_block(TCTRL, marker, label, include_doc=True)

# 交互器接口与实现、会话控制、假预览
TSI = "java/org/mozilla/fenix/home/topsites/interactor/TopSiteInteractor.kt"
for marker, label in [
    ("fun onTopSiteImpression(topSite: TopSite.Provided, position: Int)", "交互器删曝光声明"),
    ("fun onSettingsClicked()", "交互器删设置声明"),
    ("fun onSponsorPrivacyClicked()", "交互器删赞助隐私声明"),
]:
    sub_re(TSI, r"\n    /\*\*.*?\*/\n    " + re.escape(marker) + r"\n", "\n", label)
for marker, label in [
    ("override fun onTopSiteImpression", "交互器删曝光实现"),
    ("override fun onSettingsClicked", "交互器删设置实现"),
    ("override fun onSponsorPrivacyClicked", "交互器删赞助隐私实现"),
]:
    del_block(TSI, marker, label)
for marker, label in [
    ("override fun onTopSiteImpression", "会话控制删曝光"),
    ("override fun onSettingsClicked", "会话控制删设置"),
    ("override fun onSponsorPrivacyClicked", "会话控制删赞助隐私"),
]:
    del_block("java/org/mozilla/fenix/home/sessioncontrol/SessionControlInteractor.kt", marker, label)
for marker, label in [
    ("override fun onTopSiteImpression", "假预览删曝光"),
    ("override fun onSettingsClicked", "假预览删设置"),
    ("override fun onSponsorPrivacyClicked", "假预览删赞助隐私"),
]:
    del_block(FHP, marker, label)
sub_re(
    FHP,
    r"    internal fun topSites\(\n"
    r"        providedCount: Int = 2,\n"
    r"        pinnedCount: Int = 2,\n"
    r"        defaultCount: Int = 8,\n"
    r"    \) =\n"
    r"        mutableListOf<TopSite>\(\)\.apply \{\n"
    r"            repeat\(providedCount\) \{\n"
    r"                add\(\n"
    r"                    TopSite\.Provided\(\n"
    r"                        id = randomLong\(\),\n"
    r"                        title = \"Mozilla\",\n"
    r"                        url = URL,\n"
    r"                        clickUrl = URL,\n"
    r"                        imageUrl = URL,\n"
    r"                        impressionUrl = URL,\n"
    r"                        createdAt = randomLong\(\),\n"
    r"                    \)\n"
    r"                \)\n"
    r"            \}\n",
    "    internal fun topSites(\n"
    "        pinnedCount: Int = 2,\n"
    "        defaultCount: Int = 8,\n"
    "    ) =\n"
    "        mutableListOf<TopSite>().apply {\n",
    "假预览快捷方式去赞助",
)

# UI：TopSites / Shortcuts / ShortcutsScreen 去曝光与赞助菜单、标签
for rel, label in [
    ("java/org/mozilla/fenix/home/topsites/TopSites.kt", "快捷方式 UI"),
    ("java/org/mozilla/fenix/home/topsites/ui/Shortcuts.kt", "快捷方式网格"),
    ("java/org/mozilla/fenix/home/topsites/ui/ShortcutsScreen.kt", "快捷方式页"),
]:
    s = read(rel)
    # 删参数声明、传参、KDoc；保留菜单 onClick 与曝光调用行（由下方整块删除处理）
    s, n = re.subn(
        r"^.*(?:onTopSiteImpression|onSettingsClicked|onSponsorPrivacyClicked).*(?<!onClick = onSettingsClicked)(?<!onClick = onSponsorPrivacyClicked)\n",
        lambda m: m.group(0) if ("onClick = on" in m.group(0) or "(topSite, position)" in m.group(0)) else "",
        s,
        flags=re.M,
    )
    assert n >= 3, f"{label}曝光/赞助菜单行删除异常：{n}"
    write(rel, s)
    print(f"深删：{label}去曝光/赞助菜单行")

TS = "java/org/mozilla/fenix/home/topsites/TopSites.kt"
# 颜色类删 sponsoredTextColor
s = read(TS)
for old, new in [
    ("    val titleTextColor: Color,\n    val sponsoredTextColor: Color,\n", "    val titleTextColor: Color,\n"),
    ("            titleTextColor: Color = MaterialTheme.colorScheme.onSurface,\n            sponsoredTextColor: Color = MaterialTheme.colorScheme.onSurface,\n",
     "            titleTextColor: Color = MaterialTheme.colorScheme.onSurface,\n"),
    ("            val (titleTextColor, sponsoredTextColor) =\n                if (textColor == null) {\n                    MaterialTheme.colorScheme.onSurface to MaterialTheme.colorScheme.onSurface\n                } else {\n                    Color(textColor) to Color(textColor)\n                }\n",
     "            val titleTextColor =\n                if (textColor == null) {\n                    MaterialTheme.colorScheme.onSurface\n                } else {\n                    Color(textColor)\n                }\n"),
    ("                titleTextColor = titleTextColor,\n                sponsoredTextColor = sponsoredTextColor,\n",
     "                titleTextColor = titleTextColor,\n"),
]:
    assert s.count(old) >= 1, f"快捷方式颜色锚点异常：{old[:60]}"
    s = s.replace(old, new)
write(TS, s)
print("深删：快捷方式颜色删赞助色")
# 标签与曝光、菜单、标题行数
del_lines(TS, ["                isSponsored = topSite is TopSite.Provided,"], "快捷方式项删赞助标签传参")
sub_re(
    TS,
    r"\n        if \(topSite is TopSite\.Provided\) \{\n"
    r"            LaunchedEffect\(topSite\) \{\n"
    r"                onTopSiteImpression\(topSite, position\)\n"
    r"            \}\n"
    r"        \}\n",
    "\n",
    "快捷方式项删曝光上报",
)
sub(
    TS,
    " * The title and sponsored label a shortcut lays out under its favicon.\n"
    " *\n"
    " * @param title The shortcut's title.\n"
    " * @param maxTitleLines Lines the title may wrap onto.\n"
    " * @param isSponsored Whether to label the shortcut as sponsored. The label is laid out either way so every shortcut is\n"
    " *   the same height.\n",
    " * The title a shortcut lays out under its favicon. A blank label line is laid out under it so every shortcut is\n"
    " * the same height.\n"
    " *\n"
    " * @param title The shortcut's title.\n"
    " * @param maxTitleLines Lines the title may wrap onto.\n",
    "快捷方式文本注释去赞助",
)
del_lines(TS, ["    isSponsored: Boolean,"], "快捷方式文本删赞助参数")
sub(
    TS,
    '        text = if (isSponsored) stringResource(id = R.string.top_sites_sponsored_label) else "",',
    '        text = "",',
    "快捷方式文本删赞助标签",
)
sub(TS, "        color = topSiteColors.sponsoredTextColor,", "        color = topSiteColors.titleTextColor,", "快捷方式文本颜色")
sub(
    TS,
    "    val isProvidedSite = topSite is TopSite.Provided\n",
    "",
    "快捷方式菜单删赞助判断",
)
sub(
    TS,
    "    if (!isProvidedSite) {\n        result.add(",
    "    result.add(",
    "快捷方式菜单移除项去赞助条件",
)
# 上一步后移除项块多一层缩进与右括号，靠正则收尾
sub_re(
    TS,
    r"    result\.add\(\n"
    r"            MenuItem\(\n"
    r"                title =\n"
    r"                    stringResource\(\n"
    r"                        id =\n"
    r"                            if \(isPinnedOrDefaultSite\) \{\n"
    r"                                R\.string\.remove_top_site\n"
    r"                            \} else \{\n"
    r"                                R\.string\.delete_from_history\n"
    r"                            \}\n"
    r"                    \),\n"
    r"                testTag = TopSitesTestTag\.REMOVE,\n"
    r"                onClick = \{ onRemoveTopSiteClicked\(topSite\) \},\n"
    r"            \)\n"
    r"        \)\n"
    r"    \}\n",
    "    result.add(\n"
    "        MenuItem(\n"
    "            title =\n"
    "                stringResource(\n"
    "                    id =\n"
    "                        if (isPinnedOrDefaultSite) {\n"
    "                            R.string.remove_top_site\n"
    "                        } else {\n"
    "                            R.string.delete_from_history\n"
    "                        }\n"
    "                ),\n"
    "            testTag = TopSitesTestTag.REMOVE,\n"
    "            onClick = { onRemoveTopSiteClicked(topSite) },\n"
    "        )\n"
    "    )\n",
    "快捷方式菜单移除项缩进收尾",
)
sub_re(
    TS,
    r"\n    if \(isProvidedSite\) \{\n        result\.addAll\(.*?\n    \}\n",
    "\n",
    "快捷方式菜单删赞助项",
)
sub(
    TS,
    "/** Returns the maximum number of lines for a top site title based on its type. */\n"
    "private fun TopSite.getMaxLinesForTitle(): Int {\n"
    "    return if (this is TopSite.Provided) 1 else 2\n"
    "}",
    "/** Returns the maximum number of lines for a top site title. */\n"
    "private fun TopSite.getMaxLinesForTitle(): Int = 2",
    "快捷方式标题行数去赞助",
)
del_lines(
    "java/org/mozilla/fenix/home/topsites/ui/Shortcuts.kt",
    ["                        isSponsored = true,"],
    "快捷方式网格探针删赞助参数",
)
# Favicon：Provided 图片分支
sub_re(
    "java/org/mozilla/fenix/home/topsites/TopSitesFavicon.kt",
    r"\n    if \(topSite is TopSite\.Provided\) \{\n"
    r"        return TopSitesFavicon\.ImageUrl\(imageUrl = topSite\.imageUrl\)\n"
    r"    \}\n",
    "\n",
    "快捷方式图标删赞助图片分支",
)
sub(
    "java/org/mozilla/fenix/home/topsites/TopSitesFavicon.kt",
    "    /**\n     * An image URL. Image URL is only available with [TopSite.Provided].\n     *\n     * @property imageUrl The URL of the image to use. If empty or null, the favicon will be fetched using the top site\n     *   URL.\n     */",
    "    /**\n     * An image URL.\n     *\n     * @property imageUrl The URL of the image to use. If empty or null, the favicon will be fetched using the top site\n     *   URL.\n     */",
    "快捷方式图标注释去赞助",
)

# ---------------------------------------------------------------- 自带翻译：浏览器页
BF = "java/org/mozilla/fenix/browser/BrowserFragment.kt"
del_lines(
    BF,
    [
        "import org.mozilla.fenix.GleanMetrics.Translations",
        "    private val translationsBinding = ViewBoundFeatureWrapper<TranslationsBinding>()",
        "    private val translationsBannerIntegration = ViewBoundFeatureWrapper<TranslationsBannerIntegration>()",
        "        initTranslationsUpdates(context = context, rootView = view)",
    ],
    "浏览器页删翻译行",
)
del_block(BF, "private fun initTranslationsUpdates", "浏览器页删翻译绑定函数")
del_block(BF, "private fun openTranslationsDialogFromToolbar", "浏览器页删翻译弹窗入口")

BSS = "java/org/mozilla/fenix/browser/store/BrowserScreenState.kt"
del_lines(
    BSS,
    [
        "import org.mozilla.fenix.browser.PageTranslationStatus",
        " * @property pageTranslationStatus Translation status of the current page.",
        "    val pageTranslationStatus: PageTranslationStatus = PageTranslationStatus.NOT_POSSIBLE,",
    ],
    "浏览器状态删翻译状态",
)
BSA = "java/org/mozilla/fenix/browser/store/BrowserScreenAction.kt"
del_lines(BSA, ["import org.mozilla.fenix.browser.PageTranslationStatus"], "浏览器动作删翻译导入")
sub_re(
    BSA,
    r"\n    /\*\*.*?data class PageTranslationStatusUpdated\(val pageTranslationStatus: PageTranslationStatus\) : BrowserScreenAction\(\)\n",
    "\n",
    "浏览器动作删翻译状态更新",
)
del_lines(
    "java/org/mozilla/fenix/browser/store/BrowserScreenStore.kt",
    [
        "import org.mozilla.fenix.browser.store.BrowserScreenAction.PageTranslationStatusUpdated",
        "        is PageTranslationStatusUpdated -> state.copy(pageTranslationStatus = action.pageTranslationStatus)",
    ],
    "浏览器 Store 删翻译状态",
)
del_lines(
    "java/org/mozilla/fenix/BrowserDirection.kt",
    ["    FromTranslationsDialogFragment(R.id.translationsDialogFragment),"],
    "浏览器方向删翻译弹窗",
)
del_lines(
    "java/org/mozilla/fenix/BrowserDirection.kt",
    ["    FromDownloadLanguagesPreferenceFragment(R.id.downloadLanguagesPreferenceFragment),"],
    "浏览器方向删下载语言",
)
EA2 = "java/org/mozilla/fenix/ext/Activity.kt"
del_lines(
    EA2,
    [
        "import org.mozilla.fenix.translations.TranslationsDialogFragmentDirections",
        "import org.mozilla.fenix.translations.preferences.downloadlanguages.DownloadLanguagesPreferenceFragmentDirections",
    ],
    "Activity 扩展删翻译导航导入",
)
sub_re(
    EA2,
    r"\n        BrowserDirection\.FromTranslationsDialogFragment -> TranslationsDialogFragmentDirections\.actionGlobalBrowser\(\)\n",
    "\n",
    "Activity 扩展删翻译方向",
)
sub_re(
    EA2,
    r"\n        BrowserDirection\.FromDownloadLanguagesPreferenceFragment ->\n            DownloadLanguagesPreferenceFragmentDirections\.actionGlobalBrowser\(\)\n",
    "\n",
    "Activity 扩展删下载语言方向",
)

# Gecko 侧弹窗开关保留调用并强制 false（删调用可能恢复内核默认弹窗）
sub(
    "java/org/mozilla/fenix/gecko/GeckoProvider.kt",
    "            .translationsOfferPopup(context.components.settings.offerTranslation)",
    "            .translationsOfferPopup(false) // Ella：自带翻译已删除，强制不弹窗",
    "Gecko 翻译弹窗强制关",
)

# ---------------------------------------------------------------- 自带翻译：工具栏快捷方式
STC = "java/org/mozilla/fenix/settings/ToolbarShortcut.kt"
del_lines(STC, ['    TRANSLATE("translate"),'], "快捷方式类型删翻译枚举")
sub_re(
    STC,
    r"\n        ShortcutOption\(\n"
    r"            ShortcutType\.TRANSLATE,\n"
    r"            iconsR\.drawable\.mozac_ic_translate_24,\n"
    r"            R\.string\.toolbar_customize_shortcut_translate,\n"
    r"            setOf\(ShortcutAvailability\.SIMPLE, ShortcutAvailability\.EXPANDED, ShortcutAvailability\.TAB_STRIP\),\n"
    r"        \),",
    "",
    "快捷方式类型删翻译选项",
)

for rel in [
    "java/org/mozilla/fenix/settings/ToolbarExpandedShortcutPreference.kt",
    "java/org/mozilla/fenix/settings/ToolbarSimpleShortcutPreference.kt",
    "java/org/mozilla/fenix/settings/ToolbarSimpleNoShortcutPreference.kt",
    "java/org/mozilla/fenix/settings/ToolbarTabStripShortcutPreference.kt",
    "java/org/mozilla/fenix/settings/ToolbarTabStripNoShortcutPreference.kt",
]:
    del_lines(
        rel,
        [
            "import org.mozilla.fenix.nimbus.FxNimbus",
            "    var isTranslationsFeatureEnabled: Boolean = false",
        ],
        f"{rel} 删翻译开关",
    )
    if "Expanded" in rel:
        sub(
            rel,
            "        get() = expandedShortcutOptions.filterNot {\n"
            "            it.key == ShortcutType.TRANSLATE && !isTranslationsFeatureAvailable\n"
            "        }",
            "        get() = expandedShortcutOptions",
            "展开快捷方式去翻译过滤",
        )
    else:
        sub(
            rel,
            "            (it.key == ShortcutType.SUMMARIZE && !isSummarizationAvailable) ||\n"
            "                (it.key == ShortcutType.TRANSLATE && !isTranslationsFeatureAvailable)",
            "            it.key == ShortcutType.SUMMARIZE && !isSummarizationAvailable",
            f"{rel} 去翻译过滤",
        )
    del_block(rel, "private val isTranslationsFeatureAvailable", f"{rel} 删翻译可用性")

CF = "java/org/mozilla/fenix/settings/CustomizationFragment.kt"
del_lines(CF, ["import org.mozilla.fenix.translations.TranslationsEnabledSettings"], "自定义页删翻译导入")
sub(
    CF,
    "    // Cached reactive feature state used when (re)building preferences.\n"
    "    // Defaults match the DataStore defaults (summarization off, translations on)\n"
    "    private var dynamicFeaturesStatus =\n"
    "        DynamicFeaturesStatus(\n"
    "            isSummarizationFeatureEnabled = false,\n"
    "            isSummarizationGestureEnabled = false,\n"
    "            isTranslationsFeatureEnabled = true,\n"
    "            isTranslationsFeatureSupported = false,\n"
    "        )",
    "    // Cached reactive feature state used when (re)building preferences.\n"
    "    private var dynamicFeaturesStatus =\n"
    "        DynamicFeaturesStatus(\n"
    "            isSummarizationFeatureEnabled = false,\n"
    "            isSummarizationGestureEnabled = false,\n"
    "        )",
    "自定义页删翻译状态默认值",
)
sub(
    CF,
    "                val translationsDataStore = TranslationsEnabledSettings.dataStore(requireContext())\n"
    "                val browserStore = requireComponents.core.store\n"
    "                combine(\n"
    "                        summarizationDataStore.getFeatureEnabledUserStatus(),\n"
    "                        summarizationDataStore.getGestureEnabledUserStatus(),\n"
    "                        translationsDataStore.isEnabled,\n"
    "                        browserStore.stateFlow,\n"
    "                    ) { isSummarizationEnabled, isSummarizationGestureEnabled, areTranslationsEnabled, browserState ->\n"
    "                        DynamicFeaturesStatus(\n"
    "                            isSummarizationFeatureEnabled = isSummarizationEnabled == true,\n"
    "                            isSummarizationGestureEnabled = isSummarizationGestureEnabled,\n"
    "                            isTranslationsFeatureEnabled = areTranslationsEnabled,\n"
    "                            isTranslationsFeatureSupported = browserState.translationEngine.isEngineSupported ?: false,\n"
    "                        )\n"
    "                    }",
    "                combine(\n"
    "                        summarizationDataStore.getFeatureEnabledUserStatus(),\n"
    "                        summarizationDataStore.getGestureEnabledUserStatus(),\n"
    "                    ) { isSummarizationEnabled, isSummarizationGestureEnabled ->\n"
    "                        DynamicFeaturesStatus(\n"
    "                            isSummarizationFeatureEnabled = isSummarizationEnabled == true,\n"
    "                            isSummarizationGestureEnabled = isSummarizationGestureEnabled,\n"
    "                        )\n"
    "                    }",
    "自定义页 combine 去翻译",
)
s = read(CF)
assert s.count("            isTranslationsFeatureEnabled = dynamicFeaturesStatus.isTranslationsFeatureEnabled\n") == 5
write(CF, s.replace("            isTranslationsFeatureEnabled = dynamicFeaturesStatus.isTranslationsFeatureEnabled\n", ""))
print("深删：自定义页删五处翻译赋值")
del_lines(
    CF,
    [
        "        val isTranslationsFeatureEnabled: Boolean,",
        "        val isTranslationsFeatureSupported: Boolean,",
    ],
    "自定义页删翻译状态字段",
)

# 浏览器工具栏中间件
BTM = "java/org/mozilla/fenix/components/toolbar/BrowserToolbarMiddleware.kt"
del_lines(
    BTM,
    [
        "import kotlinx.coroutines.flow.first",
        "import org.mozilla.fenix.GleanMetrics.Translations",
        "import org.mozilla.fenix.components.toolbar.DisplayActions.TranslateClicked",
        "import org.mozilla.fenix.nimbus.FxNimbus",
        "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
        "    data class TranslateClicked(override val source: Source) : DisplayActions(source)",
        " * @param translationsFeatureSettings Web content translations availability status.",
        "    private val translationsFeatureSettings: TranslationsEnabledSettings,",
        "                observePageTranslationsUpdates(store)",
        "                observeTranslationsFeatureAvailabilityUpdates(store)",
        "        Translate,",
    ],
    "浏览器工具栏删翻译行",
)
sub_re(
    BTM,
    r"\n            is TranslateClicked -> \{.*?\n            \}\n",
    "\n",
    "浏览器工具栏删翻译点击分支",
)
sub(
    BTM,
    "     * - The page action buttons (Share and Translate), which were removed from smaller devices, are shown again.",
    "     * - The page action buttons (Share), which were removed from smaller devices, are shown again.",
    "浏览器工具栏注释去翻译",
)
del_lines(BTM, ["        val translateShortcutEnabled = simpleShortcut == ShortcutType.TRANSLATE"], "浏览器工具栏删翻译快捷方式判断")
sub_re(
    BTM,
    r"\n                ToolbarActionConfig\(ToolbarAction\.Translate\) \{.*?\n                \},",
    "",
    "浏览器工具栏删宽屏翻译动作",
)
del_block(BTM, "private fun observeTranslationsFeatureAvailabilityUpdates", "浏览器工具栏删翻译可用性观察")
del_block(BTM, "private fun observePageTranslationsUpdates", "浏览器工具栏删翻译状态观察")
sub_re(
    BTM,
    r"\n            ToolbarAction\.Translate ->\n                ActionButtonRes\(.*?\n                \)\n",
    "\n",
    "浏览器工具栏删翻译动作构建",
)
sub_re(
    BTM,
    r"\n            ShortcutType\.TRANSLATE ->\n"
    r"                when \(isTranslationsFeatureAvailable\(\)\) \{.*?\n                \}\n",
    "\n",
    "浏览器工具栏删翻译快捷方式映射",
)
del_block(BTM, "private suspend fun isTranslationsFeatureAvailable", "浏览器工具栏删翻译可用性")

# 主页工具栏中间件
HTM = "java/org/mozilla/fenix/home/toolbar/BrowserToolbarMiddleware.kt"
del_lines(
    HTM,
    [
        "import kotlinx.coroutines.flow.first",
        "import org.mozilla.fenix.nimbus.FxNimbus",
        "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
        " * @param translationsFeatureSettings Web content translations availability status.",
        "    private val translationsFeatureSettings: TranslationsEnabledSettings,",
        "                observeTranslationsFeatureAvailabilityUpdates(store)",
        "        FakeTranslate,",
    ],
    "主页工具栏删翻译行",
)
del_block(HTM, "private fun observeTranslationsFeatureAvailabilityUpdates", "主页工具栏删翻译可用性观察")
sub_re(
    HTM,
    r"\n            HomeToolbarAction\.FakeTranslate ->\n                createFakeActionButtonRes\(.*?\n                \)\n",
    "\n",
    "主页工具栏删假翻译按钮",
)
del_block(HTM, "private suspend fun isTranslationsFeatureAvailable", "主页工具栏删翻译可用性")
sub_re(
    HTM,
    r"\n            ShortcutType\.TRANSLATE ->\n"
    r"                when \(isTranslationsFeatureAvailable\(\)\) \{.*?\n                \}\n",
    "\n",
    "主页工具栏删翻译快捷方式映射",
)

for rel, label in [
    ("java/org/mozilla/fenix/browser/BrowserToolbarStoreBuilder.kt", "浏览器工具栏构建器"),
    ("java/org/mozilla/fenix/home/store/HomeToolbarStoreBuilder.kt", "主页工具栏构建器"),
]:
    s = read(rel)
    s, n = re.subn(r"^.*(?:translationsFeatureSettings|TranslationsEnabledSettings).*\n", "", s, flags=re.M)
    assert n == 2, f"{label}翻译行删除异常：{n}"
    write(rel, s)
    print(f"深删：{label}去翻译传参")

TP = "java/org/mozilla/fenix/browser/TabPreview.kt"
del_lines(
    TP,
    [
        "import kotlinx.coroutines.flow.first",
        "import org.mozilla.fenix.nimbus.FxNimbus",
        "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
        "    private val translationsFeatureSettings = TranslationsEnabledSettings.dataStore(context)",
        "        Translate,",
    ],
    "标签预览删翻译行",
)
sub_re(
    TP,
    r"\n            ToolbarAction\.Translate ->\n                ActionButtonRes\(.*?\n                \)\n",
    "\n",
    "标签预览删翻译动作构建",
)
sub_re(
    TP,
    r"\n            ShortcutType\.TRANSLATE ->\n"
    r"                when \(isTranslationsFeatureAvailable\(\)\) \{.*?\n                \}\n",
    "\n",
    "标签预览删翻译快捷方式映射",
)
del_block(TP, "private suspend fun isTranslationsFeatureAvailable", "标签预览删翻译可用性")

# ---------------------------------------------------------------- 自带翻译：菜单
sub_re(
    "java/org/mozilla/fenix/components/menu/configuration/FenixMenuItem.kt",
    r"\n    /\*\* A menu item allowing to translate the current page\. \*/\n    data object Translate : FenixMenuItem\n",
    "\n",
    "菜单项删翻译枚举",
)
for rel, label in [
    ("java/org/mozilla/fenix/components/menu/configuration/BrowserMenuConfiguration.kt", "浏览器菜单配置"),
    ("java/org/mozilla/fenix/components/menu/configuration/CustomTabMenuConfiguration.kt", "自定义标签菜单配置"),
]:
    s = read(rel)
    s, n = re.subn(r"^.*(?:FenixMenuItem\.Translate|^\s+Translate,$).*\n", "", s, flags=re.M)
    assert n == 2, f"{label}翻译行删除异常：{n}"
    write(rel, s)
    print(f"深删：{label}去翻译项")

MPF = "java/org/mozilla/fenix/components/menu/MenuItemProvidersFactory.kt"
del_lines(
    MPF,
    [
        "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
        "import org.mozilla.fenix.translations.TranslationsMenuItemProvider",
        "    private val translationsSettings: TranslationsEnabledSettings,",
    ],
    "菜单工厂删翻译参数",
)
sub_re(
    MPF,
    r"\n            FenixMenuItem\.Translate ->\n                TranslationsMenuItemProvider\(.*?\n                \)\n",
    "\n",
    "菜单工厂删翻译 provider",
)
for rel, label in [
    ("java/org/mozilla/fenix/components/menu/MenuFragment.kt", "菜单页"),
    ("java/org/mozilla/fenix/components/menu/compose/customize/CustomizeMenuFragment.kt", "自定义菜单页"),
]:
    del_lines(
        rel,
        [
            "import org.mozilla.fenix.translations.TranslationsEnabledSettings",
            "            translationsSettings = TranslationsEnabledSettings.dataStore(context),",
        ],
        f"{label}删翻译传参",
    )
sub_re(
    "java/org/mozilla/fenix/components/menu/store/MenuAction.kt",
    r"\n        /\*\* \[Navigate\] action dispatched when navigating to translations dialog\. \*/\n"
    r"        data object Translate : Navigate\(\)\n",
    "\n",
    "菜单动作删翻译",
)
MTM = "java/org/mozilla/fenix/components/menu/middleware/MenuTelemetryMiddleware.kt"
del_lines(MTM, ["import org.mozilla.fenix.GleanMetrics.Translations"], "菜单遥测删翻译导入")
sub_re(
    MTM,
    r"\n            MenuAction\.Navigate\.Translate -> \{.*?\n            \}\n",
    "\n",
    "菜单遥测删翻译分支",
)
sub(
    "java/org/mozilla/fenix/components/menu/compose/MenuItem.kt",
    "                        label = stringResource(id = R.string.browser_menu_translate_page_2),\n"
    "                        beforeIconPainter = painterResource(id = iconsR.drawable.mozac_ic_translate_24),",
    "                        label = stringResource(id = R.string.browser_menu_extensions),\n"
    "                        beforeIconPainter = painterResource(id = iconsR.drawable.mozac_ic_extension_24),",
    "菜单预览去翻译",
)

# 遥测中间件
TM = "java/org/mozilla/fenix/telemetry/TelemetryMiddleware.kt"
del_lines(
    TM,
    [
        "import mozilla.components.browser.state.action.TranslationsAction",
        "import mozilla.components.concept.engine.translate.TranslationOperation",
        "import org.mozilla.fenix.GleanMetrics.Translations",
    ],
    "遥测中间件删翻译导入",
)
for branch in ["TranslateAction", "TranslateSuccessAction", "TranslateExceptionAction", "SetEngineSupportedAction"]:
    sub_re(
        TM,
        r"\n            is TranslationsAction\." + branch + r" -> \{.*?\n            \}\n",
        "\n",
        f"遥测中间件删{branch}",
    )

BTTM = "java/org/mozilla/fenix/components/toolbar/BrowserToolbarTelemetryMiddleware.kt"
del_lines(
    BTTM,
    [
        "import org.mozilla.fenix.components.toolbar.DisplayActions.TranslateClicked",
        "import org.mozilla.fenix.telemetry.ACTION_TRANSLATE_CLICKED",
        "        data object TranslateClicked : ToolbarActionRecord(ACTION_TRANSLATE_CLICKED)",
    ],
    "工具栏遥测删翻译行",
)
sub_re(
    BTTM,
    r"\n            is TranslateClicked -> \{\n"
    r"                trackToolbarEvent\(ToolbarActionRecord\.TranslateClicked, action\.source\)\n"
    r"            \}\n",
    "\n",
    "工具栏遥测删翻译分支",
)
del_lines(
    "java/org/mozilla/fenix/telemetry/ToolbarTelemetryConstants.kt",
    ['const val ACTION_TRANSLATE_CLICKED = "translate"'],
    "工具栏遥测常量删翻译",
)

# 深删后无用导入清理（逐项核对上游原文）
del_lines("java/org/mozilla/fenix/FenixApplication.kt", ['import org.mozilla.fenix.GleanMetrics.Browser'], "无用导入清理 FenixApplication.kt")
del_lines("java/org/mozilla/fenix/browser/BrowserFragment.kt", ['import org.mozilla.fenix.components.appstate.AppAction.SnackbarAction', 'import org.mozilla.fenix.ext.navigateSafe', 'import org.mozilla.fenix.nimbus.FxNimbus'], "无用导入清理 BrowserFragment.kt")
del_lines("java/org/mozilla/fenix/components/Components.kt", ['import org.mozilla.gecko.search.SearchWidgetProvider'], "无用导入清理 Components.kt")
del_lines("java/org/mozilla/fenix/components/Core.kt", ['import java.util.concurrent.TimeUnit', 'import mozilla.components.support.base.worker.Frequency'], "无用导入清理 Core.kt")
del_lines("java/org/mozilla/fenix/experiments/RecordedNimbusContext.kt", ['import android.content.Context', 'import androidx.core.app.NotificationManagerCompat', 'import java.io.File', 'import kotlinx.coroutines.flow.first', 'import mozilla.components.support.base.ext.areNotificationsEnabledSafe', 'import mozilla.components.support.base.ext.isNotificationChannelEnabled', 'import mozilla.components.support.locale.LocaleManager', 'import mozilla.components.support.locale.LocaleManager.getSystemDefault', 'import mozilla.components.support.utils.ext.packageManagerCompatHelper', 'import org.mozilla.experiments.nimbus.NIMBUS_DATA_DIR', 'import org.mozilla.experiments.nimbus.NimbusDeviceInfo', 'import org.mozilla.experiments.nimbus.internal.getCalculatedAttributes', 'import org.mozilla.fenix.ext.components', 'import org.mozilla.fenix.onboarding.MARKETING_CHANNEL_ID', 'import org.mozilla.fenix.perf.runBlockingIncrement', 'import org.mozilla.fenix.termsofuse.experimentation.TermsOfUseAdvancedTargetingHelper', 'import org.mozilla.fenix.termsofuse.experimentation.utils.DefaultTermsOfUseDataProvider', 'import org.mozilla.fenix.utils.Settings'], "无用导入清理 RecordedNimbusContext.kt")
del_lines("java/org/mozilla/fenix/nimbus/NimbusBranchesFragment.kt", ['import androidx.navigation.fragment.findNavController'], "无用导入清理 NimbusBranchesFragment.kt")
del_lines("java/org/mozilla/fenix/settings/SettingsFragment.kt", ['import org.mozilla.fenix.ext.openInNewTab'], "无用导入清理 SettingsFragment.kt")
del_lines("java/org/mozilla/fenix/browser/store/BrowserScreenAction.kt", ['import org.mozilla.fenix.browser.ReaderModeStatus'], "无用导入清理 BrowserScreenAction.kt")
del_lines("java/org/mozilla/fenix/components/toolbar/BrowserToolbarMiddleware.kt", ['import org.mozilla.fenix.components.appstate.AppAction.SnackbarAction.SnackbarDismissed'], "无用导入清理 BrowserToolbarMiddleware.kt")
del_lines("java/org/mozilla/fenix/home/pocket/StoriesFragment.kt", ['import androidx.lifecycle.lifecycleScope'], "无用导入清理 StoriesFragment.kt")
del_lines("java/org/mozilla/fenix/home/pocket/ui/Stories.kt", ['import androidx.compose.foundation.layout.fillMaxWidth', 'import androidx.compose.ui.res.stringResource', 'import org.mozilla.fenix.R'], "无用导入清理 Stories.kt")
del_lines("java/org/mozilla/fenix/settings/settingssearch/PreferenceFileInformation.kt", ['import org.mozilla.fenix.R'], "无用导入清理 PreferenceFileInformation.kt")

# ---------------------------------------------------------------- 偏好键与专用字符串
def main_files():
    for path in sorted(MAIN.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(MAIN).as_posix()
        if re.match(r"res/values-[^/]+/", rel):
            continue  # 各语言翻译残留不在本补丁范围，回报中说明
        yield rel, path


def refs_outside_values(name):
    hits = []
    for rel, path in main_files():
        if rel.startswith("res/values/"):
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        if name in text:
            hits.append(rel)
    return hits


PREF_KEYS = [
    "pref_key_firefox_labs",
    "pref_key_translation",
    "pref_key_ai_controls",
    "pref_key_enable_ai_controls",
    "pref_key_data_choices",
    "pref_key_rate",
    "pref_key_remote_improvements",
    "pref_key_rollouts",
    "pref_key_rollouts_learn_more",
    "pref_key_custom_review_prompt_ui_enabled",
    "pref_key_show_first_time_translation",
    "pref_key_translations_offer",
    "pref_key_enable_contile",
    "pref_key_suppress_sponsored_tiles",
    "pref_key_pocket_sponsored_stories",
    "pref_key_enable_ads_client_for_stories",
]
pk_path = MAIN / "res/values/preference_keys.xml"
pk = pk_path.read_text()
for key in PREF_KEYS:
    refs = refs_outside_values(key)
    assert not refs, f"偏好键 {key} 仍被引用：{refs}"
    pk, n = re.subn(rf'\n    <string name="{key}"[^>]*>[^<]*</string>', "", pk)
    assert n == 1, f"偏好键 {key} 定义计数 {n} != 1"
pk_path.write_text(pk)
print(f"深删：偏好键 {len(PREF_KEYS)} 个")

STRINGS = [
    "preferences_ai_controls",
    "preferences_rate",
    "preferences_translations",
    "preferences_data_collection",
    "customize_toggle_pocket_sponsored",
    "customize_toggle_contile",
    "preferences_remote_improvements",
    "top_sites_sponsored_label",
    "pocket_stories_sponsor_indication",
    "browser_toolbar_translate",
    "browser_menu_translate_page_2",
    "toolbar_customize_shortcut_translate",
    "translation_in_progress_snackbar",
    "browser_menu_translated",
    "translation_toolbar_translated_from_and_to",
    "translation_toolbar_expand_action",
    "translation_toolbar_close_action",
    "ai_controls_banner_headline",
    "ai_controls_banner_supporting_text_2",
    "ai_controls_learn_more",
    "ai_controls_block_ai_title",
    "ai_controls_block_ai_description",
    "ai_controls_see_whats_included",
    "ai_controls_blocked_info_banner",
    "ai_controls_ai_powered_features",
    "ai_controls_translations_title",
    "ai_controls_translations_description",
    "ai_controls_more_translations_settings",
    "ai_controls_more_page_summary_settings",
    "ai_controls_voice_search_title",
    "ai_controls_voice_search_description",
    "ai_controls_listen_to_page_title",
    "ai_controls_listen_to_page_description",
    "ai_controls_block_dialog_title",
    "ai_controls_block_dialog_body",
    "ai_controls_block_dialog_what_will_be_blocked",
    "ai_controls_block_dialog_cancel",
    "ai_controls_block_dialog_block",
    "remote_improvements_title",
    "remote_improvements_description",
    "remote_improvements_learn_more",
    "translations_bottom_sheet_title",
    "translations_bottom_sheet_title_translation_completed",
    "translations_bottom_sheet_title_first_time",
    "translations_bottom_sheet_info_message",
    "translations_bottom_sheet_info_message_learn_more",
    "translations_bottom_sheet_translate_from",
    "translations_bottom_sheet_translate_to",
    "translations_bottom_sheet_translate_from_unsupported_language",
    "translations_bottom_sheet_negative_button",
    "translations_bottom_sheet_negative_button_restore",
    "translations_bottom_sheet_restore_accessibility_announcement",
    "translations_bottom_sheet_negative_button_error",
    "translations_bottom_sheet_positive_button",
    "translations_bottom_sheet_positive_button_error",
    "translations_bottom_sheet_translating_in_progress",
    "translations_bottom_sheet_translating_in_progress_content_description",
    "translations_bottom_sheet_default_dropdown_selection",
    "translation_error_could_not_translate_warning_text",
    "translation_error_could_not_load_languages_warning_text",
    "translation_error_language_not_supported_warning_text_2",
    "translations_download_language_file_dialog_title",
    "translation_option_bottom_sheet_title_heading",
    "translation_option_bottom_sheet_always_translate",
    "translation_option_bottom_sheet_always_translate_in_language",
    "translation_option_bottom_sheet_never_translate_in_language",
    "translation_option_bottom_sheet_never_translate_site",
    "translation_option_bottom_sheet_switch_never_translate_site_description",
    "translation_option_bottom_sheet_switch_description",
    "translation_option_bottom_sheet_translation_settings",
    "translation_option_bottom_sheet_about_translations",
    "translation_option_bottom_sheet_close_content_description",
    "translation_option_bottom_sheet_error_warning_text",
    "translation_settings_toolbar_title",
    "translation_settings_offer_to_translate",
    "translation_settings_always_download",
    "translation_settings_translation_preference",
    "translation_settings_automatic_translation",
    "translation_settings_automatic_never_translate_sites",
    "translation_settings_download_language",
    "translation_settings_control_title",
    "translation_settings_control_description",
    "translation_settings_control_learn_more",
    "automatic_translation_toolbar_title_preference",
    "automatic_translation_header_preference",
    "automatic_translation_error_warning_text",
    "automatic_translation_option_offer_to_translate_title_preference",
    "automatic_translation_option_offer_to_translate_summary_preference",
    "automatic_translation_option_always_translate_title_preference",
    "automatic_translation_option_always_translate_summary_preference",
    "automatic_translation_option_never_translate_title_preference",
    "automatic_translation_option_never_translate_summary_preference",
    "never_translate_site_toolbar_title_preference",
    "never_translate_site_header_preference",
    "never_translate_site_item_list_content_description_preference",
    "never_translate_site_error_warning_text",
    "never_translate_site_dialog_title_preference",
    "never_translate_site_dialog_confirm_delete_preference",
    "never_translate_site_dialog_cancel_preference",
    "download_languages_translations_toolbar_title_preference",
    "review_prompt_pre_prompt_header",
    "review_prompt_negative_button",
    "review_prompt_positive_button",
    "review_prompt_rate_header",
    "review_prompt_rate_button",
    "review_prompt_feedback_header",
    "review_prompt_feedback_button",
    "firefox_labs_title",
    "firefox_labs_banner_title_2",
    "firefox_labs_experimental_description",
    "firefox_labs_share_feedback",
    "firefox_labs_share_feedback_content_description",
    "firefox_labs_restore_default_button_text",
    "firefox_labs_feature_dialog_title",
    "firefox_labs_dialog_restart_button",
    "firefox_labs_dialog_cancel_button",
    "firefox_labs_restore_defaults_dialog_title",
    "firefox_labs_restore_defaults_dialog_message",
    "firefox_labs_feature_enable_dialog_message",
    "firefox_labs_feature_disable_dialog_message",
    "firefox_labs_feature_conflict",
    "firefox_labs_no_labs_available_description",
    "firefox_labs_website_isolation_title",
    "firefox_labs_website_isolation_description",
]
str_path = MAIN / "res/values/strings.xml"
st = str_path.read_text()
deleted_strings = []
for name in STRINGS:
    if f'name="{name}"' not in st:
        print(f"深删：字符串 {name} 不存在，跳过")
        continue
    refs = refs_outside_values(name)
    assert not refs, f"字符串 {name} 仍被引用：{refs}"
    st, n = re.subn(rf'\n    <string name="{name}"[^>]*>.*?</string>', "", st, flags=re.S)
    assert n == 1, f"字符串 {name} 定义计数 {n} != 1"
    deleted_strings.append(name)
str_path.write_text(st)
print(f"深删：专用字符串 {len(deleted_strings)} 个：{deleted_strings}")

# static_strings.xml 实验室测试字符串
_ss = MAIN / "res/values/static_strings.xml"
_ss_text = _ss.read_text()
for _name in ["firefox_labs_test_lab_title", "firefox_labs_test_lab_description"]:
    assert not refs_outside_values(_name), f"static 字符串 {_name} 仍被引用"
    _ss_text, _n = re.subn(rf'\n    <string name="{_name}"[^>]*>.*?</string>', "", _ss_text, flags=re.S)
    assert _n == 1, f"static 字符串 {_name} 计数 {_n} != 1"
_ss.write_text(_ss_text)
print("深删：static_strings 实验室字符串 2 个")

# initial_experiments.json：删实验室 schema 字段（均为 false/空），并校验 JSON 合法
import json as _json

_ie = MAIN / "res/raw/initial_experiments.json"
_ie_text = _ie.read_text()
_ie_text, _n = re.subn(r"\n *\"(?:isFirefoxLabsOptIn|firefoxLabsTitle|firefoxLabsDescription|firefoxLabsDescriptionLinks)\": [^,]+,", "", _ie_text)
assert _n in (24, 28), f"initial_experiments 实验室字段计数 {_n}（前序深删可能已删 4 处）"
_json.loads(_ie_text)
_ie.write_text(_ie_text)
print(f"深删：initial_experiments 删实验室字段 {_n} 处")

# 引导迁移文档/注释去评分中间件名
sub(
    "java/org/mozilla/fenix/onboarding/Onboarding-state-migration-and-reconciliation.md",
    "For example, `ReviewPromptMiddleware`'s `continuousOnboardingInProgress` gate hides the review\n"
    "prompt when `continuousOnboardingFeatureEnabled` is `true` and",
    "For example, the `continuousOnboardingInProgress` gate hides prompts when\n"
    "`continuousOnboardingFeatureEnabled` is `true` and",
    "引导文档去评分名",
)
sub(
    "java/org/mozilla/fenix/onboarding/OnboardingCompletionStateMigration.kt",
    " * backfilled: their seventh-day timestamp is already set, so they were never blocked by ReviewPromptMiddleware's\n"
    " * `continuousOnboardingInProgress` gate, and overwriting their genuine progress would serve no purpose. A user from the",
    " * backfilled: their seventh-day timestamp is already set, so they were never blocked by the\n"
    " * `continuousOnboardingInProgress` gate, and overwriting their genuine progress would serve no purpose. A user from the",
    "引导迁移注释去评分名",
)

# ---------------------------------------------------------------- 零残留断言
ZERO_TERMS = [
    "AIControls",
    "DataChoices",
    "FirefoxLabs",
    "RemoteImprovements",
    "ReviewPrompt",
    "PlayStoreReview",
    "TranslationsDialog",
    "TranslationSettings",
    "TranslationsEnabledSettings",
    "TranslationsMenuItemProvider",
    "PageTranslationStatus",
    "ShortcutType.TRANSLATE",
    "showContileFeature",
    "showPocketSponsoredStories",
    "SponsoredContent",
    "PocketSponsoredStory",
    "TopSite.Provided",
    "macTopSites",
    "MozAds",
    "MARSUseCases",
    "isRolloutsEnabled",
    "aiFeatureRegistry",
    "aiControlsFeatureBlock",
    "AIFeatureBlock",
    "customReviewPromptUiEnabled",
    "offerTranslation",
    "filterContile",
    "translationsBanner",
    "TopSitesRefresher",
    "enableAdsClientForStories",
    "suppressSponsoredTopSitesEnabled",
    "aiControlsFeatureFlagEnabled",
    "showFirstTimeTranslation",
    "showContile",
] + PREF_KEYS
failures = {}
for term in ZERO_TERMS:
    hits = []
    for rel, path in main_files():
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        if term in text:
            hits.append(rel)
    if hits:
        failures[term] = hits
assert not failures, f"零残留断言失败：{failures}"
print(f"深删：零残留断言通过（{len(ZERO_TERMS)} 个词，主源码+资源，排除 values-*）")
print("深删完成：七项片段/导航/接线/偏好键已删除；保留项见文件头说明")
