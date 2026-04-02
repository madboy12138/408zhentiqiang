import { afterEach, vi } from 'vitest'

function createMemoryStorage() {
  const state = new Map()
  return {
    clear() {
      state.clear()
    },
    getItem(key) {
      return state.has(key) ? state.get(key) : null
    },
    key(index) {
      return Array.from(state.keys())[index] || null
    },
    removeItem(key) {
      state.delete(String(key))
    },
    setItem(key, value) {
      state.set(String(key), String(value))
    },
    get length() {
      return state.size
    }
  }
}

Object.defineProperty(globalThis, 'localStorage', {
  configurable: true,
  enumerable: true,
  writable: true,
  value: createMemoryStorage()
})

Object.defineProperty(globalThis, 'sessionStorage', {
  configurable: true,
  enumerable: true,
  writable: true,
  value: createMemoryStorage()
})

afterEach(() => {
  if (globalThis.localStorage?.clear) {
    globalThis.localStorage.clear()
  }
  if (globalThis.sessionStorage?.clear) {
    globalThis.sessionStorage.clear()
  }
  vi.restoreAllMocks()
  vi.clearAllMocks()
})
