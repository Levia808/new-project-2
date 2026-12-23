import { desktop } from '@/electron/desktopBridge';
import Vue from 'vue';
import VueGtag from 'vue-gtag';
import App from './App.vue';
import router from './router';
import store from './store';
import i18n from '@/locale';
import '@/assets/icons';
import '@/utils/filters';
import './registerServiceWorker';
import { dailyTask } from '@/utils/common';
import { migrateLegacyAudioCache } from '@/utils/db';
import '@/assets/css/global.scss';
import NProgress from 'nprogress';

window.resetApp = () => {
  localStorage.clear();
  indexedDB.deleteDatabase('yesplaymusic');
  indexedDB.deleteDatabase('aria-audio-cache');
  document.cookie.split(';').forEach(function (c) {
    document.cookie = c
      .replace(/^ +/, '')
      .replace(/=.*/, '=;expires=' + new Date().toUTCString() + ';path=/');
  });
  return '已重置应用，请刷新页面（按Ctrl/Command + R）';
};
console.log(
  '如出现问题，可尝试在本页输入 %cresetApp()%c 然后按回车重置应用。',
  'background: #eaeffd;color:#335eea;padding: 4px 6px;border-radius:3px;',
  'background:unset;color:unset;'
);

function removeStrayRenderedBundleText() {
  if (!document.body) return;

  const rawBundleMarkers = [
    'YesPlayMusic.vue-slider-dot',
    '.vue-slider-dot{position:absolute',
  ];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const nodesToRemove = [];
  let node = walker.nextNode();

  while (node) {
    const value = node.nodeValue || '';
    const parent = node.parentElement;
    if (
      parent &&
      !parent.closest('#app') &&
      rawBundleMarkers.some(marker => value.includes(marker))
    ) {
      nodesToRemove.push(node);
    }
    node = walker.nextNode();
  }

  nodesToRemove.forEach(textNode => {
    if (textNode.parentNode) {
      textNode.parentNode.removeChild(textNode);
    }
  });
}

removeStrayRenderedBundleText();
window.addEventListener('DOMContentLoaded', removeStrayRenderedBundleText);
window.setTimeout(removeStrayRenderedBundleText, 0);

Vue.use(
  VueGtag,
  {
    config: { id: 'G-KMJJCFZDKF' },
  },
  router
);
Vue.config.productionTip = false;

NProgress.configure({ showSpinner: false, trickleSpeed: 100 });
['start', 'done', 'inc', 'set'].forEach(method => {
  NProgress[method] = () => NProgress;
});
dailyTask();

const renderer = new Vue({
  i18n,
  store,
  router,
  render: h => h(App),
}).$mount('#app');

if (process.env.IS_ELECTRON) {
  router.onReady(() => {
    renderer.$nextTick(() => desktop?.uiMounted());
  });
}

if (process.env.IS_ELECTRON === true) {
  const migrateIdleCache = () => {
    migrateLegacyAudioCache()
      .then(result => {
        if (result && (result.copied || result.alreadyPresent || result.oversized)) {
          console.info('Legacy audio cache migration:', {
            copied: result.copied,
            alreadyPresent: result.alreadyPresent,
            oversized: result.oversized,
            skipped: result.skipped,
            complete: result.complete,
          });
        }
      })
      .catch(error => console.warn('Legacy audio cache migration failed:', error.name));
  };

  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(migrateIdleCache, { timeout: 10000 });
  } else {
    window.setTimeout(migrateIdleCache, 3000);
  }
}
