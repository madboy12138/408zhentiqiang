import { useMockExamLandingSelectors } from './useMockExamLandingSelectors'
import {
  formatDateTime,
  formatDelta,
  formatMinutesCompact,
  formatMinutesLong,
  formatScore,
  toneColor,
  trendGlyph,
  trendTone
} from '../utils/mockExamLandingFormatters'

export function useMockExamLandingPresentation(options = {}) {
  return {
    formatScore,
    formatDateTime,
    formatMinutesCompact,
    formatMinutesLong,
    formatDelta,
    trendTone,
    trendGlyph,
    toneColor,
    ...useMockExamLandingSelectors(options)
  }
}
