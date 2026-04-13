import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'

const LEARNING_BASE_URL = process.env.ADMIN_E2E_LEARNING_BASE_URL || 'http://127.0.0.1:5173'
const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII=',
  'base64'
)

function createRunStamp() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
}

function createUserCredentials(prefix = 'admin_ocr_user', nicknamePrefix = '图片判分员') {
  const seed = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  return {
    account: `${prefix}_${seed}`,
    password: `Pw${seed}!`,
    nickname: `${nicknamePrefix}${seed}`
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

async function postAdminJson(request, accessToken, path, payload) {
  return await fetchAdminJson(request, accessToken, path, {
    method: 'POST',
    data: JSON.stringify(payload),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

async function registerAccountByApi(request, credentials) {
  return await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/auth/register`, {
    method: 'POST',
    data: JSON.stringify({
      account: credentials.account,
      password: credentials.password,
      name: credentials.nickname
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

async function fetchAuthedJson(request, token, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`
    }
  })
}

async function deleteAccountByApi(request, token, password) {
  const response = await request.fetch(`${BACKEND_BASE_URL}/api/v1/auth/account/delete`, {
    method: 'POST',
    data: JSON.stringify({ password }),
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json'
    }
  })

  return response.ok()
}

async function writeLearningAuthSession(page, authPayload, startPath = '/mock-exam') {
  await page.goto(`${LEARNING_BASE_URL}${startPath}`)
  await page.evaluate((session) => {
    sessionStorage.setItem('auth.session.v1', JSON.stringify({
      user: session.user,
      accessToken: session.accessToken,
      refreshToken: session.refreshToken || ''
    }))
  }, authPayload)
  await page.reload()
}

function buildQuestionPayload({ stamp, questionId, uploadedMarkdown = '', rubricDraft = {}, publishedRubric = {}, subQuestions = [] }) {
  const stemLines = [
    `E2E 主观题题干 ${stamp}`,
    '',
    '请说明一种线性结构的选择，并写出关键边界条件。',
    'E2E_OCR_RETRY_ONCE',
    uploadedMarkdown
  ].filter(Boolean)

  return {
    questionUid: '',
    year: 2099,
    questionId,
    type: 'subjective',
    subject: 'ds',
    title: `E2E 主观题评分依据链路 ${stamp}`,
    pointIds: ['DS-1-1'],
    options: [],
    answer: '可使用顺序表或链表，并说明空结构、越界和终止条件。',
    stem: stemLines.join('\n'),
    analysis: '评分时重点关注结构选择的理由，以及是否主动说明边界条件。',
    subQuestions,
    gradingRubric: publishedRubric,
    gradingRubricDraft: rubricDraft,
    overwrite: true
  }
}

function publishRubricFromDraft(draft) {
  return {
    ...draft,
    status: 'published',
    updatedBy: 'admin-e2e',
    updatedAt: ''
  }
}

test.describe.serial('后台主观题录题真实后端 Edge 测试', () => {
  test('新建主观题、上传题图、生成并发布评分依据后可在学习端图片作答并重试 OCR', async ({ page, request }) => {
    const accessToken = await loginAdminApi(request)
    const stamp = createRunStamp()
    const questionId = 800 + Math.floor(Math.random() * 100)
    const credentials = createUserCredentials()
    let userAuthPayload = null

    try {
      const uploadResponse = await request.fetch(`${BACKEND_BASE_URL}/api/v1/admin/authoring/upload-image`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`
        },
        multipart: {
          year: '2099',
          questionId: String(questionId),
          file: {
            name: `subjective-${stamp}.png`,
            mimeType: 'image/png',
            buffer: PNG_BUFFER
          }
        }
      })
      expect(uploadResponse.ok()).toBeTruthy()
      const uploadPayload = await uploadResponse.json()
      expect(String(uploadPayload?.markdown || '')).toContain('/question-assets/2099/')

      const basePayload = buildQuestionPayload({
        stamp,
        questionId,
        uploadedMarkdown: uploadPayload.markdown
      })
      const generated = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/generate-grading-rubric', {
        title: basePayload.title,
        type: basePayload.type,
        answer: basePayload.answer,
        stem: basePayload.stem,
        analysis: basePayload.analysis,
        subQuestions: []
      })
      expect(generated?.message).toContain('评分依据草稿已生成')
      expect(generated?.gradingRubricDraft?.subQuestions?.length || 0).toBeGreaterThan(0)

      const payload = buildQuestionPayload({
        stamp,
        questionId,
        uploadedMarkdown: uploadPayload.markdown,
        rubricDraft: generated.gradingRubricDraft,
        publishedRubric: publishRubricFromDraft(generated.gradingRubricDraft),
        subQuestions: generated.subQuestions
      })

      const preview = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/preview', payload)
      expect(preview?.question?.title).toBe(payload.title)
      expect(preview?.question?.stem).toContain(uploadPayload.markdown)
      expect(preview?.question?.gradingRubric?.subQuestions?.length || 0).toBeGreaterThan(0)

      const saved = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/save-markdown', payload)
      expect(saved?.message).toContain('源文件已保存')
      expect(saved?.markdown).toContain(uploadPayload.markdown)

      const published = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/publish', payload)
      expect(published?.message).toContain('题目已保存并发布')
      expect(published?.question?.questionUid).toBeTruthy()
      expect(published?.question?.gradingRubric?.status).toBe('published')
      expect(published?.question?.gradingRubricDraft?.status).toBe('draft')

      const reloaded = await fetchAdminJson(
        request,
        accessToken,
        `/api/v1/admin/authoring/${encodeURIComponent(published.question.questionUid)}`
      )
      expect(reloaded?.question?.title).toBe(payload.title)
      expect(reloaded?.question?.stem).toContain('/question-assets/2099/')
      expect(reloaded?.question?.gradingRubric?.subQuestions?.length || 0).toBeGreaterThan(0)

      const publicQuestions = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=2099&limit=1000`)
      const publicItem = Array.isArray(publicQuestions?.items)
        ? publicQuestions.items.find((item) => item.questionUid === published.question.questionUid)
        : null
      expect(publicItem?.title).toBe(payload.title)
      expect(publicItem?.type).toBe('subjective')

      userAuthPayload = await registerAccountByApi(request, credentials)
      await writeLearningAuthSession(page, userAuthPayload, '/mock-exam')
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.year-nav-item', { hasText: '2099' }).first().click()
      await page.locator('.hero-banner').getByRole('button', { name: '开始 2099 年模考', exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(/\/mock-exam\/session\/\d+\?year=2099$/)

      const sessionId = Number(page.url().match(/\/mock-exam\/session\/(\d+)/)?.[1] || 0)
      expect(sessionId).toBeGreaterThan(0)

      await page.getByRole('button', { name: `第 ${questionId} 题` }).click()
      await page.getByRole('button', { name: '图片作答' }).click()
      await page.locator('.ocr-file-input').setInputFiles({
        name: `answer-${stamp}.png`,
        mimeType: 'image/png',
        buffer: PNG_BUFFER
      })
      await expect(page.locator('.ocr-preview-area')).toContainText('当前留档图片')
      await expect(page.locator('.ocr-preview-area')).toContainText('图片已保存')

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('button', { name: '确认交卷' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await expect
        .poll(async () => {
          const result = await fetchAuthedJson(request, userAuthPayload.accessToken, `/api/v1/exams/sessions/${sessionId}/result`)
          const subjectiveItem = Array.isArray(result?.subjectiveItems)
            ? result.subjectiveItems.find((item) => item.questionUid === published.question.questionUid)
            : null
          return subjectiveItem?.subjectiveOcrStatus || ''
        }, { timeout: 30_000 })
        .toBe('failed')

      await page.reload()
      await expect(page.getByRole('button', { name: '重新识别原图' })).toBeVisible()
      await page.getByRole('button', { name: '重新识别原图' }).click()

      await expect
        .poll(async () => {
          const result = await fetchAuthedJson(request, userAuthPayload.accessToken, `/api/v1/exams/sessions/${sessionId}/result`)
          const subjectiveItem = Array.isArray(result?.subjectiveItems)
            ? result.subjectiveItems.find((item) => item.questionUid === published.question.questionUid)
            : null
          return {
            ocrStatus: subjectiveItem?.subjectiveOcrStatus || '',
            gradingStatus: subjectiveItem?.gradingStatus || '',
            ocrText: subjectiveItem?.subjectiveOcrText || ''
          }
        }, { timeout: 30_000 })
        .toEqual(expect.objectContaining({
          ocrStatus: 'completed',
          gradingStatus: 'graded',
          ocrText: expect.stringContaining('E2E OCR 转写文本')
        }))

      await page.reload()
      await expect(page.locator('.subjective-archive-section')).toContainText('E2E mock')
      await expect(page.getByRole('button', { name: '重新识别原图' })).toHaveCount(0)
    } finally {
      if (userAuthPayload?.accessToken) {
        await deleteAccountByApi(request, userAuthPayload.accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
