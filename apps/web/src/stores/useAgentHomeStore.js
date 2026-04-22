import { createThreadState } from './agent/_baseThreadStore.js'

let agentHomeStore = null

export function useAgentHomeStore() {
  if (!agentHomeStore) {
    agentHomeStore = createThreadState()
  }
  return agentHomeStore
}
