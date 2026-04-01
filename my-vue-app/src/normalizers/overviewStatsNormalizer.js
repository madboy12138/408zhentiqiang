function normalizeStatsBucket(item) {
  return {
    subject: item?.subject == null ? null : String(item.subject || ''),
    label: String(item?.label || ''),
    totalQuestions: Number(item?.totalQuestions ?? item?.total_questions ?? 0),
    submittedQuestions: Number(item?.submittedQuestions ?? item?.submitted_questions ?? 0),
    coverageRate: Number(item?.coverageRate ?? item?.coverage_rate ?? 0),
    objectiveSubmittedQuestions: Number(item?.objectiveSubmittedQuestions ?? item?.objective_submitted_questions ?? 0),
    subjectiveSubmittedQuestions: Number(item?.subjectiveSubmittedQuestions ?? item?.subjective_submitted_questions ?? 0),
    correctQuestions: Number(item?.correctQuestions ?? item?.correct_questions ?? 0),
    wrongQuestions: Number(item?.wrongQuestions ?? item?.wrong_questions ?? 0),
    objectiveAccuracy: Number(item?.objectiveAccuracy ?? item?.objective_accuracy ?? 0),
    correctRate: Number(
      item?.correctRate ?? item?.correct_rate ?? item?.objectiveAccuracy ?? item?.objective_accuracy ?? 0
    ),
    objectiveErrorRate: Number(item?.objectiveErrorRate ?? item?.objective_error_rate ?? 0),
    objectiveAttemptCount: Number(item?.objectiveAttemptCount ?? item?.objective_attempt_count ?? 0),
    correctAttempts: Number(item?.correctAttempts ?? item?.correct_attempts ?? 0),
    wrongAttempts: Number(item?.wrongAttempts ?? item?.wrong_attempts ?? 0),
    attemptAccuracy: Number(item?.attemptAccuracy ?? item?.attempt_accuracy ?? 0),
    attemptErrorRate: Number(item?.attemptErrorRate ?? item?.attempt_error_rate ?? 0),
    wrongCollected: Number(item?.wrongCollected ?? item?.wrong_collected ?? 0),
    statuses: {
      correct: Number(item?.statuses?.correct ?? 0),
      answered: Number(item?.statuses?.answered ?? 0),
      wrong: Number(item?.statuses?.wrong ?? 0),
      unanswered: Number(item?.statuses?.unanswered ?? 0)
    }
  }
}

export function normalizeOverviewStats(payload) {
  return {
    filters: {
      year:
        payload?.filters?.year == null && payload?.filters?.year == undefined
          ? null
          : Number(payload?.filters?.year ?? 0)
    },
    overview: normalizeStatsBucket(payload?.overview),
    subjects: Array.isArray(payload?.subjects) ? payload.subjects.map(normalizeStatsBucket) : []
  }
}
