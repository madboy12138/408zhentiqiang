import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '../../../..')
const apiDir = path.resolve(repoRoot, 'apps', 'api')
const apiPython = path.resolve(apiDir, '.venv', 'Scripts', 'python.exe')

function normalizeRuntimeId(rawRuntimeId) {
  return String(rawRuntimeId || '')
    .trim()
    .replace(/[^A-Za-z0-9_.-]+/g, '-')
    .replace(/^[.-]+|[.-]+$/g, '') || 'default'
}

function resolveE2EDatabaseUrl() {
  const hasIsolatedRuntime = Boolean(
    String(process.env.ADMIN_E2E_RUNTIME_ROOT || '').trim() ||
    String(process.env.ADMIN_E2E_RUNTIME_ID || '').trim()
  )
  const backendPort = String(process.env.PLAYWRIGHT_BACKEND_PORT || '').trim()
  if (!hasIsolatedRuntime || !backendPort) {
    return process.env.DATABASE_URL || ''
  }

  const runtimeRoot = process.env.ADMIN_E2E_RUNTIME_ROOT
    ? path.resolve(process.env.ADMIN_E2E_RUNTIME_ROOT)
    : path.resolve(
      repoRoot,
      'artifacts',
      'admin-e2e-runtime',
      normalizeRuntimeId(process.env.ADMIN_E2E_RUNTIME_ID || `port-${backendPort}`)
    )

  return `sqlite:///${path.join(runtimeRoot, 'admin-e2e.db').replace(/\\/g, '/')}`
}

function buildBackendMutationEnv() {
  const databaseUrl = resolveE2EDatabaseUrl()
  const aiMockBaseUrl = String(
    process.env.SUBJECTIVE_GRADING_BASE_URL ||
      process.env.PLAYWRIGHT_WEB_AI_MOCK_BASE_URL ||
      process.env.PLAYWRIGHT_ADMIN_AI_MOCK_BASE_URL ||
      ''
  ).trim()
  const nextEnv = {
    ...process.env
  }

  if (databaseUrl) {
    nextEnv.DATABASE_URL = databaseUrl
  }

  if (aiMockBaseUrl) {
    nextEnv.SUBJECTIVE_OCR_API_KEY = nextEnv.SUBJECTIVE_OCR_API_KEY || 'e2e-dummy-key'
    nextEnv.SUBJECTIVE_OCR_BASE_URL = nextEnv.SUBJECTIVE_OCR_BASE_URL || aiMockBaseUrl
    nextEnv.SUBJECTIVE_OCR_MODEL = nextEnv.SUBJECTIVE_OCR_MODEL || 'e2e-ai-mock'
    nextEnv.SUBJECTIVE_GRADING_API_KEY = nextEnv.SUBJECTIVE_GRADING_API_KEY || 'e2e-dummy-key'
    nextEnv.SUBJECTIVE_GRADING_BASE_URL = nextEnv.SUBJECTIVE_GRADING_BASE_URL || aiMockBaseUrl
    nextEnv.SUBJECTIVE_GRADING_MODEL = nextEnv.SUBJECTIVE_GRADING_MODEL || 'e2e-ai-mock'
    nextEnv.RUBRIC_GENERATION_API_KEY = nextEnv.RUBRIC_GENERATION_API_KEY || 'e2e-dummy-key'
    nextEnv.RUBRIC_GENERATION_BASE_URL = nextEnv.RUBRIC_GENERATION_BASE_URL || aiMockBaseUrl
    nextEnv.RUBRIC_GENERATION_MODEL = nextEnv.RUBRIC_GENERATION_MODEL || 'e2e-ai-mock'
  }

  return nextEnv
}

function sleep(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms)
}

function runBackendMutationScript(script, options = {}) {
  const { timeout = 120_000, retries = 0, retryDelayMs = 750 } = options
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      return execFileSync(apiPython, ['-c', script], {
        cwd: apiDir,
        env: buildBackendMutationEnv(),
        stdio: 'pipe',
        timeout
      })
    } catch (error) {
      const stderr = String(error?.stderr || error?.message || '')
      if (!/database is locked/i.test(stderr) || attempt === retries) {
        throw error
      }
      sleep(retryDelayMs * (attempt + 1))
    }
  }
}

