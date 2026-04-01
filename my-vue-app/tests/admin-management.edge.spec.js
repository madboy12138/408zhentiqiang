import { expect, test } from '@playwright/test'

const BACKEND_BASE_URL = 'http://127.0.0.1:8000'
const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

function relationCountTotal(summary) {
  return Number(summary?.commentCount || 0) + Number(summary?.tagCount || 0) + Number(summary?.wrongBookCount || 0) + Number(summary?.submissionCount || 0)
}

function createRunStamp() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
}

function buildQuestionPayload(question) {
  return {
    year: Number(question?.year || 0),
    questionId: Number(question?.questionId || 0),
    type: String(question?.type || 'choice'),
    subject: String(question?.subject || 'ds'),
    title: String(question?.title || ''),
    pointIds: Array.isArray(question?.pointIds) ? question.pointIds.map((item) => String(item || '')) : [],
    options: Array.isArray(question?.options)
      ? question.options.map((item) => ({
          key: String(item?.key || ''),
          text: String(item?.text || '')
        }))
      : [],
    answer: String(question?.answer || ''),
    stem: String(question?.stem || ''),
    analysis: String(question?.analysis || ''),
    subQuestions: Array.isArray(question?.subQuestions)
      ? question.subQuestions.map((item, index) => ({
          id: Number(item?.id || index + 1),
          stem: String(item?.stem || ''),
          answer: String(item?.answer || '')
        }))
      : []
  }
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

async function loginAdminApi(request) {
  const payload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/admin/auth/login`, {
    method: 'POST',
    data: JSON.stringify({
      account: ADMIN_ACCOUNT,
      password: ADMIN_PASSWORD
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })

  expect(payload?.accessToken).toBeTruthy()
  return String(payload.accessToken)
}

async function fetchAdminJson(request, accessToken, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${accessToken}`
    }
  })
}

async function getAdminQuestionFixture(request, accessToken) {
  const listPayload = await fetchAdminJson(request, accessToken, '/api/v1/admin/questions?limit=40')
  const items = Array.isArray(listPayload?.items) ? listPayload.items : []
  const target =
    items.find((item) => item?.questionUid && item?.title && relationCountTotal(item?.relationSummary) > 0) ||
    items.find((item) => item?.questionUid && item?.title)
  expect(target).toBeTruthy()

  const detailPayload = await fetchAdminJson(
    request,
    accessToken,
    `/api/v1/admin/questions/${encodeURIComponent(target.questionUid)}`
  )

  return {
    summary: target,
    detail: detailPayload
  }
}

