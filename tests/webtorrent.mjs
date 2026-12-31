import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { once } from 'node:events'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'
import Server from 'bittorrent-tracker/server'
import { chromium } from 'playwright'

test('exchange files with an upstream WebTorrent browser peer', { timeout: 60000 }, async t => {
  const dir = await mkdtemp(join(tmpdir(), 'sekai-'))
  t.after(() => rm(dir, { recursive: true }))
  const file = join(dir, 'binary data')
  const bytes = randomBytes(150001)
  await writeFile(file, bytes)

  const tracker = new Server({ udp: false, http: false, ws: true })
  tracker.listen(0, '127.0.0.1')
  await once(tracker, 'listening')
  t.after(() => tracker.close())
  const url = 'ws://127.0.0.1:' + tracker.http.address().port
  const browser = await chromium.launch()
  t.after(() => browser.close())
  const page = await browser.newPage({ permissions: ['local-network-access'] })
  await page.route('http://localhost/', route => route.fulfill({
    contentType: 'text/html', body: '<input type=file>'
  }))
  await page.goto('http://localhost/')
  await page.route('http://localhost/peer.js', route => route.fulfill({
    path: 'node_modules/webtorrent/dist/webtorrent.min.js'
  }))
  await page.evaluate(async () => {
    const { default: WebTorrent } = await import('/peer.js')
    window.peer = new WebTorrent()
  })

  const seed = spawn('./sekai', ['webtorrent', 'seed', file, '--tracker', url],
    { stdio: ['ignore', 'pipe', 'inherit'] })
  t.after(() => seed.kill('SIGINT'))
  const [line] = await once(seed.stdout, 'data')
  const magnet = line.toString().trim()
  assert.deepEqual(new URL(magnet).searchParams.getAll('tr'), [url])
  const received = await page.evaluate(link => new Promise((resolve, reject) => {
    peer.on('error', reject)
    peer.add(link, async torrent => resolve([...new Uint8Array(await torrent.files[0].arrayBuffer())]))
  }), magnet)
  assert.deepEqual(Buffer.from(received), bytes)
  seed.kill('SIGINT')
  await once(seed, 'exit')

  await page.reload()
  await page.locator('input').setInputFiles(file)
  const link = await page.evaluate(async tracker => {
    const { default: WebTorrent } = await import('/peer.js')
    window.peer = new WebTorrent()
    return new Promise((resolve, reject) => {
      peer.on('error', reject)
      peer.seed(document.querySelector('input').files[0], { announce: [tracker] },
        torrent => resolve(torrent.magnetURI))
    })
  }, url)
  // Hybrid magnets can list the v2 topic before the v1 hash.
  const hybrid = link.replace('magnet:?', 'magnet:?xt=urn:btmh:1220' + 'a'.repeat(64) + '&')
  for (const [name, magnet] of [['received', link], ['hybrid', hybrid]]) {
    const out = join(dir, name)
    const receive = spawn('./sekai', ['webtorrent', 'receive', magnet, '--out', out], { stdio: 'inherit' })
    t.after(() => receive.kill())
    assert.equal((await once(receive, 'exit'))[0], 0)
    assert.deepEqual(await readFile(out), bytes)
  }
})
