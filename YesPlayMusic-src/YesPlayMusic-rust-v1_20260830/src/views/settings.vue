<template>
  <div class="settings-page" @click="clickOutside">
    <div
      class="container"
      :class="{ 'is-menu-view': activeSettingsPanel === 'menu' }"
    >
      <section
        v-if="activeSettingsPanel === 'menu'"
        class="settings-home"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <div class="settings-heading">
          <span>Settings</span>
          <h1>设置</h1>
          <p>按真实功能链路归类。进入分类后再修改具体参数。</p>
        </div>
        <div class="settings-menu-grid">
          <button
            v-for="panel in settingsPanels"
            :key="panel.key"
            type="button"
            class="settings-menu-card"
            @click.stop="openSettingsPanel(panel.key)"
          >
            <span class="icon-well" aria-hidden="true">
              <svg v-if="panel.key === 'account'" viewBox="0 0 24 24">
                <rect x="4.2" y="5.5" width="15.6" height="13" rx="4" />
                <circle cx="10" cy="11.2" r="2.15" />
                <path d="M7.2 16.1c.62-1.45 1.58-2.1 2.8-2.1s2.18.65 2.8 2.1" />
                <path d="M14.8 10.1h2.6M14.8 13.4h2.1" />
              </svg>
              <svg v-else-if="panel.key === 'general'" viewBox="0 0 24 24">
                <path d="M5.4 7.2h13.2" />
                <path d="M5.4 12h13.2" />
                <path d="M5.4 16.8h13.2" />
                <circle cx="9" cy="7.2" r="1.75" />
                <circle cx="15.2" cy="12" r="1.75" />
                <circle cx="11.6" cy="16.8" r="1.75" />
              </svg>
              <svg v-else-if="panel.key === 'downloads'" viewBox="0 0 24 24">
                <path d="M12 4.2v9.1" />
                <path d="m8.4 10 3.6 3.6 3.6-3.6" />
                <path d="M5.2 14.9v1.9a3 3 0 0 0 3 3h7.6a3 3 0 0 0 3-3v-1.9" />
                <path d="M8.8 19.8h6.4" />
              </svg>
              <svg v-else-if="panel.key === 'playback'" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="2.45" />
                <path d="M7.7 8.1a5.6 5.6 0 0 0 0 7.8" />
                <path d="M16.3 8.1a5.6 5.6 0 0 1 0 7.8" />
                <path d="M5.1 5.5a9.1 9.1 0 0 0 0 13" />
                <path d="M18.9 5.5a9.1 9.1 0 0 1 0 13" />
              </svg>
              <svg v-else-if="panel.key === 'system'" viewBox="0 0 24 24">
                <path d="M5.5 8.2h13" />
                <path d="M5.5 15.8h13" />
                <circle cx="9.2" cy="8.2" r="2.2" />
                <circle cx="14.8" cy="15.8" r="2.2" />
              </svg>
              <svg v-else-if="panel.key === 'motion'" viewBox="0 0 24 24">
                <path d="M4.5 16.4c2.7-5.8 6.9-8.7 12.8-8.7" />
                <path d="M6.2 12.3c2.1-2.8 4.8-4.2 8.1-4.2" />
                <path d="M16.9 4.9v5.6h-5.6" />
                <circle cx="6.4" cy="17.1" r="1.7" />
                <circle cx="12" cy="12" r="1.35" />
                <circle cx="17.6" cy="6.9" r="1.7" />
              </svg>
              <svg v-else viewBox="0 0 24 24">
                <circle cx="7.2" cy="12" r="2.4" />
                <circle cx="16.8" cy="7.2" r="2.4" />
                <circle cx="16.8" cy="16.8" r="2.4" />
                <path d="m9.35 10.9 5.3-2.65" />
                <path d="m9.35 13.1 5.3 2.65" />
              </svg>
            </span>
            <span class="menu-copy">
              <strong>{{ panel.title }}</strong>
              <span>{{ panel.description }}</span>
            </span>
            <span class="menu-meta">
              <span>{{ panel.meta }}</span>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="m9 6 6 6-6 6" />
              </svg>
            </span>
          </button>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'account'"
        class="settings-detail-panel settings-account-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>账号与会员解析</h2>
          <p
            >管理 Aria 账号状态、Netease URL
            后端地址、Cookie/MUSIC_U、二维码和网页登录。</p
          >
        </div>

        <div v-if="showUserInfo" class="user">
          <div class="left">
            <img class="avatar" :src="data.user.avatarUrl" loading="lazy" />
            <div class="info">
              <div class="nickname">{{ data.user.nickname }}</div>
              <div class="extra-info">
                <span v-if="data.user.vipType !== 0" class="vip"
                  ><img
                    class="cvip"
                    src="data:image/png;base64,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"
                    loading="lazy"
                  />
                  <span class="text">黑胶VIP</span>
                </span>
                <span v-else class="text">{{ data.user.signature }}</span>
              </div>
            </div>
          </div>
          <div class="right netease-url-service-actions">
            <button @click="logout">
              <svg-icon icon-class="logout" />
              {{ $t('settings.logout') }}
            </button>
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'general'"
        class="settings-detail-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>基础与外观</h2>
          <p
            >语言、主题、推荐偏好、默认播放音质和设备输出，均保留原有设置写入链路。</p
          >
        </div>

        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.language') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="lang"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option label="🇬🇧 English" value="en" />
              <el-option label="🇹🇷 Türkçe" value="tr" />
              <el-option label="🇨🇳 简体中文" value="zh-CN" />
              <el-option label="繁體中文" value="zh-TW" />
            </el-select>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.appearance.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="appearance"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.appearance.auto')" value="auto" />
              <el-option :label="'🌞 ' + $t('settings.appearance.light')" value="light" />
              <el-option :label="'🌚 ' + $t('settings.appearance.dark')" value="dark" />
            </el-select>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.themeColor.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="themeColor"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.themeColor.default')" value="default" />
              <el-option :label="$t('settings.themeColor.sunset')" value="sunset" />
              <el-option :label="$t('settings.themeColor.ocean')" value="ocean" />
              <el-option :label="$t('settings.themeColor.forest')" value="forest" />
            </el-select>
          </div>
        </div>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.trayIcon.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="trayIconTheme"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.trayIcon.auto')" value="auto" />
              <el-option :label="$t('settings.trayIcon.light')" value="light" />
              <el-option :label="$t('settings.trayIcon.dark')" value="dark" />
            </el-select>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">
              {{ $t('settings.MusicGenrePreference.text') }}
            </div>
          </div>
          <div class="right">
            <el-select
              v-model="musicLanguage"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.MusicGenrePreference.none')" value="all" />
              <el-option :label="$t('settings.MusicGenrePreference.mandarin')" value="zh" />
              <el-option :label="$t('settings.MusicGenrePreference.western')" value="ea" />
              <el-option :label="$t('settings.MusicGenrePreference.japanese')" value="jp" />
              <el-option :label="$t('settings.MusicGenrePreference.korean')" value="kr" />
            </el-select>
          </div>
        </div>

        <!-- <h3>音质</h3> -->
        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.musicQuality.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="musicQuality"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.musicQuality.low') + ' - 128Kbps'" value="128000" />
              <el-option :label="$t('settings.musicQuality.medium') + ' - 192Kbps'" value="192000" />
              <el-option :label="$t('settings.musicQuality.high') + ' - 320Kbps'" value="320000" />
              <el-option :label="$t('settings.musicQuality.lossless') + ' - FLAC'" value="flac" />
              <el-option label="Hi-Res" value="999000" />
            </el-select>
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'account'"
        class="settings-detail-panel settings-account-service-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <h3>Netease URL 核心服务</h3>
        <div class="item">
          <div class="left">
            <div class="title">服务地址</div>
            <div class="description">
              用于会员音质解析、下载任务和 Cookie 复用。
            </div>
          </div>
          <div class="right netease-url-service-actions">
            <input
              v-model="neteaseUrlServiceBaseUrl"
              class="text-input margin-right-0"
              placeholder="http://127.0.0.1:51230"
            />
            <button @click="refreshNeteaseUrlBackendStatus">检查服务</button>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">服务状态</div>
            <div class="description">{{ neteaseUrlBackendStatus }}</div>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">网易云 Cookie / MUSIC_U</div>
            <div class="description">
              保存到 Netease URL 后端；Cookie 失效前无需重复扫码。
            </div>
          </div>
          <div class="right netease-url-cookie-actions">
            <input
              v-model="neteaseUrlCookieInput"
              class="text-input margin-right-0"
              placeholder="MUSIC_U=..."
            />
            <button @click="saveNeteaseUrlCookie">保存</button>
            <button @click="refreshNeteaseUrlCookieState">检查</button>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">Aria 账号状态</div>
            <div class="description">{{ yesPlayMusicAccountStatus }}</div>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">Netease URL Cookie 状态</div>
            <div class="description">{{ neteaseUrlCookieStatus }}</div>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">登录策略</div>
            <div class="description">
              推荐使用同一个二维码完成双端登录。若有异常，请优先重新扫码，其次手动保存
              MUSIC_U。
            </div>
          </div>
        </div>
        <div class="item netease-url-login-panel">
          <div class="left">
            <div class="title">Netease URL 登录链路</div>
            <div class="description">
              复用本项目的扫码、网页登录和 Cookie 持久化；Cookie
              失效前会自动沿用。
            </div>
            <div v-if="neteaseUrlQrImage" class="netease-url-qr">
              <img :src="neteaseUrlQrImage" loading="lazy" />
              <div class="description">{{ neteaseUrlQrStatus }}</div>
            </div>
          </div>
          <div class="right netease-url-login-actions">
            <button @click="refreshNeteaseUrlLoginStatus">登录状态</button>
            <button @click="createNeteaseUrlQrLogin(false)">扫码登录</button>
            <button @click="startNeteaseUrlBrowserLogin">网页登录</button>
            <button @click="clearNeteaseUrlLogin">清除</button>
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'downloads'"
        class="settings-detail-panel settings-download-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>下载与缓存</h2>
          <p>设置下载目录、输出设备和本地缓存策略。</p>
        </div>

        <div class="item">
          <div class="left">
            <div class="title">下载目录</div>
            <div class="description">
              新下载任务会保存到这里；下载页“打开文件夹”也按同一目录校验。
            </div>
            <div class="description">
              {{ neteaseUrlDownloadDirectoryStatus }}
            </div>
          </div>
          <div class="right netease-url-directory-actions">
            <input
              v-model="neteaseUrlDownloadDirectory"
              class="text-input margin-right-0"
              placeholder="选择或输入下载目录"
            />
            <button
              v-if="isElectron"
              :disabled="neteaseUrlDownloadDirectoryLoading"
              @click="setNeteaseUrlDownloadDirectory"
            >
              设置下载目录
            </button>
            <button
              :disabled="neteaseUrlDownloadDirectoryLoading"
              @click="saveNeteaseUrlDownloadDirectory"
            >
              {{ neteaseUrlDownloadDirectoryLoading ? '保存中' : '保存目录' }}
            </button>
            <button @click="refreshNeteaseUrlDownloadDirectory"
              >检查目录</button
            >
            <button @click="openNeteaseUrlDownloadDirectory">打开目录</button>
          </div>
        </div>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.deviceSelector') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="outputDevice"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option
                v-for="device in allOutputDevices"
                :key="device.deviceId"
                :label="$t(device.label)"
                :value="device.deviceId"
              />
            </el-select>
          </div>
        </div>

        <h3 v-if="isElectron">缓存</h3>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title">
              {{ $t('settings.automaticallyCacheSongs') }}
            </div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="automatically-cache-songs"
                v-model="automaticallyCacheSongs"
                type="checkbox"
                name="automatically-cache-songs"
              />
              <label for="automatically-cache-songs"></label>
            </div>
          </div>
        </div>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.cacheLimit.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="cacheLimit"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.cacheLimit.none')" :value="false" />
              <el-option label="500MB" :value="512" />
              <el-option label="1GB" :value="1024" />
              <el-option label="2GB" :value="2048" />
              <el-option label="4GB" :value="4096" />
              <el-option label="8GB" :value="8192" />
            </el-select>
          </div>
        </div>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title">
              {{
                $t('settings.cacheCount', {
                  song: tracksCache.length,
                  size: tracksCache.size,
                })
              }}</div
            >
          </div>
          <div class="right">
            <button @click="clearCache()">
              {{ $t('settings.clearSongsCache') }}
            </button>
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'motion'"
        class="settings-detail-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>动效</h2>
          <p
            >控制页面入场、加载反馈和动效节奏，不覆盖播放器、歌词、导航和控件自身动效。</p
          >
        </div>

        <div class="item">
          <div class="left">
            <div class="title">页面切换动效</div>
            <div class="description">关闭后页面切换立即完成。</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="page-motion-enabled"
                v-model="pageMotionEnabled"
                type="checkbox"
                name="page-motion-enabled"
              />
              <label for="page-motion-enabled"></label>
            </div>
          </div>
        </div>

        <div class="item">
          <div class="left">
            <div class="title">切换方式</div>
            <div class="description">淡入、轻移或轻缩放三种全局页面过渡。</div>
          </div>
          <div class="right">
            <el-select
              v-model="pageMotionPreset"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
              :disabled="!pageMotionEnabled"
            >
              <el-option label="轻移" value="slide" />
              <el-option label="淡入" value="fade" />
              <el-option label="轻缩放" value="scale" />
            </el-select>
          </div>
        </div>

        <div class="item motion-setting-row">
          <div class="left">
            <div class="title">时长</div>
            <div class="description">{{ pageMotionDuration }}ms</div>
          </div>
          <div class="right motion-control">
            <input
              v-model.number="pageMotionDuration"
              type="range"
              min="120"
              max="700"
              step="20"
              :disabled="!pageMotionEnabled"
            />
          </div>
        </div>

        <div class="item motion-setting-row">
          <div class="left">
            <div class="title">位移</div>
            <div class="description">{{ pageMotionDistance }}px</div>
          </div>
          <div class="right motion-control">
            <input
              v-model.number="pageMotionDistance"
              type="range"
              min="4"
              max="42"
              step="2"
              :disabled="!pageMotionEnabled || pageMotionPreset !== 'slide'"
            />
          </div>
        </div>

        <div class="item motion-setting-row">
          <div class="left">
            <div class="title">缩放起点</div>
            <div class="description">{{ pageMotionScale }}%</div>
          </div>
          <div class="right motion-control">
            <input
              v-model.number="pageMotionScale"
              type="range"
              min="96"
              max="100"
              step="1"
              :disabled="!pageMotionEnabled || pageMotionPreset !== 'scale'"
            />
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">分层上浮</div>
            <div class="description">页面进入时让内容一层层浮现。</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="page-layered-motion-enabled"
                v-model="pageLayeredMotionEnabled"
                type="checkbox"
                name="page-layered-motion-enabled"
                :disabled="!pageMotionEnabled"
              />
              <label for="page-layered-motion-enabled"></label>
            </div>
          </div>
        </div>

        <div class="motion-panel-card">
          <div class="motion-panel-copy">
            <div class="title">加载动画类型</div>
            <div class="description">
              选择网络请求、页面跳转和解析链路使用的轻量加载反馈样式。
            </div>
          </div>
          <div class="motion-preset-grid">
            <button
              v-for="preset in loadingMotionPresets"
              :key="preset.key"
              type="button"
              class="motion-preset-card"
              :class="{
                active: loadingMotionPreset === preset.key,
                'is-click-bouncing': loadingMotionBounceKey === preset.key,
              }"
              :disabled="!pageMotionEnabled"
              @click.stop="selectLoadingMotionPreset(preset.key)"
            >
              <span class="motion-preset-visual" :class="`is-${preset.key}`">
                <SquareLoader
                  v-if="preset.loader"
                  :variant="preset.key"
                  :size="32"
                  :duration="loadingMotionDuration"
                />
                <template v-else>
                  <span></span>
                  <span></span>
                  <span></span>
                </template>
              </span>
              <strong>{{ preset.title }}</strong>
              <small>{{ preset.description }}</small>
            </button>
          </div>
        </div>

        <div class="item motion-setting-row">
          <div class="left">
            <div class="title">加载动画时长</div>
            <div class="description">{{ loadingMotionDuration }}ms</div>
          </div>
          <div class="right motion-control">
            <input
              v-model.number="loadingMotionDuration"
              type="range"
              min="240"
              max="1200"
              step="40"
              :disabled="!pageMotionEnabled"
            />
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'playback'"
        class="settings-detail-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>播放、歌词与音源</h2>
          <p
            >歌词显示、Linux OSDLyrics、UnblockNeteaseMusic
            音源和相关播放兼容设置。</p
          >
        </div>

        <h3>{{ $t('settings.lyric') }}</h3>
        <div class="item">
          <div class="left">
            <div class="title">{{ $t('settings.showLyricsTranslation') }}</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="show-lyrics-translation"
                v-model="showLyricsTranslation"
                type="checkbox"
                name="show-lyrics-translation"
              />
              <label for="show-lyrics-translation"></label>
            </div>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title">{{ $t('settings.lyricsBackground.text') }}</div>
          </div>
          <div class="right">
            <el-select
              v-model="lyricsBackground"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.lyricsBackground.off')" :value="false" />
              <el-option :label="$t('settings.lyricsBackground.on')" :value="true" />
              <el-option label="模糊封面" value="blur" />
              <el-option :label="$t('settings.lyricsBackground.dynamic')" value="dynamic" />
            </el-select>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.showLyricsTime') }} </div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="show-lyrics-time"
                v-model="showLyricsTime"
                type="checkbox"
                name="show-lyrics-time"
              />
              <label for="show-lyrics-time"></label>
            </div>
          </div>
        </div>
        <div class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.lyricFontSize.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="lyricFontSize"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.lyricFontSize.small') + ' - 16px'" value="16" />
              <el-option :label="$t('settings.lyricFontSize.medium') + ' - 22px'" value="22" />
              <el-option :label="$t('settings.lyricFontSize.large') + ' - 28px'" value="28" />
              <el-option :label="$t('settings.lyricFontSize.xlarge') + ' - 36px'" value="36" />
            </el-select>
          </div>
        </div>
        <div v-if="isElectron && isLinux" class="item">
          <div class="left">
            <div class="title">
              {{ $t('settings.unm.enable') }}
              <a target="_blank" href="https://github.com/osdlyrics/osdlyrics"
                >OSDLyrics</a
              >
              {{ $t('settings.enableOsdlyricsSupport.title') }}
            </div>
            <div class="description">
              {{ $t('settings.enableOsdlyricsSupport.desc1') }}
              <br />
              {{ $t('settings.enableOsdlyricsSupport.desc2') }}
            </div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="enable-osdlyrics-support"
                v-model="enableOsdlyricsSupport"
                type="checkbox"
                name="enable-osdlyrics-support"
              />
              <label for="enable-osdlyrics-support"></label>
            </div>
          </div>
        </div>

        <section v-if="isElectron" class="unm-configuration">
          <h3>UnblockNeteaseMusic</h3>
          <div class="item">
            <div class="left">
              <div class="title"
                >{{ $t('settings.unm.enable') }}
                <a
                  href="https://github.com/UnblockNeteaseMusic/server"
                  target="blank"
                  >UnblockNeteaseMusic</a
                ></div
              >
            </div>
            <div class="right">
              <div class="toggle">
                <input
                  id="enable-unblock-netease-music"
                  v-model="enableUnblockNeteaseMusic"
                  type="checkbox"
                  name="enable-unblock-netease-music"
                />
                <label for="enable-unblock-netease-music"></label>
              </div>
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title">
                {{ $t('settings.unm.audioSource.title') }}
              </div>
              <div class="description">
                音源的具体代号
                <a
                  href="https://github.com/UnblockNeteaseMusic/server-rust/blob/main/README.md#支援的所有引擎"
                  target="_blank"
                >
                  可以点此到 UNM 的说明页面查询。 </a
                ><br />
                多个音源请用 <code>,</code> 逗号分隔。<br />
                留空则使用 UNM 内置的默认值。
              </div>
            </div>
            <div class="right">
              <input
                v-model="unmSource"
                class="text-input margin-right-0"
                placeholder="例 bilibili, kuwo"
              />
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title">
                {{ $t('settings.unm.enableFlac.title') }}
              </div>
              <div class="description">
                {{ $t('settings.unm.enableFlac.desc') }}
              </div>
            </div>
            <div class="right">
              <div class="toggle">
                <input
                  id="unm-enable-flac"
                  v-model="unmEnableFlac"
                  type="checkbox"
                />
                <label for="unm-enable-flac" />
              </div>
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title">
                {{ $t('settings.unm.searchMode.title') }}
              </div>
            </div>
            <div class="right">
              <el-select
                v-model="unmSearchMode"
                class="settings-select"
                size="large"
                popper-class="settings-select-popper"
                :teleported="true"
              >
                <el-option :label="$t('settings.unm.searchMode.fast')" value="fast-first" />
                <el-option :label="$t('settings.unm.searchMode.order')" value="order-first" />
              </el-select>
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title">{{ $t('settings.unm.cookie.joox') }}</div>
              <div class="description">
                <a
                  href="https://github.com/UnblockNeteaseMusic/server-rust/tree/main/engines#joox-cookie-設定說明"
                  target="_blank"
                  >{{ $t('settings.unm.cookie.desc1') }}
                </a>
                {{ $t('settings.unm.cookie.desc2') }}
              </div>
            </div>
            <div class="right">
              <input
                v-model="unmJooxCookie"
                class="text-input margin-right-0"
                placeholder="wmid=..; session_key=.."
              />
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title"> {{ $t('settings.unm.cookie.qq') }} </div>
              <div class="description">
                <a
                  href="https://github.com/UnblockNeteaseMusic/server-rust/tree/main/engines#qq-cookie-設定說明"
                  target="_blank"
                  >{{ $t('settings.unm.cookie.desc1') }}
                </a>
                {{ $t('settings.unm.cookie.desc2') }}
              </div>
            </div>
            <div class="right">
              <input
                v-model="unmQQCookie"
                class="text-input margin-right-0"
                placeholder="uin=..; qm_keyst=..;"
              />
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title"> {{ $t('settings.unm.ytdl') }} </div>
              <div class="description">
                <a
                  href="https://github.com/UnblockNeteaseMusic/server-rust/tree/main/engines#ytdlexe-設定說明"
                  target="_blank"
                  >{{ $t('settings.unm.cookie.desc1') }}
                </a>
                {{ $t('settings.unm.cookie.desc2') }}
              </div>
            </div>
            <div class="right">
              <input
                v-model="unmYtDlExe"
                class="text-input margin-right-0"
                placeholder="ex. youtube-dl"
              />
            </div>
          </div>

          <div class="item">
            <div class="left">
              <div class="title"> {{ $t('settings.unm.proxy.title') }} </div>
              <div class="description">
                {{ $t('settings.unm.proxy.desc1') }}<br />
                {{ $t('settings.unm.proxy.desc2') }}
              </div>
            </div>
            <div class="right">
              <input
                v-model="unmProxyUri"
                class="text-input margin-right-0"
                placeholder="ex. https://192.168.11.45"
              />
            </div>
          </div>
        </section>
      </section>

      <section
        v-show="activeSettingsPanel === 'system'"
        class="settings-detail-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>系统与联动</h2>
          <p>Last.fm、Discord、窗口关闭行为、资料库显示和界面偏好。</p>
        </div>

        <h3>{{ $t('settings.customization') }}</h3>
        <div class="item">
          <div class="left">
            <div class="title">
              {{
                isLastfmConnected
                  ? `已连接到 Last.fm (${lastfm.name})`
                  : '连接 Last.fm '
              }}</div
            >
          </div>
          <div class="right">
            <button v-if="isLastfmConnected" @click="lastfmDisconnect()"
              >断开连接
            </button>
            <button v-else @click="lastfmConnect()"> 授权连接 </button>
          </div>
        </div>
        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title">
              {{ $t('settings.enableDiscordRichPresence') }}</div
            >
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="enable-discord-rich-presence"
                v-model="enableDiscordRichPresence"
                type="checkbox"
                name="enable-discord-rich-presence"
              />
              <label for="enable-discord-rich-presence"></label>
            </div>
          </div>
        </div>

        <h3>{{ $t('settings.others') }}</h3>
        <div v-if="isElectron && !isMac" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.closeAppOption.text') }} </div>
          </div>
          <div class="right">
            <el-select
              v-model="closeAppOption"
              class="settings-select"
              size="large"
              popper-class="settings-select-popper"
              :teleported="true"
            >
              <el-option :label="$t('settings.closeAppOption.ask')" value="ask" />
              <el-option :label="$t('settings.closeAppOption.exit')" value="exit" />
              <el-option :label="$t('settings.closeAppOption.minimizeToTray')" value="minimizeToTray" />
            </el-select>
          </div>
        </div>

        <div v-if="isElectron && isLinux" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.enableCustomTitlebar') }} </div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="enable-custom-titlebar"
                v-model="enableCustomTitlebar"
                type="checkbox"
                name="enable-custom-titlebar"
              />
              <label for="enable-custom-titlebar"></label>
            </div>
          </div>
        </div>

        <div v-if="isElectron" class="item">
          <div class="left">
            <div class="title"> {{ $t('settings.showLibraryDefault') }}</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="show-library-default"
                v-model="showLibraryDefault"
                type="checkbox"
                name="show-library-default"
              />
              <label for="show-library-default"></label>
            </div>
          </div>
        </div>

        <div class="item">
          <div class="left">
            <div class="title">
              {{ $t('settings.showPlaylistsByAppleMusic') }}</div
            >
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="show-playlists-by-apple-music"
                v-model="showPlaylistsByAppleMusic"
                type="checkbox"
                name="show-playlists-by-apple-music"
              />
              <label for="show-playlists-by-apple-music"></label>
            </div>
          </div>
        </div>

        <div class="item">
          <div class="left">
            <div class="title">{{ $t('settings.subTitleDefault') }}</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="sub-title-default"
                v-model="subTitleDefault"
                type="checkbox"
                name="sub-title-default"
              />
              <label for="sub-title-default"></label>
            </div>
          </div>
        </div>

        <div class="item">
          <div class="left">
            <div class="title">{{ $t('settings.enableReversedMode') }}</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="enable-reversed-mode"
                v-model="enableReversedMode"
                type="checkbox"
                name="enable-reversed-mode"
              />
              <label for="enable-reversed-mode"></label>
            </div>
          </div>
        </div>

        <div class="item">
          <div class="left">
            <div class="title" style="transform: scaleX(-1)">🐈️ 🏳️‍🌈</div>
          </div>
          <div class="right">
            <div class="toggle">
              <input
                id="nyancat-style"
                v-model="nyancatStyle"
                type="checkbox"
                name="nyancat-style"
              />
              <label for="nyancat-style"></label>
            </div>
          </div>
        </div>
      </section>

      <section
        v-show="activeSettingsPanel === 'network'"
        class="settings-detail-panel"
        :class="{ 'no-panel-motion': !pageMotionEnabled }"
      >
        <button
          class="settings-back"
          type="button"
          @click.stop="openSettingsPanel('menu')"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="m15 18-6-6 6-6" />
          </svg>
          返回设置
        </button>
        <div class="detail-head">
          <h2>网络与快捷键</h2>
          <p
            >代理、Real IP 和 Electron 全局快捷键设置，仍使用原有 IPC
            写入逻辑。</p
          >
        </div>

        <div v-if="isElectron">
          <h3>代理</h3>
          <div class="item">
            <div class="left">
              <div class="title"> 代理协议 </div>
            </div>
            <div class="right">
              <el-select
                v-model="proxyProtocol"
                class="settings-select"
                size="large"
                popper-class="settings-select-popper"
                :teleported="true"
              >
                <el-option label="关闭代理" value="noProxy" />
                <el-option label="HTTP 代理" value="HTTP" />
                <el-option label="HTTPS 代理" value="HTTPS" />
                <!-- <option value="SOCKS"> SOCKS 代理 </option> -->
              </el-select>
            </div>
          </div>
          <div
            id="proxy-form"
            :class="{ disabled: proxyProtocol === 'noProxy' }"
          >
            <input
              v-model="proxyServer"
              class="text-input"
              placeholder="服务器地址"
              :disabled="proxyProtocol === 'noProxy'"
            /><input
              v-model="proxyPort"
              class="text-input"
              placeholder="端口"
              type="number"
              min="1"
              max="65535"
              :disabled="proxyProtocol === 'noProxy'"
            />
            <button @click="sendProxyConfig">更新代理</button>
          </div>
        </div>
        <div v-if="isElectron">
          <h3>Real IP</h3>
          <div class="item">
            <div class="left">
              <div class="title"> Real IP </div>
            </div>
            <div class="right">
              <div class="toggle">
                <input
                  id="enable-real-ip"
                  v-model="enableRealIP"
                  type="checkbox"
                  name="enable-real-ip"
                />
                <label for="enable-real-ip"></label>
              </div>
            </div>
          </div>
          <div id="real-ip" :class="{ disabled: !enableRealIP }">
            <input
              v-model="realIP"
              class="text-input"
              placeholder="IP地址"
              :disabled="!enableRealIP"
            />
          </div>
        </div>

        <div v-if="isElectron">
          <h3>快捷键</h3>
          <div class="item">
            <div class="left">
              <div class="title">
                {{ $t('settings.enableGlobalShortcut') }}</div
              >
            </div>
            <div class="right">
              <div class="toggle">
                <input
                  id="enable-enable-global-shortcut"
                  v-model="enableGlobalShortcut"
                  type="checkbox"
                  name="enable-enable-global-shortcut"
                />
                <label for="enable-enable-global-shortcut"></label>
              </div>
            </div>
          </div>
          <div
            id="shortcut-table"
            :class="{ 'global-disabled': !enableGlobalShortcut }"
            tabindex="0"
            @keydown="handleShortcutKeydown"
          >
            <div class="row row-head">
              <div class="col">功能</div>
              <div class="col">快捷键</div>
              <div class="col">全局快捷键</div>
            </div>
            <div
              v-for="shortcut in settings.shortcuts"
              :key="shortcut.id"
              class="row"
            >
              <div class="col">{{ shortcut.name }}</div>
              <div class="col">
                <div
                  class="keyboard-input"
                  :class="{
                    active:
                      shortcutInput.id === shortcut.id &&
                      shortcutInput.type === 'shortcut',
                  }"
                  @click.stop="readyToRecordShortcut(shortcut.id, 'shortcut')"
                >
                  {{
                    shortcutInput.id === shortcut.id &&
                    shortcutInput.type === 'shortcut' &&
                    recordedShortcutComputed !== ''
                      ? formatShortcut(recordedShortcutComputed)
                      : formatShortcut(shortcut.shortcut)
                  }}
                </div>
              </div>
              <div class="col">
                <div
                  class="keyboard-input"
                  :class="{
                    active:
                      shortcutInput.id === shortcut.id &&
                      shortcutInput.type === 'globalShortcut' &&
                      enableGlobalShortcut,
                  }"
                  @click.stop="
                    readyToRecordShortcut(shortcut.id, 'globalShortcut')
                  "
                  >{{
                    shortcutInput.id === shortcut.id &&
                    shortcutInput.type === 'globalShortcut' &&
                    recordedShortcutComputed !== ''
                      ? formatShortcut(recordedShortcutComputed)
                      : formatShortcut(shortcut.globalShortcut)
                  }}</div
                >
              </div>
            </div>
            <button
              class="restore-default-shortcut"
              @click="restoreDefaultShortcuts"
              >恢复默认快捷键</button
            >
          </div>
        </div>
      </section>

      <div v-if="activeSettingsPanel !== 'menu'" class="footer">
        <p class="author"
          >MADE BY
          <a href="http://github.com/qier222" target="_blank">QIER222</a></p
        >
        <p class="version">v{{ version }}</p>

        <a
          v-if="!isElectron"
          href="https://vercel.com/?utm_source=ohmusic&utm_campaign=oss"
        >
          <img
            height="36"
            src="https://www.datocms-assets.com/31049/1618983297-powered-by-vercel.svg"
          />
        </a>
      </div>
    </div>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex';
