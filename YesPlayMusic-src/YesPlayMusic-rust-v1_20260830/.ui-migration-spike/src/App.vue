<template>
  <main class="spike">
    <h1>Aria component compatibility</h1>
    <el-button type="primary" round @click="dialogOpen = true">
      Open dialog
    </el-button>
    <el-switch v-model="enabled" />
    <el-dialog v-model="dialogOpen" title="Playback controls" width="360px">
      <p>Vue compatibility build with Element Plus.</p>
    </el-dialog>
  </main>
</template>

<script>
export default {
  data() {
    return { dialogOpen: false, enabled: true };
  },
};
</script>

<style>
html,
body,
#app {
  min-height: 100%;
  margin: 0;
}

.spike {
  display: grid;
  min-height: 100vh;
  place-content: center;
  justify-items: start;
  gap: 16px;
  background: #17191d;
  color: #f5f6f8;
  font-family: system-ui, sans-serif;
}
</style>
