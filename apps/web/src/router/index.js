import { createRouter, createWebHistory } from 'vue-router'
import {
  buildExamSelectionLocation,
  isExamSelectionRoute,
  normalizeExamCode
} from './examRouteContext'
import { resolveExamSwitchSelectionTarget } from './examSwitchRouteContext'
import { buildMockExamLandingLocation } from './mockExamRouteContext'
import { isPracticeRoute, isSpecialPracticeExamEnabled } from './practiceRouteContext'

const LearningShellLayout = () => import('../layouts/LearningShellLayout.vue')
const ExamSelectionView = () => import('../views/ExamSelectionView.vue')
const PracticeWorkspaceView = () => import('../views/PracticeWorkspaceView.vue')
const WrongBookWorkspaceView = () => import('../views/WrongBookWorkspaceView.vue')
const WrongBookReviewView = () => import('../views/WrongBookReviewView.vue')
const MockExamView = () => import('../views/MockExamView.vue')
const ExamSessionView = () => import('../views/ExamSessionView.vue')
const ExamResultView = () => import('../views/ExamResultView.vue')
const ExamReviewView = () => import('../views/ExamReviewView.vue')
const AgentHomeView = () => import('../views/AgentHomeView.vue')
const AgentInlineView = () => import('../views/AgentInlineView.vue')
const AgentPracticeView = () => import('../views/AgentPracticeView.vue')
const AgentReviewView = () => import('../views/AgentReviewView.vue')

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
    path: '/agent',
    name: 'agent',
    component: AgentHomeView
  },
  {
    path: '/agent/practice/:threadId',
    name: 'agent-practice',
    component: AgentPracticeView,
    meta: {
      requiresAuth: true
    }
  },
  {
    path: '/agent/inline/:threadId',
    name: 'agent-inline',
    component: AgentInlineView,
    meta: {
      requiresAuth: true
    }
  },
  {
    path: '/agent/review/:threadId',
    name: 'agent-review',
    component: AgentReviewView,
    meta: {
      requiresAuth: true
    }
  },
  {
    path: '/',
    component: LearningShellLayout,
    children: [
      {
        path: 'practice',
        name: 'practice',
        component: PracticeWorkspaceView,
        meta: {
          requiresExam: true,
          workspaceMode: 'specialPractice',
          examContext: 'weak'
        }
      },
      {
        path: 'wrong-book',
        name: 'wrong-book',
        component: WrongBookWorkspaceView,
        meta: {
          requiresAuth: true,
          requiresExam: true,
          workspaceMode: 'wrongBook',
          examContext: 'weak'
        }
      },
      {
        path: 'wrong-book/review',
        name: 'wrong-book-review',
        component: WrongBookReviewView,
        meta: {
          requiresAuth: true,
          requiresExam: true,
          workspaceMode: 'wrongBook',
          examContext: 'strong'
        }
      },
      {
        path: 'mock-exam',
        name: 'mock-exam',
        component: MockExamView,
        meta: {
          requiresAuth: true,
          requiresExam: true,
          workspaceMode: 'mockExam',
          examContext: 'weak'
        }
      },
      {
        path: 'mock-exam/session/:sessionId',
        name: 'mock-exam-session',
        component: ExamSessionView,
        meta: {
          requiresAuth: true,
          requiresExam: true,
          workspaceMode: 'mockExam',
          examContext: 'strong'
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
          requiresExam: true,
          workspaceMode: 'mockExam',
          examContext: 'strong'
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
          requiresExam: true,
          workspaceMode: 'mockExam',
          examContext: 'strong'
        },
        props: (route) => ({
          sessionId: Number(route.params.sessionId || 0),
          scope: String(route.query.scope || 'reviewable'),
          backLabel:
            String(route.query.from || 'landing') === 'result'
              ? '返回考试结果'
              : '返回模考首页'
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
  const examCode = normalizeExamCode(to.query?.exam)
  if (!examCode) {
    return buildExamSelectionLocation(resolveExamSwitchSelectionTarget(to))
  }
  if (isPracticeRoute(to) && !isSpecialPracticeExamEnabled(examCode)) {
    return buildMockExamLandingLocation(0, examCode)
  }
  return true
})
