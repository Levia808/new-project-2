<template>
  <div v-if="totalPages > 1" class="tabs" role="navigation" aria-label="分页">
    <div v-for="page in visiblePages" :key="page" class="tab-group">
      <input
        :id="`${idPrefix}-${page}`"
        :checked="page === value"
        :name="idPrefix"
        :value="page"
        type="radio"
        @change="$emit('input', page)"
      />
      <label :for="`${idPrefix}-${page}`">
        <span>{{ page }}</span>
      </label>
    </div>
    <div v-if="showEllipsis" class="tab-group ellipsis" aria-hidden="true">
      <span>...</span>
    </div>
  </div>
</template>

<script>
export default {
  name: 'PageTabs',
  props: {
    value: {
      type: Number,
      required: true,
    },
    totalPages: {
      type: Number,
      required: true,
    },
    idPrefix: {
      type: String,
      default: 'page-tab',
    },
    maxVisiblePages: {
      type: Number,
      default: 5,
    },
    showOverflow: {
      type: Boolean,
      default: false,
    },
  },
  computed: {
    visiblePages() {
      const pageCount = Math.min(this.totalPages, this.maxVisiblePages);
      const halfWindow = Math.floor(pageCount / 2);
      const lastStart = Math.max(1, this.totalPages - pageCount + 1);
      const start = Math.min(Math.max(1, this.value - halfWindow), lastStart);
      return Array.from({ length: pageCount }, (_, index) => start + index);
    },
    showEllipsis() {
      const pages = this.visiblePages;
      const lastVisiblePage = pages[pages.length - 1] || 0;
      return this.showOverflow || lastVisiblePage < this.totalPages;
    },
  },
};
</script>

<style lang="scss" scoped>
.tabs {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-top: 32px;
  padding-bottom: 24px;
}

.tab-group {
  input {
    appearance: none;
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }

  label {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    line-height: 1;
    border: 1px solid var(--color-border-hairline);
    border-radius: var(--radius-md, 12px);
    cursor: pointer;
    font-size: 13px;
    font-weight: 640;
    position: relative;
    background-color: var(--color-surface);
    color: var(--color-secondary);
    transition: background var(--motion-dur-hover, 130ms) ease,
      color var(--motion-dur-hover, 130ms) ease,
      border-color var(--motion-dur-hover, 130ms) ease,
      transform var(--motion-dur-hover, 130ms) ease;
  }

  label:hover {
    border-color: var(--color-border-subtle);
    background-color: var(--color-surface-subtle);
    color: var(--color-text);
  }

  input:focus-visible + label {
    border-color: var(--color-primary);
    box-shadow: 0 0 0 3px var(--color-primary-bg);
  }

  input:checked + label {
    border-color: var(--color-primary);
    background-color: var(--color-primary);
    color: #ffffff;
    box-shadow: var(--shadow-xs);
  }
}

.ellipsis {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 40px;
  color: var(--color-secondary);
  font-size: 16px;
  font-weight: 600;
  user-select: none;
}
</style>
