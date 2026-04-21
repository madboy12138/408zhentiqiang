<script setup lang="ts">
import { ref } from "vue";

const apiBase = import.meta.env.VITE_AGENT_API_BASE ?? "http://localhost:8100";
const health = ref<string>("未检测");

async function checkHealth() {
  try {
    const resp = await fetch(`${apiBase}/api/v1/healthz`);
    const data = await resp.json();
    health.value = `${data.status} (${data.service})`;
  } catch (e) {
    health.value = `失败：${(e as Error).message}`;
  }
}
</script>

<template>
  <main class="container">
    <h1>kaoyanAgent</h1>
    <p>MVP 脚手架 · Tauri + Vue 3.5</p>
    <button @click="checkHealth">检测 agent 后端</button>
    <p>状态：{{ health }}</p>
  </main>
</template>

<style scoped>
.container {
  max-width: 720px;
  margin: 0 auto;
  padding: 2rem;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
}
button {
  padding: 0.5rem 1rem;
  cursor: pointer;
}
</style>
