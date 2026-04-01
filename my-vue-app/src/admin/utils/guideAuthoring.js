import { getSyllabusTreeBySubject } from '../../data/questionBank/syllabus'
import { specialPracticeSubjectNameMap } from '../../utils/specialPracticeTreeBuilder'

export const SUBJECT_OPTIONS = Object.entries(specialPracticeSubjectNameMap).map(([value, label]) => ({ value, label }))

export function createDefaultGuideForm() {
  return {
    kind: 'point',
    subject: 'ds',
    chapterNumber: '1',
    pointId: 'DS-1-1',
    title: '',
    summary: '',
    contentMarkdown: '',
    overwrite: true
  }
}

export function buildGuideTargetLabel(form) {
  if (form.kind === 'subject') {
    return `${specialPracticeSubjectNameMap[form.subject] || form.subject} / 学科总览`
  }
  if (form.kind === 'chapter') {
    return `${specialPracticeSubjectNameMap[form.subject] || form.subject} / 第 ${form.chapterNumber} 章`
  }
  return `${specialPracticeSubjectNameMap[form.subject] || form.subject} / ${form.pointId}`
}

export function formatGuideLoadedFrom(loadedFrom) {
  if (loadedFrom === 'markdown') return '源文件'
  if (loadedFrom === 'database') return '已发布内容'
  return '当前内容'
}

export function syncGuideStatusTone(status) {
  if (status === 'synced') return 'success'
  if (status === 'mismatch') return 'warn'
  return 'info'
}

export function formatGuideSyncStatus(status) {
  if (status === 'synced') return '源文件与已发布内容一致'
  if (status === 'mismatch') return '源文件已更新，待发布'
  if (status === 'markdown-only') return '仅保存了源文件'
  if (status === 'database-only') return '仅存在已发布内容'
  return '待确认'
}

export function getGuideChapterOptions(subject) {
  return getSyllabusTreeBySubject(specialPracticeSubjectNameMap[subject] || '')?.chapters || []
}

export function getGuidePointOptions(subject, chapterNumber) {
  const chapter = getGuideChapterOptions(subject).find((item) => item.chapterNumber === chapterNumber)
  return chapter?.points || []
}
