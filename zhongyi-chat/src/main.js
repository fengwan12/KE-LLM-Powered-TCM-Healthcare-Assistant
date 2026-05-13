import { createApp } from 'vue'
import App from './App.vue'
import axios from 'axios'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'

const app = createApp(App)
// 配置 axios 全局实例（统一接口地址）
app.config.globalProperties.$axios = axios.create({
  baseURL: 'http://127.0.0.1:8000',  // 后端接口基础地址
  timeout: 30000  // 超时时间（30秒，适配模型调用）
})
app.use(ElementPlus)
app.mount('#app')