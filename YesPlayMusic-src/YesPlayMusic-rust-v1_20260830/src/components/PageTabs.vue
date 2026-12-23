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
    width: 48px;
    height: 48px;
    line-height: 1.6;
    border: 1px solid rgba(255, 255, 255, 0.34);
    border-radius: 12px;
    cursor: pointer;
    font-weight: 700;
    position: relative;
    background-color: transparent;
    color: var(--color-text);
    transition: all 0.48s cubic-bezier(0.23, 1, 0.32, 1);
  }

  label::after {
    content: '';
    position: absolute;
    bottom: -32px;
    left: 50%;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background-color: #ffffff;
    transform: translateX(-50%);
    transform-origin: 0 0;
    scale: 0;
    opacity: 0;
    z-index: -1;
    transition: all 0.48s 0.2s cubic-bezier(0.23, 1, 0.32, 1);
  }

  label::before {
    content: '';
    position: absolute;
    top: -24px;
    left: 50%;
    width: 48px;
    height: 48px;
    border-radius: 12px;
    background-color: #ffffff;
    transform: translate(-50%, -50%);
    z-index: -1;
    opacity: 0;
    scale: 0;
    transform-origin: 0 0;
    transition: all 0.48s cubic-bezier(0.23, 1, 0.32, 1);
  }

  label:hover {
    border-color: #ffffff;
    color: #ffffff;
  }

  input:focus-visible + label {
    border-color: #ffffff;
    box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.18);
  }

  input:checked + label {
    border-color: transparent;
    color: #0b0d10;
    scale: 1.1;
  }

  input:checked + label::after {
    bottom: -16px;
    opacity: 1;
    scale: 1;
    box-shadow: 0rem 6px 13px rgba(255, 255, 255, 0.1),
      0rem 24px 24px rgba(255, 255, 255, 0.09),
      0rem 55px 33px rgba(255, 255, 255, 0.05),
      0rem 97px 39px rgba(255, 255, 255, 0.01),
      0rem 152px 43px rgba(255, 255, 255, 0);
  }

  input:checked + label::before {
    opacity: 1;
    scale: 1;
    top: 50%;
    box-shadow: 0rem 6px 13px rgba(255, 255, 255, 0.1),
      0rem 24px 24px rgba(255, 255, 255, 0.09),
      0rem 55px 33px rgba(255, 255, 255, 0.05),
      0rem 97px 39px rgba(255, 255, 255, 0.01),
      0rem 152px 43px rgba(255, 255, 255, 0);
  }
}

.ellipsis {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  color: var(--color-text);
  font-size: 20px;
  font-weight: 700;
  opacity: 0.58;
  user-select: none;
}
</style>
