import { configureCompat, createApp } from 'vue';
import VueGtag from 'vue-gtag';
import 'element-plus/es/components/slider/style/css';
import App from './App.vue';
import router from './router';
import store from './store';
import { i18nPlugin } from '@/locale';
import SvgIcon from '@/components/SvgIcon';
import filters from '@/utils/filters';
import '@/assets/icons';
import './registerServiceWorker';
import { dailyTask } from '@/utils/common';
import '@/assets/css/global.scss';
import NProgress from 'nprogress';

configureCompat({ MODE: 2 });

window.resetApp = () => {
  localStorage.clear();
  indexedDB.deleteDatabase('yesplaymusic');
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

const app = createApp(App);
app.use(store);
app.use(router);
app.use(i18nPlugin);
app.use(
  VueGtag,
  {
    config: { id: 'G-KMJJCFZDKF' },
  },
  router
);
app.component('svg-icon', SvgIcon);
Object.entries(filters).forEach(([name, filter]) => app.filter(name, filter));

NProgress.configure({ showSpinner: false, trickleSpeed: 100 });
['start', 'done', 'inc', 'set'].forEach(method => {
  NProgress[method] = () => NProgress;
});
dailyTask();

app.mount('#app');
