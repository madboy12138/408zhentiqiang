import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    include: ['tests/unit/**/*.spec.js'],
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./tests/unit/setup.js']
  }
})
