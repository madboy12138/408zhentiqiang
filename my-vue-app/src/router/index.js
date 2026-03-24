import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import {
  clearPendingAuthRedirect,
  setPendingAuthRedirect
} from './authRedirect'

// 学习端路由入口。受保护页面统一经由路由守卫拦截，
// 未登录时记录目标地址、打开登录弹窗，并把用户送回公开的 practice 工作区。

const PracticeWorkspaceView = () => import('../views/PracticeWorkspaceView.vue')
const WrongBookWorkspaceView = () => import('../views/WrongBookWorkspaceView.vue')
const MockExamView = () => import('../views/MockExamView.vue')
const ExamSessionView = () => import('../views/ExamSessionView.vue')
const ExamResultView = () => import('../views/ExamResultView.vue')
const ExamReviewView = () => import('../views/ExamReviewView.vue')

const learningRoutes = [
  {
    path: '/',
    redirect: '/practice'
  },
  {
    path: '/practice',
    name: 'practice',
    component: PracticeWorkspaceView
  },
  {
    path: '/wrong-book',
    name: 'wrong-book',
    component: WrongBookWorkspaceView,
    meta: {
      requiresAuth: true
    }
  },
  {
    path: '/mock-exam',
    name: 'mock-exam',
    component: MockExamView,
    meta: {
      requiresAuth: true
    }
  },
  {
    path: '/mock-exam/session/:sessionId',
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
    path: '/mock-exam/result/:sessionId',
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
    path: '/mock-exam/review/:sessionId',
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

export const router = createRouter({
  history: createWebHistory(),
  routes: learningRoutes
})

router.beforeEach((to) => {
  if (!to.meta?.requiresAuth) return true

  const auth = useAuth()
  if (auth.isLoggedIn.value) {
    // 已登录访问受保护页时顺手清理旧的待回跳地址，避免后续误跳。
    clearPendingAuthRedirect()
    return true
  }

  // 路由守卫只负责拦截与记录目标地址，真正的登录后跳回由壳层消费处理。
  setPendingAuthRedirect(to.fullPath)
  auth.openLoginDialog()

  return {
    name: 'practice'
  }
})
