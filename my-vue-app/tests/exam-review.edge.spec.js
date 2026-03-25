import { expect, test } from '@playwright/test'
import {
  BACKEND_BASE_URL,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  fetchJson,
  getAccessToken,
  getChoiceFixture,
  getSubjectiveFixture,
  registerAccount
} from './helpers/userSession'

function findWrongOption(question) {
  const correctAnswer = String(question.answer || '').toUpperCase()
  return (
    Array.isArray(question.options) &&
    question.options.find((item) => String(item?.key || '').toUpperCase() !== correctAnswer)
  )
}

function stripMarkdownText(value) {
  return String(value || '')
    .replace(/!\[[^\]]*]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)]\([^)]*\)/g, '$1')
    .replace(/[`*_>#~-]/g, ' ')
    .replace(/\$+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

async function getCompactChoiceFixture(request) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  for (const year of years) {
    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const question = items.find((item) => {
      if (item?.type !== 'choice' || !Array.isArray(item?.options) || item.options.length < 2 || item.options.length > 4) {
        return false
      }
      return item.options.every((option) => stripMarkdownText(option?.text).length > 0 && stripMarkdownText(option?.text).length <= 18)
    })

    if (question) {
      return { year, question }
    }
  }

  return await getChoiceFixture(request)
}

async function openExamReview(page, request, options = {}) {
  if (options.viewport) {
    await page.setViewportSize(options.viewport)
  }

  const credentials = createCredentials(options.accountPrefix || 'edge_exam_review_user', options.nicknamePrefix || '复盘测试员')
  const loadFixture = options.fixtureLoader || getChoiceFixture
  const { year, question } = await loadFixture(request)
  const wrongOption = findWrongOption(question)

  expect(wrongOption).toBeTruthy()

  await page.goto('/')
  await page.getByRole('button', { name: '登录' }).click()
  await registerAccount(page, credentials)

  await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
  const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年模考`, exact: true })
  if (!(await startButton.isVisible().catch(() => false))) {
    await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
  }
  await startButton.click()
  await expect(page.locator('.exam-shell')).toBeVisible()

  await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
  await page.getByRole('button', { name: new RegExp(`^${String(wrongOption?.key || '').toUpperCase()}`) }).click()
  await expect(page.locator('.save-status')).toContainText('已自动保存')

  await page.getByRole('button', { name: '交卷' }).click()
  await page.getByRole('button', { name: '确认交卷' }).click()
  await expect(page.locator('.exam-result-view')).toBeVisible()
  await page.getByRole('button', { name: options.reviewEntryButtonName || '仅查看错题解析' }).click()
  await expect(page.locator('.exam-review-view')).toBeVisible()

  const token = await getAccessToken(page)
  expect(token).toBeTruthy()

  return {
    credentials,
    token,
    question
  }
}

