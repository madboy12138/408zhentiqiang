import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import {
  clearPendingAuthRedirect,
  setPendingAuthRedirect
} from './authRedirect'

const LearningShellLayout = () => import('../layouts/LearningShellLayout.vue')
const PracticeWorkspaceView = () => import('../views/PracticeWorkspaceView.vue')
const WrongBookWorkspaceView = () => import('../views/WrongBookWorkspaceView.vue')
const WrongBookReviewView = () => import('../views/WrongBookReviewView.vue')
const MockExamView = () => import('../views/MockExamView.vue')
const ExamSessionView = () => import('../views/ExamSessionView.vue')
const ExamResultView = () => import('../views/ExamResultView.vue')
const ExamReviewView = () => import('../views/ExamReviewView.vue')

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
        path: 'wrong-book/review',
        name: 'wrong-book-review',
        component: WrongBookReviewView,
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
              : '返回真题模考首页'
        })
      }
    ]
  }
]

export const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to) => {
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
