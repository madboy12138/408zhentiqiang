import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '../../..')
const backendDir = path.resolve(repoRoot, 'backend')
const backendPython = path.resolve(backendDir, '.venv', 'Scripts', 'python.exe')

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

  execFileSync(backendPython, ['-c', script], {
    cwd: backendDir,
    stdio: 'pipe'
  })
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
            ExamSessionItem.question_type == "subjective",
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

  execFileSync(backendPython, ['-c', script], {
    cwd: backendDir,
    stdio: 'pipe'
  })
}
