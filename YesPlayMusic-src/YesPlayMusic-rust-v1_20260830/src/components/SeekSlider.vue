<template>
  <el-slider
    :model-value="draft"
    :min="min"
    :max="max"
    :step="step"
    :show-tooltip="showTooltip"
    :format-tooltip="formatTooltip"
    @update:model-value="updateDraft"
    @change="commitDraft"
  />
</template>

<script>
import { ElSlider } from 'element-plus';

export default {
  name: 'SeekSlider',
  components: { ElSlider },
  props: {
    value: { type: Number, default: 0 },
    min: { type: Number, default: 0 },
    max: { type: Number, default: 1 },
    step: { type: Number, default: 1 },
    showTooltip: { type: Boolean, default: true },
    formatTooltip: { type: Function, default: undefined },
  },
  data() {
    return {
      draft: this.value,
      dragging: false,
    };
  },
  watch: {
    value(value) {
      if (!this.dragging) this.draft = value;
    },
    max() {
      this.dragging = false;
      this.draft = this.value;
    },
  },
  methods: {
    updateDraft(value) {
      this.draft = value;
      this.dragging = true;
    },
    commitDraft(value) {
      this.draft = value;
      this.dragging = false;
      this.$emit('change', value);
    },
  },
};
</script>
