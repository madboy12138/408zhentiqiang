import { getSyllabusTreeBySubject } from '../../data/questionBank/syllabus'
import { specialPracticeSubjectNameMap } from '../../utils/specialPracticeTreeBuilder'
import {
  getSectionLabel,
  getSectionOptions,
  getSectionTaxonomyKey,
  normalizeExamCode
} from './examConfig'

export function createDefaultGuideForm(examCode = '') {
  const normalizedExamCode = normalizeExamCode(examCode)
  const defaultSection = String(getSectionOptions(normalizedExamCode)[0]?.value || '')
  return {
    examCode: normalizedExamCode,
    kind: 'point',
    section: defaultSection,
    chapterNumber: '',
    pointId: '',
    title: '',
    summary: '',
    contentMarkdown: '',
    overwrite: true
  }
}

export function buildGuideTargetLabel(form) {
  const sectionLabel = getSectionLabel(form.examCode, form.section) || form.section || '未选择分册'
  if (form.kind === 'subject') {
    return `${sectionLabel} / 分册总览`
  }
  if (form.kind === 'chapter') {
    return `${sectionLabel} / 第 ${form.chapterNumber || '-'} 章`
  }
  return `${sectionLabel} / ${form.pointId || '未选择考点'}`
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

function resolveSyllabusSubject(examCode, section) {
  const taxonomyKey = getSectionTaxonomyKey(examCode, section)
  return specialPracticeSubjectNameMap[taxonomyKey] || ''
}

export function getGuideSectionOptions(examCode) {
  return getSectionOptions(examCode)
}

export function getGuideChapterOptions(examCode, section) {
  const syllabusSubject = resolveSyllabusSubject(examCode, section)
  return getSyllabusTreeBySubject(syllabusSubject)?.chapters || []
}

export function getGuidePointOptions(examCode, section, chapterNumber) {
  const chapter = getGuideChapterOptions(examCode, section).find((item) => item.chapterNumber === chapterNumber)
  return chapter?.points || []
}
