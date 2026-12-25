#!/usr/bin/env python3
"""推荐扩展：AdGuard 下方加 Tampermonkey、Immersive Translate，介绍中文化（名字除外）。"""
from pathlib import Path

PROVIDER = r'''/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

package org.mozilla.fenix.addons

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import mozilla.components.concept.fetch.Client
import mozilla.components.concept.fetch.Request
import mozilla.components.concept.fetch.isSuccess
import mozilla.components.feature.addons.Addon
import mozilla.components.feature.addons.AddonsProvider

/**
 * Ella 推荐列表：在 AMO 官方集合（mozilla/Extensions-for-Android）基础上
 * 合并 Tampermonkey 与 Immersive Translate，固定顺序 uBlock Origin、
 * AdGuard AdBlocker、Tampermonkey、Immersive Translate，其余保持原序。
 * 插件介绍译为中文，名字保持原名（沉浸式翻译用官方英文名）。
 */
class EllaAddonsProvider(
    private val client: Client,
    private val delegate: AddonsProvider,
) : AddonsProvider {

    override suspend fun getFeaturedAddons(
        allowCache: Boolean,
        readTimeoutInSeconds: Long?,
        language: String?,
    ): List<Addon> = coroutineScope {
        val featuredDeferred = async {
            runCatching {
                delegate.getFeaturedAddons(allowCache, readTimeoutInSeconds, language)
            }.getOrDefault(emptyList())
        }
        val extraDeferred = EXTRA_IDS.map { id ->
            async {
                runCatching {
                    delegate.getAddonByID(id, readTimeoutInSeconds, language)?.withIcon()
                }.getOrNull()
            }
        }
        val featured = featuredDeferred.await()
        val extras = extraDeferred.awaitAll().filterNotNull()
        val merged = (featured + extras).distinctBy { it.id }.map { it.localized() }
        val pinned = PINNED_IDS.mapNotNull { id -> merged.firstOrNull { it.id == id } }
        pinned + merged.filter { it.id !in PINNED_IDS }
    }

    override suspend fun getAddonByID(
        id: String,
        readTimeoutInSeconds: Long?,
        language: String?,
    ): Addon? = delegate.getAddonByID(id, readTimeoutInSeconds, language)?.localized()

    /** 介绍中文化：只换 summary/description，名字不动；沉浸式翻译强制官方英文名。 */
    private fun Addon.localized(): Addon {
        val zh = ZH_SUMMARIES[id] ?: ZH_SUMMARIES_BY_NAME[translatableName.values.firstOrNull()]
        var result = this
        if (zh != null) {
            result = result.copy(
                translatableSummary = translatableSummary + ("zh-CN" to zh) + (defaultLocale to zh),
                translatableDescription = translatableDescription + ("zh-CN" to zh) + (defaultLocale to zh),
            )
        }
        if (id == IMMERSIVE_ID) {
            result = result.copy(
                translatableName = translatableName + ("zh-CN" to "Immersive Translate") +
                    (defaultLocale to "Immersive Translate"),
            )
        }
        return result
    }

    /** getAddonByID 不带图标位图，单独拉 iconUrl 解码，避免列表显示默认图标。 */
    private suspend fun Addon.withIcon(): Addon {
        if (icon != null || iconUrl.isBlank()) return this
        val bitmap = runCatching {
            client.fetch(Request(url = iconUrl, useCaches = true, conservative = true)).use { response ->
                if (!response.isSuccess) {
                    null
                } else {
                    response.body.useStream { stream ->
                        BitmapFactory.decodeStream(stream)?.let { decoded ->
                            if (decoded.width > ICON_SIZE_PX) {
                                Bitmap.createScaledBitmap(decoded, ICON_SIZE_PX, ICON_SIZE_PX, true)
                            } else {
                                decoded
                            }
                        }
                    }
                }
            }
        }.getOrNull()
        return if (bitmap != null) copy(icon = bitmap) else this
    }

    companion object {
        private const val ICON_SIZE_PX = 96
        private const val IMMERSIVE_ID = "{5efceaa7-f3a2-4e59-a54b-85319448e305}"

        private val EXTRA_IDS = listOf(
            "firefox@tampermonkey.net",
            IMMERSIVE_ID,
        )

        private val PINNED_IDS = listOf(
            "uBlock0@raymondhill.net",
            "adguardadblocker@adguard.com",
            "firefox@tampermonkey.net",
            IMMERSIVE_ID,
        )

        private val ZH_SUMMARIES = mapOf(
            "uBlock0@raymondhill.net" to "高效的广谱内容拦截器，省 CPU 和内存。",
            "adguardadblocker@adguard.com" to "强大的广告拦截扩展，拦截广告和弹窗，覆盖 Facebook、YouTube 等所有网站。",
            "firefox@tampermonkey.net" to "最受欢迎的用户脚本管理器，轻松运行和管理各类用户脚本。",
            IMMERSIVE_ID to "沉浸式双语对照翻译，支持网页、PDF、电子书和视频字幕翻译。",
        )

        private val ZH_SUMMARIES_BY_NAME = mapOf(
            "Ghostery – Privacy Ad Blocker" to "隐私与广告拦截工具，拦截跟踪器、加速网站，拦截 YouTube、Facebook 等各处广告。",
            "Firefox Relay" to "生成转发到真实收件箱的邮箱别名，隐藏真实邮箱，防黑客和垃圾邮件。",
            "ClearURLs" to "自动移除网址中的跟踪参数。",
            "Web Archives" to "查看网页在 Wayback Machine、Archive.is 等搜索引擎中的存档和缓存版本。",
            "FoxyProxy Standard" to "开源高级代理管理工具，完全替代 Firefox 有限的代理功能，无需付费账号，自备代理即可。",
            "Google Search Fixer" to "改写发给 Google 搜索的浏览器标识，获得与 Chrome 相同的搜索体验。",
            "Video Background Play Fix" to "修复部分网站在 Firefox 安卓版后台播放视频的问题，拦截页面可见性和全屏接口。",
            "YouTube High Definition" to "自动以高清播放所有 YouTube 视频，可改播放器大小、自动静音等。",
            "Decentraleyes" to "防止通过免费集中式内容分发被跟踪，本地提供常用库文件，避免网站损坏，与内容拦截器互补。",
            "Search by Image" to "强大的以图搜图工具，支持 Google、Bing、Yandex、百度、TinEye 等搜索引擎。",
            "Dark Reader" to "为每个网站启用深色模式，护眼，适合夜间和日常浏览。",
            "NoScript Security Suite" to "浏览器里最强的安全防护，只允许你信任的网站运行可能有害的网页内容，防 XSS 等攻击。",
            "Privacy Badger" to "不止广告拦截，由 EFF 开发，阻止公司暗中监视你。",
        )
    }
}
'''

