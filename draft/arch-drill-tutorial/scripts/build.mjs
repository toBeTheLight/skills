#!/usr/bin/env node
/**
 * 把 nodes.json 注入 assets/template.html，生成单文件教程。
 *
 * 用法: node scripts/build.mjs <教程目录>
 *   读取 <教程目录>/nodes.json
 *   写出 <教程目录>/index.html
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const skillRoot = path.dirname(here)

const target = process.argv[2]
if (!target) {
  console.error('用法: node scripts/build.mjs <教程目录>')
  process.exit(2)
}

const dir = path.resolve(target)
const dataPath = path.join(dir, 'nodes.json')
const tplPath = path.join(skillRoot, 'assets', 'template.html')
const outPath = path.join(dir, 'index.html')

for (const p of [dataPath, tplPath]) {
  if (!fs.existsSync(p)) {
    console.error(`缺少文件: ${p}`)
    process.exit(1)
  }
}

let data
try {
  data = JSON.parse(fs.readFileSync(dataPath, 'utf8'))
} catch (e) {
  console.error(`nodes.json 解析失败: ${e.message}`)
  process.exit(1)
}

if (!data.root || !data.nodes || !data.nodes[data.root]) {
  console.error('nodes.json 缺少 root，或 root 指向不存在的节点')
  process.exit(1)
}

const payload = JSON.stringify(data).replace(/<\/script/gi, '<\\/script')
let html = fs.readFileSync(tplPath, 'utf8')
html = html
  .replace('__DATA__', payload)
  .replace('__N__', String(Object.keys(data.nodes).length))
  .replace('__P__', String((data.paths || []).length))

fs.writeFileSync(outPath, html, 'utf8')
console.log(`written: ${outPath}（${Object.keys(data.nodes).length} 节点 / ${(data.paths || []).length} 路径）`)
