// Original winter-festive soundtrack + sound effects, made live with the
// Web Audio API (no audio files, no copyright). Starts muted; the 🔊 button
// calls setSoundOn(true) on a click, which browsers allow.

// ─── Which background music to play ───────────────────────────────────────
// 'track'     = the wedding instrumental in public/audio/wedding-loop.mp3 (first 35 s, looped)
// 'generated' = the original music-box tune made in code below (no audio file)
export const MUSIC = 'track'
const TRACK_URL = `${import.meta.env.BASE_URL}audio/wedding-loop.mp3`

let ctx = null
let master, musicBus, sfxBus, reverb
let on = false
let timer = 0
let nextTime = 0
let step = 0
const listeners = new Set()

const BPM = 88
const EIGHTH = 60 / BPM / 2
const midi = (n) => 440 * Math.pow(2, (n - 69) / 12)

// I – vi – IV – V in D major, two bars each
const CHORDS = [
  [62, 66, 69], // D
  [59, 62, 66], // Bm
  [55, 59, 62], // G
  [57, 61, 64], // A
]
// original little tune over the chords (scale degrees of D major pentatonic, -1 = rest)
const PENTA = [62, 64, 66, 69, 71, 74, 76, 78, 81]
const TUNE = [
  4, -1, 3, 2, 3, -1, 5, -1, 4, 3, 2, -1, 1, -1, -1, -1,
  2, -1, 3, 4, 5, -1, 4, -1, 3, 2, 1, -1, 2, -1, -1, -1,
  5, -1, 6, 5, 4, -1, 3, -1, 4, 5, 6, -1, 7, -1, -1, -1,
  6, -1, 5, 4, 3, -1, 2, 1, 2, -1, 3, -1, 4, -1, -1, -1,
]

function makeImpulse(seconds = 2.6) {
  const len = ctx.sampleRate * seconds
  const buf = ctx.createBuffer(2, len, ctx.sampleRate)
  for (let c = 0; c < 2; c++) {
    const d = buf.getChannelData(c)
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3)
  }
  return buf
}

let noiseBuf
function init() {
  if (ctx) return
  ctx = new (window.AudioContext || window.webkitAudioContext)()
  master = ctx.createGain()
  master.gain.value = 0
  const comp = ctx.createDynamicsCompressor()
  master.connect(comp).connect(ctx.destination)

  reverb = ctx.createConvolver()
  reverb.buffer = makeImpulse()
  const wet = ctx.createGain()
  wet.gain.value = 0.35
  reverb.connect(wet).connect(master)

  musicBus = ctx.createGain()
  musicBus.gain.value = 0.55
  musicBus.connect(master)
  musicBus.connect(reverb)

  sfxBus = ctx.createGain()
  sfxBus.gain.value = 0.8
  sfxBus.connect(master)
  sfxBus.connect(reverb)

  noiseBuf = ctx.createBuffer(1, ctx.sampleRate * 0.5, ctx.sampleRate)
  const d = noiseBuf.getChannelData(0)
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
}

// music-box / bell voice
function bell(note, t, vol = 0.18, dur = 1.6, bus = musicBus) {
  const f = midi(note)
  const g = ctx.createGain()
  g.gain.setValueAtTime(0.0001, t)
  g.gain.exponentialRampToValueAtTime(vol, t + 0.005)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  g.connect(bus)
  ;[[1, 1], [2.76, 0.25], [5.4, 0.08]].forEach(([ratio, amp]) => {
    const o = ctx.createOscillator()
    const og = ctx.createGain()
    o.type = 'sine'
    o.frequency.value = f * ratio
    og.gain.value = amp
    o.connect(og).connect(g)
    o.start(t)
    o.stop(t + dur + 0.05)
  })
}

// warm pad for the chord
function pad(notes, t, dur) {
  const lp = ctx.createBiquadFilter()
  lp.type = 'lowpass'
  lp.frequency.value = 900
  const g = ctx.createGain()
  g.gain.setValueAtTime(0.0001, t)
  g.gain.linearRampToValueAtTime(0.05, t + 0.8)
  g.gain.linearRampToValueAtTime(0.0001, t + dur)
  lp.connect(g).connect(musicBus)
  notes.forEach((n, i) => {
    for (const det of [-6, 6]) {
      const o = ctx.createOscillator()
      o.type = 'triangle'
      o.frequency.value = midi(n - 12)
      o.detune.value = det + i
      o.connect(lp)
      o.start(t)
      o.stop(t + dur + 0.1)
    }
  })
}

