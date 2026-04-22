import { createThreadState } from './agent/_baseThreadStore.js'

let agentInlineStore = null

export function useAgentInlineStore() {
  if (!agentInlineStore) {
    agentInlineStore = createThreadState()
  }
  return agentInlineStore
}
