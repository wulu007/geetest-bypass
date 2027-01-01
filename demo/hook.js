; (function () {
  // 这两个 key 只在 w 明文里出现，用来把 customTheme 之类的其它调用过滤掉
  var MARKER = ['pow_msg', 'pow_sign']

  var captures = []
  var tracks = []
  var scenes = []
  var sceneDedupe = new Set()
  var fn = null

  Object.defineProperty(Object.prototype, 'stringify', {
    set: function (val) {
      if (this === Object.prototype) return
      if (typeof val !== 'function') {
        Object.defineProperty(this, 'stringify', {
          value: val,
          writable: true,
          configurable: true,
          enumerable: true,
        })
        return
      }
      if (!fn) {
        fn = val
        console.log('[gt4-hook] 已 hook Object.prototype.stringify')
      }
      var wrapped = function () {
        record(Array.prototype.slice.call(arguments))
        return val.apply(this, arguments)
      }
      Object.defineProperty(this, 'stringify', {
        value: wrapped,
        writable: true,
        configurable: true,
        enumerable: true,
      })
    },
    configurable: true,
  })

  Object.defineProperty(Object.prototype, 'toJSON', {
    value: function () {
      if (this && this.ct === '3' && this.env && typeof this.env === 'object' && 'du' in this) {
        var snap = snapshot(this)
        console.log('[gt4-hook] toJSON ← GeeGuard 明文载荷', Object.keys(snap).join(','), snap)
        window.dispatchEvent(new CustomEvent('gg-payload', { detail: snap }))
      }
      return this
    },
    configurable: true,
    writable: true,
  })

  Object.defineProperty(Object.prototype, 'new_track', {
    set: function (val) {
      if (this === Object.prototype) return
      // enumerable 必须为 true：普通赋值建出来的就是可枚举属性，
      // 而 defineProperty 默认 false，会让 for...in 拍不到 new_track
      Object.defineProperty(this, 'new_track', {
        value: val,
        writable: true,
        configurable: true,
        enumerable: true,
      })
      recordTrack(this)
    },
    configurable: true,
  })

  Object.defineProperty(Object.prototype, 'questionPath', {
    set: function (val) {
      if (this === Object.prototype) return
      Object.defineProperty(this, 'questionPath', {
        value: val,
        writable: true,
        configurable: true,
        enumerable: true,
      })
      var target = this
      if (typeof val !== 'string' || !val) return
      Promise.resolve().then(function () {
        recordScene(target)
      })
    },
    configurable: true,
  })

  // GeeGuard 的 f47 是「先 `collectors.forEach(g => Object.assign(flat, g))`（gee.output.js:3662），
  // 再 `f46(flat, ...)`（:3684）去调」。所以在 forEach 之前把每个采集器就地包一层，
  // SDK 拷进扁平表的就是我们的 wrapper —— 它跑一次，我们同时拿到值，没有二次副作用。
  // forEach 本身必须转发给原生：手写 for 循环会丢稀疏数组跳空，而且每轮重读 length。
  var collectors = []
  var seenCollectors = new WeakSet()
  var wrappedCollectors = new WeakSet()
  var collectorOriginals = new WeakMap()
  var nativeForEach = Array.prototype.forEach
  var collectorRun = null

  Object.defineProperty(Array.prototype, 'forEach', {
    value: function (callback, thisArg) {
      if (Array.isArray(this) && this.length > 0 && this.length <= 4 && !seenCollectors.has(this)) {
        try {
          if (isCollectors(this)) recordCollectors(this)
        } catch (e) {}
      }
      return nativeForEach.call(this, callback, thisArg)
    },
    writable: true,
    configurable: true,
    enumerable: false,
  })

  // 判据：1~4 个纯对象、每个值都是函数、键名都是「字母+数字」、总数 >= 20。
  // v1.2.5 将采集表拆为 preloadSources(26) + realtimeSources(53) 两批调用。
  function isCollectors(arr) {
    var n = 0
    for (var i = 0; i < arr.length; i++) {
      var g = arr[i]
      if (!g || typeof g !== 'object' || Array.isArray(g)) return false
      for (var k in g) {
        if (!Object.prototype.hasOwnProperty.call(g, k)) continue
        if (typeof g[k] !== 'function' || !/^[a-z]+\d+$/.test(k)) return false
        n++
      }
    }
    return n >= 20
  }

  function recordCollectors(arr) {
    seenCollectors.add(arr)
    var groups = []
    var flat = {}
    for (var i = 0; i < arr.length; i++) {
      groups.push(Object.keys(arr[i]))
      for (var k in arr[i]) {
        if (!Object.prototype.hasOwnProperty.call(arr[i], k)) continue
        flat[k] = unwrap(arr[i][k])
      }
    }
    // flat 里统一存**原始**函数，留给手动重跑用（第二轮时 arr 里的已经是 wrapper 了）；
    // 就地包装的是 arr 里那些对象本身，SDK 的 Object.assign 会拷走 wrapper。
    var now = Date.now()
    var mergeInto =
      collectorRun &&
      now - collectorRun.ts < 5000 &&
      Object.keys(flat).some((k) => !(k in collectorRun.flat))
    var run
    if (mergeInto) {
      run = collectorRun
      run.groups = run.groups.concat(groups)
      Object.assign(run.flat, flat)
      run.total = Object.keys(run.flat).length
      run.ts = now
    } else {
      run = { ts: now, groups: groups, flat: flat, total: Object.keys(flat).length, values: {} }
      collectorRun = run
      collectors.push(run)
    }
    for (var j = 0; j < arr.length; j++) wrapGroup(arr[j])
    console.log('[gg-hook] 捕获并包装采集器', run.groups.length + ' 组 /', run.total + ' 个', groups)
    window.dispatchEvent(new CustomEvent('gg-collectors', { detail: run }))
  }

  function unwrap(fn) {
    return collectorOriginals.get(fn) || fn
  }

  function wrapGroup(g) {
    for (var k in g) {
      if (!Object.prototype.hasOwnProperty.call(g, k)) continue
      if (wrappedCollectors.has(g[k])) continue
      var orig = g[k]
      var w = makeWrapper(orig, k)
      collectorOriginals.set(w, orig)
      wrappedCollectors.add(w)
      g[k] = w
    }
  }

  // 包装必须完全透明：返回值原样透传（f39 靠 isPromise 分流），
  // 同步抛错和 reject 都要重新抛出，否则 SDK 会当成采集成功。
  // run 在调用时才读，这样同一批采集器被跑第二轮时记录会落到新的 run 上。
  //
  // ★ f46 只解两级（gee.output.js:3562 判 typeof → :3571 再调一次），
  //   但 f39（:3454）会**先把 Promise 拆掉**：`v = fn()`，`isPromise(v)` 就 `.then(v => cb(true, v))`。
  //   所以「第一层的值」既可能是同步返回的函数，也可能是 **Promise resolve 出来的函数**
  //   （g18 是 `__generator` 的 async，正好是后者）。两种都要接住，
  //   否则工厂式的值会被当成普通值记下来 —— 面板里就会冒出函数源码。
  function makeWrapper(orig, key) {
    return function () {
      var t0 = Date.now()
      return firstLevel(call(orig, this, arguments, key, t0), key, t0)
    }
  }

  function firstLevel(v, key, t0) {
    if (v && typeof v.then === 'function') {
      return v.then(
        function (r) {
          return typeof r === 'function' ? makeInner(r, key, t0) : passThrough(key, t0, r)
        },
        function (e) {
          failCollect(key, t0, e)
          throw e
        }
      )
    }
    return typeof v === 'function' ? makeInner(v, key, t0) : passThrough(key, t0, v)
  }

  // 第二层：f46 不会再往下解了，这里的返回值就是最终值
  function makeInner(orig, key, t0) {
    return function () {
      return passThrough(key, t0, call(orig, this, arguments, key, t0))
    }
  }

  function call(fn, self, args, key, t0) {
    try {
      return fn.apply(self, args)
    } catch (e) {
      failCollect(key, t0, e)
      throw e
    }
  }

  function passThrough(key, t0, v) {
    var run = collectorRun
    var save = function (r) {
      if (run) run.values[key] = r
    }
    if (v && typeof v.then === 'function') {
      return v.then(
        function (r) {
          save({ ok: true, ms: Date.now() - t0, value: r })
          return r
        },
        function (e) {
          save({ ok: false, ms: Date.now() - t0, error: errText(e) })
          throw e
        }
      )
    }
    save({ ok: true, ms: Date.now() - t0, value: v })
    return v
  }

  function failCollect(key, t0, e) {
    var run = collectorRun
    if (run) run.values[key] = { ok: false, ms: Date.now() - t0, error: errText(e) }
  }

  // 复刻 f39 + f46 的调用约定：collector.call(null, {duration, cache})，
  // **先 await 拆 Promise**（f39:3457），再判 typeof —— 是函数就再调一层（f46:3562/3571，第二层不带参数）。
  // 顺序不能反：g18 这种 async 工厂第一层返回的就是 Promise<函数>。
  function invoke(fn, args) {
    return new Promise(function (resolve, reject) {
      var v
      try {
        v = fn.apply(null, args)
      } catch (e) {
        return reject(e)
      }
      Promise.resolve(v).then(function (r) {
        if (typeof r !== 'function') return resolve(r)
        var v2
        try {
          v2 = r()
        } catch (e) {
          return reject(e)
        }
        Promise.resolve(v2).then(resolve, reject)
      }, reject)
    })
  }

  function errText(e) {
    return String((e && e.message) || e)
  }

  // 手动重跑（正常流程用不到，SDK 那次已经被包装截胡了）。
  // 原版 f47 用 Promise.race 兜 1s 总超时，这里改成按单个采集器计时，免得一个卡死拖住整轮。
  function runCollectors(rec, timeout) {
    var keys = Object.keys(rec.flat)
    var limit = timeout === undefined ? 3000 : timeout
    return Promise.all(
      keys.map(function (key) {
        var t0 = Date.now()
        return new Promise(function (resolve) {
          var done = false
          // timer 在 finish 里被引用，但 finish 最早也要等 setTimeout 回调触发，
          // 那时 timer 早已赋值，所以不会拿到 undefined
          var finish = function (r) {
            if (done) return
            done = true
            clearTimeout(timer)
            resolve(r)
          }
          var timer = setTimeout(function () {
            finish({ ok: false, ms: Date.now() - t0, error: 'timeout ' + limit + 'ms' })
          }, limit)
          invoke(rec.flat[key], [{ duration: false, cache: {} }]).then(
            function (v) {
              finish({ ok: true, ms: Date.now() - t0, value: v })
            },
            function (e) {
              finish({ ok: false, ms: Date.now() - t0, error: errText(e) })
            }
          )
        })
      })
    ).then(function (list) {
      var out = {}
      keys.forEach(function (k, i) {
        out[k] = list[i]
      })
      return out
    })
  }

  function record(args) {
    var input = args[0]
    if (!input || typeof input !== 'object') return

    var snap = snapshot(input)
    var rec = { input: input, snapshot: snap, args: args, keys: Object.keys(snap), ts: Date.now() }
    captures.push(rec)

    var hit = MARKER.every((m) => m in snap)
    var ggHit = snap.ct === '3' && snap.env && typeof snap.env === 'object' && 'du' in snap
    console.log(
      '[gt4-hook] stringify 调用',
      hit ? '← w 明文载荷' : ggHit ? '← GeeGuard 明文载荷' : '',
      rec.keys.join(','),
      snap
    )

    window.dispatchEvent(new CustomEvent('gt4-stringify', { detail: rec }))
    if (hit) window.dispatchEvent(new CustomEvent('gt4-capture', { detail: snap }))
    if (ggHit) window.dispatchEvent(new CustomEvent('gg-payload', { detail: snap }))
  }

  function recordTrack(owner) {
    var snap = snapshot(owner)
    tracks.push({ owner: owner, snapshot: snap, ts: Date.now() })
    console.log('[gt4-hook] new_track（轨迹归一化）', snap)
    window.dispatchEvent(new CustomEvent('gt4-track', { detail: snap }))
  }

  function recordScene(owner) {
    if (!owner || typeof owner !== 'object') return
    if (owner.captchaType !== 'canvas' && owner.sceneProtocol !== 1) return
    if (typeof owner.questionPath !== 'string' || !owner.questionPath) return
    var key = (owner.lotNumber || '') + '|' + owner.questionPath
    if (sceneDedupe.has(key)) return
    sceneDedupe.add(key)

    var snap = {
      lot_number: owner.lotNumber || null,
      captcha_type: owner.captchaType || 'canvas',
      scene_protocol: owner.sceneProtocol,
      ttl_ms: owner.ttlMs,
      question_path: owner.questionPath,
      answer_path: owner.answerPath || null,
      ts: Date.now(),
    }
    scenes.push(snap)
    console.log('[gt4-hook] 捕获到 Scene Packet', snap.lot_number, snap.question_path.length + ' chars', snap)
    window.dispatchEvent(new CustomEvent('gt4-scene', { detail: snap }))
  }

  // 必须用 defineProperty 建副本：直接 out[k] = obj[k] 会命中我们自己装的
  // setter（out 没有自有属性，赋值会走原型链），递归到栈溢出
  function snapshot(obj) {
    var out = {}
    for (var k in obj) {
      if (!Object.prototype.hasOwnProperty.call(obj, k)) continue
      Object.defineProperty(out, k, {
        value: obj[k],
        writable: true,
        enumerable: true,
        configurable: true,
      })
    }
    return out
  }

  // client_report 上报只走 XHR（gee.output.js:3013 的 f32），没有 JSONP 兜底 ——
  // f33 的 JSONP 只给 id6.me / nisportal.10010.com 那几个运营商端点用。
  // 拦掉之后必须伪造一个 200 + {"status":"success"}：f32 失败会轮询下一个 server，
  // 全失败还会走 offline 兜底（:3063），那等于白拦。
  var REPORT_RE = /\/g2\/api\/v1\/client_report(\/[^?]*)?(\?|$)/
  var reports = []
  var blockReport = true
  var xhrOpen = XMLHttpRequest.prototype.open
  var xhrSend = XMLHttpRequest.prototype.send

  XMLHttpRequest.prototype.open = function (method, url) {
    this.__gt4 = { method: method, url: String(url) }
    return xhrOpen.apply(this, arguments)
  }

  XMLHttpRequest.prototype.send = function (body) {
    var meta = this.__gt4
    if (!blockReport || !meta || !REPORT_RE.test(meta.url)) return xhrSend.apply(this, arguments)

    var rec = { ts: Date.now(), url: meta.url, body: body }
    try {
      rec.payload = JSON.parse(body)
    } catch (e) {}
    reports.push(rec)
    console.log('[gg-hook] 已拦截 client_report 上报', rec)
    window.dispatchEvent(new CustomEvent('gg-report', { detail: rec }))

    var sentToken =
      rec.payload && typeof rec.payload === 'object'
        ? rec.payload.gee_token || ''
        : typeof rec.payload === 'string'
          ? rec.payload
          : ''

    var xhr = this
    setTimeout(function () {
      var text = JSON.stringify({ status: 'success', code: 0, data: { gee_token: sentToken } })
      var def = function (k, v) {
        Object.defineProperty(xhr, k, { value: v, configurable: true })
      }
      def('readyState', 4)
      def('status', 200)
      def('responseText', text)
      def('response', text)
      if (typeof xhr.onreadystatechange === 'function') xhr.onreadystatechange()
      if (typeof xhr.onload === 'function') xhr.onload()
    }, 0)
  }

  window.__gt4Hook = {
    captures: captures,
    tracks: tracks,
    scenes: scenes,
    collectors: collectors,
    reports: reports,
    // 不带参数=读开关；传值=设置，返回设置后的状态
    blockReport: function (v) {
      if (v === undefined) return blockReport
      blockReport = !!v
      return blockReport
    },
    fn: function () {
      return fn
    },
    last: function () {
      return captures[captures.length - 1]
    },
    lastTrack: function () {
      return tracks[tracks.length - 1]
    },
    lastScene: function () {
      return scenes[scenes.length - 1]
    },
    lastCollectors: function () {
      return collectors[collectors.length - 1]
    },
    currentRun: function () {
      return collectorRun
    },
    runCollectors: runCollectors,
    clear: function () {
      captures.length = 0
      tracks.length = 0
      scenes.length = 0
      sceneDedupe.clear()
      collectors.length = 0
      reports.length = 0
      collectorRun = null
    },
  }
})()