// sleigh-bell jingle
function jingle(t, vol = 0.05, bus = musicBus) {
  for (let k = 0; k < 3; k++) {
    const src = ctx.createBufferSource()
    src.buffer = noiseBuf
    const hp = ctx.createBiquadFilter()
    hp.type = 'bandpass'
    hp.frequency.value = 7000 + Math.random() * 2500
    hp.Q.value = 3
    const g = ctx.createGain()
    const s = t + k * 0.025
    g.gain.setValueAtTime(0.0001, s)
    g.gain.exponentialRampToValueAtTime(vol, s + 0.003)
    g.gain.exponentialRampToValueAtTime(0.0001, s + 0.12)
    src.connect(hp).connect(g).connect(bus)
    src.start(s)
    src.stop(s + 0.15)
  }
}

function scheduleStep(i, t) {
  const bar = Math.floor(i / 8) % 8
  const chord = CHORDS[Math.floor(bar / 2) % 4]
  const pos = i % 8
  if (pos === 0 && bar % 2 === 0) pad(chord, t, EIGHTH * 16)
  // soft arpeggio
  const arp = [0, 1, 2, 1, 2, 1, 0, 1][pos]
  bell(chord[arp] - 12, t, 0.06, 1.2)
  // tune
  const n = TUNE[i % TUNE.length]
  if (n >= 0) bell(PENTA[n] + 12, t, 0.12, 1.8)
  // sleigh bells on the off-beats
  if (pos % 2 === 1) jingle(t, 0.025)
}

function scheduler() {
  while (nextTime < ctx.currentTime + 0.25) {
    scheduleStep(step, nextTime)
    nextTime += EIGHTH
    step++
  }
}

export function isSoundOn() {
  return on
}

export function onSoundChange(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

let trackStarted = false
async function startTrack() {
  if (trackStarted) return
  trackStarted = true
  try {
    const res = await fetch(TRACK_URL)
    const buf = await ctx.decodeAudioData(await res.arrayBuffer())
    const src = ctx.createBufferSource()
    src.buffer = buf
    src.loop = true
    src.loopStart = 0
    src.loopEnd = Math.min(buf.duration, 35)
    const g = ctx.createGain()
    g.gain.value = 0.9
    src.connect(g).connect(master)
    src.start()
  } catch (err) {
    console.warn('Could not load the music track, using the generated tune instead', err)
    startGenerated()
  }
}

function startGenerated() {
  if (timer) return
  nextTime = ctx.currentTime + 0.1
  timer = setInterval(scheduler, 60)
}

export function setSoundOn(value) {
  on = value
  listeners.forEach((fn) => fn(on))
  if (on) {
    init()
    ctx.resume()
    master.gain.cancelScheduledValues(ctx.currentTime)
    master.gain.setTargetAtTime(0.7, ctx.currentTime, 0.4)
    if (MUSIC === 'track') startTrack()
    else startGenerated()
  } else if (ctx) {
    // fade out, then pause everything (music continues from here when turned back on)
    master.gain.setTargetAtTime(0, ctx.currentTime, 0.15)
    setTimeout(() => {
      if (!on) ctx.suspend()
    }, 600)
  }
}

// short sound effects
export function sfx(name) {
  if (!on || !ctx) return
  const t = ctx.currentTime + 0.01
  if (name === 'happy' || name === 'save') {
    ;[74, 78, 81, 86, 90].forEach((n, i) => bell(n, t + i * 0.07, 0.16, 1.4, sfxBus))
    jingle(t, 0.08, sfxBus)
    jingle(t + 0.2, 0.06, sfxBus)
  } else if (name === 'sad') {
    // a little "awww" — gliding down
    const o = ctx.createOscillator()
    const lp = ctx.createBiquadFilter()
    const g = ctx.createGain()
    o.type = 'sawtooth'
    lp.type = 'lowpass'
    lp.frequency.value = 1200
    o.frequency.setValueAtTime(midi(72), t)
    o.frequency.exponentialRampToValueAtTime(midi(62), t + 0.7)
    g.gain.setValueAtTime(0.0001, t)
    g.gain.exponentialRampToValueAtTime(0.08, t + 0.05)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.8)
    o.connect(lp).connect(g).connect(sfxBus)
    o.start(t)
    o.stop(t + 0.85)
  } else if (name === 'click') {
    bell(86, t, 0.06, 0.3, sfxBus)
  }
}