export function expireExamSessionInBackend(sessionId, secondsAgo = 120) {
  const safeSessionId = Number(sessionId || 0)
  const safeSecondsAgo = Math.max(1, Math.floor(Number(secondsAgo || 120)))

  if (!Number.isInteger(safeSessionId) || safeSessionId <= 0) {
    throw new Error(`无效的考试 sessionId: ${sessionId}`)
  }

  const script = `
from datetime import datetime, timedelta, timezone

from app.db.runtime import SessionLocal
from app.models.exam_session import ExamSession

db = SessionLocal()
try:
    session = db.get(ExamSession, ${safeSessionId})
    if not session:
        raise SystemExit("session_not_found")
    session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=${safeSecondsAgo})
    db.add(session)
    db.commit()
finally:
    db.close()
`

  runBackendMutationScript(script)
}

export function markExamSessionReviewedInBackend(sessionId) {
  const safeSessionId = Number(sessionId || 0)

  if (!Number.isInteger(safeSessionId) || safeSessionId <= 0) {
    throw new Error(`无效的考试 sessionId: ${sessionId}`)
  }

  const script = `
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.runtime import SessionLocal
from app.models.exam_session import ExamSession, ExamSessionAnswer, ExamSessionItem

db = SessionLocal()
try:
    session = db.get(ExamSession, ${safeSessionId})
    if not session:
        raise SystemExit("session_not_found")

    session.reviewed_at = datetime.now(timezone.utc)
    db.add(session)

    subjective_items = db.scalars(
        select(ExamSessionItem).where(
            ExamSessionItem.session_id == ${safeSessionId},
            ExamSessionItem.answer_type == "structured_text",
        )
    ).all()
    subjective_question_uids = {item.question_uid for item in subjective_items}
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == ${safeSessionId})).all()

    for answer in answers:
        if answer.question_uid not in subjective_question_uids:
            continue
        answer.subjective_grading_status = "graded"
        answer.subjective_grading_summary = ""
        answer.subjective_grading_result = {}
        answer.subjective_grading_error = ""
        answer.subjective_graded_at = datetime.now(timezone.utc)
        db.add(answer)

    db.commit()
finally:
    db.close()
`

  runBackendMutationScript(script, { retries: 6 })
}

export function completeSubjectiveGradingInBackend(sessionId) {
  const safeSessionId = Number(sessionId || 0)

  if (!Number.isInteger(safeSessionId) || safeSessionId <= 0) {
    throw new Error(`无效的考试 sessionId: ${sessionId}`)
  }

  const script = `
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.runtime import SessionLocal
from app.models.exam_session import ExamSession, ExamSessionAnswer, ExamSessionItem

db = SessionLocal()
try:
    session = db.get(ExamSession, ${safeSessionId})
    if not session:
        raise SystemExit("session_not_found")

    subjective_items = db.scalars(
        select(ExamSessionItem).where(
            ExamSessionItem.session_id == ${safeSessionId},
            ExamSessionItem.answer_type == "structured_text",
        )
    ).all()
    subjective_question_uids = {item.question_uid for item in subjective_items}
    answers = db.scalars(select(ExamSessionAnswer).where(ExamSessionAnswer.session_id == ${safeSessionId})).all()

    for answer in answers:
        if answer.question_uid not in subjective_question_uids:
            continue
        answer.subjective_grading_status = "graded"
        answer.subjective_grading_summary = answer.subjective_grading_summary or "E2E mock：主观题判卷已完成。"
        answer.subjective_grading_result = answer.subjective_grading_result or {}
        answer.subjective_grading_error = ""
        answer.subjective_graded_at = datetime.now(timezone.utc)
        answer.score_awarded = int(answer.score_awarded or 0)
        db.add(answer)

    db.commit()
finally:
    db.close()
`

  runBackendMutationScript(script, { timeout: 120_000, retries: 8, retryDelayMs: 1000 })
}
