import syllabusDocument from '../../../../config/question-bank/syllabus.json'

function normalizeToken(value) {
  return String(value ?? '').trim()
}

function normalizeList(values) {
  return Array.isArray(values) ? values.map((value) => normalizeToken(value)).filter(Boolean) : []
}

function pushMapValue(map, key, value) {
  if (!key) return
  const list = map.get(key)
  if (list) {
    list.push(value)
    return
  }
  map.set(key, [value])
}

function normalizeChapter(rawChapter = {}) {
  return {
    number: normalizeToken(rawChapter.number),
    name: normalizeToken(rawChapter.name),
    shortName: normalizeToken(rawChapter.shortName) || normalizeToken(rawChapter.name),
    focus: normalizeToken(rawChapter.focus),
    points: []
  }
}

function decoratePoint(taxonomy, chapter, rawPoint = {}, order) {
  const chapterNumber = normalizeToken(rawPoint.chapterNumber) || chapter.number
  const pointNumber = normalizeToken(rawPoint.pointNumber)
  const subjectCode = normalizeToken(taxonomy.subjectCode) || normalizeToken(taxonomy.sectionCode)

  return Object.freeze({
    id: normalizeToken(rawPoint.id),
    name: normalizeToken(rawPoint.name),
    subject: taxonomy.displayName,
    subjectKey: taxonomy.sectionCode,
    subjectCode,
    taxonomyKey: taxonomy.key,
    examCode: taxonomy.examCode,
    examName: taxonomy.examName,
    sectionCode: taxonomy.sectionCode,
    sectionLabel: taxonomy.sectionLabel,
    chapterNumber,
    chapterName: chapter.name,
    chapterShortName: chapter.shortName,
    chapterFocus: chapter.focus,
    pointNumber,
    legacyIds: normalizeList(rawPoint.legacyIds),
    searchAliases: normalizeList(rawPoint.searchAliases),
    sourceRefs: normalizeList(rawPoint.sourceRefs),
    order,
    displayLabel: `${chapterNumber}.${pointNumber} ${normalizeToken(rawPoint.name)}`
  })
}

function normalizeTaxonomy(rawTaxonomy = {}) {
  const taxonomy = {
    key: normalizeToken(rawTaxonomy.key),
    examCode: normalizeToken(rawTaxonomy.examCode),
    examName: normalizeToken(rawTaxonomy.examName),
    sectionCode: normalizeToken(rawTaxonomy.sectionCode),
    sectionLabel: normalizeToken(rawTaxonomy.sectionLabel),
    subjectCode: normalizeToken(rawTaxonomy.subjectCode),
    displayName: normalizeToken(rawTaxonomy.displayName),
    legacyTaxonomyKeys: normalizeList(rawTaxonomy.legacyTaxonomyKeys),
    searchAliases: normalizeList(rawTaxonomy.searchAliases),
    sourceRefs: normalizeList(rawTaxonomy.sourceRefs),
    chapters: []
  }

  taxonomy.chapters = (Array.isArray(rawTaxonomy.chapters) ? rawTaxonomy.chapters : []).map((rawChapter) => {
    const chapter = normalizeChapter(rawChapter)
    chapter.points = (Array.isArray(rawChapter?.points) ? rawChapter.points : []).map((rawPoint, index) =>
      decoratePoint(taxonomy, chapter, rawPoint, index)
    )
    return Object.freeze(chapter)
  })

  return Object.freeze(taxonomy)
}

function normalizePointOptions(options = {}) {
  return {
    taxonomyKey: normalizeToken(options.taxonomyKey),
    examCode: normalizeToken(options.examCode),
    sectionCode: normalizeToken(options.sectionCode),
    subjectCode: normalizeToken(options.subjectCode),
    displayName: normalizeToken(options.displayName),
    legacyTaxonomyKey: normalizeToken(options.legacyTaxonomyKey)
  }
}

