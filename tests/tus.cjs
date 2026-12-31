// Node 22.12+ with @tus/server@2, @tus/file-store@2 and tus-js-client@4
// node tests/tus.cjs
const assert = require('node:assert/strict')
const {execFile} = require('node:child_process')
const {randomBytes} = require('node:crypto')
const fs = require('node:fs')
const http = require('node:http')
const os = require('node:os')
const path = require('node:path')
const exec = require('node:util').promisify(execFile)
const {Server} = require('@tus/server')
const {FileStore} = require('@tus/file-store')
const {Upload} = require('tus-js-client')

async function test() {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'sekai-tus-'))
  const tus = new Server({path: '/files', relativeLocation: true,
    datastore: new FileStore({directory})})
  const offsets = []
  const server = http.createServer((req, res) => {
    if (req.method === 'PATCH') offsets.push(Number(req.headers['upload-offset']))
    tus.handle(req, res)
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  try {
    const endpoint = `http://127.0.0.1:${server.address().port}/files/`
    const file = path.join(directory, 'two words.bin')
    const stored = url => fs.readFileSync(path.join(directory, path.basename(url)))
    const run = (action, url) => exec('./sekai', ['tus', action, url, file])
    const data = randomBytes(5_000_000)
    const prefix = 123457
    const url = await new Promise((resolve, reject) => {
      const upload = new Upload(data, {
        endpoint, chunkSize: prefix, onError: reject,
        onChunkComplete() {
          upload.abort().then(() => resolve(upload.url), reject)
        }
      })
      upload.start()
    })
    assert.deepEqual(stored(url), data.subarray(0, prefix))
    fs.writeFileSync(file, 'wrong length')
    await assert.rejects(run('resume', url), /upload length/)
    fs.writeFileSync(file, data)
    await run('resume', url)
    assert.equal(offsets[1], prefix)
    assert.deepEqual(stored(url), data)
    const count = offsets.length
    await run('resume', url)
    assert.equal(offsets.length, count)
    for (const bytes of [data, Buffer.alloc(0)]) {
      fs.writeFileSync(file, bytes)
      const {stdout} = await run('send', endpoint)
      assert.deepEqual(stored(stdout.trim()), bytes)
    }
    console.log('tus transfers verified byte for byte')
  } finally {
    server.close()
    fs.rmSync(directory, {recursive: true, force: true})
  }
}

test().catch(error => { console.error(error); process.exitCode = 1 })
