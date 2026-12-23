<template>
  <button :style="buttonStyle" :class="color">
    <svg-icon
      v-if="iconClass !== null"
      :icon-class="iconClass"
      :style="{ marginRight: iconButton ? '0px' : '8px' }"
    />
    <slot></slot>
  </button>
</template>

<script>
export default {
  name: 'ButtonTwoTone',
  props: {
    iconClass: {
      type: String,
      default: null,
    },
    iconButton: {
      type: Boolean,
      default: false,
    },
    horizontalPadding: {
      type: Number,
      default: 16,
    },
    color: {
      type: String,
      default: 'blue',
    },
    backgroundColor: {
      type: String,
      default: '',
    },
    textColor: {
      type: String,
      default: '',
    },
    shape: {
      type: String,
      default: 'square',
    },
  },
  computed: {
    buttonStyle() {
      let styles = {
        borderRadius: this.shape === 'round' ? '50%' : '8px',
        padding: `8px ${this.horizontalPadding}px`,
        // height: "38px",
        width: this.shape === 'round' ? '38px' : 'auto',
      };
      if (this.backgroundColor !== '')
        styles.backgroundColor = this.backgroundColor;
      if (this.textColor !== '') styles.color = this.textColor;
      return styles;
    },
  },
};
</script>

<style lang="scss" scoped>
button {
  height: 38px;
  min-width: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  line-height: 1;
  font-weight: 620;
  background-color: var(--color-primary);
  color: #ffffff;
  margin-right: 10px;
  border-radius: var(--radius-pill, 999px);
  transition: transform var(--motion-dur-hover, 130ms) ease,
    background var(--motion-dur-hover, 130ms) ease,
    opacity var(--motion-dur-hover, 130ms) ease;
  user-select: none;
  .svg-icon {
    width: 15px;
    height: 15px;
  }
  &:hover {
    background-color: var(--color-primary-hover);
  }
  &:active {
    transform: scale(0.96);
  }
}
button.grey {
  background-color: var(--color-surface-subtle);
  color: var(--color-text);
  border: 1px solid var(--color-border-hairline);
  &:hover {
    background-color: var(--color-surface-hover);
  }
}
button.transparent {
  background-color: transparent;
  color: var(--color-text);
}
</style>
