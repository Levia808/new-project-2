<template>
  <div class="login">
    <div class="login-container">
      <div class="section-1">
        <img src="/img/logos/netease-music.png" />
      </div>
      <div class="title">{{ $t('login.loginText') }}</div>
      <div class="section-2">
        <div v-show="mode === 'phone'" class="input-box">
          <div
            class="container"
            :class="{ active: ['phone', 'countryCode'].includes(inputFocus) }"
          >
            <svg-icon icon-class="mobile" />
            <div class="inputs">
              <input
                id="countryCode"
                v-model="countryCode"
                :placeholder="
                  inputFocus === 'countryCode' ? '' : $t('login.countryCode')
                "
                @focus="inputFocus = 'countryCode'"
                @blur="inputFocus = ''"
                @keyup.enter="login"
              />
              <input
                id="phoneNumber"
                v-model="phoneNumber"
                :placeholder="inputFocus === 'phone' ? '' : $t('login.phone')"
                @focus="inputFocus = 'phone'"
                @blur="inputFocus = ''"
                @keyup.enter="login"
              />
            </div>
          </div>
        </div>

        <div v-show="mode === 'email'" class="input-box">
          <div class="container" :class="{ active: inputFocus === 'email' }">
            <svg-icon icon-class="mail" />
            <div class="inputs">
              <input
                id="email"
                v-model="email"
                type="email"
                :placeholder="inputFocus === 'email' ? '' : $t('login.email')"
                @focus="inputFocus = 'email'"
                @blur="inputFocus = ''"
                @keyup.enter="login"
              />
            </div>
          </div>
        </div>
        <div v-show="mode !== 'qrCode'" class="input-box">
          <div class="container" :class="{ active: inputFocus === 'password' }">
            <svg-icon icon-class="lock" />
            <div class="inputs">
              <input
                id="password"
                v-model="password"
                type="password"
                :placeholder="
                  inputFocus === 'password' ? '' : $t('login.password')
                "
                @focus="inputFocus = 'password'"
                @blur="inputFocus = ''"
                @keyup.enter="login"
              />
            </div>
          </div>
        </div>

        <div v-show="mode == 'qrCode'">
          <div v-show="qrCodeSvg" class="qr-code-container">
            <img :src="qrCodeSvg" loading="lazy" />
          </div>
          <div class="qr-code-info">
            {{ qrCodeInformation }}
          </div>
        </div>
      </div>
      <div v-show="mode !== 'qrCode'" class="confirm">
        <button v-show="!processing" @click="login">
          {{ $t('login.login') }}
        </button>
        <button v-show="processing" class="loading" disabled>
          <span></span>
          <span></span>
          <span></span>
        </button>
      </div>
      <div class="other-login">
        <a v-show="mode !== 'email'" @click="changeMode('email')">{{
          $t('login.loginWithEmail')
        }}</a>
        <span v-show="mode === 'qrCode'">|</span>
        <a v-show="mode !== 'phone'" @click="changeMode('phone')">{{
          $t('login.loginWithPhone')
        }}</a>
        <span v-show="mode !== 'qrCode'">|</span>
        <a v-show="mode !== 'qrCode'" @click="changeMode('qrCode')">
          二维码登录
        </a>
      </div>
      <div
        v-show="mode !== 'qrCode'"
        class="notice"
        v-html="isElectron ? $t('login.noticeElectron') : $t('login.notice')"
      ></div>
    </div>
  </div>
</template>

<script>
import md5 from 'crypto-js/md5';
import NProgress from 'nprogress';
import { mapMutations } from 'vuex';
import {
  getCookie,
  setCookies,
  setNeteaseUrlLoginState,
} from '@/utils/auth';
import nativeAlert from '@/utils/nativeAlert';
import { loginWithPhone, loginWithEmail } from '@/api/auth';
import {
  createQrLogin,
  checkQrLogin,
  getNeteaseUrlLoginStatus,
} from '@/api/neteaseUrl';

