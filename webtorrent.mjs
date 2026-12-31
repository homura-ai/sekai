import { fileURLToPath } from 'node:url'
import { constants, copyFile } from 'node:fs/promises'

const [action, source, option] = process.argv.slice(2)
const seed = action === 'seed'

function checkTracker(value) {
  if (!URL.canParse(value) || !['ws:', 'wss:'].includes(new URL(value).protocol)) {
    throw new Error('Expected a ws:// or wss:// tracker')
  }
}

async function main() {
  if (seed) {
    if (option) checkTracker(option)
  } else {
    const link = new URL(source)
    if (link.protocol !== 'magnet:' || !link.searchParams.getAll('xt').some(xt => xt.startsWith('urn:btih:'))) {
      throw new Error('Expected a BitTorrent magnet link')
    }
    const trackers = link.searchParams.getAll('tr').filter(t => /^wss?:/i.test(t))
    if (!trackers.length) throw new Error('Magnet needs a WebSocket tracker')
    trackers.forEach(checkTracker)
  }

  const bundle = import.meta.resolve('webtorrent/dist/webtorrent.min.js')
  const { chromium } = await import('playwright')
  const browser = await chromium.launch({ handleSIGINT: false })
  process.once('SIGINT', () => {
    process.exitCode = 130
    browser.close().catch(() => {})
  })
  try {
    const page = await browser.newPage({ permissions: ['local-network-access'] })
    // Give the browser a secure origin without running a web server.
    await page.route('**/*', route => {
      switch (route.request().url()) {
        case 'http://localhost/':
          return route.fulfill({ contentType: 'text/html', body: '<input type=file>' })
        case 'http://localhost/client.js':
          return route.fulfill({ path: fileURLToPath(bundle) })
        default:
          return route.abort()
      }
    })
    await page.goto('http://localhost/')
    if (seed) await page.locator('input').setInputFiles(source)
    await page.exposeFunction('showMagnet', link => console.log(link))
    const download = seed ? null : new Promise(resolve => page.once('download', resolve))
    await page.evaluate(async ({ seed, magnet, tracker }) => {
      const { default: WebTorrent } = await import('/client.js')
      const client = new WebTorrent({ webSeeds: false })
      window.client = client
      await new Promise((resolve, reject) => {
        client.on('error', reject)
        if (seed) {
          const file = document.querySelector('input').files[0]
          client.seed(file, tracker ? { announce: [tracker] } : {}, torrent => {
            window.showMagnet(torrent.magnetURI)
          })
        } else {
          client.add(magnet, torrent => {
            if (torrent.files.length !== 1) return reject(new Error('Expected one file'))
            torrent.files[0].blob().then(blob => {
              const a = document.createElement('a')
              a.href = URL.createObjectURL(blob)
              a.download = 'download'
              a.click()
              resolve()
            }).catch(reject)
          })
        }
      })
    }, { seed, magnet: seed ? null : source, tracker: seed ? option : null })
    if (download) {
      const file = await download
      await copyFile(await file.path(), option, constants.COPYFILE_EXCL)
    }
  } finally {
    await browser.close()
  }
}

main().catch(error => {
  if (process.exitCode === 130) return
  console.error('WebTorrent:', error.message)
  process.exitCode = 1
})
