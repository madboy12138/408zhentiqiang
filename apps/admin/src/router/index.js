import { createRouter, createWebHistory } from 'vue-router'
import { handleAdminAuthGuard } from './adminGuards'

const AdminShellLayout = () => import('../layouts/AdminShellLayout.vue')
const AdminLoginView = () => import('../views/AdminLoginView.vue')
const AdminAuthoringView = () => import('../admin/AdminAuthoringApp.vue')
const AdminGuidesView = () => import('../admin/AdminGuideAuthoringApp.vue')
const AdminQuestionsView = () => import('../admin/AdminQuestionManager.vue')

const routes = [
  {
    path: '/login',
    name: 'admin-login',
    component: AdminLoginView,
    meta: {
      guestOnlyAdmin: true
    }
  },
  {
    path: '/',
    component: AdminShellLayout,
    meta: {
      requiresAdminAuth: true
    },
    children: [
      {
        path: '',
        redirect: '/authoring'
      },
      {
        path: 'authoring',
        name: 'admin-authoring',
        component: AdminAuthoringView
      },
      {
        path: 'guides',
        name: 'admin-guides',
        component: AdminGuidesView
      },
      {
        path: 'questions',
        name: 'admin-questions',
        component: AdminQuestionsView
      }
    ]
  }
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

router.beforeEach((to) => handleAdminAuthGuard(to))
