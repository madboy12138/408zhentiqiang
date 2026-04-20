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

export async function polishSnippet({ rawText, pointTitle }) {
  return requestJson(`${BASE_PATH}/polish`, {
    method: 'POST',
    auth: true,
    data: {
      rawText: String(rawText || ''),
      pointTitle: pointTitle ? String(pointTitle) : null
    }
  })
}
