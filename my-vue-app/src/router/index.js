import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import { handleAdminAuthGuard } from './adminGuards'
import {
  clearPendingAuthRedirect,
  setPendingAuthRedirect
} from './authRedirect'

const LearningShellLayout = () => import('../layouts/LearningShellLayout.vue')
const AdminShellLayout = () => import('../layouts/AdminShellLayout.vue')
const AdminLoginView = () => import('../views/AdminLoginView.vue')
const PracticeWorkspaceView = () => import('../views/PracticeWorkspaceView.vue')
const WrongBookWorkspaceView = () => import('../views/WrongBookWorkspaceView.vue')
const MockExamView = () => import('../views/MockExamView.vue')
const ExamSessionView = () => import('../views/ExamSessionView.vue')
const ExamResultView = () => import('../views/ExamResultView.vue')
const ExamReviewView = () => import('../views/ExamReviewView.vue')
const AdminAuthoringView = () => import('../admin/AdminAuthoringApp.vue')
const AdminGuidesView = () => import('../admin/AdminGuideAuthoringApp.vue')
const AdminQuestionsView = () => import('../admin/AdminQuestionManager.vue')

const routes = [
  {
    path: '/',
    component: LearningShellLayout,
    children: [
      {
        path: '',
        redirect: '/practice'
      },
      {
        path: 'practice',
        name: 'practice',
        component: PracticeWorkspaceView
      },
      {
        path: 'wrong-book',
        name: 'wrong-book',
        component: WrongBookWorkspaceView,
        meta: {
          requiresAuth: true
        }
      },
      {
        path: 'mock-exam',
        name: 'mock-exam',
        component: MockExamView,
        meta: {
          requiresAuth: true
        }
      },
      {
        path: 'mock-exam/session/:sessionId',
        name: 'mock-exam-session',
        component: ExamSessionView,
        meta: {
          requiresAuth: true
        },
        props: (route) => ({
          sessionId: Number(route.params.sessionId || 0)
        })
      },
      {
        path: 'mock-exam/result/:sessionId',
        name: 'mock-exam-result',
        component: ExamResultView,
        meta: {
          requiresAuth: true
        },
        props: (route) => ({
          sessionId: Number(route.params.sessionId || 0)
        })
      },
      {
        path: 'mock-exam/review/:sessionId',
        name: 'mock-exam-review',
        component: ExamReviewView,
        meta: {
          requiresAuth: true
        },
        props: (route) => ({
          sessionId: Number(route.params.sessionId || 0),
          scope: String(route.query.scope || 'reviewable'),
          backLabel:
            String(route.query.from || 'landing') === 'result'
              ? '返回考试结果'
              : '返回整卷模拟首页'
        })
      }
    ]
  },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: AdminLoginView,
    meta: {
      guestOnlyAdmin: true
    }
  },
  {
    path: '/admin',
    component: AdminShellLayout,
    meta: {
      requiresAdminAuth: true
    },
    children: [
      {
        path: '',
        redirect: '/admin/authoring'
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
  history: createWebHistory(),
  routes
})

router.beforeEach((to) => {
  const adminNavigation = handleAdminAuthGuard(to)
  if (adminNavigation !== true) {
    return adminNavigation
  }

  if (!to.meta?.requiresAuth) return true

  const auth = useAuth()
  if (auth.isLoggedIn.value) {
    clearPendingAuthRedirect()
    return true
  }

  setPendingAuthRedirect(to.fullPath)
  auth.openLoginDialog()

  return {
    name: 'practice'
  }
})
