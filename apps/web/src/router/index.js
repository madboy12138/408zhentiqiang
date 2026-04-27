import { createRouter, createWebHistory } from 'vue-router'

const DEFAULT_AGENT_EXAM = '408'

const AgentHomeView = () => import('../views/AgentHomeView.vue')
const AgentInlineView = () => import('../views/AgentInlineView.vue')
const AgentPracticeView = () => import('../views/AgentPracticeView.vue')
const AgentReviewView = () => import('../views/AgentReviewView.vue')

function withDefaultAgentExam(to) {
  const exam = String(to?.query?.exam || '').trim()
  if (exam) return true
  return {
    name: to.name || 'agent',
    params: to.params,
    query: {
      ...to.query,
      exam: DEFAULT_AGENT_EXAM
    },
    replace: true
  }
}

const routes = [
  {
    path: '/',
    name: 'agent-root',
    redirect: {
      name: 'agent',
      query: { exam: DEFAULT_AGENT_EXAM }
    }
  },
  {
    path: '/agent',
    name: 'agent',
    component: AgentHomeView,
    beforeEnter: withDefaultAgentExam
  },
  {
    path: '/agent/practice/:threadId',
    name: 'agent-practice',
    component: AgentPracticeView,
    meta: {
      requiresAuth: true
    },
    beforeEnter: withDefaultAgentExam
  },
  {
    path: '/agent/inline/:threadId',
    name: 'agent-inline',
    component: AgentInlineView,
    meta: {
      requiresAuth: true
    },
    beforeEnter: withDefaultAgentExam
  },
  {
    path: '/agent/review/:threadId',
    name: 'agent-review',
    component: AgentReviewView,
    meta: {
      requiresAuth: true
    },
    beforeEnter: withDefaultAgentExam
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: {
      name: 'agent',
      query: { exam: DEFAULT_AGENT_EXAM }
    }
  }
]

export const router = createRouter({
  history: createWebHistory(),
  routes
})
