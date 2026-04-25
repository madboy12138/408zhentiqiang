import { getExamWorkspaceCard } from '@zhentiqiang/frontend-shared/exams/workspace'
import { normalizeExamCode } from '../router/examRouteContext'

const FALLBACK_ACCENT_TONE = 'blue'

export const WORKSPACE_ACCENT_STYLES = Object.freeze({
  blue: {
    accent: '#2563eb',
    accentSoft: '#dbeafe',
    accentMuted: '#eff6ff',
    accentStrong: '#1d4ed8',
    accentContrast: '#0f172a',
    border: 'rgba(37, 99, 235, 0.18)',
    glow: 'rgba(37, 99, 235, 0.12)',
    illustrationStart: '#60a5fa',
    illustrationEnd: '#2563eb',
    illustrationAlt: '#38bdf8',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(244, 249, 255, 0.98) 100%)'
  },
  indigo: {
    accent: '#5b5bd6',
    accentSoft: '#e5e7ff',
    accentMuted: '#f5f3ff',
    accentStrong: '#4338ca',
    accentContrast: '#0f172a',
    border: 'rgba(91, 91, 214, 0.2)',
    glow: 'rgba(91, 91, 214, 0.14)',
    illustrationStart: '#818cf8',
    illustrationEnd: '#5b5bd6',
    illustrationAlt: '#a855f7',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(246, 244, 255, 0.98) 100%)'
  },
  teal: {
    accent: '#0f9f8f',
    accentSoft: '#ccfbf1',
    accentMuted: '#f0fdfa',
    accentStrong: '#0f766e',
    accentContrast: '#0f172a',
    border: 'rgba(15, 159, 143, 0.2)',
    glow: 'rgba(13, 148, 136, 0.14)',
    illustrationStart: '#2dd4bf',
    illustrationEnd: '#0f9f8f',
    illustrationAlt: '#34d399',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(241, 253, 250, 0.98) 100%)'
  },
  orange: {
    accent: '#ea580c',
    accentSoft: '#ffedd5',
    accentMuted: '#fff7ed',
    accentStrong: '#c2410c',
    accentContrast: '#0f172a',
    border: 'rgba(234, 88, 12, 0.2)',
    glow: 'rgba(234, 88, 12, 0.13)',
    illustrationStart: '#fb923c',
    illustrationEnd: '#ea580c',
    illustrationAlt: '#ef4444',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(255, 246, 238, 0.98) 100%)'
  }
})

export function resolveWorkspaceAccentPalette(input) {
  const tone = String(typeof input === 'string' ? input : input?.accentTone || '').trim().toLowerCase()
  return WORKSPACE_ACCENT_STYLES[tone] || WORKSPACE_ACCENT_STYLES[FALLBACK_ACCENT_TONE]
}

export function buildWorkspaceAccentStyle(input) {
  const accent = resolveWorkspaceAccentPalette(input)
  return {
    '--card-accent': accent.accent,
    '--card-accent-soft': accent.accentSoft,
    '--card-accent-muted': accent.accentMuted,
    '--card-accent-strong': accent.accentStrong,
    '--card-accent-contrast': accent.accentContrast,
    '--card-border': accent.border,
    '--card-glow': accent.glow,
    '--card-gradient': accent.gradient,
    '--card-illustration-start': accent.illustrationStart,
    '--card-illustration-end': accent.illustrationEnd,
    '--card-illustration-alt': accent.illustrationAlt
  }
}

export function getWorkspaceCardByExamCode(examCode) {
  const normalizedCode = normalizeExamCode(examCode)
  return getExamWorkspaceCard(normalizedCode)
}

export function buildWorkspaceDisplayCard(examCode) {
  const normalizedCode = normalizeExamCode(examCode)
  if (!normalizedCode) return null

  const workspaceCard = getExamWorkspaceCard(normalizedCode)
  if (!workspaceCard) return null

  return {
    code: normalizedCode,
    title: workspaceCard.title,
    subtitle: workspaceCard.subtitle,
    iconKey: workspaceCard.iconKey,
    accentTone: workspaceCard.accentTone,
    categoryKey: workspaceCard.categoryKey,
    categoryLabel: workspaceCard.categoryLabel,
    accentStyle: buildWorkspaceAccentStyle(workspaceCard)
  }
}

export function getWorkspaceVisualByExamCode(examCode) {
  const workspaceCard = getWorkspaceCardByExamCode(examCode)
  return {
    workspaceCard,
    accentStyle: buildWorkspaceAccentStyle(workspaceCard),
    accentPalette: resolveWorkspaceAccentPalette(workspaceCard)
  }
}
