#!/usr/bin/env python3
# Ella 删遥测（Fenix）：能删的删干净、不能删关闭。
# - Glean 全仓调用点太多删不干净：强制 uploadEnabled=false，指标只本地排队不上报。
# - 崩溃上报删 Sentry/Socorro 服务，只留本地接管（install/nonFatal 意图保留），
#   Glean 崩溃服务上传关闭、shouldPrompt=NEVER 不弹上报提示。
# - 设置遥测默认关；营销遥测本就默认关。
# - Nimbus/实验保留本地初始化（功能开关依赖），不删 beginSetupMegazord 类初始化，
#   密码/书签 Rust 组件初始化原样保留。
from pathlib import Path
import re

BASE = Path("mobile/android/fenix/app/src/main/java/org/mozilla/fenix")

def patch(rel, old, new, label):
    p = BASE / rel
    s = p.read_text()
    assert s.count(old) == 1, f"{label} 锚点计数 {s.count(old)} != 1"
    p.write_text(s.replace(old, new))
    print(f"遥测补丁：{label}")

# 1) Glean 强制不上报
patch("components/GleanHelper.kt",
      "        uploadEnabled = isTelemetryUploadEnabled,",
      "        uploadEnabled = false, // Ella：遥测删除，Glean 永不上报",
      "Glean 上传关闭")

# 2) 设置遥测默认关
patch("utils/Settings.kt",
      """    var isTelemetryEnabled by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_telemetry),
            default = true,
        )""",
      """    var isTelemetryEnabled by
        booleanPreference(
            appContext.getPreferenceKey(R.string.pref_key_telemetry),
            default = false, // Ella：遥测默认关
        )""",
      "遥测设置默认关")

# 3) 崩溃上报删 Sentry/Socorro，只留本地接管
p = BASE / "components/Analytics.kt"
s = p.read_text()
# 删 Sentry 块
s2 = re.sub(r"        if \(isSentryEnabled\(\)\) \{.*?\n        \}\n", "", s, count=1, flags=re.S)
assert s2 != s, "Sentry 块未删"
s = s2
# 删 Socorro 块
s2 = re.sub(r"        // The name \"Fenix\".*?services\.add\(socorroService\)\n", "", s, count=1, flags=re.S)
assert s2 != s, "Socorro 块未删"
s = s2
assert "SentryService(" not in s and "MozillaSocorroService(" not in s
# Glean 崩溃上传关 + 不弹上报提示 + 不走 legacy 上报
assert s.count("isUploadEnabled = settings.isTelemetryEnabled,") == 1
s = s.replace("isUploadEnabled = settings.isTelemetryEnabled,",
              "isUploadEnabled = false, // Ella：崩溃不上报")
assert s.count("shouldPrompt = CrashReporter.Prompt.ALWAYS,") == 1
s = s.replace("shouldPrompt = CrashReporter.Prompt.ALWAYS,",
              "shouldPrompt = CrashReporter.Prompt.NEVER, // Ella：不弹上报提示")
assert s.count("useLegacyReporting = settings.crashReportOption() != CrashReportOption.Auto,") == 1
s = s.replace("useLegacyReporting = settings.crashReportOption() != CrashReportOption.Auto,",
              "useLegacyReporting = false, // Ella：不走上报通道")
for imp in ["import mozilla.components.lib.crash.sentry.SentryService\n", "import mozilla.components.lib.crash.service.socorro.MozillaSocorroService\n"]:
    s = s.replace(imp, "")
p.write_text(s)
print("遥测补丁：崩溃上报删 Sentry/Socorro，本地接管保留")
print("删遥测完成")
