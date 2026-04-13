function normalizeStatsBucket(item) {
  return {
    section: item?.section == null ? String(item?.subject || '') : String(item?.section || ''),
    subject: item?.section == null ? String(item?.subject || '') : String(item?.section || ''),
    label: String(item?.label || ''),
    totalQuestions: Number(item?.totalQuestions ?? 0),
    submittedQuestions: Number(item?.submittedQuestions ?? 0),
    coverageRate: Number(item?.coverageRate ?? 0),
    objectiveSubmittedQuestions: Number(item?.objectiveSubmittedQuestions ?? 0),
    subjectiveSubmittedQuestions: Number(item?.subjectiveSubmittedQuestions ?? 0),
    correctQuestions: Number(item?.correctQuestions ?? 0),
    wrongQuestions: Number(item?.wrongQuestions ?? 0),
    objectiveAccuracy: Number(item?.objectiveAccuracy ?? 0),
    correctRate: Number(
      item?.correctRate ?? item?.objectiveAccuracy ?? 0
    ),
    objectiveErrorRate: Number(item?.objectiveErrorRate ?? 0),
    objectiveAttemptCount: Number(item?.objectiveAttemptCount ?? 0),
    correctAttempts: Number(item?.correctAttempts ?? 0),
    wrongAttempts: Number(item?.wrongAttempts ?? 0),
    attemptAccuracy: Number(item?.attemptAccuracy ?? 0),
    attemptErrorRate: Number(item?.attemptErrorRate ?? 0),
    wrongCollected: Number(item?.wrongCollected ?? 0),
    statuses: {
      correct: Number(item?.statuses?.correct ?? 0),
      answered: Number(item?.statuses?.answered ?? 0),
      wrong: Number(item?.statuses?.wrong ?? 0),
      unanswered: Number(item?.statuses?.unanswered ?? 0)
    }
  }
}

export function normalizeOverviewStats(payload) {
  const buckets = Array.isArray(payload?.sections) ? payload.sections : payload?.subjects
  return {
    filters: {
      examCode: String(payload?.filters?.examCode || ''),
      year:
        payload?.filters?.year == null && payload?.filters?.year == undefined
          ? null
          : Number(payload?.filters?.year ?? 0)
    },
    overview: normalizeStatsBucket(payload?.overview),
    sections: Array.isArray(buckets) ? buckets.map(normalizeStatsBucket) : [],
    subjects: Array.isArray(buckets) ? buckets.map(normalizeStatsBucket) : []
  }
}
