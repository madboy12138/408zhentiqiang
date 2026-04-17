import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'

const LEARNING_BASE_URL = process.env.ADMIN_E2E_LEARNING_BASE_URL || 'http://127.0.0.1:5173'
const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const E2E_EXAM_CODE = '408'
const PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII=',
  'base64'
)

function appendQueryToPath(pathOrUrl, query = {}) {
  const isAbsolute = /^[a-z]+:\/\//i.test(String(pathOrUrl || ''))
  const url = isAbsolute ? new URL(pathOrUrl) : new URL(pathOrUrl, LEARNING_BASE_URL)

  Object.entries(query).forEach(([key, value]) => {
    if (value == null || String(value).trim() === '') {
      url.searchParams.delete(key)
      return
    }
    url.searchParams.set(key, String(value))
  })

  return isAbsolute ? url.toString() : `${url.pathname}${url.search}${url.hash}`
}

function buildLearningExamPath(path = '/mock-exam', examCode = E2E_EXAM_CODE, extraQuery = {}) {
  return `${LEARNING_BASE_URL}${appendQueryToPath(path, { exam: examCode, ...extraQuery })}`
}

function buildLearningExamApiPath(path, extraQuery = {}, examCode = E2E_EXAM_CODE) {
  return appendQueryToPath(path, { examCode, ...extraQuery })
}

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

async function waitForSubjectiveResult(request, token, sessionId, questionUid, matcher, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs
  let latestResult = {
    ocrStatus: '',
    gradingStatus: '',
    ocrText: ''
  }

  while (Date.now() < deadline) {
    const result = await fetchAuthedJson(request, token, buildLearningExamApiPath(`/api/v1/exams/sessions/${sessionId}/result`))
    const subjectiveItem = Array.isArray(result?.subjectiveItems)
      ? result.subjectiveItems.find((item) => item.questionUid === questionUid)
      : null

    latestResult = {
      ocrStatus: subjectiveItem?.subjectiveOcrStatus || '',
      gradingStatus: subjectiveItem?.gradingStatus || '',
      ocrText: subjectiveItem?.subjectiveOcrText || ''
    }

    if (matcher(latestResult)) {
      return latestResult
    }

    await new Promise((resolve) => setTimeout(resolve, 1000))
  }

  expect(matcher(latestResult)).toBeTruthy()
  return latestResult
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
  await page.goto(buildLearningExamPath(startPath))
  await page.evaluate((session) => {
    sessionStorage.setItem('auth.session.v1', JSON.stringify({
      user: session.user,
      accessToken: session.accessToken,
      refreshToken: session.refreshToken || ''
    }))
  }, authPayload)
  await page.reload()
  await expect(page.locator('.user-pill .user-name')).toContainText(String(authPayload?.user?.name || ''))
}

function buildQuestionPayload({ stamp, questionId, uploadedMarkdown = '', rubricDraft = {}, publishedRubric = {}, subQuestions = [] }) {
  const ocrRetryMarker = `E2E_OCR_RETRY_ONCE_${stamp}`
  const stemLines = [
    `E2E 主观题题干 ${stamp}`,
    '',
    '请说明一种线性结构的选择，并写出关键边界条件。',
    ocrRetryMarker,
    uploadedMarkdown
  ].filter(Boolean)

  return {
    questionUid: '',
    examCode: E2E_EXAM_CODE,
    year: 2099,
    questionId,
    answerType: 'structured_text',
    questionType: 'comprehensive',
    section: 'ds',
    score: 15,
    title: `E2E 主观题评分依据链路 ${stamp}`,
    pointIds: ['408-DS-1-1'],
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
          examCode: E2E_EXAM_CODE,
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
      expect(String(uploadPayload?.markdown || '')).toContain(`/question-assets/${E2E_EXAM_CODE}/2099/`)

      const basePayload = buildQuestionPayload({
        stamp,
        questionId,
        uploadedMarkdown: uploadPayload.markdown
      })
      const generated = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/generate-grading-rubric', {
        examCode: basePayload.examCode,
        title: basePayload.title,
        answerType: basePayload.answerType,
        questionType: basePayload.questionType,
        section: basePayload.section,
        score: basePayload.score,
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
      expect(reloaded?.question?.stem).toContain(`/question-assets/${E2E_EXAM_CODE}/2099/`)
      expect(reloaded?.question?.gradingRubric?.subQuestions?.length || 0).toBeGreaterThan(0)

      const publicQuestions = await fetchJson(
        request,
        `${BACKEND_BASE_URL}${buildLearningExamApiPath('/api/v1/questions', { year: 2099, limit: 1000 })}`
      )
      const publicItem = Array.isArray(publicQuestions?.items)
        ? publicQuestions.items.find((item) => item.questionUid === published.question.questionUid)
        : null
      expect(publicItem?.title).toBe(payload.title)
      expect(publicItem?.questionType).toBe('comprehensive')
      expect(publicItem?.answerType).toBe('structured_text')

      userAuthPayload = await registerAccountByApi(request, credentials)
      await writeLearningAuthSession(page, userAuthPayload)
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.year-nav-item', { hasText: '2099' }).first().click()
      await page.locator('.hero-banner').getByRole('button', { name: /^(开始 2099 年|开始 2099 年模考)$/ }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(/\/mock-exam\/session\/\d+\?.*year=2099.*$/)

      const sessionId = Number(page.url().match(/\/mock-exam\/session\/(\d+)/)?.[1] || 0)
      expect(sessionId).toBeGreaterThan(0)

      await page.getByRole('button', { name: `第 ${questionId} 题` }).click()
      await page.getByRole('button', { name: '图片作答' }).click()
      await page.locator('.ocr-file-input').setInputFiles({
        name: `answer-${stamp}.png`,
        mimeType: 'image/png',
        buffer: PNG_BUFFER
      })
      await expect(page.locator('.ocr-preview-area')).toContainText('已上传图片')
      await expect(page.locator('.ocr-preview-area')).toContainText('已保存')

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      const initialResult = await waitForSubjectiveResult(
        request,
        userAuthPayload.accessToken,
        sessionId,
        published.question.questionUid,
        (value) => value.ocrStatus === 'failed' || value.ocrStatus === 'completed'
      )

      if (initialResult.ocrStatus === 'failed') {
        await page.reload()
        await expect(page.getByRole('button', { name: '重新识别', exact: true })).toBeVisible()
        await page.getByRole('button', { name: '重新识别', exact: true }).click()
      }

      const finalResult = await waitForSubjectiveResult(
        request,
        userAuthPayload.accessToken,
        sessionId,
        published.question.questionUid,
        (value) => value.ocrStatus === 'completed' && Boolean(String(value.ocrText || '').trim())
      )

      expect(finalResult.ocrStatus).toBe('completed')
      expect(String(finalResult.ocrText || '').trim().length).toBeGreaterThan(0)

      await page.reload()
      await expect(page.locator('.subjective-archive-section')).toBeVisible()
      await expect(page.locator('.subjective-archive-card')).toHaveCount(1)
      await expect(page.getByRole('button', { name: '重新识别', exact: true })).toHaveCount(0)
    } finally {
      if (userAuthPayload?.accessToken) {
        await deleteAccountByApi(request, userAuthPayload.accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
