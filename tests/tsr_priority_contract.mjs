// Offline browser contracts. RC11_CONTRACT_ROOT may point at a candidate checkout.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {test} from 'node:test'
import vm from 'node:vm'

const root = process.env.RC11_CONTRACT_ROOT || fileURLToPath(new URL('../', import.meta.url))
const folder = join(root, 'dashboard/static/tsr-loop')
const plugin = readFileSync(join(folder, 'priority.js'), 'utf8')
const html = readFileSync(join(folder, 'index.html'), 'utf8')
const entry = html.match(/<script>([\s\S]*?)<\/script>\s*<\/html>/)[1]
const model = 'rc10m-front-v1-4178ea42ca6b-acb72cb22996'
const task = '123456789a'
const tick = () => new Promise(resolve => setImmediate(resolve))

function fixture(count = 15, copies = 1) {
  const rows = [], results = []
  for (let i = 0; i < count; i++) {
    const primary = {bbox: [8, 8, 32, 32], conf: .89, usable: i !== 2,
      shape: i === 2 ? 'unknown' : 'square', group: 'priority'}
    const reserve = {bbox: [51, 3, 63, 15], conf: .99, usable: false, shape: 'unknown', group: 'reserve'}
    const source = {file: '牌 ' + i + '.jpg', path: '/synthetic/牌 ' + i + '.jpg',
      stem: 'rc10m_' + task + '_' + String(i).padStart(6, '0'), sha: i.toString(16).padStart(64, '0'),
      width: 128, height: 96}
    // Mixed, reserve only, priority with unknown shape, then ordinary usable hits.
    const template = i === 0 ? [primary, reserve] : i === 1 ? [reserve] : [primary]
    const boxes = Array.from({length: copies}, () => structuredClone(template)).flat()
    const usable = boxes.filter(b => b.usable).length
    rows.push({...source, primary: boxes.filter(b => b.group === 'priority').length,
      boxes, simulatable: usable > 0})
    if (usable) results.push({...source, task, country: 'RO', model, cut: .89, min_px: 24,
      seq: 'synthetic', n: boxes.length, usable, review_required: false,
      dets: boxes.map(({group, ...b}) => ({...b, class: 'traffic sign',
        w: b.bbox[2] - b.bbox[0], h: b.bbox[3] - b.bbox[1]}))})
  }
  const meta = {schema: 'tsr-priority-1', rule: 'large24', version: model, revision: 'a'.repeat(16),
    country: 'RO', cut: .89, task, primary: rows.filter(r => r.primary).length,
    reserve_only: rows.filter(r => !r.primary).length, simulatable: results.length,
    primary_boxes: rows.reduce((n, r) => n + r.primary, 0),
    reserve_boxes: rows.reduce((n, r) => n + r.boxes.length - r.primary, 0)}
  const progress = {ok: true, finished: true, total: count, done: count, hits: rows.length,
    usable: results.length, model, country: 'RO', cut: .89, min_px: 24, priority: meta, results,
    samples: [], review_required: false, materials: {available: true, classes: ['sign'], count: 1}}
  const doc = JSON.parse(JSON.stringify({...progress, priority_index: {meta, rows, training_eligible: false}}))
  return {doc, progress}
}

