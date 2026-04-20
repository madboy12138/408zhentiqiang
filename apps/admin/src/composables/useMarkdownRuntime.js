import { createMarkdownRuntime } from '@zhentiqiang/frontend-shared/markdown/runtime'

export function useMarkdownRuntime() {
  return createMarkdownRuntime({
    loadKatexStyle: () => import('katex/dist/katex.min.css'),
    loadRenderer: () => import('../utils/markdownRenderer')
  })
}