function hasTaxonomyContext(options = {}) {
  return Boolean(
    options.taxonomyKey ||
      options.examCode ||
      options.sectionCode ||
      options.subjectCode ||
      options.displayName ||
      options.legacyTaxonomyKey
  )
}

function taxonomyMatchesOptions(taxonomy, subjectName, options = {}) {
  if (subjectName && taxonomy.displayName !== subjectName) return false
  if (options.taxonomyKey && taxonomy.key !== options.taxonomyKey) return false
  if (options.examCode && taxonomy.examCode !== options.examCode) return false
  if (options.sectionCode && taxonomy.sectionCode !== options.sectionCode) return false
  if (options.subjectCode && taxonomy.subjectCode !== options.subjectCode) return false
  if (options.displayName && taxonomy.displayName !== options.displayName) return false
  if (options.legacyTaxonomyKey && !taxonomy.legacyTaxonomyKeys.includes(options.legacyTaxonomyKey)) return false
  return true
}

function pointMatchesOptions(point, options = {}) {
  if (options.taxonomyKey && point.taxonomyKey !== options.taxonomyKey) return false
  if (options.examCode && point.examCode !== options.examCode) return false
  if (options.sectionCode && point.sectionCode !== options.sectionCode) return false
  if (options.subjectCode && point.subjectCode !== options.subjectCode) return false
  if (options.displayName && point.subject !== options.displayName) return false
  return true
}

const rawTaxonomies = Array.isArray(syllabusDocument?.taxonomies) ? syllabusDocument.taxonomies : []

if (!rawTaxonomies.length) {
  throw new Error('Question bank syllabus config must define at least one taxonomy')
}

const taxonomyByKey = new Map()
const taxonomyByDisplayName = new Map()
const taxonomyByLegacyKey = new Map()
const pointById = new Map()
const pointIdsByLegacyId = new Map()
const taxonomyDefinitions = []
const syllabusEntries = []

for (const rawTaxonomy of rawTaxonomies) {
  const taxonomy = normalizeTaxonomy(rawTaxonomy)
  taxonomyDefinitions.push(taxonomy)
  taxonomyByKey.set(taxonomy.key, taxonomy)
  pushMapValue(taxonomyByDisplayName, taxonomy.displayName, taxonomy)

  for (const legacyKey of taxonomy.legacyTaxonomyKeys) {
    pushMapValue(taxonomyByLegacyKey, legacyKey, taxonomy)
  }

  for (const chapter of taxonomy.chapters) {
    for (const point of chapter.points) {
      pointById.set(point.id, point)
      syllabusEntries.push([point.id, point])
      for (const legacyId of point.legacyIds) {
        pushMapValue(pointIdsByLegacyId, legacyId, point.id)
      }
    }
  }
}

export const SYLLABUS = Object.freeze(Object.fromEntries(syllabusEntries))

function resolveTaxonomyByKey(subjectKey) {
  const normalizedKey = normalizeToken(subjectKey)
  if (!normalizedKey) return null

  if (taxonomyByKey.has(normalizedKey)) {
    return taxonomyByKey.get(normalizedKey)
  }

  const legacyMatches = taxonomyByLegacyKey.get(normalizedKey) || []
  if (legacyMatches.length === 1) {
    return legacyMatches[0]
  }

  const displayMatches = taxonomyByDisplayName.get(normalizedKey) || []
  if (displayMatches.length === 1) {
    return displayMatches[0]
  }

  return null
}

function resolveTaxonomyForSubject(subjectName, options = {}) {
  const normalizedSubjectName = normalizeToken(subjectName)
  const normalizedOptions = normalizePointOptions(options)

  if (normalizedOptions.taxonomyKey && taxonomyByKey.has(normalizedOptions.taxonomyKey)) {
    const scopedTaxonomy = taxonomyByKey.get(normalizedOptions.taxonomyKey)
    return taxonomyMatchesOptions(scopedTaxonomy, normalizedSubjectName, normalizedOptions) ? scopedTaxonomy : null
  }

  const candidates = taxonomyDefinitions.filter((taxonomy) =>
    taxonomyMatchesOptions(taxonomy, normalizedSubjectName, normalizedOptions)
  )

  if (candidates.length === 1) {
    return candidates[0]
  }

  if (!normalizedSubjectName && !hasTaxonomyContext(normalizedOptions)) {
    return null
  }

  return candidates[0] || null
}