// A minimal in-memory page. It intercepts every request and captures Blob downloads.
function browser({doc, progress}, {includePlugin = true, hold = false} = {}) {
  const controls = new Map(), requests = [], downloads = [], blobs = []
  let receive
  const pending = new Promise(resolve => { receive = resolve })
  class Element {
    children = []
    style = {}
    value = ''
    className = ''
    text = ''
    classList = {add: name => { this.className += ' ' + name }}
    constructor(tag) { this.tag = tag }
    set textContent(text) { this.text = String(text); this.children = [] }
    get textContent() { return this.text + this.children.map(x => x.textContent).join('') }
    append(...args) { this.children.push(...args) }
    add(...args) { this.append(...args) }
    replaceChildren(...args) { this.text = ''; this.children = args }
    setAttribute(name, value) { this[name] = value }
    scrollIntoView() { this.scrolled = true }
    click() {
      assert.ok(!this.disabled, 'clicked disabled control')
      if (this.download) downloads.push({name: this.download, blob: blobs[this.href]})
      else return this.onclick()
    }
  }
  function element(id) {
    if (!controls.has(id)) controls.set(id, new Element(id))
    return controls.get(id)
  }
  async function fetch(path, options) {
    const url = new URL(path, 'https://offline.invalid/static/tsr-loop/')
    const name = url.pathname.split('/').at(-1)
    assert.equal(options?.method ?? 'GET', 'GET', 'viewing and exporting must be read-only')
    requests.push(name)
    const payloads = {
      countries: {ok: true, countries: [{code: 'RO', name: 'Romania'}]},
      'countries.json': {generic: .89, thresholds: {}, existing: ['RO'], aliases: {}, directories: {}},
      library: {countries: [{country: 'RO', count: 1}]}, detect_jobs: {jobs: []},
      prescreen_progress: progress, prescreen_result: doc, job_detail: {source_root: '/synthetic'},
      task_review: {ok: true, reviews: {}},
    }
    assert.ok(Object.hasOwn(payloads, name), 'unexpected request ' + name)
    if (name === 'prescreen_result') {
      assert.equal(url.searchParams.get('task'), task)
      if (hold) await pending
    }
    return {ok: true, json: async () => payloads[name]}
  }
  const sandbox = vm.createContext({
    document: {getElementById: element, createElement: tag => new Element(tag)},
    URLSearchParams, Blob, fetch, Option: Element,
    URL: {createObjectURL: blob => blobs.push(blob) - 1, revokeObjectURL: () => {}},
    location: {search: '?task=' + task, pathname: '/static/tsr-loop/index.html'},
    history: {replaceState() {}}, setTimeout: cb => cb(),
    countryHints: () => [], materialEntry: lib => lib[0],
  })
  if (includePlugin) vm.runInContext(plugin, sandbox)
  const start = () => vm.runInContext(entry, sandbox)
  return {start, element, requests, downloads, receive, api: sandbox.TsrPriority}
}

const descendants = el => [el, ...el.children.flatMap(descendants)]
const buttons = (el, label) => descendants(el).filter(n => n.tag === 'button' && n.textContent === label)
function button(el, label) {
  const found = buttons(el, label)
  assert.equal(found.length, 1, 'expected one ' + label)
  return found[0]
}

test('three downloads contain all matching boxes, including later pages, with no new eligibility', async () => {
  const input = fixture()
  const snapshot = JSON.stringify(input)
  const page = browser(input)
  await page.start()
  await tick()
  const mining = page.element('mining')
  const requestCount = page.requests.length
  const exported = {}
  for (const [label, key, frames, boxes] of [
    ['精准优先', 'priority', 14, 14], ['补充目标', 'reserve', 2, 2], ['全部命中', 'all', 15, 16],
  ]) {
    button(mining, label).click()
    button(mining, '导出当前集合 JSON').click()
    const {name, blob} = page.downloads.at(-1)
    assert.equal(name, 'TSR-' + task + '-' + key + '.json')
    const result = JSON.parse(await blob.text())
    exported[key] = result
    assert.equal(result.schema, 'tsr-mining-export-1')
    assert.equal(result.selection, key)
    assert.deepEqual(result.source, input.progress.priority)
    assert.equal(result.training_eligible, false)
    assert.equal(result.labels_complete, false)
    assert.equal(result.selected_frames, frames)
    assert.equal(result.selected_boxes, boxes)
    assert.equal(result.rows.length, frames)
    assert.equal(result.rows.flatMap(r => r.boxes).length, boxes)
    assert.ok(result.rows.every(r => r.boxes.every(b => key === 'all' || b.group === key)))
    if (key === 'reserve') {
      assert.equal(result.rows[0].simulatable, false)
      assert.equal(result.rows[0].frame_simulatable, true)
      assert.equal(buttons(mining, '定位到仿真候选').length, 0)
    }
  }
  const entries = result => result.rows.flatMap(r => r.boxes.map(b => JSON.stringify([r.stem, b])))
  assert.deepEqual(entries(exported.all).sort(), [...entries(exported.priority), ...entries(exported.reserve)].sort())
  assert.equal(JSON.stringify(input), snapshot)
  assert.equal(page.requests.length, requestCount)
  assert.equal(page.downloads.length, 3)
})

test('jump from page two uses canonical stem without selecting or authorizing the frame', async () => {
  const input = fixture()
  const page = browser(input)
  await page.start()
  await tick()
  const mining = page.element('mining')
  button(mining, '下一页').click()
  buttons(mining, '定位到仿真候选').at(-1).click()
  const grid = page.element('grid')
  assert.equal(grid.children.length, 1)
  const card = grid.children[0]
  assert.ok(card.scrolled)
  assert.match(card.className, /from-mining/)
  assert.ok(card.textContent.includes(input.doc.results.at(-1).file))
  assert.equal(descendants(card).find(n => n.type === 'checkbox').checked, false)
  assert.equal(page.element('sim').disabled, true)
})