test.describe.serial('Edge 考后复盘', () => {
  test('交卷后可以进入考试复盘并加入错题本', async ({ page, request }) => {
    const { credentials, token, question } = await openExamReview(page, request)

    const wrongBookBefore = await fetchAuthedJson(request, token, '/api/v1/wrong-book')
    expect(Array.isArray(wrongBookBefore?.items)).toBeTruthy()
    expect(wrongBookBefore.items.some((item) => item.questionUid === question.questionUid)).toBeFalsy()

    await expect(page.getByRole('button', { name: '返回考试结果' })).toBeVisible()
    await expect(page.locator('.review-list-item').first()).toContainText(`第 ${question.questionId} 题`)
    await expect(page.locator('.review-list-item.active .review-item-status')).toContainText('错误')
    await expect(page.locator('.review-list-item.active .result-dot.wrong')).toBeVisible()
    const reviewListStyle = await page.locator('.review-list').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        overflowY: style.overflowY,
        height: style.height,
        position: style.position
      }
    })
    expect(['auto', 'scroll']).toContain(reviewListStyle.overflowY)
    expect(reviewListStyle.height).not.toBe('auto')
    expect(['static', 'relative', 'sticky']).toContain(reviewListStyle.position)
    const workspaceMetrics = await page.locator('.review-workspace').evaluate((node) => {
      const style = window.getComputedStyle(node)
      const rect = node.getBoundingClientRect()
      return {
        position: style.position,
        height: style.height,
        viewportHeight: window.innerHeight,
        boxHeight: Math.round(rect.height)
      }
    })
    expect(['static', 'relative']).toContain(workspaceMetrics.position)
    expect(workspaceMetrics.height).not.toBe('auto')
    expect(workspaceMetrics.boxHeight).toBeGreaterThan(0)
    const staticSectionMetrics = await page.locator('.workspace-static').evaluate((node) => {
      const style = window.getComputedStyle(node)
      const stemBlock = node.querySelector('.stem-block')
      const optionsBlock = node.querySelector('.options-block')
      return {
        overflowY: style.overflowY,
        stemBottom: stemBlock ? Math.round(stemBlock.getBoundingClientRect().bottom) : 0,
        optionsBottom: optionsBlock ? Math.round(optionsBlock.getBoundingClientRect().bottom) : 0,
        sectionBottom: Math.round(node.getBoundingClientRect().bottom)
      }
    })
    expect(['visible', 'clip']).toContain(staticSectionMetrics.overflowY)
    expect(staticSectionMetrics.optionsBottom).toBeLessThanOrEqual(staticSectionMetrics.sectionBottom + 2)
    const stemScrollStyle = await page.locator('.stem-block').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        overflowY: style.overflowY,
        clientHeight: node.clientHeight,
        scrollHeight: node.scrollHeight
      }
    })
    expect(['visible', 'clip']).toContain(stemScrollStyle.overflowY)
    expect(stemScrollStyle.scrollHeight).toBeGreaterThanOrEqual(stemScrollStyle.clientHeight)

    const analysisScrollStyle = await page.locator('.analysis-scroll').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        overflowY: style.overflowY,
        clientHeight: node.clientHeight,
        scrollHeight: node.scrollHeight
      }
    })
    expect(['visible', 'clip', 'auto', 'scroll']).toContain(analysisScrollStyle.overflowY)
    expect(analysisScrollStyle.scrollHeight).toBeGreaterThanOrEqual(analysisScrollStyle.clientHeight)
    if (['auto', 'scroll'].includes(analysisScrollStyle.overflowY) && analysisScrollStyle.scrollHeight > analysisScrollStyle.clientHeight) {
      const scrollBefore = await page.locator('.analysis-scroll').evaluate((node) => Math.round(node.scrollTop))
      await page.locator('.analysis-scroll').evaluate((node) => {
        node.scrollTop = node.scrollHeight
      })
      const scrollAfter = await page.locator('.analysis-scroll').evaluate((node) => Math.round(node.scrollTop))
      expect(scrollAfter).toBeGreaterThan(scrollBefore)
    }
    const reviewBlockHeights = await page.locator('.review-workspace .review-block').evaluateAll((nodes) =>
      nodes.map((node) => Math.round(node.getBoundingClientRect().height))
    )
    expect(new Set(reviewBlockHeights).size).toBeGreaterThan(1)
    const optionMetrics = await page.locator('.options-block').evaluate((node) => {
      const optionNodes = Array.from(node.querySelectorAll('.review-option'))
      return {
        optionsBottom: Math.round(node.getBoundingClientRect().bottom),
        workspaceStaticBottom: Math.round(node.closest('.workspace-static')?.getBoundingClientRect().bottom || 0),
        optionHeights: optionNodes.map((item) => Math.round(item.getBoundingClientRect().height))
      }
    })
    expect(optionMetrics.optionsBottom).toBeLessThanOrEqual(optionMetrics.workspaceStaticBottom + 2)
    expect(Math.max(...optionMetrics.optionHeights)).toBeLessThan(62)
    const layoutMetrics = await page.locator('.review-workspace').evaluate((node) => {
      const analysisBlock = node.querySelector('.analysis-block')
      const actions = node.querySelector('.workspace-actions')
      if (!analysisBlock || !actions) return null
      const analysisRect = analysisBlock.getBoundingClientRect()
      const actionsRect = actions.getBoundingClientRect()
      return {
        gap: Math.round(actionsRect.top - analysisRect.bottom)
      }
    })
    expect(layoutMetrics).not.toBeNull()
    expect(layoutMetrics.gap).toBeLessThan(120)

    await page.getByRole('button', { name: '加入错题本', exact: true }).click()
    await expect(page.getByRole('button', { name: '已加入错题本', exact: true })).toBeVisible()

    const wrongBookPayload = await fetchAuthedJson(request, token, '/api/v1/wrong-book')
    expect(Array.isArray(wrongBookPayload?.items)).toBeTruthy()
    expect(wrongBookPayload.items.some((item) => item.questionUid === question.questionUid)).toBeTruthy()

    await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
    await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('移动端错题复盘会收成横向导航，避免长题单把页面拉爆', async ({ page, request }) => {
    const { credentials, token } = await openExamReview(page, request, {
      viewport: { width: 430, height: 932 },
      accountPrefix: 'edge_exam_review_mobile_user',
      nicknamePrefix: '移动复盘员'
    })

    const mobileListStyle = await page.locator('.review-list').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        display: style.display,
        overflowX: style.overflowX,
        overflowY: style.overflowY
      }
    })
    expect(mobileListStyle.display).toBe('flex')
    expect(['auto', 'scroll']).toContain(mobileListStyle.overflowX)
    expect(['hidden', 'clip']).toContain(mobileListStyle.overflowY)

    const mobileItemWidth = await page.locator('.review-list-item').first().evaluate((node) =>
      Math.round(node.getBoundingClientRect().width)
    )
    expect(mobileItemWidth).toBeLessThan(420)
    expect(mobileItemWidth).toBeGreaterThan(180)

    const mobileWorkspace = await page.locator('.review-workspace').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        height: style.height
      }
    })
    expect(mobileWorkspace.height).not.toBe('auto')

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('短选项题会收成更紧凑的双列排布', async ({ page, request }) => {
    const { credentials, token } = await openExamReview(page, request, {
      accountPrefix: 'edge_exam_review_compact_user',
      nicknamePrefix: '紧凑排布员',
      fixtureLoader: getCompactChoiceFixture
    })

    const compactClassPresent = await page.locator('.review-option-list').evaluate((node) =>
      node.classList.contains('compact')
    )
    expect(compactClassPresent).toBeTruthy()

    const optionPositions = await page.locator('.review-option').evaluateAll((nodes) =>
      nodes.map((node) => {
        const rect = node.getBoundingClientRect()
        return {
          left: Math.round(rect.left),
          top: Math.round(rect.top),
          width: Math.round(rect.width)
        }
      })
    )
    const uniqueLefts = new Set(optionPositions.map((item) => item.left))
    expect(uniqueLefts.size).toBeGreaterThan(1)

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('结果页和复盘页会纳入主观题', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_review_subjective_user', '主观复盘员')
    const { year, question } = await getSubjectiveFixture(request)

    await page.goto('/')
    await page.getByRole('button', { name: '登录' }).click()
    await registerAccount(page, credentials)

    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年模考`, exact: true })
    if (!(await startButton.isVisible().catch(() => false))) {
      await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
    }
    await startButton.click()
    await expect(page.locator('.exam-shell')).toBeVisible()

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    await page.locator('.exam-subjective-input').fill('主观题测试作答内容')
    await expect(page.locator('.save-status')).toContainText('已自动保存')

    await page.getByRole('button', { name: '交卷' }).click()
    await page.getByRole('button', { name: '确认交卷' }).click()
    await expect(page.locator('.exam-result-view')).toBeVisible()

    const subjectiveSummaryCard = page.locator('.summary-card').filter({ hasText: '主观题待复盘' }).first()
    await expect(subjectiveSummaryCard).toBeVisible()
    await expect(
      page.locator('.heatmap-cell.subjective', { hasText: new RegExp(`^${question.questionId}$`) }).first()
    ).toBeVisible()
    await page.getByRole('button', { name: '查看全卷解析' }).click()
    await expect(page.locator('.exam-review-view')).toBeVisible()

    await page.locator('.review-list-item').filter({ hasText: `第 ${question.questionId} 题` }).first().click()
    await expect(page.locator('.review-list-item.active .review-item-status')).toContainText('已作答')
    await expect(page.locator('.workspace-meta')).toContainText('主观题')
    await expect(page.locator('.subjective-answer-block')).toContainText('主观题测试作答内容')

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()
    await deleteAccountByApi(request, token, credentials.password)
  })
})
