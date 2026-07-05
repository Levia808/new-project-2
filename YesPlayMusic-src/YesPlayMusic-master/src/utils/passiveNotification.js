import store from '@/store';

export function showPassiveNotification(title, body, duration = 4200) {
  const oldTimer = store.state.passiveNotification.timer;
  if (oldTimer) clearTimeout(oldTimer);

  const timer = setTimeout(() => {
    store.commit('updatePassiveNotification', {
      show: false,
      timer: null,
    });
  }, duration);

  store.commit('updatePassiveNotification', {
    show: true,
    title,
    body,
    timer,
  });
}

export function showLoginRequiredNotification() {
  showPassiveNotification(
    '\u767b\u5f55\u72b6\u6001\u9700\u8981\u5904\u7406',
    '\u8bf7\u5728\u8bbe\u7f6e\u7684\u8d26\u53f7\u9762\u677f\u4e2d\u68c0\u67e5 Cookie \u6216\u91cd\u65b0\u767b\u5f55'
  );
}
