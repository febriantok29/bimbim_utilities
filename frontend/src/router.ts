import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: HomeView, meta: { title: 'Beranda' } },
    { path: '/tools/:key', name: 'tool', component: () => import('./views/ToolView.vue'), meta: { title: 'Tool' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('./views/NotFoundView.vue'), meta: { title: 'Tidak ditemukan' } },
  ],
  scrollBehavior: () => ({ top: 0 }),
})