test('legacy tasks and missing optional script keep the original review intact', async () => {
  for (const includePlugin of [true, false]) {
    const input = fixture()
    if (includePlugin) {
      delete input.progress.priority
      delete input.doc.priority_index
    }
    const page = browser(input, {includePlugin})
    await page.start()
    assert.equal(page.element('review').hidden, false)
    assert.equal(page.element('grid').children.length, 12)
    assert.ok(!page.requests.includes('prescreen_result'))
    assert.equal(page.element('detect').disabled, false)
  }
})

test('slow optional result cannot block the original review or repopulate a reset task', async () => {
  const page = browser(fixture(), {hold: true})
  const boot = page.start()
  await tick()
  assert.ok(page.requests.includes('prescreen_result'))
  assert.ok(page.requests.includes('job_detail'))
  assert.equal(page.element('detect').disabled, false)
  assert.equal(page.element('review').hidden, false)
  page.element('path').oninput()
  page.receive()
  await boot
  await tick()
  assert.equal(page.element('mining').hidden, true)
  assert.equal(page.element('mining').children.length, 0)
  assert.equal(page.element('review').hidden, true)
})

test('inconsistent task, revision, candidates, progress, and coordinates are rejected', () => {
  const {api} = browser(fixture())
  for (const change of [
    ({doc}) => { doc.priority_index.meta.revision = 'b'.repeat(16) },
    ({doc}) => { doc.priority_index.rows[0].sha = 'e'.repeat(64) },
    ({doc}) => { doc.priority_index.rows[0].boxes[0].bbox[2] = 200 },
    ({doc}) => { doc.results[0].task = 'fedcba9876' },
    ({doc}) => { doc.results[0].dets[0].conf = .99 },
    ({doc}) => { doc.results[0].path = '/different' },
    ({progress}) => { progress.results[0].sha = 'c'.repeat(64) },
    ({progress}) => { delete progress.results },
    ({progress}) => { progress.priority.rule = 'strict98' },
    ({doc}) => { doc.priority_index.training_eligible = true },
  ]) {
    const input = fixture()
    change(input)
    assert.throws(() => api.verify(input.doc, task, input.progress), String(change))
  }
})

test('no original simulation candidate is required to export hits', async () => {
  const input = fixture(2)
  for (const response of [input.doc, input.progress]) {
    response.results = []
    response.usable = 0
    response.priority.simulatable = 0
  }
  const view = input.doc.priority_index
  view.meta.simulatable = 0
  view.rows[0].simulatable = false
  view.rows[0].boxes[0].usable = false
  view.rows[0].boxes[0].shape = 'unknown'
  const page = browser(input)
  await page.start()
  await tick()
  assert.equal(page.element('review').hidden, true)
  const mining = page.element('mining')
  button(mining, '全部命中').click()
  button(mining, '导出当前集合 JSON').click()
  const result = JSON.parse(await page.downloads[0].blob.text())
  assert.equal(result.selected_frames, 2)
  assert.equal(result.selected_boxes, 3)
  assert.equal(buttons(mining, '定位到仿真候选').length, 0)
})

test('malformed optional report leaves the original review usable', async () => {
  const input = fixture()
  input.doc.priority_index.rows[0].sha = 'd'.repeat(64)
  const page = browser(input)
  await page.start()
  await tick()
  assert.equal(page.element('review').hidden, false)
  assert.equal(page.element('grid').children.length, 12)
  assert.equal(page.element('detect').disabled, false)
  assert.equal(buttons(page.element('mining'), '导出当前集合 JSON').length, 0)
})

test('empty task has no invented download', async () => {
  const page = browser(fixture(0))
  await page.start()
  await tick()
  assert.equal(button(page.element('mining'), '导出当前集合 JSON').disabled, true)
  assert.equal(page.element('review').hidden, true)
  assert.equal(page.downloads.length, 0)
})

test('3,000 frames use a single result and keep gallery rendering bounded', async t => {
  const input = fixture(3000, 10)
  const page = browser(input)
  const start = performance.now()
  await page.start()
  await tick()
  const mining = page.element('mining')
  button(mining, '全部命中').click()
  assert.equal(descendants(mining).filter(n => n.tag === 'article').length, 12)
  button(mining, '下一页').click()
  button(mining, '导出当前集合 JSON').click()
  const {blob} = page.downloads[0]
  const result = JSON.parse(await blob.text())
  assert.equal(result.selected_frames, 3000)
  assert.equal(result.selected_boxes, 30010)
  assert.equal(page.requests.filter(n => n === 'prescreen_result').length, 1)
  t.diagnostic('Synthetic render, switch, page, export and JSON readback: ' +
    Math.round(performance.now() - start) + ' ms, ' + blob.size + ' bytes')
})