import { ElOption, ElSelect } from 'element-plus';
import 'element-plus/es/components/select/style/css';
import {
  clearNeteaseUrlLoginState,
  doLogout,
  getCookie,
  isLooseLoggedIn,
  normalizeNeteaseUrlProfile,
  syncNeteaseUrlLoginResult,
  unwrapNeteaseUrlPayload,
} from '@/utils/auth';
import { auth as lastfmAuth } from '@/api/lastfm';
import {
  changeAppearance,
  changeThemeColor,
  bytesToSize,
} from '@/utils/common';
import { countDBSize, clearDB } from '@/utils/db';
import SquareLoader from '@/components/SquareLoader.vue';
import {
  checkQrLogin,
  clearMemberCookie,
  createQrLogin,
  getBackendHealth,
  getDownloadDirectory,
  getMemberCookieState,
  getNeteaseUrlLoginStatus,
  openDownloadDirectory,
  saveDownloadDirectory,
  saveMemberCookie,
  startBrowserCookieLogin,
} from '@/api/neteaseUrl';
import pkg from '../../package.json';

const electron =
  process.env.IS_ELECTRON === true ? window.require('electron') : null;
const ipcRenderer =
  process.env.IS_ELECTRON === true ? electron.ipcRenderer : null;

const validShortcutCodes = ['=', '-', '~', '[', ']', ';', "'", ',', '.', '/'];