def main() -> None:
    dest = Path(
        "mobile/android/fenix/app/src/main/java/org/mozilla/fenix/addons/EllaAddonsProvider.kt"
    )
    assert dest.parent.is_dir(), "fenix addons 目录不存在"
    dest.write_text(PROVIDER)

    comp = Path("mobile/android/fenix/app/src/main/java/org/mozilla/fenix/components/Components.kt")
    s = comp.read_text()
    old_head = "    val addonsProvider by lazy {\n"
    assert s.count(old_head) == 1, "addonsProvider 锚点不唯一"
    s = s.replace(old_head, "    val addonsProvider by lazy {\n        EllaAddonsProvider(core.client, run {\n")
    old_tail = """            AMOAddonsProvider(context, core.client, maxCacheAgeInMinutes = AMO_COLLECTION_MAX_CACHE_AGE)
        }
    }
"""
    assert s.count(old_tail) == 1, "addonsProvider 结尾锚点不唯一"
    s = s.replace(
        old_tail,
        """            AMOAddonsProvider(context, core.client, maxCacheAgeInMinutes = AMO_COLLECTION_MAX_CACHE_AGE)
        }
        })
    }
""",
    )
    anchor = "import mozilla.components.feature.addons.update.DefaultAddonUpdater\n"
    assert s.count(anchor) == 1
    s = s.replace(anchor, anchor + "import org.mozilla.fenix.addons.EllaAddonsProvider\n")
    comp.write_text(s)
    print("推荐扩展补丁已应用：Tampermonkey、Immersive Translate 位于 AdGuard 下方，介绍中文化")


if __name__ == "__main__":
    main()