export default {
  name: 'Login',
  data() {
    return {
      processing: false,
      mode: 'qrCode',
      countryCode: '+86',
      phoneNumber: '',
      email: '',
      password: '',
      smsCode: '',
      inputFocus: '',
      qrCodeKey: '',
      qrCodeProvider: '',
      qrCodeSvg: '',
      qrCodeCheckInterval: null,
      qrCodeInformation: '打开网易云音乐 APP 扫码登录',
    };
  },
  computed: {
    isElectron() {
      return process.env.IS_ELECTRON;
    },
  },
  created() {
    if (['phone', 'email', 'qrCode'].includes(this.$route.query.mode)) {
      this.mode = this.$route.query.mode;
    }
    this.getQrCodeKey();
  },
  beforeDestroy() {
    clearInterval(this.qrCodeCheckInterval);
  },
  methods: {
    ...mapMutations(['updateData']),
    showPassiveNotification(title, body) {
      const oldTimer = this.$store.state.passiveNotification.timer;
      if (oldTimer) clearTimeout(oldTimer);
      const timer = setTimeout(() => {
        this.$store.commit('updatePassiveNotification', {
          show: false,
          timer: null,
        });
      }, 4200);
      this.$store.commit('updatePassiveNotification', {
        show: true,
        title,
        body,
        timer,
      });
    },
    validatePhone() {
      if (
        this.countryCode === '' ||
        this.phone === '' ||
        this.password === ''
      ) {
        nativeAlert('国家区号或手机号不正确');
        this.processing = false;
        return false;
      }
      return true;
    },
    validateEmail() {
      const emailReg =
        /^(([^<>()[\]\\.,;:\s@"]+(\.[^<>()[\]\\.,;:\s@"]+)*)|(".+"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$/;
      if (
        this.email === '' ||
        this.password === '' ||
        !emailReg.test(this.email)
      ) {
        nativeAlert('邮箱不正确');
        return false;
      }
      return true;
    },
    login() {
      if (this.mode === 'phone') {
        this.processing = this.validatePhone();
        if (!this.processing) return;
        loginWithPhone({
          countrycode: this.countryCode.replace('+', '').replace(/\s/g, ''),
          phone: this.phoneNumber.replace(/\s/g, ''),
          password: 'fakePassword',
          md5_password: md5(this.password).toString(),
        })
          .then(this.handleLoginResponse)
          .catch(error => {
            this.processing = false;
            nativeAlert(`发生错误，请检查你的账号密码是否正确\n${error}`);
          });
      } else {
        this.processing = this.validateEmail();
        if (!this.processing) return;
        loginWithEmail({
          email: this.email.replace(/\s/g, ''),
          password: 'fakePassword',
          md5_password: md5(this.password).toString(),
        })
          .then(this.handleLoginResponse)
          .catch(error => {
            this.processing = false;
            nativeAlert(`发生错误，请检查你的账号密码是否正确\n${error}`);
          });
      }
    },
    handleLoginResponse(data) {
      if (!data) {
        this.processing = false;
        return;
      }
      if (data.code === 200) {
        setCookies(data.cookie);
        this.updateData({ key: 'loginMode', value: 'account' });
        this.$store.dispatch('fetchUserProfile').then(() => {
          this.$store.dispatch('fetchLikedPlaylist').then(() => {
            this.$router.push({ path: '/library' });
          });
        });
      } else {
        this.processing = false;
        nativeAlert(data.msg ?? data.message ?? '账号或密码错误，请检查');
      }
    },
    getQrCodeKey() {
      clearInterval(this.qrCodeCheckInterval);
      this.qrCodeKey = '';
      this.qrCodeProvider = '';
      this.qrCodeSvg = '';
      this.qrCodeInformation = '正在生成网易云扫码登录二维码...';
      NProgress.start();
      return createQrLogin({ forceLogin: false })
        .then(result => {
          if (
            result.reuse_existing_cookie ||
            result.login_status === 'reused'
          ) {
            return this.handleNeteaseUrlLoginSuccess(result.member || result, {
              reused: true,
            });
          }

          this.qrCodeKey = result.qr_key || result.qrKey || '';
          this.qrCodeProvider =
            result.qr_provider || result.qrProvider || 'eapi';
          this.qrCodeSvg =
            result.qr_image ||
            result.qrImage ||
            this.buildQrImageUrl(result.qr_image_url || result.qrImageUrl);

          if (!this.qrCodeKey || !this.qrCodeSvg) {
            throw new Error('后端未返回可显示的扫码登录二维码');
          }

          this.qrCodeInformation = '打开网易云音乐 APP 扫码登录';
          this.checkQrCodeLogin();
        })
        .catch(error => {
          this.qrCodeInformation = `生成二维码失败：${error?.message || error}`;
          nativeAlert(this.qrCodeInformation);
        })
        .finally(() => {
          NProgress.done();
        });
    },
    buildQrImageUrl(path) {
      if (!path) return '';
      if (/^https?:\/\//i.test(path) || path.startsWith('data:')) return path;
      try {
        const settings = JSON.parse(localStorage.getItem('settings') || '{}');
        const serviceBase =
          settings.neteaseUrlServiceBaseUrl ||
          localStorage.getItem('neteaseUrlServiceBaseUrl') ||
          'http://127.0.0.1:51230';
        return `${serviceBase.replace(/\/+$/, '')}${path}`;
      } catch {
        return `http://127.0.0.1:51230${path}`;
      }
    },
    checkQrCodeLogin() {
      // 清除二维码检测
      clearInterval(this.qrCodeCheckInterval);
      this.qrCodeCheckInterval = setInterval(() => {
        if (this.qrCodeKey === '') return;
        checkQrLogin(
          {
            qrKey: this.qrCodeKey,
            qrProvider: this.qrCodeProvider,
          },
          {
            probeAccount: false,
            verifyParse: false,
          }
        )
          .then(result => {
            const status = result.login_status || result.status;
            const code = Number(result.code);
            if (status === 'expired' || code === 800) {
              clearInterval(this.qrCodeCheckInterval);
              this.qrCodeInformation = '二维码已过期，请重新扫码';
              return;
            }
            if (status === 'scanned' || code === 802) {
              this.qrCodeInformation =
                result.message || '扫描成功，请在手机上确认登录';
              return;
            }
            if (status === 'waiting' || code === 801) {
              this.qrCodeInformation =
                result.message || '打开网易云音乐 APP 扫码登录';
              return;
            }
            if (status === 'success' || code === 803 || result.logged_in) {
              clearInterval(this.qrCodeCheckInterval);
              this.qrCodeInformation =
                result.message || '登录成功，正在启用会员解析和下载...';
              this.handleNeteaseUrlLoginSuccess(result.member || result);
              return;
            }
            if (status === 'error' || code >= 400) {
              throw new Error(result.message || `登录状态异常 ${code}`);
            }
          })
          .catch(error => {
            clearInterval(this.qrCodeCheckInterval);
            this.qrCodeInformation = `扫码状态检查失败：${
              error?.message || error
            }`;
            nativeAlert(this.qrCodeInformation);
          });
      }, 1800);
    },
    normalizeNeteaseUrlProfile(result = {}) {
      return (
        result.profile ||
        result.account ||
        result.member?.account_probe?.profile ||
        result.account_probe?.profile ||
        result.data?.profile ||
        result.data?.account ||
        {}
      );
    },
    extractYesPlayCookie(result = {}) {
      return (
        result.yesplay_cookie ||
        result.yesPlayCookie ||
        result.member?.yesplay_cookie ||
        result.member?.yesPlayCookie ||
        result.data?.yesplay_cookie ||
        result.data?.yesPlayCookie ||
        ''
      );
    },
    syncYesPlayCookieFromNeteaseUrl(result = {}) {
      const cookie = this.extractYesPlayCookie(result);
      if (!cookie) return false;
      setCookies(cookie);
      return true;
    },
    commitNeteaseUrlAccountProfile(profile = {}) {
      setNeteaseUrlLoginState(profile);
      if (profile.userId) {
        this.updateData({ key: 'user', value: profile });
        this.updateData({ key: 'loginMode', value: 'account' });
        return true;
      }
      if (getCookie('MUSIC_U') !== undefined) {
        this.updateData({ key: 'loginMode', value: 'account' });
        return true;
      }
      this.updateData({ key: 'user', value: {} });
      this.updateData({ key: 'loginMode', value: null });
      this.updateData({ key: 'likedSongPlaylistID', value: undefined });
      return false;
    },
    finishNeteaseUrlLogin(options = {}) {
      if (!this.$store.state.data.user?.userId) {
        this.showPassiveNotification(
          options.reused ? '已复用 Cookie' : 'Cookie 已写入',
          '会员解析和下载已启用；暂未取得账号资料，音乐库会显示为不可用状态。'
        );
        this.leaveLoginPage('/library');
        return;
      }

      if (options.reused) {
        this.showPassiveNotification(
          '已复用 Cookie',
          'Cookie 失效前无需再次扫码，账号资料已同步。'
        );
      }

      this.$store
        .dispatch('fetchUserProfile')
        .catch(error => {
          nativeAlert(
            `登录成功，但同步用户资料失败：${error?.message || error}`
          );
        })
        .finally(() => {
          this.$store
            .dispatch('fetchLikedPlaylist')
            .catch(error => {
              nativeAlert(
                `登录成功，但同步喜欢歌单失败：${error?.message || error}`
              );
            })
            .finally(() => {
              this.leaveLoginPage('/library');
            });
        });
    },
    leaveLoginPage(fallback = '/downloads') {
      const redirect =
        typeof this.$route.query.redirect === 'string'
          ? this.$route.query.redirect
          : '';
      if (redirect && redirect !== this.$route.fullPath) {
        this.$router.replace(redirect);
        return;
      }
      this.$router.replace({ path: fallback });
    },
    handleNeteaseUrlLoginSuccess(result = {}, options = {}) {
      this.syncYesPlayCookieFromNeteaseUrl(result);
      const profile = this.normalizeNeteaseUrlProfile(result);
      this.commitNeteaseUrlAccountProfile(profile);

      getNeteaseUrlLoginStatus({ probeAccount: true })
        .then(status => {
          this.syncYesPlayCookieFromNeteaseUrl(status);
          const refreshedProfile = this.normalizeNeteaseUrlProfile(status);
          this.commitNeteaseUrlAccountProfile(refreshedProfile);
        })
        .catch(error => {
          nativeAlert(
            `登录已写入 Cookie，但账号状态确认失败：${error?.message || error}`
          );
        })
        .finally(() => {
          this.finishNeteaseUrlLogin(options);
        });
    },
    changeMode(mode) {
      this.mode = mode;
      if (mode === 'qrCode') {
        this.getQrCodeKey();
      } else {
        clearInterval(this.qrCodeCheckInterval);
      }
    },
  },
};
</script>

<style lang="scss" scoped>
.login {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  margin-top: 32px;
}

.login-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.title {
  font-size: 24px;
  font-weight: 700;
  margin-bottom: 48px;
  color: var(--color-text);
}

.section-1 {
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  img {
    height: 64px;
    margin: 20px;
    user-select: none;
  }
}

.section-2 {
  display: flex;
  align-items: center;
  flex-direction: column;
}

.input-box {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 16px;
  color: var(--color-text);

  .container {
    display: flex;
    align-items: center;
    height: 46px;
    background: var(--color-secondary-bg);
    border-radius: 8px;
    width: 300px;
  }

  .svg-icon {
    height: 18px;
    width: 18px;
    color: #aaaaaa;
    margin: {
      left: 12px;
      right: 6px;
    }
  }

  .inputs {
    display: flex;
    width: 85%;
  }

  input {
    font-size: 20px;
    border: none;
    background: transparent;
    width: 100%;
    font-weight: 600;
    margin-top: -1px;
    color: var(--color-text);
  }

  input::placeholder {
    color: var(--color-text);
    opacity: 0.38;
  }

  input#countryCode {
    flex: 3;
  }
  input#phoneNumber {
    flex: 12;
  }

  .active {
    background: var(--color-primary-bg);
    input,
    .svg-icon {
      color: var(--color-primary);
    }
  }
}

