import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const srcRoot = path.resolve(__dirname, '../src')

const importPattern = /import\s+(?:[^'"]+from\s+)?['"]([^'"]+)['"]/g
const sourceFiles = []

function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      if (fullPath.includes(`${path.sep}admin`)) continue
      walk(fullPath)
      continue
    }

    if (/\.(js|vue)$/.test(entry.name)) {
      sourceFiles.push(fullPath)
    }
  }
}

function resolveImport(fromFile, specifier) {
  if (!specifier.startsWith('.')) return null

  const fromDir = path.dirname(fromFile)
  const rawTarget = path.resolve(fromDir, specifier)
  const candidateFiles = [
    rawTarget,
    `${rawTarget}.js`,
    `${rawTarget}.vue`,
    path.join(rawTarget, 'index.js'),
    path.join(rawTarget, 'index.vue')
  ]

  return candidateFiles.find((candidate) => fs.existsSync(candidate)) || null
}

walk(srcRoot)

const graph = new Map()
for (const file of sourceFiles) {
  const code = fs.readFileSync(file, 'utf8')
  const dependencies = new Set()

  for (const match of code.matchAll(importPattern)) {
    const resolved = resolveImport(file, match[1])
    if (resolved && sourceFiles.includes(resolved)) {
      dependencies.add(resolved)
    }
  }

  graph.set(file, [...dependencies])
}

const visited = new Set()
const stack = []
const cycles = []

function visit(node) {
  if (stack.includes(node)) {
    const cycleStart = stack.indexOf(node)
    cycles.push([...stack.slice(cycleStart), node])
    return
  }

  if (visited.has(node)) return
  visited.add(node)
  stack.push(node)

  for (const dependency of graph.get(node) || []) {
    visit(dependency)
  }

  stack.pop()
}

for (const node of graph.keys()) {
  visit(node)
}

if (!cycles.length) {
  console.log('NO_CYCLES_FOUND')
  process.exit(0)
}

console.error('CYCLES_DETECTED')
for (const cycle of cycles) {
  console.error(cycle.map((item) => path.relative(srcRoot, item)).join(' -> '))
}

process.exit(1)
