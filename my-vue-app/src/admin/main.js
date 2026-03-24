import { createApp } from 'vue'
import '../style.css'
import AdminAppShell from './AdminAppShell.vue'

// 管理端与学习端复用同一套全局样式入口，但应用壳完全隔离，避免状态彼此污染。
createApp(AdminAppShell).mount('#app')
