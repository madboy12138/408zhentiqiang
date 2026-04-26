import process from 'node:process'

export function createDesktopChromiumUse() {
  const explicitChannel = String(process.env.PLAYWRIGHT_DESKTOP_CHANNEL || '').trim()
  const channel = explicitChannel
  const use = {
    browserName: 'chromium'
  }

  // Fresh POSIX installs use Playwright's bundled Chromium from `playwright install`.
  if (channel) {
    use.channel = channel
  }

  return use
}
