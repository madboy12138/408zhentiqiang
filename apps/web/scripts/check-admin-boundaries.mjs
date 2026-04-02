import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const srcRoot = path.resolve(__dirname, '../src')

const importPattern = /import\s+(?:[^'"]+from\s+)?['"]([^'"]+)['"]/g
const storeCallPattern = /\buseAdmin[A-Z][A-Za-z0-9]*Store\s*\(/
const fetchPattern = /\bfetch\s*\(/
const violations = []

function walk(dir, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name)
    if (entry.isDirectory()) {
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

function isAdminSurface(relativePath) {
  return (
    relativePath.startsWith(`admin${path.sep}`) ||
    relativePath.startsWith(`views${path.sep}Admin`) ||
    relativePath.startsWith(`layouts${path.sep}Admin`)
  )
}

function isAdminViewLike(relativePath) {
  return (
    (relativePath.startsWith(`admin${path.sep}`) && relativePath.endsWith('.vue')) ||
    relativePath.startsWith(`views${path.sep}Admin`) ||
    relativePath.startsWith(`layouts${path.sep}Admin`)
  )
}

const sourceFiles = walk(srcRoot)
const allowedFetchFiles = new Set([
  path.join(srcRoot, 'services', 'apiClient.js'),
  path.join(srcRoot, 'repositories', 'adminApiClient.js')
])

for (const file of sourceFiles) {
  const relativePath = path.relative(srcRoot, file)
  if (!isAdminSurface(relativePath)) continue

  const code = fs.readFileSync(file, 'utf8')

  for (const match of code.matchAll(importPattern)) {
    const specifier = match[1]
    const resolved = resolveImport(file, specifier)
    const resolvedPath = typeof resolved === 'string' ? resolved : ''

    if (
      isAdminViewLike(relativePath) &&
      (resolvedPath.includes(`${path.sep}repositories${path.sep}`) || resolvedPath.includes(`${path.sep}services${path.sep}`))
    ) {
      violations.push(`${relativePath}: admin view/component/layout 直接依赖 data/service 层 -> ${specifier}`)
    }
  }

  if (relativePath.startsWith(`admin${path.sep}composables${path.sep}`) && storeCallPattern.test(code)) {
    violations.push(`${relativePath}: admin 非 store composable 内部调用了 useAdminXxxStore()`)
  }

  if (fetchPattern.test(code) && !allowedFetchFiles.has(file)) {
    violations.push(`${relativePath}: 管理端只有 repository transport 可以直接调用 fetch()`)
  }
}

if (!violations.length) {
  console.log('ADMIN_BOUNDARY_CHECK_PASSED')
  process.exit(0)
}

console.error('ADMIN_BOUNDARY_CHECK_FAILED')
for (const violation of violations) {
  console.error(violation)
}

process.exit(1)
