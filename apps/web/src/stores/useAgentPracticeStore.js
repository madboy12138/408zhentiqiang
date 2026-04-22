import { createThreadState } from './agent/_baseThreadStore.js'

let agentPracticeStore = null

export function useAgentPracticeStore() {
  if (!agentPracticeStore) {
    agentPracticeStore = createThreadState()
  }
  return agentPracticeStore
}
