import { createRouter, createWebHistory } from 'vue-router'
import {
  buildExamSelectionLocation,
  isExamSelectionRoute,
  normalizeExamCode
} from './examRouteContext'
import { buildMockExamLandingLocation } from './mockExamRouteContext'

const LearningShellLayout = () => import('../layouts/LearningShellLayout.vue')
const ExamSelectionView = () => import('../views/ExamSelectionView.vue')
const WrongBookWorkspaceView = () => import('../views/WrongBookWorkspaceView.vue')
const WrongBookReviewView = () => import('../views/WrongBookReviewView.vue')
const MockExamView = () => import('../views/MockExamView.vue')
const ExamSessionView = () => import('../views/ExamSessionView.vue')
const ExamResultView = () => import('../views/ExamResultView.vue')
const ExamReviewView = () => import('../views/ExamReviewView.vue')

function redirectLegacyPracticeRoute(to) {
  const examCode = normalizeExamCode(to.query?.exam)
  if (!examCode) {
    return buildExamSelectionLocation('/mock-exam')
  }
  return buildMockExamLandingLocation(0, examCode)
}

const routes = [
  {
    path: '/',
    name: 'welcome',
    component: ExamSelectionView
  },
  {
    path: '/exam-select',
    name: 'exam-select',
    component: ExamSelectionView
  },
  {
    path: '/',
    component: LearningShellLayout,
    children: [
      {
        path: 'practice',
        redirect: redirectLegacyPracticeRoute
      },
      {
        path: 'wrong-book',
        name: 'wrong-book',
        component: WrongBookWorkspaceView,
        meta: {
          requiresAuth: true,
          requiresExam: true
        }
      },
      {
        path: 'wrong-book/review',
        name: 'wrong-book-review',
        component: WrongBookReviewView,
        meta: {
          requiresAuth: true,
          requiresExam: true
        }
      },
      {
        path: 'mock-exam',
        name: 'mock-exam',
        component: MockExamView,
        meta: {
          requiresAuth: true,
          requiresExam: true
        }
      },
      {
        path: 'mock-exam/session/:sessionId',
        name: 'mock-exam-session',
        component: ExamSessionView,
        meta: {
          requiresAuth: true,
          requiresExam: true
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
          requiresAuth: true,
          requiresExam: true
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
          requiresAuth: true,
          requiresExam: true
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
  if (isExamSelectionRoute(to)) return true
  if (!to.matched.some((record) => record.meta?.requiresExam)) return true
  if (normalizeExamCode(to.query?.exam)) return true
  return buildExamSelectionLocation(to)
})
