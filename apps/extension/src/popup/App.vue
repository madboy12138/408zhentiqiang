<script setup lang="ts">
import { ref, onMounted } from "vue";

const token = ref<string>("");
const status = ref<string>("未登录");

onMounted(async () => {
  const { access_token } = await chrome.storage.local.get("access_token");
  if (access_token) {
    token.value = access_token;
    status.value = "已登录";
  }
});

async function saveToken() {
  await chrome.storage.local.set({ access_token: token.value });
  status.value = "已保存";
}

async function clearToken() {
  await chrome.storage.local.remove("access_token");
  token.value = "";
  status.value = "已清除";
}
</script>

<template>
  <div>
    <h3 style="margin: 0 0 12px">kaoyanAgent</h3>
    <label style="display: block; font-size: 12px; margin-bottom: 4px">Access Token</label>
    <input v-model="token" style="width: 100%; padding: 6px; font-family: monospace" />
    <div style="display: flex; gap: 8px; margin-top: 8px">
      <button @click="saveToken">保存</button>
      <button @click="clearToken">清除</button>
    </div>
    <p style="margin-top: 12px; font-size: 12px; color: #666">状态：{{ status }}</p>
  </div>
</template>
