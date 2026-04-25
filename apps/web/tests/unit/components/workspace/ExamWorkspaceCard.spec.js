import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import ExamWorkspaceCard from '../../../../src/components/workspace/ExamWorkspaceCard.vue'
import { buildWorkspaceDisplayCard } from '../../../../src/utils/examWorkspaceVisuals'

function mountComponent(props = {}) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(ExamWorkspaceCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('ExamWorkspaceCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders exam workspace metadata and illustration', () => {
    const wrapper = mountComponent({
      card: buildWorkspaceDisplayCard('408'),
      showFavorite: true,
      favoritePressed: true,
      favoriteLabel: '已收藏',
      primaryLabel: '进入'
    })

    expect(wrapper.host.textContent).toContain('408 计科')
    expect(wrapper.host.textContent).toContain('计算机学科专业基础')
    expect(wrapper.host.textContent).toContain('专业课')
    expect(wrapper.host.querySelector('.exam-workspace-illustration')).not.toBeNull()
    expect(wrapper.host.querySelector('.favorite-toggle')?.getAttribute('aria-pressed')).toBe('true')
    wrapper.unmount()
  })

  it('emits primary and favorite actions with the exam code', async () => {
    const primary = vi.fn()
    const favorite = vi.fn()
    const wrapper = mountComponent({
      card: buildWorkspaceDisplayCard('396'),
      showFavorite: true,
      onPrimary: primary,
      onFavorite: favorite
    })

    wrapper.host.querySelector('.enter-exam-button').click()
    wrapper.host.querySelector('.favorite-toggle').click()
    await nextTick()

    expect(primary).toHaveBeenCalledWith('396')
    expect(favorite).toHaveBeenCalledWith('396')
    wrapper.unmount()
  })

  it('renders a lightweight empty state when no card is provided', () => {
    const wrapper = mountComponent({
      card: null,
      variant: 'context',
      primaryLabel: '选择考试'
    })

    expect(wrapper.host.textContent).toContain('选择考试科目')
    expect(wrapper.host.textContent).toContain('选择考试')
    expect(wrapper.host.querySelector('.exam-workspace-illustration')).toBeNull()
    wrapper.unmount()
  })

  it('hides the primary button when showPrimary is false', () => {
    const wrapper = mountComponent({
      card: buildWorkspaceDisplayCard('408'),
      variant: 'compact',
      showPrimary: false
    })

    expect(wrapper.host.querySelector('.enter-exam-button')).toBeNull()
    expect(wrapper.host.querySelector('.workspace-card-actions')).toBeNull()
    wrapper.unmount()
  })

  it('keeps the actions row when only favorite is enabled without primary', () => {
    const wrapper = mountComponent({
      card: buildWorkspaceDisplayCard('408'),
      variant: 'compact',
      showPrimary: false,
      showFavorite: true
    })

    expect(wrapper.host.querySelector('.enter-exam-button')).toBeNull()
    expect(wrapper.host.querySelector('.favorite-toggle')).not.toBeNull()
    wrapper.unmount()
  })
})
