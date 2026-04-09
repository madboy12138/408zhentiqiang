import { createRouter, createWebHistory } from 'vue-router'
import { handleAdminAuthGuard } from './adminGuards'
import {
  ADMIN_AUTHORING_PATH,
  ADMIN_AUTHORING_ROUTE_NAME,
  ADMIN_GUIDES_PATH,
  ADMIN_GUIDES_ROUTE_NAME,
  ADMIN_LOGIN_PATH,
  ADMIN_LOGIN_ROUTE_NAME,
  ADMIN_NOT_FOUND_ROUTE_NAME
} from './adminRoutePaths'

const AdminShellLayout = () => import('../layouts/AdminShellLayout.vue')
const AdminLoginView = () => import('../views/AdminLoginView.vue')
const AdminAuthoringView = () => import('../admin/AdminAuthoringApp.vue')
const AdminGuidesView = () => import('../admin/AdminGuideAuthoringApp.vue')
const AdminNotFoundView = () => import('../views/AdminNotFoundView.vue')

const routes = [
  {
    path: ADMIN_LOGIN_PATH,
    name: ADMIN_LOGIN_ROUTE_NAME,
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
        redirect: ADMIN_AUTHORING_PATH
      },
      {
        path: ADMIN_AUTHORING_PATH.slice(1),
        name: ADMIN_AUTHORING_ROUTE_NAME,
        component: AdminAuthoringView
      },
      {
        path: ADMIN_GUIDES_PATH.slice(1),
        name: ADMIN_GUIDES_ROUTE_NAME,
        component: AdminGuidesView
      },
      {
        path: ':pathMatch(.*)*',
        name: ADMIN_NOT_FOUND_ROUTE_NAME,
        component: AdminNotFoundView
      }
    ]
  }
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

router.beforeEach((to) => handleAdminAuthGuard(to))
