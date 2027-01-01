import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const origin = process.env.FRONTEND_URL ?? 'http://127.0.0.1:3000'

function call(path, options = {}) {
  return fetch(new URL(path, origin), { ...options, signal: AbortSignal.timeout(10_000) })
}

function chat(message) {
  return call('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
}

for (const [path, title] of [
  ['/', 'IDS XAI Suite'],
  ['/ids', 'Intrusion detection'],
  ['/live', 'Live packet analysis'],
  ['/security', 'Security findings'],
  ['/assistant', 'Knowledge assistant'],
]) {
  const page = await call(path)
  assert.equal(page.status, 200, path)
  assert.ok((await page.text()).includes(title), path)
}

const matched = await chat('What is least privilege?')
assert.equal(matched.status, 200)
assert.match(matched.headers.get('x-request-id') ?? '', /^[a-f0-9]{32}$/)
assert.equal(matched.headers.get('cache-control'), 'no-store')
const answer = await matched.json()
assert.equal(answer.context_used, true)
assert.equal(answer.source, 'OWASP sample: Broken Access Control')
assert.equal(answer.citations[0].id, 'access-control')

const unmatched = await chat('How does DNS work?')
assert.equal(unmatched.status, 200)
assert.equal((await unmatched.json()).context_used, false)
const combined = await chat('How do I restrict file uploads and what should our audit log record?')
assert.equal(combined.status, 200)
const combinedAnswer = await combined.json()
assert.deepEqual(combinedAnswer.citations.map(source => source.id), ['file-upload', 'security-logging'])
assert.deepEqual(combinedAnswer.sections.map(section => section.citation_id), ['file-upload', 'security-logging'])

assert.equal((await chat('   ')).status, 422)
assert.equal((await chat('x'.repeat(33 * 1024))).status, 413)
assert.equal((await call('/api/chat', { method: 'POST', body: 'hello' })).status, 415)
assert.equal((await call('/scan/combined')).status, 404)
assert.equal((await call('/health/metrics')).status, 404)
if (process.env.IDS_ENROLLMENT_SOURCE) {
  assert.equal((await call('/api/workspace/sessions', { method: 'POST' })).status, 403)
}

async function session() {
  const key = process.env.IDS_ENROLLMENT_SOURCE
    ? readFileSync(process.env.IDS_ENROLLMENT_SOURCE, 'utf8').trim() : ''
  const response = await call('/api/workspace/sessions', {
    method: 'POST', headers: key ? { 'X-Enrollment-Key': key } : {},
  })
  assert.equal(response.status, 201)
  const cookie = response.headers.get('set-cookie')
  if (key && origin.startsWith('https:')) assert.match(cookie, /; Secure(?:;|$)/i)
  return cookie.split(';')[0]
}

const cookie = await session()
const other = await session()
const workspace = (path, options = {}) => call(`/api/workspace/${path}`, {
  ...options, headers: { Cookie: cookie, ...options.headers },
})

async function runJob(kind, body, suffix = '') {
  const options = { method: 'POST', headers: { 'Idempotency-Key': kind + '-smoke' + suffix }, body }
  const created = await workspace(`jobs/${kind}`, options)
  assert.equal(created.status, 202)
  const { id } = await created.json()
  assert.equal((await (await workspace(`jobs/${kind}`, options)).json()).id, id)
  const foreign = await call(`/api/workspace/jobs/${id}`, { headers: { Cookie: other } })
  assert.equal(foreign.status, 404)
  for (let attempt = 0; attempt < 20; attempt++) {
    const status = await (await workspace(`jobs/${id}`)).json()
    assert.notEqual(status.status, 'failed')
    if (status.status === 'succeeded') {
      const artifact = await workspace(`artifacts/${id}`)
      assert.equal(artifact.status, 200)
      return { id, result: await artifact.json() }
    }
    await new Promise(resolve => setTimeout(resolve, 300))
  }
  throw new Error(`Job did not complete: ${kind}`)
}

const captureHeader = Buffer.from('d4c3b2a1020004000000000000000000ffff000001000000', 'hex')
const capture = await runJob('capture', captureHeader)
assert.equal(capture.result.feature_schema, 'ethernet-ipv4-ipv6-tcp/v2')
const finding = { ruleId: 'TEST', message: { text: 'Review permissions' } }
const report = await runJob('findings', JSON.stringify({ version: '2.1.0', runs: [{ results: [finding, finding] }] }))
assert.equal(report.result.findings.length, 1)
const updated = await workspace(`artifacts/${report.id}/findings/${report.result.findings[0].id}`, {
  method: 'PATCH', body: JSON.stringify({ state: 'resolved', note: 'Fixture reviewed' }),
})
assert.equal(updated.status, 200)
assert.equal((await updated.json()).state, 'resolved')
const recent = await workspace('jobs/recent/findings')
assert.equal((await recent.json())[0].id, report.id)
const foreignRecent = await call('/api/workspace/jobs/recent/findings', { headers: { Cookie: other } })
assert.deepEqual(await foreignRecent.json(), [])

const inventory = await runJob('findings', '<nmaprun><host><address addr="192.0.2.10" addrtype="ipv4"/><ports><port protocol="tcp" portid="443"><state state="open"/><service name="https"/></port></ports></host></nmaprun>', '-nmap')
assert.equal(inventory.result.source, 'nmap')
assert.equal(inventory.result.services[0].port, 443)
assert.equal(inventory.result.findings.length, 0)
const zap = await runJob('findings', JSON.stringify({ site: [{ alerts: [{ pluginid: '10001', name: 'Review response headers', riskcode: 2 }] }] }), '-zap')
assert.equal(zap.result.source, 'zap')
assert.equal(zap.result.findings[0].severity, 'warning')

const start = await workspace('live/start', { method: 'POST' })
assert.equal(start.status, 201)
const { key } = await start.json()
const telemetry = { mode: 'demo', packets: [
  { source: '192.0.2.1', destination: '192.0.2.2', protocol: 'DNS', length: 90, dns_code: 3 },
  { source: '192.0.2.2', destination: '192.0.2.1', protocol: 'TCP', length: 60, reset: true },
] }
const ingest = () => call('/api/workspace/live/ingest', {
  method: 'POST', headers: { 'X-Capture-Key': key, 'Content-Type': 'application/json' }, body: JSON.stringify(telemetry),
})
assert.equal((await ingest()).status, 200)
const live = await (await workspace('live/snapshot')).json()
assert.equal(live.status, 'receiving')
assert.equal(live.mode, 'demo')
assert.equal(live.window.dns_errors, 1)
assert.equal(live.window.resets, 1)
const foreignLive = await call('/api/workspace/live/snapshot', { headers: { Cookie: other } })
assert.deepEqual(await foreignLive.json(), { status: 'idle' })
assert.equal((await workspace('live/stop', { method: 'POST' })).status, 200)
assert.equal((await ingest()).status, 403)
console.log('Compose smoke passed: PCAP, SARIF, Nmap and ZAP review, cited chat, private live telemetry and capture revocation.')
