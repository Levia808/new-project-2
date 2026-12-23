let pending = 0;

function emit(name) {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(name));
}

export function startGlobalLoading() {
  pending += 1;
  emit('app-loading-start');
}

export function endGlobalLoading() {
  pending = Math.max(0, pending - 1);
  emit('app-loading-end');
}

export function trackGlobalLoading(promise) {
  startGlobalLoading();
  return Promise.resolve(promise).finally(endGlobalLoading);
}

export function resetGlobalLoading() {
  while (pending > 0) {
    pending -= 1;
    emit('app-loading-end');
  }
}