.confirm button {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 600;
  background-color: var(--color-primary-bg);
  color: var(--color-primary);
  border-radius: 8px;
  margin-top: 24px;
  transition: 0.2s;
  padding: 8px;
  width: 100%;
  width: 300px;
  &:hover {
    transform: scale(1.06);
  }
  &:active {
    transform: scale(0.94);
  }
}

.other-login {
  margin-top: 24px;
  font-size: 13px;
  color: var(--color-text);
  opacity: 0.68;
  a {
    padding: 0 8px;
  }
}

.notice {
  width: 300px;
  border-top: 1px solid rgba(128, 128, 128);
  margin-top: 48px;
  padding-top: 12px;
  font-size: 12px;
  color: var(--color-text);
  opacity: 0.48;
}

@keyframes loading {
  0% {
    opacity: 0.2;
  }
  20% {
    opacity: 1;
  }
  100% {
    opacity: 0.2;
  }
}

button.loading {
  height: 44px;
  cursor: unset;
  &:hover {
    transform: none;
  }
}
.loading span {
  width: 6px;
  height: 6px;
  background-color: var(--color-primary);
  border-radius: 50%;
  margin: 0 2px;
  animation: loading 1.4s infinite both;
}

.loading span:nth-child(2) {
  animation-delay: 0.2s;
}

.loading span:nth-child(3) {
  animation-delay: 0.4s;
}

.qr-code-container {
  background-color: var(--color-primary-bg);
  padding: 24px 24px 21px 24px;
  border-radius: 1.25rem;
  margin-bottom: 12px;
}
.qr-code-info {
  color: var(--color-text);
  text-align: center;
  margin-bottom: 28px;
}
</style>