export default {
  name: 'Settings',
  components: {
    ElOption,
    ElSelect,
    SquareLoader,
  },
  data() {
    return {
      activeSettingsPanel: 'menu',
      tracksCache: {
        size: '0KB',
        length: 0,
      },
      allOutputDevices: [
        {
          deviceId: 'default',
          label: 'settings.permissionRequired',
        },
      ],
      shortcutInput: {
        id: '',
        type: '',
        recording: false,
      },
      neteaseUrlCookieInput: '',
      yesPlayMusicAccountStatus: '未检查',
      neteaseUrlCookieStatus: '未检查',
      neteaseUrlBackendStatus: '未检查',
      neteaseUrlQrImage: '',
      neteaseUrlQrKey: '',
      neteaseUrlQrProvider: '',
      neteaseUrlQrStatus: '未生成二维码',
      neteaseUrlQrTimer: null,
      neteaseUrlDownloadDirectory: '',
      neteaseUrlDownloadDirectoryStatus: '未检查',
      neteaseUrlDownloadDirectoryLoading: false,
      loadingMotionBounceKey: '',
      loadingMotionBounceTimer: null,
      recordedShortcut: [],
    };
  },
  computed: {
    ...mapState(['player', 'settings', 'data', 'lastfm']),
    isElectron() {
      return process.env.IS_ELECTRON;
    },
    isMac() {
      return /macintosh|mac os x/i.test(navigator.userAgent);
    },
    isLinux() {
      return process.platform === 'linux';
    },
    version() {
      return pkg.version;
    },
    settingsPanels() {
      const panels = [
        {
          key: 'account',
          title: '账号',
          description:
            '会员登录、Cookie/MUSIC_U、二维码、网页登录和 Netease URL 后端状态。',
          meta: '登录链路',
        },
        {
          key: 'general',
          title: '基础',
          description: '语言、外观、主题色、推荐偏好、默认音质和输出设备。',
          meta: '偏好设置',
        },
        {
          key: 'downloads',
          title: '下载',
          description: '下载与解码历史、任务操作、本地缓存策略和缓存清理。',
          meta: '任务与缓存',
        },
        {
          key: 'motion',
          title: '动效',
          description: '页面入场、加载反馈、过渡时长、位移和缩放幅度。',
          meta: '节奏控制',
        },
        {
          key: 'playback',
          title: '播放',
          description:
            '歌词显示、Linux OSDLyrics 和 UnblockNeteaseMusic 音源配置。',
          meta: '歌词与音源',
        },
        {
          key: 'system',
          title: '系统',
          description: 'Last.fm、Discord、窗口关闭行为、资料库和界面偏好。',
          meta: '应用行为',
        },
      ];
      if (this.isElectron) {
        panels.push({
          key: 'network',
          title: '网络',
          description: '代理、Real IP 和 Electron 快捷键配置。',
          meta: '代理与快捷键',
        });
      }
      return panels;
    },
    showUserInfo() {
      return isLooseLoggedIn() && this.data.user.nickname;
    },
    recordedShortcutComputed() {
      let shortcut = [];
      this.recordedShortcut.map(e => {
        if (e.keyCode >= 65 && e.keyCode <= 90) {
          // A-Z
          shortcut.push(e.code.replace('Key', ''));
        } else if (e.key === 'Meta') {
          // ⌘ Command on macOS
          shortcut.push('Command');
        } else if (['Alt', 'Control', 'Shift'].includes(e.key)) {
          shortcut.push(e.key);
        } else if (e.keyCode >= 48 && e.keyCode <= 57) {
          // 0-9
          shortcut.push(e.code.replace('Digit', ''));
        } else if (e.keyCode >= 112 && e.keyCode <= 123) {
          // F1-F12
          shortcut.push(e.code);
        } else if (
          ['ArrowRight', 'ArrowLeft', 'ArrowUp', 'ArrowDown'].includes(e.key)
        ) {
          // Arrows
          shortcut.push(e.code.replace('Arrow', ''));
        } else if (validShortcutCodes.includes(e.key)) {
          shortcut.push(e.key);
        }
      });
      const sortTable = {
        Control: 1,
        Shift: 2,
        Alt: 3,
        Command: 4,
      };
      shortcut = shortcut.sort((a, b) => {
        if (!sortTable[a] || !sortTable[b]) return 0;
        if (sortTable[a] - sortTable[b] <= -1) {
          return -1;
        } else if (sortTable[a] - sortTable[b] >= 1) {
          return 1;
        } else {
          return 0;
        }
      });
      shortcut = shortcut.join('+');
      return shortcut;
    },

    lang: {
      get() {
        return this.settings.lang;
      },
      set(lang) {
        this.$i18n.locale = lang;
        this.$store.commit('changeLang', lang);
      },
    },
    musicLanguage: {
      get() {
        return this.settings.musicLanguage ?? 'all';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'musicLanguage',
          value,
        });
      },
    },
    appearance: {
      get() {
        if (this.settings.appearance === undefined) return 'auto';
        return this.settings.appearance;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'appearance',
          value,
        });
        changeAppearance(value);
        const resolvedAppearance =
          value === 'auto'
            ? document.body?.getAttribute('data-theme') || 'light'
            : value;
        changeThemeColor(this.themeColor, resolvedAppearance);
      },
    },
    themeColor: {
      get() {
        if (this.settings.themeColor === undefined) return 'default';
        return this.settings.themeColor;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'themeColor',
          value,
        });
        const resolvedAppearance =
          this.settings.appearance === 'auto'
            ? document.body?.getAttribute('data-theme') || 'light'
            : this.settings.appearance;
        changeThemeColor(value, resolvedAppearance);
      },
    },
    trayIconTheme: {
      get() {
        if (this.settings.trayIconTheme === undefined) return 'auto';
        return this.settings.trayIconTheme;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'trayIconTheme',
          value,
        });
        if (this.isElectron) {
          ipcRenderer.send('updateTrayIcon', value);
        }
      },
    },
    musicQuality: {
      get() {
        return this.settings.musicQuality ?? 320000;
      },
      set(value) {
        if (value === this.settings.musicQuality) return;
        this.$store.commit('changeMusicQuality', value);
        this.clearCache();
      },
    },
    neteaseUrlServiceBaseUrl: {
      get() {
        return (
          this.settings.neteaseUrlServiceBaseUrl || 'http://127.0.0.1:51230'
        );
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'neteaseUrlServiceBaseUrl',
          value: value || 'http://127.0.0.1:51230',
        });
      },
    },
    pageMotionEnabled: {
      get() {
        return this.settings.pageMotionEnabled !== false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'pageMotionEnabled',
          value,
        });
      },
    },
    pageMotionPreset: {
      get() {
        const value = this.settings.pageMotionPreset || 'slide';
        return ['slide', 'fade', 'scale'].includes(value) ? value : 'slide';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'pageMotionPreset',
          value: ['slide', 'fade', 'scale'].includes(value) ? value : 'slide',
        });
      },
    },
    pageMotionDuration: {
      get() {
        const value = Number(this.settings.pageMotionDuration);
        if (!Number.isFinite(value)) return 280;
        return Math.min(700, Math.max(120, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'pageMotionDuration',
          value: Number.isFinite(numericValue)
            ? Math.min(700, Math.max(120, numericValue))
            : 280,
        });
      },
    },
    pageMotionDistance: {
      get() {
        const value = Number(this.settings.pageMotionDistance);
        if (!Number.isFinite(value)) return 18;
        return Math.min(42, Math.max(4, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'pageMotionDistance',
          value: Number.isFinite(numericValue)
            ? Math.min(42, Math.max(4, numericValue))
            : 18,
        });
      },
    },
    pageMotionScale: {
      get() {
        const value = Number(this.settings.pageMotionScale);
        if (!Number.isFinite(value)) return 98;
        return Math.min(100, Math.max(96, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'pageMotionScale',
          value: Number.isFinite(numericValue)
            ? Math.min(100, Math.max(96, numericValue))
            : 98,
        });
      },
    },
    pageLayeredMotionEnabled: {
      get() {
        return this.settings.pageLayeredMotionEnabled !== false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'pageLayeredMotionEnabled',
          value,
        });
      },
    },
    loadingMotionPresets() {
      return [
        {
          key: 'bar',
          title: '极简进度线',
          description: '适合页面跳转和轻量请求。',
        },
        {
          key: 'pulse',
          title: '柔和脉冲',
          description: '适合解析和等待反馈。',
        },
        {
          key: 'skeleton',
          title: '层级骨架',
          description: '适合列表和封面加载。',
        },
        {
          key: 'square-5',
          title: 'Square 5',
          description: '五点方块顺序，用于封面马赛克变清晰。',
          loader: true,
        },
        {
          key: 'square-11',
          title: 'Square 11',
          description: '十一点矩阵顺序，用于封面马赛克变清晰。',
          loader: true,
        },
        {
          key: 'square-12',
          title: 'Square 12',
          description: '十二点左上扩散，用于封面马赛克变清晰。',
          loader: true,
        },
      ];
    },
    loadingMotionPreset: {
      get() {
        const value = this.settings.loadingMotionPreset || 'bar';
        return [
          'bar',
          'pulse',
          'skeleton',
          'square-5',
          'square-11',
          'square-12',
        ].includes(value)
          ? value
          : 'bar';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'loadingMotionPreset',
          value: [
            'bar',
            'pulse',
            'skeleton',
            'square-5',
            'square-11',
            'square-12',
          ].includes(value)
            ? value
            : 'bar',
        });
      },
    },
    loadingMotionDuration: {
      get() {
        const value = Number(this.settings.loadingMotionDuration);
        if (!Number.isFinite(value)) return 520;
        return Math.min(1200, Math.max(240, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'loadingMotionDuration',
          value: Number.isFinite(numericValue)
            ? Math.min(1200, Math.max(240, numericValue))
            : 520,
        });
      },
    },
    scrollLayerMotionEnabled: {
      get() {
        return this.settings.scrollLayerMotionEnabled !== false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'scrollLayerMotionEnabled',
          value,
        });
      },
    },
    scrollLayerMotionThreshold: {
      get() {
        const value = Number(this.settings.scrollLayerMotionThreshold);
        if (!Number.isFinite(value)) return 1.6;
        return Math.min(4, Math.max(0.8, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'scrollLayerMotionThreshold',
          value: Number.isFinite(numericValue)
            ? Math.min(4, Math.max(0.8, numericValue))
            : 1.6,
        });
      },
    },
    scrollLayerMotionDistance: {
      get() {
        const value = Number(this.settings.scrollLayerMotionDistance);
        if (!Number.isFinite(value)) return 16;
        return Math.min(28, Math.max(8, value));
      },
      set(value) {
        const numericValue = Number(value);
        this.$store.commit('updateSettings', {
          key: 'scrollLayerMotionDistance',
          value: Number.isFinite(numericValue)
            ? Math.min(28, Math.max(8, numericValue))
            : 16,
        });
      },
    },
    lyricFontSize: {
      get() {
        if (this.settings.lyricFontSize === undefined) return 28;
        return this.settings.lyricFontSize;
      },
      set(value) {
        this.$store.commit('changeLyricFontSize', value);
      },
    },
    outputDevice: {
      get() {
        const isValidDevice = this.allOutputDevices.find(
          device => device.deviceId === this.settings.outputDevice
        );
        if (
          this.settings.outputDevice === undefined ||
          isValidDevice === undefined
        )
          return 'default'; // Default deviceId
        return this.settings.outputDevice;
      },
      set(deviceId) {
        if (deviceId === this.settings.outputDevice || deviceId === undefined)
          return;
        this.$store.commit('changeOutputDevice', deviceId);
        this.player.setOutputDevice();
      },
    },
    enableUnblockNeteaseMusic: {
      get() {
        const value = this.settings.enableUnblockNeteaseMusic;
        return value !== undefined ? value : true;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableUnblockNeteaseMusic',
          value,
        });
      },
    },
    showPlaylistsByAppleMusic: {
      get() {
        if (this.settings.showPlaylistsByAppleMusic === undefined) return true;
        return this.settings.showPlaylistsByAppleMusic;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'showPlaylistsByAppleMusic',
          value,
        });
      },
    },
    nyancatStyle: {
      get() {
        if (this.settings.nyancatStyle === undefined) return false;
        return this.settings.nyancatStyle;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'nyancatStyle',
          value,
        });
      },
    },
    automaticallyCacheSongs: {
      get() {
        if (this.settings.automaticallyCacheSongs === undefined) return false;
        return this.settings.automaticallyCacheSongs;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'automaticallyCacheSongs',
          value,
        });
        if (value === false) {
          this.clearCache();
        }
      },
    },
    showLyricsTranslation: {
      get() {
        return this.settings.showLyricsTranslation;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'showLyricsTranslation',
          value,
        });
      },
    },
    lyricsBackground: {
      get() {
        return this.settings.lyricsBackground || false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'lyricsBackground',
          value,
        });
      },
    },
    showLyricsTime: {
      get() {
        return this.settings.showLyricsTime;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'showLyricsTime',
          value,
        });
      },
    },
    enableOsdlyricsSupport: {
      get() {
        return this.settings.enableOsdlyricsSupport;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableOsdlyricsSupport',
          value,
        });
      },
    },
    closeAppOption: {
      get() {
        return this.settings.closeAppOption;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'closeAppOption',
          value,
        });
      },
    },
    enableDiscordRichPresence: {
      get() {
        return this.settings.enableDiscordRichPresence;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableDiscordRichPresence',
          value,
        });
      },
    },
    subTitleDefault: {
      get() {
        return this.settings.subTitleDefault;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'subTitleDefault',
          value,
        });
      },
    },
    enableReversedMode: {
      get() {
        if (this.settings.enableReversedMode === undefined) return false;
        return this.settings.enableReversedMode;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableReversedMode',
          value,
        });
        if (value === false) {
          this.$store.state.player.reversed = false;
        }
      },
    },
    enableGlobalShortcut: {
      get() {
        return this.settings.enableGlobalShortcut;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableGlobalShortcut',
          value,
        });
      },
    },
    showLibraryDefault: {
      get() {
        return this.settings.showLibraryDefault || false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'showLibraryDefault',
          value,
        });
      },
    },
    cacheLimit: {
      get() {
        return this.settings.cacheLimit || false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'cacheLimit',
          value,
        });
      },
    },
    proxyProtocol: {
      get() {
        return this.settings.proxyConfig?.protocol || 'noProxy';
      },
      set(value) {
        let config = this.settings.proxyConfig || {};
        config.protocol = value;
        if (value === 'noProxy') {
          ipcRenderer.send('removeProxy');
          this.showToast('已关闭代理');
        }
        this.$store.commit('updateSettings', {
          key: 'proxyConfig',
          value: config,
        });
      },
    },
    proxyServer: {
      get() {
        return this.settings.proxyConfig?.server || '';
      },
      set(value) {
        let config = this.settings.proxyConfig || {};
        config.server = value;
        this.$store.commit('updateSettings', {
          key: 'proxyConfig',
          value: config,
        });
      },
    },
    enableRealIP: {
      get() {
        return this.settings.enableRealIP || false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'enableRealIP',
          value: value,
        });
      },
    },
    realIP: {
      get() {
        return this.settings.realIP || '';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'realIP',
          value: value,
        });
      },
    },
    proxyPort: {
      get() {
        return this.settings.proxyConfig?.port || '';
      },
      set(value) {
        let config = this.settings.proxyConfig || {};
        config.port = value;
        this.$store.commit('updateSettings', {
          key: 'proxyConfig',
          value: config,
        });
      },
    },
    unmSource: {
      /**
       * @returns {string}
       */
      get() {
        return this.settings.unmSource || '';
      },
      /** @param {string?} value */
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmSource',
          value: value.length && value,
        });
      },
    },
    unmSearchMode: {
      get() {
        return this.settings.unmSearchMode || 'fast-first';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmSearchMode',
          value: value,
        });
      },
    },
    unmEnableFlac: {
      get() {
        return this.settings.unmEnableFlac || false;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmEnableFlac',
          value: value || false,
        });
      },
    },
    unmProxyUri: {
      get() {
        return this.settings.unmProxyUri || '';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmProxyUri',
          value: value.length && value,
        });
      },
    },
    unmJooxCookie: {
      get() {
        return this.settings.unmJooxCookie || '';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmJooxCookie',
          value: value.length && value,
        });
      },
    },
    unmQQCookie: {
      get() {
        return this.settings.unmQQCookie || '';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmQQCookie',
          value: value.length && value,
        });
      },
    },
    unmYtDlExe: {
      get() {
        return this.settings.unmYtDlExe || '';
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'unmYtDlExe',
          value: value.length && value,
        });
      },
    },
    enableCustomTitlebar: {
      get() {
        return this.settings.linuxEnableCustomTitlebar;
      },
      set(value) {
        this.$store.commit('updateSettings', {
          key: 'linuxEnableCustomTitlebar',
          value,
        });
      },
    },
    isLastfmConnected() {
      return this.lastfm.key !== undefined;
    },
  },
  watch: {
    '$route.query.panel'() {
      this.applyRouteSettingsPanel();
    },
  },
  created() {
    this.applyRouteSettingsPanel();
    this.countDBSize('tracks');
    if (process.env.IS_ELECTRON) this.getAllOutputDevices();
    this.refreshNeteaseUrlLoginStatus(false);
    this.refreshNeteaseUrlDownloadDirectory(false);
  },
  activated() {
    this.applyRouteSettingsPanel();
    this.countDBSize('tracks');
    if (process.env.IS_ELECTRON) this.getAllOutputDevices();
    this.refreshNeteaseUrlLoginStatus(false);
    this.refreshNeteaseUrlDownloadDirectory(false);
  },
  beforeDestroy() {
    this.stopNeteaseUrlQrPolling();
    if (this.loadingMotionBounceTimer) {
      clearTimeout(this.loadingMotionBounceTimer);
      this.loadingMotionBounceTimer = null;
    }
  },
  methods: {
    ...mapActions(['showToast']),
    isValidSettingsPanel(panel) {
      return ['menu', ...this.settingsPanels.map(item => item.key)].includes(
        panel
      );
    },
    applyRouteSettingsPanel() {
      const panel = this.$route.query.panel;
      if (typeof panel === 'string' && this.isValidSettingsPanel(panel)) {
        this.activeSettingsPanel = panel;
      }
    },
    openSettingsPanel(panel) {
      this.activeSettingsPanel = panel;
      this.$nextTick(() => {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    },
    selectLoadingMotionPreset(key) {
      this.loadingMotionPreset = key;
      this.loadingMotionBounceKey = '';
      if (this.loadingMotionBounceTimer) {
        clearTimeout(this.loadingMotionBounceTimer);
        this.loadingMotionBounceTimer = null;
      }
      this.$nextTick(() => {
        this.loadingMotionBounceKey = key;
        this.loadingMotionBounceTimer = setTimeout(() => {
          this.loadingMotionBounceKey = '';
          this.loadingMotionBounceTimer = null;
        }, 640);
      });
    },
    getAllOutputDevices() {
      navigator.mediaDevices.enumerateDevices().then(devices => {
        this.allOutputDevices = devices.filter(device => {
          return device.kind == 'audiooutput';
        });
        if (
          this.allOutputDevices.length > 0 &&
          this.allOutputDevices[0].label !== ''
        ) {
          this.withoutAudioPriviledge = false;
        } else {
          this.allOutputDevices = [
            {
              deviceId: 'default',
              label: 'settings.permissionRequired',
            },
          ];
        }
      });
    },
    logout() {
      doLogout();
      this.$router.push({ name: 'home' });
    },
    saveNeteaseUrlCookie() {
      const cookie = this.neteaseUrlCookieInput.trim();
      if (!cookie) {
        this.showToast('请输入 Cookie 或 MUSIC_U');
        return;
      }
      saveMemberCookie(cookie, {
        level: this.musicQuality,
      })
        .then(result => {
          this.syncNeteaseUrlLoginState(result);
          this.neteaseUrlCookieStatus =
            result.message ||
            result.status ||
            'Cookie 已保存，后端将优先复用会员态';
          this.reportCombinedLoginState(result, true);
        })
        .catch(error => {
          this.neteaseUrlCookieStatus = `Cookie 保存失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlCookieStatus);
        });
    },
    refreshNeteaseUrlCookieState() {
      getMemberCookieState()
        .then(result => {
          this.neteaseUrlCookieStatus =
            result.message ||
            result.status ||
            (result.has_cookie ? '已配置 Cookie' : '未配置 Cookie');
          this.showToast(this.neteaseUrlCookieStatus);
        })
        .catch(error => {
          this.neteaseUrlCookieStatus = `状态检查失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlCookieStatus);
        });
    },
    formatYesPlayMusicAccountState() {
      const profile = this.$store.state.data.user || {};
      const hasMusicU = getCookie('MUSIC_U') !== undefined;
      const isAccountMode = this.$store.state.data.loginMode === 'account';
      if (hasMusicU && isAccountMode && profile.userId) {
        return `已登录：${profile.nickname || profile.name || profile.userId}`;
      }
      if (!hasMusicU) return '异常：Aria 本地缺少 MUSIC_U';
      if (!isAccountMode) return '已持有 MUSIC_U，待同步账号模式';
      return '已持有 MUSIC_U，待同步账号资料';
    },
    getYesPlayMusicAccountReady() {
      return getCookie('MUSIC_U') !== undefined;
    },
    getNeteaseUrlCookieReady(result = {}) {
      const payload = unwrapNeteaseUrlPayload(result);
      return Boolean(
        payload.loggedIn ||
          payload.logged_in ||
          payload.cookie?.ready_for_parse ||
          payload.member?.cookie?.ready_for_parse ||
          result.loggedIn ||
          result.logged_in
      );
    },
    reportCombinedLoginState(result = {}, showToast = true) {
      this.yesPlayMusicAccountStatus = this.formatYesPlayMusicAccountState();
      const neteaseReady = this.getNeteaseUrlCookieReady(result);
      if (neteaseReady) {
        this.neteaseUrlCookieStatus = this.formatNeteaseUrlLoginState(result);
      }
      const issues = [];
      if (!this.getYesPlayMusicAccountReady()) {
        issues.push(
          `Aria 账号异常：${this.yesPlayMusicAccountStatus.replace(
            /^异常：/,
            ''
          )}`
        );
      }
      if (!neteaseReady) {
        issues.push(
          `Netease URL Cookie 异常：${this.formatNeteaseUrlLoginState(result)}`
        );
      }
      if (showToast) {
        this.showToast(
          issues.length
            ? issues.join('；')
            : '登录状态正常：Aria 与 Netease URL 均可用'
        );
      }
      return issues;
    },
    formatNeteaseUrlLoginState(result) {
      const payload = unwrapNeteaseUrlPayload(result);
      const loggedIn =
        payload.loggedIn ||
        payload.logged_in ||
        payload.cookie?.ready_for_parse ||
        payload.member?.cookie?.ready_for_parse ||
        result.loggedIn ||
        result.logged_in;
      const profile = normalizeNeteaseUrlProfile(result);
      const name = profile?.nickname || profile?.name || profile?.userName;
      if (loggedIn) {
        return name
          ? `已登录：${name}，Cookie 失效前会自动复用`
          : '已检测到可用 Cookie，失效前会自动复用';
      }
      const probeMessage =
        payload.account_probe?.message ||
        payload.member?.account_probe?.message ||
        payload.cookie?.message ||
        result.account_probe?.message ||
        result.member?.account_probe?.message ||
        result.cookie?.message;
      return probeMessage || '未检测到可用网易云登录态';
    },
    syncNeteaseUrlLoginState(result) {
      syncNeteaseUrlLoginResult(result);
    },
    refreshNeteaseUrlLoginStatus(showToast = true) {
      getNeteaseUrlLoginStatus({ probeAccount: true })
        .then(result => {
          this.syncNeteaseUrlLoginState(result);
          this.neteaseUrlCookieStatus = this.formatNeteaseUrlLoginState(result);
          this.reportCombinedLoginState(result, showToast);
        })
        .catch(error => {
          this.neteaseUrlCookieStatus = `登录状态检查失败：${
            error?.message || error
          }`;
          this.yesPlayMusicAccountStatus =
            this.formatYesPlayMusicAccountState();
          if (showToast) this.showToast(this.neteaseUrlCookieStatus);
        });
    },
    createNeteaseUrlQrLogin(forceLogin = false) {
      this.stopNeteaseUrlQrPolling();
      this.neteaseUrlQrStatus = '正在生成二维码...';
      createQrLogin({ forceLogin })
        .then(result => {
          if (
            result.reuse_existing_cookie ||
            result.login_status === 'reused'
          ) {
            this.syncNeteaseUrlLoginState(result.member || result);
            this.neteaseUrlQrImage = '';
            this.neteaseUrlQrKey = '';
            this.neteaseUrlQrProvider = '';
            this.neteaseUrlQrStatus =
              result.message || '已复用本地网易云登录态，无需再次扫码';
            this.neteaseUrlCookieStatus = this.neteaseUrlQrStatus;
            this.reportCombinedLoginState(result.member || result, true);
            return;
          }

          this.neteaseUrlQrImage = result.qr_image || result.qrImage || '';
          this.neteaseUrlQrKey = result.qr_key || result.qrKey || '';
          this.neteaseUrlQrProvider =
            result.qr_provider || result.qrProvider || 'eapi';
          if (!this.neteaseUrlQrKey || !this.neteaseUrlQrImage) {
            throw new Error('后端未返回可显示的扫码登录二维码');
          }
          this.neteaseUrlQrStatus = '请使用网易云音乐 App 扫码登录';
          this.showToast(this.neteaseUrlQrStatus);
          this.startNeteaseUrlQrPolling();
        })
        .catch(error => {
          this.neteaseUrlQrImage = '';
          this.neteaseUrlQrStatus = `生成二维码失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlQrStatus);
        });
    },
    startNeteaseUrlQrPolling() {
      if (!this.neteaseUrlQrKey) return;
      this.stopNeteaseUrlQrPolling();
      this.neteaseUrlQrTimer = window.setInterval(() => {
        checkQrLogin(
          {
            qrKey: this.neteaseUrlQrKey,
            qrProvider: this.neteaseUrlQrProvider,
          },
          {
            level: this.musicQuality,
            probeAccount: false,
            verifyParse: false,
          }
        )
          .then(result => {
            const status = result.login_status || result.status;
            const code = Number(result.code);
            if (status === 'success' || code === 803) {
              this.stopNeteaseUrlQrPolling();
              this.neteaseUrlQrImage = '';
              this.neteaseUrlQrStatus =
                result.message || '扫码登录成功，Cookie 已写入解析后端';
              this.syncNeteaseUrlLoginState(result.member || result);
              this.neteaseUrlCookieStatus = this.formatNeteaseUrlLoginState(
                result.member || result
              );
              this.reportCombinedLoginState(result.member || result, true);
              return;
            }
            if (status === 'expired' || code === 800) {
              this.stopNeteaseUrlQrPolling();
              this.neteaseUrlQrStatus = '二维码已过期，请重新生成';
              this.showToast(this.neteaseUrlQrStatus);
              return;
            }
            this.neteaseUrlQrStatus =
              result.message ||
              (status === 'scanned' || code === 802
                ? '已扫码，请在手机上确认'
                : '等待扫码');
          })
          .catch(error => {
            this.stopNeteaseUrlQrPolling();
            this.neteaseUrlQrStatus = `扫码状态检查失败：${
              error?.message || error
            }`;
            this.showToast(this.neteaseUrlQrStatus);
          });
      }, 2200);
    },
    stopNeteaseUrlQrPolling() {
      if (!this.neteaseUrlQrTimer) return;
      window.clearInterval(this.neteaseUrlQrTimer);
      this.neteaseUrlQrTimer = null;
    },
    startNeteaseUrlBrowserLogin() {
      this.stopNeteaseUrlQrPolling();
      this.neteaseUrlCookieStatus = '正在打开临时浏览器登录...';
      startBrowserCookieLogin({
        level: this.musicQuality,
        timeout: 240,
        probeAccount: false,
        verifyParse: false,
      })
        .then(result => {
          this.syncNeteaseUrlLoginState(result.member || result);
          this.neteaseUrlCookieStatus =
            result.message ||
            this.formatNeteaseUrlLoginState(result.member || result);
          this.reportCombinedLoginState(result.member || result, true);
        })
        .catch(error => {
          this.neteaseUrlCookieStatus = `网页登录失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlCookieStatus);
        });
    },
    clearNeteaseUrlLogin() {
      this.stopNeteaseUrlQrPolling();
      clearMemberCookie()
        .then(result => {
          clearNeteaseUrlLoginState();
          this.yesPlayMusicAccountStatus =
            this.formatYesPlayMusicAccountState();
          this.neteaseUrlQrImage = '';
          this.neteaseUrlQrKey = '';
          this.neteaseUrlQrProvider = '';
          this.neteaseUrlQrStatus = '未生成二维码';
          this.neteaseUrlCookieStatus =
            result.message || 'Netease URL 登录态已清除';
          this.showToast(this.neteaseUrlCookieStatus);
        })
        .catch(error => {
          this.neteaseUrlCookieStatus = `清除登录态失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlCookieStatus);
        });
    },
    refreshNeteaseUrlBackendStatus() {
      getBackendHealth()
        .then(result => {
          const cookieStatus =
            result.cookie_status ||
            result.cookieStatus ||
            result.cookie?.status ||
            'unknown';
          const external =
            result.external_api?.message ||
            result.externalApi?.message ||
            result.service ||
            'running';
          const ffmpeg =
            result.ffmpeg?.message ||
            (result.ffmpeg?.metadata_write_available
              ? 'ffmpeg 可用'
              : 'ffmpeg 状态未知');
          this.neteaseUrlBackendStatus = `运行中 / Cookie: ${cookieStatus} / ${external} / ${ffmpeg}`;
          this.showToast(this.neteaseUrlBackendStatus);
        })
        .catch(error => {
          this.neteaseUrlBackendStatus = `服务不可用：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlBackendStatus);
        });
    },
    formatNeteaseUrlDownloadDirectory(result = {}) {
      const directory =
        result.downloads_dir || result.configured_downloads_dir || '';
      const writable = result.writable === undefined ? true : result.writable;
      return directory
        ? `${writable ? '当前目录' : '目录不可写'}：${directory}`
        : '未配置下载目录';
    },
    refreshNeteaseUrlDownloadDirectory(showSuccessToast = true) {
      getDownloadDirectory()
        .then(result => {
          this.neteaseUrlDownloadDirectory =
            result.downloads_dir || result.configured_downloads_dir || '';
          this.neteaseUrlDownloadDirectoryStatus =
            this.formatNeteaseUrlDownloadDirectory(result);
          if (showSuccessToast) {
            this.showToast(this.neteaseUrlDownloadDirectoryStatus);
          }
        })
        .catch(error => {
          this.neteaseUrlDownloadDirectoryStatus = `下载目录检查失败：${
            error?.message || error
          }`;
          if (showSuccessToast) {
            this.showToast(this.neteaseUrlDownloadDirectoryStatus);
          }
        });
    },
    setNeteaseUrlDownloadDirectory() {
      if (!ipcRenderer) {
        this.showToast('当前环境不支持系统目录选择，请手动输入路径后保存');
        return;
      }
      this.neteaseUrlDownloadDirectoryLoading = true;
      ipcRenderer
        .invoke('select-download-directory')
        .then(directory => {
          if (!directory) return null;
          this.neteaseUrlDownloadDirectory = directory;
          return saveDownloadDirectory(directory);
        })
        .then(result => {
          if (!result) return;
          this.neteaseUrlDownloadDirectory =
            result.downloads_dir ||
            result.configured_downloads_dir ||
            this.neteaseUrlDownloadDirectory;
          this.neteaseUrlDownloadDirectoryStatus =
            this.formatNeteaseUrlDownloadDirectory(result);
          this.showToast('下载目录已更新');
        })
        .catch(error => {
          this.neteaseUrlDownloadDirectoryStatus = `下载目录保存失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlDownloadDirectoryStatus);
        })
        .finally(() => {
          this.neteaseUrlDownloadDirectoryLoading = false;
        });
    },
    saveNeteaseUrlDownloadDirectory() {
      const directory = this.neteaseUrlDownloadDirectory.trim();
      if (!directory) {
        this.showToast('请输入或选择下载目录');
        return;
      }
      this.neteaseUrlDownloadDirectoryLoading = true;
      saveDownloadDirectory(directory)
        .then(result => {
          this.neteaseUrlDownloadDirectory =
            result.downloads_dir ||
            result.configured_downloads_dir ||
            directory;
          this.neteaseUrlDownloadDirectoryStatus =
            this.formatNeteaseUrlDownloadDirectory(result);
          this.showToast('下载目录已更新');
        })
        .catch(error => {
          this.neteaseUrlDownloadDirectoryStatus = `下载目录保存失败：${
            error?.message || error
          }`;
          this.showToast(this.neteaseUrlDownloadDirectoryStatus);
        })
        .finally(() => {
          this.neteaseUrlDownloadDirectoryLoading = false;
        });
    },
    openNeteaseUrlDownloadDirectory() {
      openDownloadDirectory()
        .then(result => {
          this.neteaseUrlDownloadDirectory =
            result.downloads_dir ||
            result.configured_downloads_dir ||
            this.neteaseUrlDownloadDirectory;
          this.neteaseUrlDownloadDirectoryStatus =
            this.formatNeteaseUrlDownloadDirectory(result);
          this.showToast(result.message || '已打开下载目录');
        })
        .catch(error => {
          this.showToast(`打开下载目录失败：${error?.message || error}`);
        });
    },
    countDBSize() {
      countDBSize().then(data => {
        if (data === undefined) {
          this.tracksCache = {
            size: '0KB',
            length: 0,
          };
          return;
        }
        this.tracksCache.size = bytesToSize(data.bytes);
        this.tracksCache.length = data.length;
      });
    },
    clearCache() {
      clearDB().then(() => {
        this.countDBSize();
      });
    },
    lastfmConnect() {
      lastfmAuth();
      let lastfmChecker = setInterval(() => {
        const session = localStorage.getItem('lastfm');
        if (session) {
          this.$store.commit('updateLastfm', JSON.parse(session));
          clearInterval(lastfmChecker);
        }
      }, 1000);
    },
    lastfmDisconnect() {
      localStorage.removeItem('lastfm');
      this.$store.commit('updateLastfm', {});
    },
    sendProxyConfig() {
      if (this.proxyProtocol === 'noProxy') return;
      const config = this.settings.proxyConfig;
      if (
        config.server === '' ||
        !config.port ||
        config.protocol === 'noProxy'
      ) {
        ipcRenderer.send('removeProxy');
      } else {
        ipcRenderer.send('setProxy', config);
      }
      this.showToast('已更新代理设置');
    },
    clickOutside() {
      this.exitRecordShortcut();
    },
    formatShortcut(shortcut) {
      shortcut = shortcut
        .replaceAll('+', ' + ')
        .replace('Up', '↑')
        .replace('Down', '↓')
        .replace('Right', '→')
        .replace('Left', '←');
      if (this.settings.lang === 'zh-CN') {
        shortcut = shortcut.replace('Space', '空格');
      } else if (this.settings.lang === 'zh-TW') {
        shortcut = shortcut.replace('Space', '空白鍵');
      }
      if (process.platform === 'darwin') {
        return shortcut
          .replace('CommandOrControl', '⌘')
          .replace('Command', '⌘')
          .replace('Alt', '⌥')
          .replace('Control', '⌃')
          .replace('Shift', '⇧');
      }
      return shortcut.replace('CommandOrControl', 'Ctrl');
    },
    readyToRecordShortcut(id, type) {
      if (type === 'globalShortcut' && this.enableGlobalShortcut === false) {
        return;
      }
      this.shortcutInput = { id, type, recording: true };
      this.recordedShortcut = [];
      ipcRenderer.send('switchGlobalShortcutStatusTemporary', 'disable');
    },
    handleShortcutKeydown(e) {
      if (this.shortcutInput.recording === false) return;
      e.preventDefault();
      if (this.recordedShortcut.find(s => s.keyCode === e.keyCode)) return;
      this.recordedShortcut.push(e);
      if (
        (e.keyCode >= 65 && e.keyCode <= 90) || // A-Z
        (e.keyCode >= 48 && e.keyCode <= 57) || // 0-9
        (e.keyCode >= 112 && e.keyCode <= 123) || // F1-F12
        ['ArrowRight', 'ArrowLeft', 'ArrowUp', 'ArrowDown'].includes(e.key) || // Arrows
        validShortcutCodes.includes(e.key)
      ) {
        this.saveShortcut();
      }
    },
    handleShortcutKeyup(e) {
      if (this.recordedShortcut.find(s => s.keyCode === e.keyCode)) {
        this.recordedShortcut = this.recordedShortcut.filter(
          s => s.keyCode !== e.keyCode
        );
      }
    },
    saveShortcut() {
      const { id, type } = this.shortcutInput;
      const payload = {
        id,
        type,
        shortcut: this.recordedShortcutComputed,
      };
      this.$store.commit('updateShortcut', payload);
      ipcRenderer.send('updateShortcut', payload);
      this.showToast('快捷键已保存');
      this.recordedShortcut = [];
    },
    exitRecordShortcut() {
      if (this.shortcutInput.recording === false) return;
      this.shortcutInput = { id: '', type: '', recording: false };
      this.recordedShortcut = [];
      ipcRenderer.send('switchGlobalShortcutStatusTemporary', 'enable');
    },
    restoreDefaultShortcuts() {
      this.$store.commit('restoreDefaultShortcuts');
      ipcRenderer.send('restoreDefaultShortcuts');
    },
  },
};
</script>

<style lang="scss" scoped>
.settings-page {
  display: flex;
  justify-content: center;
  margin-top: 32px;
}
.container {
  margin-top: 24px;
  width: 720px;
  max-width: calc(100vw - 56px);
}
.container.is-menu-view {
  width: min(960px, calc(100vw - 56px));
}
.settings-home,
.settings-detail-panel {
  animation: settingsPanelIn 0.32s cubic-bezier(0.22, 0.9, 0.25, 1);
}
.settings-home.no-panel-motion,
.settings-detail-panel.no-panel-motion {
  animation: none;
}
.settings-heading {
  display: grid;
  gap: 10px;
  margin-bottom: 24px;
  color: var(--color-text);
  span {
    font-size: 12px;
    font-weight: 700;
    opacity: 0.48;
  }
  h1 {
    margin: 0;
    font-size: 42px;
    line-height: 1.05;
    font-weight: 800;
  }
  p {
    margin: 0;
    max-width: 620px;
    font-size: 15px;
    line-height: 1.55;
    opacity: 0.62;
  }
}
.settings-menu-grid {
  display: grid;
  gap: 14px;
}
.settings-menu-card {
  width: 100%;
  min-height: 116px;
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) auto;
  align-items: center;
  gap: 20px;
  padding: 22px;
  border-radius: 18px;
  text-align: left;
  background: var(--color-secondary-bg);
  color: var(--color-text);
  transition: transform 0.22s cubic-bezier(0.22, 0.9, 0.25, 1),
    background 0.22s ease;
  &:hover {
    transform: translateY(-2px);
    background: var(--color-primary-bg-for-transparent);
  }
  &:active {
    transform: translateY(0) scale(0.99);
  }
}
.icon-well {
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border-radius: 16px;
  background: var(--color-primary-bg-for-transparent);
  color: var(--color-primary);
  svg {
    width: 25px;
    height: 25px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.9;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
}
.menu-copy {
  min-width: 0;
  display: grid;
  gap: 6px;
  strong {
    font-size: 18px;
    line-height: 1.15;
  }
  span {
    max-width: 560px;
    font-size: 13px;
    line-height: 1.45;
    opacity: 0.62;
  }
}
.menu-meta {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  font-weight: 700;
  opacity: 0.58;
  white-space: nowrap;
  svg {
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
}
.settings-detail-panel {
  width: 100%;
}
.settings-back {
  min-height: 36px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 18px;
  border-radius: 999px;
  padding: 0 12px;
  font-size: 13px;
  opacity: 0.72;
  svg {
    width: 17px;
    height: 17px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  &:hover {
    opacity: 1;
  }
}
.detail-head {
  display: grid;
  gap: 8px;
  margin-bottom: 24px;
  color: var(--color-text);
  h2 {
    margin: 0;
    font-size: 30px;
    line-height: 1.12;
  }
  p {
    margin: 0;
    max-width: 680px;
    font-size: 14px;
    line-height: 1.55;
    opacity: 0.62;
  }
}
@keyframes settingsPanelIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
@media (max-width: 860px) {
  .settings-menu-card {
    grid-template-columns: 48px minmax(0, 1fr);
  }
  .menu-meta {
    grid-column: 2;
    justify-self: start;
  }
}
h2 {
  margin-top: 48px;
  font-size: 36px;
  color: var(--color-text);
}

h3 {
  margin-top: 48px;
  padding-bottom: 12px;
  font-size: 26px;
  color: var(--color-text);
  border-bottom: 1px solid rgba(128, 128, 128, 0.18);
}

.user {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--color-secondary-bg);
  color: var(--color-text);
  padding: 16px 20px;
  border-radius: 16px;
  margin-bottom: 48px;
  img.avatar {
    border-radius: 50%;
    height: 64px;
    width: 64px;
  }
  img.cvip {
    height: 13px;
    margin-right: 4px;
  }
  .left {
    display: flex;
    align-items: center;
    .info {
      margin-left: 24px;
    }
    .nickname {
      font-size: 20px;
      font-weight: 600;
      margin-bottom: 2px;
    }
    .extra-info {
      font-size: 13px;
      .text {
        opacity: 0.68;
      }
      .vip {
        display: flex;
        align-items: center;
      }
    }
  }
  .right {
    .svg-icon {
      height: 18px;
      width: 18px;
      margin-right: 4px;
    }
    button {
      display: flex;
      align-items: center;
      font-size: 18px;
      font-weight: 600;
      text-decoration: none;
      border-radius: 10px;
      padding: 8px 12px;
      opacity: 0.68;
      color: var(--color-text);
      transition: 0.2s;
      margin: {
        right: 12px;
        left: 12px;
      }
      &:hover {
        opacity: 1;
        background: #eaeffd;
        color: #335eea;
      }
      &:active {
        opacity: 1;
        transform: scale(0.92);
        transition: 0.2s;
      }
    }
  }
}

.item {
  margin: 24px 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--color-text);

  .title {
    font-size: 16px;
    font-weight: 500;
    opacity: 0.78;
  }

  .description {
    font-size: 14px;
    margin-top: 0.5em;
    opacity: 0.7;
  }
}

.settings-select {
  width: auto;
  min-width: 192px;
  max-width: min(600px, 60vw);
  font-weight: 600;
  :deep(.el-select__wrapper) {
    min-height: 40px;
    padding: 8px 12px;
    border: 0;
    border-radius: 8px;
    color: var(--color-text);
    background: var(--color-secondary-bg);
    box-shadow: none;
    transition: background-color 160ms ease, box-shadow 160ms ease;
  }
  :deep(.el-select__wrapper.is-focused) {
    color: var(--color-primary);
    background: var(--color-primary-bg);
    box-shadow: 0 0 0 2px rgba(51, 94, 234, 0.14);
  }
  :deep(.el-select__placeholder) {
    color: var(--color-text);
    font-weight: 600;
  }
}

:global(.settings-select-popper.el-popper) {
  --el-bg-color-overlay: var(--color-body-bg);
  --el-border-color-light: var(--color-secondary-bg-for-transparent);
  --el-border-radius-base: 8px;
  --el-text-color-regular: var(--color-text);
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.2);
  backdrop-filter: saturate(180%) blur(18px);
}

:global(.settings-select-popper .el-select-dropdown__item) {
  color: var(--color-text);
}

:global(.settings-select-popper .el-select-dropdown__item.is-hovering) {
  background: var(--color-secondary-bg-for-transparent);
}

:global(.settings-select-popper .el-select-dropdown__item.is-selected) {
  color: var(--color-primary);
  font-weight: 600;
}

button {
  color: var(--color-text);
  background: var(--color-secondary-bg);
  padding: 8px 12px 8px 12px;
  font-weight: 600;
  border-radius: 8px;
  transition: 0.2s;
  &:hover {
    transform: scale(1.06);
  }
  &:active {
    transform: scale(0.94);
  }
}

input.text-input.margin-right-0 {
  margin-right: 0;
}
.netease-url-service-actions,
.netease-url-cookie-actions,
.netease-url-directory-actions,
.netease-url-login-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  input.text-input {
    width: 260px;
  }
}
.netease-url-login-actions {
  flex-wrap: wrap;
  justify-content: flex-end;
  max-width: 320px;
}
.netease-url-directory-actions {
  flex-wrap: wrap;
  justify-content: flex-end;
  input.text-input {
    width: min(420px, 42vw);
  }
}
.netease-url-login-panel {
  align-items: flex-start;
}
.netease-url-qr {
  margin-top: 12px;
  img {
    display: block;
    width: 148px;
    height: 148px;
    padding: 10px;
    border-radius: 12px;
    background: #fff;
  }
}
.settings-account-panel,
.settings-account-service-panel {
  --account-accent: #002fa7;

  .item {
    gap: 18px;
    .left {
      min-width: 0;
    }
    .description {
      max-width: 620px;
      line-height: 1.58;
    }
  }

  button,
  input.text-input {
    border-radius: 12px;
  }

  button {
    &:hover {
      color: var(--account-accent);
      background: var(--color-primary-bg);
      transform: scale(1.03);
    }
    &:active {
      transform: scale(0.96);
    }
  }

  input.text-input {
    &:focus {
      color: var(--account-accent);
      background: var(--color-primary-bg);
      box-shadow: 0 0 0 2px rgba(0, 47, 167, 0.14);
    }
  }
}
.settings-account-service-panel {
  margin-top: 0;

  > h3 {
    margin-top: 0;
  }

  .right {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
  }

  .netease-url-cookie-actions,
  .netease-url-login-actions {
    flex-wrap: wrap;
  }

  .netease-url-login-actions {
    max-width: 330px;
  }

  .netease-url-service-actions,
  .netease-url-cookie-actions {
    input.text-input {
      width: min(360px, 38vw);
    }
  }

  .netease-url-qr {
    display: inline-grid;
    gap: 10px;
    margin-top: 14px;
    color: var(--color-text);
    img {
      width: 136px;
      height: 136px;
      border-radius: 14px;
    }
    .description {
      max-width: 220px;
      margin-top: 0;
    }
  }

  @media (max-width: 860px) {
    .item,
    .netease-url-login-panel {
      align-items: flex-start;
    }

    .right,
    .netease-url-cookie-actions,
    .netease-url-login-actions {
      justify-content: flex-start;
    }

    .netease-url-service-actions,
    .netease-url-cookie-actions {
      input.text-input {
        width: min(100%, 360px);
      }
    }
  }
}
.netease-url-download-header {
  margin-bottom: 12px;
}
.netease-url-download-list {
  margin: 0 0 24px 0;
}
.download-task {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 14px;
  margin: 8px 0;
  border-radius: 12px;
  color: var(--color-text);
  background: var(--color-secondary-bg);
}
.download-task-main {
  min-width: 0;
  .title,
  .description {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}
.download-task-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 8px;
}
.settings-download-panel {
  --download-accent: #002fa7;

  .item {
    gap: 18px;
    .left {
      min-width: 0;
    }
    .description {
      line-height: 1.58;
    }
  }

  button,
  .settings-select,
  input.text-input {
    border-radius: 12px;
  }

  .settings-select :deep(.el-select__wrapper) {
    border-radius: 12px;
  }

  button {
    &:hover {
      color: var(--download-accent);
      background: var(--color-primary-bg);
      transform: scale(1.03);
    }
    &:active {
      transform: scale(0.96);
    }
  }

  input.text-input {
    &:focus {
      color: var(--download-accent);
      background: var(--color-primary-bg);
      box-shadow: 0 0 0 2px rgba(0, 47, 167, 0.14);
    }
  }

  .netease-url-directory-actions {
    justify-content: flex-end;
    input.text-input {
      width: min(420px, 42vw);
    }
  }

  .download-task {
    border-radius: 12px;
  }

  .download-task-main {
    .title {
      opacity: 0.92;
    }
    .warning {
      color: #d88b7a;
      opacity: 0.9;
    }
    .file-path {
      color: var(--download-accent);
      opacity: 0.86;
    }
  }

  .download-task-actions button {
    color: var(--download-accent);
    background: rgba(0, 47, 167, 0.1);
    &:hover {
      color: #fff;
      background: var(--download-accent);
    }
  }

  @media (max-width: 860px) {
    .item {
      align-items: flex-start;
    }
    .netease-url-directory-actions {
      justify-content: flex-start;
      input.text-input {
        width: min(100%, 420px);
      }
    }
  }
}
input.text-input {
  background: var(--color-secondary-bg);
  border: none;
  margin-right: 22px;
  padding: 8px 12px 8px 12px;
  border-radius: 8px;
  color: var(--color-text);
  font-weight: 600;
  font-size: 16px;
}
input::-webkit-outer-spin-button,
input::-webkit-inner-spin-button {
  -webkit-appearance: none;
}
input[type='number'] {
  -moz-appearance: textfield;
}

.motion-control {
  min-width: min(320px, 42vw);
  input[type='range'] {
    width: 100%;
    accent-color: var(--color-primary);
  }
  input[type='range']:disabled {
    opacity: 0.36;
  }
}
.motion-setting-row {
  align-items: flex-start;
}
.motion-panel-card {
  margin: 26px 0 18px;
  padding: 20px;
  border-radius: 18px;
  color: var(--color-text);
  background: var(--color-secondary-bg);
}
.motion-panel-copy {
  display: grid;
  gap: 7px;
  margin-bottom: 16px;
  .title {
    font-size: 16px;
    font-weight: 600;
    opacity: 0.82;
  }
  .description {
    max-width: 620px;
    font-size: 14px;
    line-height: 1.55;
    opacity: 0.62;
  }
}
.motion-preset-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.motion-preset-card {
  min-height: 142px;
  display: grid;
  grid-template-rows: 42px auto 1fr;
  gap: 8px;
  align-items: start;
  justify-items: start;
  padding: 16px;
  border-radius: 16px;
  text-align: left;
  color: var(--color-text);
  background: var(--color-primary-bg-for-transparent);
  box-shadow: inset 0 0 0 1px rgba(128, 128, 128, 0.08);
  transform: translateY(0);
  transition: color 0.22s ease, background 0.22s ease, box-shadow 0.22s ease,
    transform 0.28s cubic-bezier(0.22, 0.9, 0.25, 1);
  will-change: transform;
  &:hover:not(:disabled) {
    color: var(--color-primary);
    transform: translateY(-8px);
    box-shadow: inset 0 0 0 1px rgba(128, 128, 128, 0.14),
      0 20px 42px rgba(0, 0, 0, 0.12);
  }
  &:active:not(:disabled) {
    transform: translateY(-5px) scale(0.97);
  }
  &.active {
    color: var(--color-primary);
    background: var(--color-primary-bg);
    box-shadow: inset 0 0 0 1px rgba(0, 47, 167, 0.16);
  }
  &.is-click-bouncing:not(:disabled) {
    animation: motionPresetClickBounce 0.64s cubic-bezier(0.2, 0.95, 0.22, 1)
      both;
  }
  &:disabled {
    cursor: default;
    opacity: 0.42;
    transform: none;
  }
  strong {
    font-size: 14px;
    line-height: 1.2;
  }
  small {
    font-size: 12px;
    line-height: 1.42;
    opacity: 0.62;
  }
}
@keyframes motionPresetClickBounce {
  0% {
    transform: translateY(-5px) scale(0.97);
  }
  42% {
    transform: translateY(-11px) scale(1.025);
  }
  68% {
    transform: translateY(-7px) scale(0.992);
  }
  100% {
    transform: translateY(-8px) scale(1);
  }
}
@media (prefers-reduced-motion: reduce) {
  .motion-preset-card {
    transition: color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
    will-change: auto;
    &:hover:not(:disabled),
    &:active:not(:disabled),
    &.is-click-bouncing:not(:disabled) {
      animation: none;
      transform: none;
    }
  }
}
.motion-preset-visual {
  width: 50px;
  height: 34px;
  position: relative;
  display: block;
  color: currentColor;
  span {
    position: absolute;
    display: block;
    background: currentColor;
  }
  &.is-bar {
    span:nth-child(1) {
      left: 0;
      right: 0;
      top: 15px;
      height: 3px;
      border-radius: 999px;
      opacity: 0.22;
    }
    span:nth-child(2) {
      left: 0;
      top: 15px;
      width: 28px;
      height: 3px;
      border-radius: 999px;
    }
    span:nth-child(3) {
      display: none;
    }
  }
  &.is-pulse {
    span {
      border-radius: 999px;
    }
    span:nth-child(1) {
      left: 3px;
      top: 8px;
      width: 18px;
      height: 18px;
      opacity: 0.18;
    }
    span:nth-child(2) {
      left: 15px;
      top: 3px;
      width: 28px;
      height: 28px;
      opacity: 0.26;
    }
    span:nth-child(3) {
      left: 23px;
      top: 11px;
      width: 12px;
      height: 12px;
    }
  }
  &.is-skeleton {
    span {
      left: 0;
      height: 7px;
      border-radius: 999px;
    }
    span:nth-child(1) {
      top: 3px;
      width: 46px;
      opacity: 0.28;
    }
    span:nth-child(2) {
      top: 14px;
      width: 34px;
      opacity: 0.5;
    }
    span:nth-child(3) {
      top: 25px;
      width: 42px;
      opacity: 0.2;
    }
  }
}
@media (max-width: 720px) {
  .motion-preset-grid {
    grid-template-columns: 1fr;
  }
  .motion-preset-card {
    min-height: 116px;
  }
}

#proxy-form,
#real-ip {
  display: flex;
  align-items: center;
}
#proxy-form.disabled,
#real-ip.disabled {
  opacity: 0.47;
  button:hover {
    transform: unset;
  }
}

#shortcut-table {
  font-size: 14px;
  /* border: 1px solid black; */
  user-select: none;
  color: var(--color-text);
  .row {
    display: flex;
  }
  .row.row-head {
    opacity: 0.58;
    font-size: 13px;
    font-weight: 500;
  }
  .col {
    min-width: 192px;
    padding: 8px;
    display: flex;
    align-items: center;
    /* border: 1px solid red; */
    &:first-of-type {
      padding-left: 0;
      min-width: 128px;
    }
  }
  .keyboard-input {
    font-weight: 600;
    background-color: var(--color-secondary-bg);
    padding: 8px 12px 8px 12px;
    border-radius: 0.5rem;
    min-width: 146px;
    min-height: 34px;
    box-sizing: border-box;
    &.active {
      color: var(--color-primary);
      background-color: var(--color-primary-bg);
    }
  }
  .restore-default-shortcut {
    margin-top: 12px;
  }
  &.global-disabled {
    .row .col:last-child {
      opacity: 0.48;
    }
    .row.row-head .col:last-child {
      opacity: 1;
    }
  }
  &:focus {
    outline: none;
  }
}

.footer {
  text-align: center;
  margin-top: 6rem;
  color: var(--color-text);
  font-weight: 600;
  .author {
    font-size: 0.9rem;
  }
  .version {
    font-size: 0.88rem;
    opacity: 0.58;
    margin-top: -10px;
  }
}

.beforeAnimation {
  -webkit-transition: 0.2s cubic-bezier(0.24, 0, 0.5, 1);
  transition: 0.2s cubic-bezier(0.24, 0, 0.5, 1);
}
.afterAnimation {
  box-shadow: 0 0 0 1px hsla(0, 0%, 0%, 0.1), 0 4px 0px 0 hsla(0, 0%, 0%, 0.04),
    0 4px 9px hsla(0, 0%, 0%, 0.13), 0 3px 3px hsla(0, 0%, 0%, 0.05);
  -webkit-transition: 0.35s cubic-bezier(0.54, 1.6, 0.5, 1);
  transition: 0.35s cubic-bezier(0.54, 1.6, 0.5, 1);
}
.toggle {
  margin: auto;
}
.toggle input {
  opacity: 0;
  position: absolute;
}
.toggle input + label {
  position: relative;
  display: inline-block;
  -webkit-user-select: none;
  -moz-user-select: none;
  -ms-user-select: none;
  user-select: none;
  -webkit-transition: 0.4s ease;
  transition: 0.4s ease;
  height: 32px;
  width: 52px;
  background: var(--color-secondary-bg);
  border-radius: 8px;
}
.toggle input + label:before {
  content: '';
  position: absolute;
  display: block;
  -webkit-transition: 0.2s cubic-bezier(0.24, 0, 0.5, 1);
  transition: 0.2s cubic-bezier(0.24, 0, 0.5, 1);
  height: 32px;
  width: 52px;
  top: 0;
  left: 0;
  border-radius: 8px;
}
.toggle input + label:after {
  content: '';
  position: absolute;
  display: block;
  box-shadow: 0 0 0 1px hsla(0, 0%, 0%, 0.02), 0 4px 0px 0 hsla(0, 0%, 0%, 0.01),
    0 4px 9px hsla(0, 0%, 0%, 0.08), 0 3px 3px hsla(0, 0%, 0%, 0.03);
  -webkit-transition: 0.35s cubic-bezier(0.54, 1.6, 0.5, 1);
  transition: 0.35s cubic-bezier(0.54, 1.6, 0.5, 1);
  background: #fff;
  height: 20px;
  width: 20px;
  top: 6px;
  left: 6px;
  border-radius: 6px;
}
.toggle input:checked + label:before {
  background: var(--color-primary-gradient);
  -webkit-transition: width 0.2s cubic-bezier(0, 0, 0, 0.1);
  transition: width 0.2s cubic-bezier(0, 0, 0, 0.1);
}
.toggle input:checked + label:after {
  left: 26px;
}
</style>
