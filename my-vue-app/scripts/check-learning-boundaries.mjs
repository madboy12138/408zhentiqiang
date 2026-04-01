import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const srcRoot = path.resolve(__dirname, '../src')

const importPattern = /import\s+(?:[^'"]+from\s+)?['"]([^'"]+)['"]/g
const storeCallPattern = /\buse[A-Z][A-Za-z0-9]*Store\s*\(/
const fetchPattern = /\bfetch\s*\(/
const violations = []

function walk(dir, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      if (fullPath.includes(`${path.sep}admin`)) continue
      walk(fullPath, files)
      continue
    }

    if (/\.(js|vue)$/.test(entry.name)) {
      files.push(fullPath)
    }
  }

  return files
}

function resolveImport(fromFile, specifier) {
  if (!specifier.startsWith('.')) return specifier

  const fromDir = path.dirname(fromFile)
  const rawTarget = path.resolve(fromDir, specifier)
  const candidateFiles = [
    rawTarget,
    `${rawTarget}.js`,
    `${rawTarget}.vue`,
    path.join(rawTarget, 'index.js'),
    path.join(rawTarget, 'index.vue')
  ]

  return candidateFiles.find((candidate) => fs.existsSync(candidate)) || rawTarget
}

const sourceFiles = walk(srcRoot)
const allowedFetchFiles = new Set([
  path.join(srcRoot, 'services', 'apiClient.js'),
  path.join(srcRoot, 'repositories', 'adminApiClient.js')
])

function isPageComposable(relativePath) {
  return relativePath.startsWith(`composables${path.sep}pages${path.sep}`)
}

for (const file of sourceFiles) {
  const relativePath = path.relative(srcRoot, file)
  const code = fs.readFileSync(file, 'utf8')

  for (const match of code.matchAll(importPattern)) {
    const specifier = match[1]
    const resolved = resolveImport(file, specifier)
    const resolvedPath = typeof resolved === 'string' ? resolved : ''

    if (
      (relativePath.startsWith('views') || relativePath.startsWith('components')) &&
      (resolvedPath.includes(`${path.sep}repositories${path.sep}`) || resolvedPath.includes(`${path.sep}services${path.sep}`))
    ) {
      violations.push(`${relativePath}: view/component 直接依赖 data/service 层 -> ${specifier}`)
    }
  }

  if (relativePath.startsWith('composables') && !isPageComposable(relativePath) && storeCallPattern.test(code)) {
    violations.push(`${relativePath}: 非 store composable 内部调用了 useXxxStore()`)
  }

  if (fetchPattern.test(code) && !allowedFetchFiles.has(file)) {
    violations.push(`${relativePath}: 仅 shared transport client 可以直接调用 fetch()`)
  }
}

if (!violations.length) {
  console.log('BOUNDARY_CHECK_PASSED')
  process.exit(0)
}

console.error('BOUNDARY_CHECK_FAILED')
for (const violation of violations) {
  console.error(violation)
}

process.exit(1)
