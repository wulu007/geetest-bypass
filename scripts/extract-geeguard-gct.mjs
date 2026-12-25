import { spawnSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import vm from 'node:vm'

const PRELOAD_URL = 'https://riskct.geetest.com/g2/api/v1/pre_load'
const STATIC_BASE = 'https://static.geetest.com'
const BUILD_RE = /\/(v?\d+\.\d+\.\d+)\/js\/geeGuard\.([0-9a-fA-F]+)\.js(?:$|\?)/

function runInSandbox(source) {
  if (!vm.constants?.DONT_CONTEXTIFY) {
    throw new Error('needs node >= 22.8: without vm.constants.DONT_CONTEXTIFY the host realm leaks in')
  }
  const ctx = vm.createContext(vm.constants.DONT_CONTEXTIFY)

  // Minimal globals: GeeGuard attaches `window._gct` before touching DOM (`document.createElement`).
  vm.runInContext('globalThis.window = globalThis; globalThis.setTimeout = function () { return 0; };', ctx)

  let sdkError
  try {
    vm.runInContext(source, ctx, { timeout: 5_000 })
  } catch (e) {
    sdkError = e
  }

  if (!vm.runInContext('typeof window._gct === "function"', ctx)) {
    throw new Error(`window._gct not found (${sdkError?.message ?? 'unknown error'})`)
  }

  const result = JSON.parse(
    vm.runInContext(
      `(function () {
        var o = { lang: {}, ep: {} };
        var ret = window._gct(o);
        var key = Object.keys(o).find(function (k) { return k !== 'lang' && k !== 'ep'; });
        if (!key) return JSON.stringify({ key: null, val: null });
        var val = String(o[key]).slice(0, 10);
        if (ret && ret.gg && typeof ret.gg.f === 'function') {
          var state = new ret.gg.f(o, key);
          var dirs = ['n', 's', 'e', 'es', 'en', 'w', 'wn', 'ws'];
          var maxIdx = dirs.length - 2;
          for (var i = 0; i < key.length; i++) {
            var digits = Math.abs(key[i].charCodeAt() - 70).toString();
            var dirIdx = Number(digits[1]);
            var dirName = dirIdx > maxIdx ? dirs[1 + maxIdx] : dirs[dirIdx];
            var handler = ret.gg[dirName](state);
            for (var j = 0; j < Number(digits[0]); j++) {
              handler.cc();
            }
          }
          if (Array.isArray(state.random)) {
            val = state.random.join('').slice(0, 10);
          }
        }
        return JSON.stringify({ key: key, val: val });
      })()`,
      ctx,
    ),
  )

  if (!result.key) {
    throw new Error('Expected 1 gct entry, got none')
  }
  return { gct_key: result.key, gct_val: result.val }
}

function extractIsolated(source) {
  const child = spawnSync(
    process.execPath,
    ['--permission', '--allow-fs-read=*', fileURLToPath(import.meta.url), '--sandbox'],
    {
      input: source,
      env: process.platform === 'win32' ? { SystemRoot: process.env.SystemRoot } : {},
      timeout: 30_000,
      maxBuffer: 8 * 1024 * 1024,
      encoding: 'utf8',
    },
  )
  if (child.error) throw new Error(`sandbox child failed: ${child.error.message}`)
  if (child.status !== 0) {
    throw new Error(`sandbox child exited ${child.status}: ${(child.stderr || '').trim().slice(0, 400)}`)
  }
  if (/[\r\n]/.test(child.stdout)) {
    throw new Error(`sandbox child wrote more than the result line: ${JSON.stringify(child.stdout.slice(0, 200))}`)
  }
  return JSON.parse(child.stdout)
}

async function fetchText(url) {
  const res = await fetch(url, { signal: AbortSignal.timeout(15_000) })
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`)
  return await res.text()
}

async function loadSource(target) {
  if (target) {
    if (!existsSync(target)) {
      throw new Error(`GeeGuard JS file not found: ${target}`)
    }
    const match = target.replaceAll('\\', '/').match(BUILD_RE)
    return {
      build: match ? `${match[1]}-${match[2]}` : null,
      source: readFileSync(target, 'utf8'),
    }
  }

  const preloadUrl = new URL(PRELOAD_URL)
  preloadUrl.searchParams.set('client_type', 'web')
  preloadUrl.searchParams.set('appid', randomBytes(16).toString('hex'))
  const preload = JSON.parse(await fetchText(preloadUrl))
  if (preload.status !== 'success' || (preload.code ?? 0) !== 0) {
    throw new Error(`pre_load failed: ${JSON.stringify(preload)}`)
  }
  const { static_path: staticPath, js: jsPath } = preload.data || {}
  if (!staticPath || !jsPath) {
    throw new Error(`pre_load missing static_path/js: ${JSON.stringify(preload)}`)
  }
  const scriptPath = `${staticPath}${jsPath}`
  const match = scriptPath.match(BUILD_RE)
  return {
    build: match ? `${match[1]}-${match[2]}` : null,
    source: await fetchText(`${STATIC_BASE}${scriptPath}`),
  }
}

if (process.argv.includes('--sandbox')) {
  const source = readFileSync(0, 'utf8')
  process.stdout.write(JSON.stringify(runInSandbox(source)))
} else {
  const { build, source } = await loadSource(process.argv[2])
  const extracted = extractIsolated(source)
  const output = build ? { build, ...extracted } : extracted
  console.log(JSON.stringify(output, null, 2))
}