async function updateAdminQuestionApi(request, accessToken, questionUid, payload) {
  return await fetchAdminJson(request, accessToken, `/api/v1/admin/questions/${encodeURIComponent(questionUid)}`, {
    method: 'PUT',
    data: JSON.stringify(payload),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

async function waitForAuthoringDraftTitle(request, accessToken, { year, questionId }, expectedTitle) {
  await expect
    .poll(
      async () => {
        const draft = await loadAuthoringDraftApi(request, accessToken, { year, questionId })
        return String(draft?.question?.title || '')
      },
      {
        message: '等待录题工作台草稿标题与发布结果一致',
        timeout: 10000
      }
    )
    .toBe(expectedTitle)

  return await loadAuthoringDraftApi(request, accessToken, { year, questionId })
}

async function loadAuthoringDraftApi(request, accessToken, { year, questionId }) {
  return await fetchAdminJson(
    request,
    accessToken,
    `/api/v1/admin/authoring/load?year=${encodeURIComponent(String(year))}&question_id=${encodeURIComponent(String(questionId))}`
  )
}

async function publishAuthoringDraftApi(request, accessToken, payload) {
  return await fetchAdminJson(request, accessToken, '/api/v1/admin/authoring/publish', {
    method: 'POST',
    data: JSON.stringify({
      ...payload,
      overwrite: true
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

async function loginAdminUi(page) {
  await page.goto('/admin/login')
  await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

  const loginForm = page.locator('.login-form')
  await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
  await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
  await loginForm.getByRole('button', { name: '进入管理台' }).click()

  await expect(page.locator('.workspace-nav')).toBeVisible()
  await expect(page.getByRole('button', { name: '录题工作台' })).toHaveClass(/active/)
}

async function getAdminAccessToken(page) {
  return await page.evaluate(() => {
    const raw = sessionStorage.getItem('admin.auth.session.v1')
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  })
}

test.describe.serial('后台管理 Edge 测试', () => {
  test('未登录访问后台受保护页会跳转到登录页，登录后回到原目标页', async ({ page }) => {
    await page.goto('/admin/questions')
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

    const loginForm = page.locator('.login-form')
    await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
    await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
    await loginForm.getByRole('button', { name: '进入管理台' }).click()

    await expect(page).toHaveURL(/\/admin\/questions$/)
    await expect(page.getByRole('button', { name: '题库管理' })).toHaveClass(/active/)
  })

  test('管理员可以登录后台并在题库管理里预览保存题目', async ({ page, request }) => {
    test.slow()

    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const originalTitle = String(originalQuestion?.title || '')
    const updatedTitle = `${originalTitle} [后台测试 ${runStamp}]`
    const keyword = originalTitle.slice(0, Math.min(originalTitle.length, 8))
    let testError = null

      try {
        await loginAdminUi(page)

        await page.getByPlaceholder('例如：时间复杂度 / 银行家算法 / AOE 网').fill(`后台预览检查 ${runStamp}`)
        await page.getByPlaceholder('例如：DS-1-1, DS-5-5').fill('DS-1-1')
        await page.getByPlaceholder('请输入题干').fill('请判断该算法的时间复杂度。')
        await page.getByPlaceholder('请输入解析内容').fill('先识别循环层数，再判断每层工作量。')
        await page.getByPlaceholder('请输入选项 A').fill('O(log n)')
        await page.getByPlaceholder('请输入选项 B').fill('O(n)')

        const authoringPreviewResponsePromise = page.waitForResponse(
          (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/preview')
        )
        await page.getByRole('button', { name: '生成预览' }).click()
        const authoringPreviewResponse = await authoringPreviewResponsePromise
        expect(authoringPreviewResponse.ok()).toBeTruthy()
        await expect(page.locator('.preview-block').first()).toContainText(`后台预览检查 ${runStamp}`)

      await page.getByRole('button', { name: '题库管理' }).click()
      await expect(page.locator('h1', { hasText: '题库管理台' })).toBeVisible()

      const filtersCard = page.locator('.filters-card')
      await filtersCard.locator('label').nth(0).locator('input').fill(String(originalQuestion.year))
      await filtersCard.locator('label').nth(1).locator('select').selectOption(String(originalQuestion.subject))
      await filtersCard.locator('label').nth(2).locator('input').fill(keyword)
      const queryResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/questions?')
      )
      await page.getByRole('button', { name: '查询题目' }).click()
      await queryResponsePromise

      const questionCard = page
        .locator('.question-card')
        .filter({
          hasText: new RegExp(`${originalQuestion.year}\\s*·\\s*第\\s*${originalQuestion.questionId}\\s*题`)
        })
        .first()
      await expect(questionCard).toBeVisible()
      const detailResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === 'GET' &&
          response.url().includes(`/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`)
      )
      await questionCard.click()
      await detailResponsePromise

      await expect(page.locator('.meta-banner')).toContainText(originalQuestion.questionUid)
      await expect(page.locator('.editor-card')).toContainText(originalTitle)

      const titleInput = page.getByPlaceholder('请输入题目标题')
      await expect(titleInput).toHaveValue(originalTitle)
      await titleInput.fill(updatedTitle)
      await expect(titleInput).toHaveValue(updatedTitle)

      await page.getByRole('button', { name: '刷新预览' }).click()
      await expect(page.locator('.preview-question h4')).not.toHaveText('未填写标题')
      await expect(page.locator('.preview-question h4')).toHaveText(updatedTitle)

      const saveResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === 'PUT' &&
          response.url().includes(`/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`)
      )
      await page.getByRole('button', { name: '保存更改' }).click()
      const saveResponse = await saveResponsePromise
      expect(saveResponse.ok()).toBeTruthy()
      const savePayload = await saveResponse.json()

      await expect(page.getByText('题目已更新，相关学习记录已同步。')).toBeVisible()
      await expect(page.locator('.migration-card')).toContainText('更改已保存')
      await expect(page.locator('.editor-card')).toContainText(updatedTitle)
      await expect(page.locator('.question-card').filter({ hasText: updatedTitle }).first()).toBeVisible()

      const uiAccessToken = await getAdminAccessToken(page)
      expect(uiAccessToken).toBeTruthy()

      expect(savePayload?.question?.questionUid).toBe(originalQuestion.questionUid)
      expect(savePayload?.question?.title).toBe(updatedTitle)
      expect(savePayload?.relationSummary).toBeTruthy()
      expect(savePayload?.sourceSummary?.hasDatabase).toBeTruthy()

      const adminProfile = await fetchAdminJson(request, uiAccessToken, '/api/v1/admin/auth/me')
      expect(adminProfile?.user?.role).toBe('admin')
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDetail = await fetchAdminJson(
          request,
          adminToken,
          `/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`
        )

        if (String(currentDetail?.question?.title || '') !== originalTitle) {
          const restorePayload = buildQuestionPayload({
            ...currentDetail.question,
            ...originalPayload
          })

          const restoredDetail = await updateAdminQuestionApi(request, adminToken, originalQuestion.questionUid, restorePayload)

          expect(restoredDetail?.question?.questionUid).toBe(originalQuestion.questionUid)
          expect(restoredDetail?.question?.title).toBe(originalTitle)
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin manager restore failed', restoreError)
      }
    }
  })

  test('管理员可以在录题工作台读取已有题目并写入发布', async ({ page, request }) => {
    test.slow()

    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const originalTitle = String(originalQuestion?.title || '')
    const updatedTitle = `${originalTitle} [录题发布 ${runStamp}]`
    let testError = null

    try {
      await loginAdminUi(page)

      const loadCard = page.locator('.utility-grid article').first()
      await loadCard.locator('input').nth(0).fill(String(originalQuestion.year))
      await loadCard.locator('input').nth(1).fill(String(originalQuestion.questionId))
      await page.getByRole('button', { name: '读取题目' }).click()

      await expect(page.getByText('题目已载入，可继续编辑。')).toBeVisible()
      await expect(page.locator('.preview-card')).toContainText(originalTitle)

      const titleInput = page.getByPlaceholder('例如：时间复杂度 / 银行家算法 / AOE 网')
      await titleInput.fill(updatedTitle)

      const authoringPreviewResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/preview')
      )
      await page.getByRole('button', { name: '生成预览' }).click()
      const authoringPreviewResponse = await authoringPreviewResponsePromise
      expect(authoringPreviewResponse.ok()).toBeTruthy()
      await expect(page.locator('.preview-block').first()).toContainText(updatedTitle)

      await page.getByRole('button', { name: '保存源文件' }).click()
      await expect(page.getByText('源文件已保存到题库目录。')).toBeVisible()
      await expect(page.locator('.preview-card')).toContainText(String(originalQuestion.questionId))

      await page.getByRole('button', { name: '发布到题库' }).click()
      await expect(page.getByText('题目已保存并发布到题库。')).toBeVisible()

      const uiAccessToken = await getAdminAccessToken(page)
      expect(uiAccessToken).toBeTruthy()

      const loadedDraft = await waitForAuthoringDraftTitle(request, uiAccessToken, {
        year: originalQuestion.year,
        questionId: originalQuestion.questionId
      }, updatedTitle)
      expect(loadedDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
      expect(loadedDraft?.question?.title).toBe(updatedTitle)
      expect(loadedDraft?.sourceSummary?.hasMarkdown).toBeTruthy()
      expect(loadedDraft?.sourceSummary?.hasDatabase).toBeTruthy()
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDraft = await loadAuthoringDraftApi(request, adminToken, {
          year: originalQuestion.year,
          questionId: originalQuestion.questionId
        })

        if (String(currentDraft?.question?.title || '') !== originalTitle) {
          const restoredDraft = await publishAuthoringDraftApi(request, adminToken, originalPayload)
          expect(restoredDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
          expect(restoredDraft?.question?.title).toBe(originalTitle)
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin authoring restore failed', restoreError)
      }
    }
  })

  test('管理员可以在题库管理里迁移年份题号并保留 questionUid 和关联统计', async ({ page, request }) => {
    test.slow()

    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const originalRelationSummary = fixture.detail.relationSummary || {}
    const targetYear = Number(originalQuestion.year) === 2099 ? 2098 : 2099
    const targetQuestionId = 90000 + Number(String(runStamp).replace(/\D/g, '').slice(-3) || 0)
    let testError = null

    try {
      await loginAdminUi(page)
      await page.getByRole('button', { name: '题库管理' }).click()
      await expect(page.locator('h1', { hasText: '题库管理台' })).toBeVisible()

      const questionCard = page
        .locator('.question-card')
        .filter({
          hasText: new RegExp(`${originalQuestion.year}\\s*·\\s*第\\s*${originalQuestion.questionId}\\s*题`)
        })
        .first()
      await expect(questionCard).toBeVisible()
      const detailResponsePromise = page.waitForResponse(
        (response) =>
          response.request().method() === 'GET' &&
          response.url().includes(`/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`)
      )
      await questionCard.click()
      await detailResponsePromise

      const editorCard = page.locator('.editor-card')
      const yearInput = editorCard.locator('label').filter({ hasText: '年份' }).locator('input[type="number"]')
      const questionIdInput = editorCard.locator('label').filter({ hasText: '题号' }).locator('input[type="number"]')
      await yearInput.fill(String(targetYear))
      await expect(yearInput).toHaveValue(String(targetYear))
      await questionIdInput.fill(String(targetQuestionId))
      await expect(questionIdInput).toHaveValue(String(targetQuestionId))

      await expect(page.locator('.warning-card')).toBeVisible()
      await expect(page.locator('.warning-card')).toContainText(`${originalQuestion.year} / ${originalQuestion.questionId}`)
      await expect(page.locator('.warning-card')).toContainText(`${targetYear} / ${targetQuestionId}`)

      await page.getByRole('button', { name: '保存更改' }).click()
      await expect(page.getByText('题目已更新，相关学习记录已同步。')).toBeVisible()
      await expect(page.locator('.migration-card')).toContainText('题号已更新')

      const migratedDetail = await fetchAdminJson(
        request,
        adminToken,
        `/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`
      )

      expect(migratedDetail?.question?.questionUid).toBe(originalQuestion.questionUid)
      expect(Number(migratedDetail?.question?.year || 0)).toBe(targetYear)
      expect(Number(migratedDetail?.question?.questionId || 0)).toBe(targetQuestionId)
      expect(Number(migratedDetail?.relationSummary?.commentCount || 0)).toBeGreaterThanOrEqual(
        Number(originalRelationSummary.commentCount || 0)
      )
      expect(Number(migratedDetail?.relationSummary?.tagCount || 0)).toBeGreaterThanOrEqual(
        Number(originalRelationSummary.tagCount || 0)
      )
      expect(Number(migratedDetail?.relationSummary?.wrongBookCount || 0)).toBeGreaterThanOrEqual(
        Number(originalRelationSummary.wrongBookCount || 0)
      )
      expect(Number(migratedDetail?.relationSummary?.submissionCount || 0)).toBeGreaterThanOrEqual(
        Number(originalRelationSummary.submissionCount || 0)
      )

      const migratedDraft = await loadAuthoringDraftApi(request, adminToken, {
        year: targetYear,
        questionId: targetQuestionId
      })
      expect(migratedDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDetail = await fetchAdminJson(
          request,
          adminToken,
          `/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`
        )

        if (
          Number(currentDetail?.question?.year || 0) !== Number(originalQuestion.year) ||
          Number(currentDetail?.question?.questionId || 0) !== Number(originalQuestion.questionId)
        ) {
          const restoredDetail = await updateAdminQuestionApi(request, adminToken, originalQuestion.questionUid, originalPayload)
          expect(restoredDetail?.question?.questionUid).toBe(originalQuestion.questionUid)
          expect(Number(restoredDetail?.question?.year || 0)).toBe(Number(originalQuestion.year))
          expect(Number(restoredDetail?.question?.questionId || 0)).toBe(Number(originalQuestion.questionId))
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin migration restore failed', restoreError)
      }
    }
  })

  test('题库管理发布后的新题干会在学习端重新进入题目时立即可见', async ({ page, request }) => {
    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const updatedStem = `${String(originalQuestion?.stem || '')}\n\n学习端同步检查 ${runStamp}`
    let testError = null

    try {
      const updatedDetail = await updateAdminQuestionApi(request, adminToken, originalQuestion.questionUid, {
        ...originalPayload,
        stem: updatedStem
      })

      expect(updatedDetail?.question?.stem).toContain(`学习端同步检查 ${runStamp}`)

      await page.goto('/')
      const subjectLabel = SUBJECT_LABEL_MAP[String(originalQuestion.subject || 'ds')] || SUBJECT_LABEL_MAP.ds
      const subjectChip = page.locator('.subject-switcher .subject-chip').filter({ hasText: subjectLabel }).first()
      await subjectChip.click()
      const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
      await practiceButton.click()
      await expect(practiceButton).toHaveClass(/active/)

      const questionButton = page
        .locator('.q-cell')
        .filter({ hasText: new RegExp(`^${String(originalQuestion.year).slice(-2)}\\s*${originalQuestion.questionId}$`) })
        .first()
      await questionButton.click()
      await expect(page.locator('.drawer.open')).toBeVisible()
      await expect(page.locator('.stem')).toContainText(`学习端同步检查 ${runStamp}`)
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDetail = await fetchAdminJson(
          request,
          adminToken,
          `/api/v1/admin/questions/${encodeURIComponent(originalQuestion.questionUid)}`
        )

        if (String(currentDetail?.question?.stem || '') !== String(originalQuestion?.stem || '')) {
          const restoredDetail = await updateAdminQuestionApi(request, adminToken, originalQuestion.questionUid, originalPayload)
          expect(restoredDetail?.question?.stem).toBe(String(originalQuestion?.stem || ''))
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin learning sync restore failed', restoreError)
      }
    }
  })

  test('管理端请求返回 401 时会清空会话并退回登录页', async ({ page }) => {
    await loginAdminUi(page)

    let authoringExpiredOnce = false
    await page.route('**/api/v1/admin/authoring/preview', async (route) => {
      if (authoringExpiredOnce) {
        await route.continue()
        return
      }
      authoringExpiredOnce = true
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '登录已过期，请重新进入管理台' })
      })
    })

    const authoringExpiredResponse = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/preview')
    )
    await page.getByRole('button', { name: '生成预览' }).click()
    await authoringExpiredResponse

    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.locator('.feedback.error')).toContainText('登录已过期，请重新进入管理台')
    await expect(page.locator('.workspace-nav')).toHaveCount(0)
    await expect
      .poll(() => page.evaluate(() => sessionStorage.getItem('admin.auth.session.v1')))
      .toBeNull()

    await loginAdminUi(page)

    let managerExpiredOnce = false
    await page.route('**/api/v1/admin/questions?*', async (route) => {
      if (managerExpiredOnce) {
        await route.continue()
        return
      }
      managerExpiredOnce = true
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '登录已过期，请重新进入管理台' })
      })
    })

    const managerExpiredResponse = page.waitForResponse(
      (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/questions?')
    )
    await page.getByRole('button', { name: '题库管理' }).click()
    await managerExpiredResponse

    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.locator('.feedback.error')).toContainText('登录已过期，请重新进入管理台')
    await expect(page.locator('.workspace-nav')).toHaveCount(0)
    await expect
      .poll(() => page.evaluate(() => sessionStorage.getItem('admin.auth.session.v1')))
      .toBeNull()
  })
})
