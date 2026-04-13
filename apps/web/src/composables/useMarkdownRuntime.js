import { createMarkdownRuntime } from '@408zhentiqiang/frontend-shared/markdown/runtime'

export function useMarkdownRuntime() {
  return createMarkdownRuntime({
    loadKatexStyle: () => import('katex/dist/katex.min.css'),
    loadRenderer: () => import('../utils/markdownRenderer')
  })
}
