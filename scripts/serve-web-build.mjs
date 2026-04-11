import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptsDir = path.dirname(fileURLToPath(import.meta.url))
const repoRoot = path.resolve(scriptsDir, '..')
const distDir = path.resolve(repoRoot, 'apps', 'web', 'dist')
const listenHost = process.env.PUBLIC_WEB_HOST || '127.0.0.1'
const listenPort = Number(process.env.PUBLIC_WEB_PORT || 5173)
const backendHost = process.env.PUBLIC_BACKEND_HOST || '127.0.0.1'
const backendPort = Number(process.env.PUBLIC_BACKEND_PORT || 8000)

const backendPrefixes = ['/api/', '/question-assets/', '/guide-assets/', '/uploads/']
const mimeTypes = new Map([
  ['.html', 'text/html; charset=utf-8'],
  ['.js', 'text/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'],
  ['.json', 'application/json; charset=utf-8'],
  ['.svg', 'image/svg+xml'],
  ['.png', 'image/png'],
  ['.jpg', 'image/jpeg'],
  ['.jpeg', 'image/jpeg'],
  ['.gif', 'image/gif'],
  ['.webp', 'image/webp'],
  ['.ico', 'image/x-icon'],
  ['.woff', 'font/woff'],
  ['.woff2', 'font/woff2'],
  ['.ttf', 'font/ttf'],
  ['.txt', 'text/plain; charset=utf-8']
])

function shouldProxyToBackend(urlPath = '/') {
  return backendPrefixes.some((prefix) => urlPath.startsWith(prefix))
}

function safeDecodeURIComponent(value = '') {
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

function resolveFilePath(urlPath = '/') {
  const cleanPath = safeDecodeURIComponent(urlPath.split('?')[0] || '/')
  const normalizedPath = cleanPath === '/' ? '/index.html' : cleanPath
  const joinedPath = path.join(distDir, normalizedPath)
  const resolvedPath = path.resolve(joinedPath)

  if (!resolvedPath.startsWith(distDir)) {
    return null
  }

  return resolvedPath
}

function sendFile(filePath, response) {
  const extension = path.extname(filePath).toLowerCase()
  const contentType = mimeTypes.get(extension) || 'application/octet-stream'
  response.writeHead(200, {
    'Content-Type': contentType
  })
  fs.createReadStream(filePath).pipe(response)
}

function serveStatic(urlPath, response) {
  const filePath = resolveFilePath(urlPath)
  if (filePath && fs.existsSync(filePath) && fs.statSync(filePath).isFile()) {
    sendFile(filePath, response)
    return
  }

  const hasExplicitExtension = path.extname(urlPath.split('?')[0] || '') !== ''
  if (hasExplicitExtension) {
    response.writeHead(404, {
      'Content-Type': 'text/plain; charset=utf-8'
    })
    response.end('Not Found')
    return
  }

  sendFile(path.join(distDir, 'index.html'), response)
}

function proxyToBackend(request, response) {
  const upstream = http.request(
    {
      hostname: backendHost,
      port: backendPort,
      method: request.method,
      path: request.url,
      headers: {
        ...request.headers,
        host: `${backendHost}:${backendPort}`
      }
    },
    (upstreamResponse) => {
      response.writeHead(upstreamResponse.statusCode || 502, upstreamResponse.headers)
      upstreamResponse.pipe(response)
    }
  )

  upstream.on('error', (error) => {
    if (!response.headersSent) {
      response.writeHead(502, {
        'Content-Type': 'text/plain; charset=utf-8'
      })
    }
    response.end(`Backend proxy error: ${error.message}`)
  })

  request.pipe(upstream)
}

if (!fs.existsSync(path.join(distDir, 'index.html'))) {
  console.error(`[serve-web-build] dist entry was not found: ${path.join(distDir, 'index.html')}`)
  process.exit(1)
}

const server = http.createServer((request, response) => {
  const urlPath = request.url || '/'
  if (shouldProxyToBackend(urlPath)) {
    proxyToBackend(request, response)
    return
  }

  serveStatic(urlPath, response)
})

server.listen(listenPort, listenHost, () => {
  console.log(`[serve-web-build] listening on http://${listenHost}:${listenPort}`)
  console.log(`[serve-web-build] dist=${distDir}`)
  console.log(`[serve-web-build] backend=http://${backendHost}:${backendPort}`)
})

