import { createThreadState } from './agent/_baseThreadStore.js'

let agentReviewStore = null

export function useAgentReviewStore() {
  if (!agentReviewStore) {
    agentReviewStore = createThreadState()
  }
  return agentReviewStore
}
