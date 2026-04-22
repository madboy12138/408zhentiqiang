import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'

const EDGE_CHANNEL = 'msedge'
const DESKTOP_BROWSER_ENV_NAME = 'PLAYWRIGHT_DESKTOP_BROWSER'

function isExecutableFile(filePath) {
  if (!filePath) return false

  try {
    fs.accessSync(filePath, fs.constants.F_OK)
    return true
  } catch {
    return false
  }
}

function getWindowsEdgeCandidates() {
  return [
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    process.env['PROGRAMFILES(X86)'] &&
      path.join(process.env['PROGRAMFILES(X86)'], 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    process.env.ProgramFiles && path.join(process.env.ProgramFiles, 'Microsoft', 'Edge', 'Application', 'msedge.exe')
  ].filter(Boolean)
}

function findMicrosoftEdgeExecutablePath() {
  if (process.platform !== 'win32') return null
  return getWindowsEdgeCandidates().find((candidate) => isExecutableFile(candidate)) || null
}

export function resolveDesktopBrowserUse({ label = 'playwright' } = {}) {
  const preferredBrowser = String(process.env[DESKTOP_BROWSER_ENV_NAME] || 'auto')
    .trim()
    .toLowerCase()

  if (preferredBrowser === 'chromium') {
    console.log(`[${label}] browser=chromium`)
    return {
      browserName: 'chromium'
    }
  }

  const edgeExecutablePath = findMicrosoftEdgeExecutablePath()
  if (preferredBrowser !== 'edge' && preferredBrowser !== 'msedge' && !edgeExecutablePath) {
    console.warn(`[${label}] browser=chromium (Microsoft Edge not found)`)
    return {
      browserName: 'chromium'
    }
  }

  if (preferredBrowser === 'edge' || preferredBrowser === 'msedge') {
    if (edgeExecutablePath) {
      console.log(`[${label}] browser=${EDGE_CHANNEL}`)
      return {
        browserName: 'chromium',
        channel: EDGE_CHANNEL
      }
    }

    throw new Error(
      `${DESKTOP_BROWSER_ENV_NAME}=${preferredBrowser} but Microsoft Edge is unavailable.`
    )
  }

  if (edgeExecutablePath) {
    console.log(`[${label}] browser=${EDGE_CHANNEL}`)
    return {
      browserName: 'chromium',
      channel: EDGE_CHANNEL
    }
  }

  console.warn(`[${label}] browser=chromium (Microsoft Edge not found)`)
  return {
    browserName: 'chromium'
  }
}