function resolvePointCandidates(pointId, options = {}) {
  const normalizedPointId = normalizeToken(pointId)
  if (!normalizedPointId) return []

  const normalizedOptions = normalizePointOptions(options)

  if (pointById.has(normalizedPointId)) {
    const canonicalPoint = pointById.get(normalizedPointId)
    return pointMatchesOptions(canonicalPoint, normalizedOptions) ? [canonicalPoint] : []
  }

  return (pointIdsByLegacyId.get(normalizedPointId) || [])
    .map((candidateId) => pointById.get(candidateId))
    .filter((point) => point && pointMatchesOptions(point, normalizedOptions))
}

export function getSyllabusSubjectNameByKey(subjectKey) {
  return resolveTaxonomyByKey(subjectKey)?.displayName || ''
}

export function resolveSyllabusPointId(pointId, options = {}) {
  const candidates = resolvePointCandidates(pointId, options)
  return candidates.length === 1 ? candidates[0].id : ''
}

export function getSyllabusPointMeta(pointId, options = {}) {
  const candidates = resolvePointCandidates(pointId, options)
  if (!candidates.length) return null
  if (candidates.length === 1) return candidates[0]
  return {
    ...candidates[0],
    ambiguousCanonicalIds: candidates.map((candidate) => candidate.id)
  }
}

export function getSyllabusPointName(pointId, options = {}) {
  const meta = getSyllabusPointMeta(pointId, options)
  if (!meta || Array.isArray(meta.ambiguousCanonicalIds)) {
    return normalizeToken(pointId)
  }
  return meta.name || normalizeToken(pointId)
}

export function getOrderedPointEntriesBySubject(subjectName, options = {}) {
  const taxonomy = resolveTaxonomyForSubject(subjectName, options)
  if (!taxonomy) return []
  return taxonomy.chapters.flatMap((chapter) => chapter.points.map((point) => ({ ...point })))
}

export function getSyllabusTreeBySubject(subjectName, options = {}) {
  const taxonomy = resolveTaxonomyForSubject(subjectName, options)
  const orderedPoints = getOrderedPointEntriesBySubject(subjectName, options)

  if (!taxonomy) {
    return {
      subject: normalizeToken(subjectName),
      subjectKey: '',
      taxonomyKey: '',
      chapters: []
    }
  }

  const chapterMap = new Map(
    taxonomy.chapters.map((chapter) => [
      chapter.number,
      {
        id: `${taxonomy.key}-chapter-${chapter.number}`,
        name: chapter.name,
        shortName: chapter.shortName,
        displayName: `第${chapter.number}章 ${chapter.name}`,
        focus: chapter.focus,
        chapterNumber: chapter.number,
        points: []
      }
    ])
  )

  const fallbackChapter = {
    id: `${taxonomy.key}-chapter-misc`,
    name: '未归类章节',
    shortName: '未归类章节',
    displayName: '未归类章节',
    focus: '',
    chapterNumber: 'misc',
    points: []
  }

  for (const point of orderedPoints) {
    const chapter = chapterMap.get(point.chapterNumber)
    if (chapter) {
      chapter.points.push(point)
      continue
    }
    fallbackChapter.points.push(point)
  }

  const chapters = [...chapterMap.values()]
  if (fallbackChapter.points.length > 0) {
    chapters.push(fallbackChapter)
  }

  return {
    subject: taxonomy.displayName,
    subjectKey: taxonomy.sectionCode,
    taxonomyKey: taxonomy.key,
    examCode: taxonomy.examCode,
    chapters
  }
}
