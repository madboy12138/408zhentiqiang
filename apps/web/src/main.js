import { createApp } from 'vue'
import './style.css'
import './styles/motion.css'
import './styles/learning-theme.css'
import App from './App.vue'
import { router } from './router'

// 学习端入口保持极薄，只负责挂载根组件与路由，业务初始化都放到应用壳内部完成。
createApp(App).use(router).mount('#app')
