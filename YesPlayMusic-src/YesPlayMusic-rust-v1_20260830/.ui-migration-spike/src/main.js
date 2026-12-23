import { createApp, configureCompat } from 'vue';
import ElementPlus from 'element-plus';
import 'element-plus/dist/index.css';
import App from './App.vue';

configureCompat({ MODE: 2 });

createApp(App).use(ElementPlus).mount('#app');
