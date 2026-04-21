import { requestJson } from '../services/apiClient'

const BASE_PATH = '/api/v1/notes'

function buildQuery({ examCode, pointId }) {
  return {
    examCode: String(examCode || '').trim(),
    pointId: String(pointId || '').trim()
  }
}

export async function fetchNote({ examCode, pointId }) {
  return requestJson(BASE_PATH, {
    auth: true,
    query: buildQuery({ examCode, pointId })
  })
}

export async function saveNote({ examCode, pointId, contentMarkdown }) {
  return requestJson(BASE_PATH, {
    method: 'PUT',
    auth: true,
    query: buildQuery({ examCode, pointId }),
    data: { contentMarkdown: String(contentMarkdown || '') }
  })
}

export async function uploadNoteImage(file) {
  const form = new FormData()
  form.append('file', file)
  return requestJson(`${BASE_PATH}/upload-image`, {
    method: 'POST',
    auth: true,
    body: form
  })
}

export async function searchNotes({ examCode, keyword, limit }) {
  const query = {
    examCode: String(examCode || '').trim(),
    keyword: String(keyword || '').trim()
  }
  if (Number.isFinite(limit) && limit > 0) {
    query.limit = Math.floor(limit)
  }
  return requestJson(`${BASE_PATH}/search`, {
    auth: true,
    query
  })
}
