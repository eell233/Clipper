/**
 * Manga studio: draws panels with a free local image model, then lays out and letters them.
 * Layout, bubbles, page export and prompts come from Panelsmith (vendor/panelsmith, Apache-2.0).
 *
 *   manga.sh sheet   DIR [--only Name] [--seed N]    character sheets
 *   manga.sh draw    DIR [--only 1.2,1.3] [--seed N] panel art (needs the sheets)
 *   manga.sh fix     DIR --only 1.4 --say "remove the bandage from her cheek"   change one detail, keep the rest
 *   manga.sh page    DIR                             finished manga pages + PDF
 *   manga.sh webtoon DIR                             finished vertical strip(s)
 *
 * DIR holds story.json (format: ../SKILL.md). Finished pictures are kept; --only redraws.
 */
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { PDFDocument } from 'pdf-lib'
import type { Aspect, Bubble, Character, Panel, Project } from '../vendor/panelsmith/src/core/types'
import { exportPng } from '../vendor/panelsmith/src/export/png'
import { assignTemplate } from '../vendor/panelsmith/src/layout/assign'
import { BORDER, getTemplate, nearestAspect, PAGE_H, PAGE_W, slotRects, type PxRect } from '../vendor/panelsmith/src/layout/templates'
import { LINE_HEIGHT, loadFont, textWidth } from '../vendor/panelsmith/src/lettering/fonts'
import { placeBubbles, type PlacedBubble } from '../vendor/panelsmith/src/lettering/placement'
import { forStyle } from '../vendor/panelsmith/src/pipeline/monochrome'
import { stylePrompt } from '../vendor/panelsmith/src/pipeline/styles'
import { panelPrompt } from '../vendor/panelsmith/src/pipeline/prompts'
import { decodePng, encodePng } from '../vendor/panelsmith/src/providers/sheet-crop'

const HOME = process.env.MANGA_HOME || '/opt/manga'
const PIXELS = Number(process.env.MANGA_PIXELS || 640_000)

interface StoryBubble { kind: Bubble['kind']; speaker?: string; text: string; box?: [number, number, number, number]; tail?: [number, number]; size?: number }
interface StoryPanel {
  shot: Panel['shot']; description: string; camera?: string; light?: string; characters?: string[]
  /** Drawn over the art by code. */
  effect?: 'focus-lines' | 'speed-lines'
  /** Centre of the focus lines, or the calm area's height for speed lines (0..1). */
  effectAt?: [number, number]
  /** Webtoon only: shape of the panel, and blank space above it in pixels. */
  tall?: Aspect; gap?: number
  seed?: number
  /** Filled in after looking at the art: where each head is, as [x, y, w, h] fractions of the panel PICTURE. */
  heads?: Record<string, [number, number, number, number]>
  bubbles?: StoryBubble[]
}
interface Story {
  title: string; style?: Project['style']['presetId']; styleExtra?: string; direction?: 'rtl' | 'ltr'
  screentone?: boolean; background?: string
  characters: { name: string; role?: string; hair: string; build: string; outfit: string; colours: string; /** The one or two details that make them recognisable, repeated in every prompt. */ mark?: string
    /** Optional picture to base the character on (your own drawing, or a face from another story folder). */ reference?: string }[]
  pages: { template?: string; panels: StoryPanel[] }[]
}

const args = process.argv.slice(2)
const [cmd, dirArg] = args
const opt = (n: string) => { const i = args.indexOf(`--${n}`); return i < 0 ? undefined : args[i + 1] }
const die = (m: string): never => { console.error(`error: ${m}`); process.exit(1) }
if (!cmd || !dirArg || !['sheet', 'draw', 'fix', 'page', 'webtoon'].includes(cmd)) die('usage: manga.sh sheet|draw|fix|page|webtoon DIR')
const dir = path.resolve(dirArg!)
const story: Story = JSON.parse(fs.readFileSync(path.join(dir, 'story.json'), 'utf8'))
const webtoon = fs.existsSync(path.join(dir, 'story.json')) && story.direction !== 'rtl' && story.pages.some((p) => p.panels.some((x) => x.tall))
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-')
const at = (...p: string[]) => path.join(dir, ...p)
const style = { presetId: story.style ?? 'manga-bw', extra: story.styleExtra ?? '' } as Project['style']
const cast: Character[] = story.characters.map((c) => ({
  id: slug(c.name), name: c.name, role: c.role ?? 'main character',
  look: { hair: c.hair, build: c.build, outfit: c.outfit, colours: c.colours }, sheet: `${slug(c.name)}.png`, sheetHistory: [],
}))
const who = (name: string) => cast.find((c) => c.name === name) ?? die(`"${name}" is not in "characters"`)

const pages = story.pages.map((pg, pi) => {
  const panels: Panel[] = pg.panels.map((p, i) => {
    const heads = Object.entries(p.heads ?? {}).map(([n, [x, y, w, h]]) => ({
      characterId: who(n).id, x: x + w / 2, y: y + h * 0.72, box: { x, y, w, h },
    }))
    return {
      id: `p${pi + 1}-${i + 1}`, slot: i, shot: p.shot, aspect: p.tall ?? '1:1', image: null, imageHistory: [], status: 'done',
      description: [p.description, p.camera && `Camera: ${p.camera}.`, p.light && `Lighting: ${p.light}.`].filter(Boolean).join(' '),
      characterIds: (p.characters ?? []).map((n) => who(n).id),
      check: { ok: true, issues: [], textDetected: false, heads },
      bubbles: (p.bubbles ?? []).map((b, k) => ({
        id: `p${pi + 1}-${i + 1}-b${k}`, kind: b.kind, characterId: b.speaker ? who(b.speaker).id : null, text: b.text, order: k,
        box: b.box ? { x: b.box[0], y: b.box[1], w: b.box[2], h: b.box[3] } : null,
        tail: b.tail ? { x: b.tail[0], y: b.tail[1] } : null, fontSize: b.size ?? null,
      })),
    }
  })
  const page = { id: `p${pi + 1}`, index: pi, templateId: pg.template ?? '', panels }
  if (webtoon) return page
  if (!pg.template) return assignTemplate(page)
  const slots = slotRects(getTemplate(pg.template))
  if (slots.length !== panels.length) die(`page ${pi + 1}: template ${pg.template} holds ${slots.length} panels, not ${panels.length}`)
  return { ...page, panels: panels.map((p, i) => ({ ...p, aspect: nearestAspect(slots[i]!.w, slots[i]!.h) })) }
})

/** The panel's place on the page. Right-to-left pages are mirrored, so panel 1 is top right. */
function slotOf(pi: number, i: number): PxRect {
  const s = slotRects(getTemplate(pages[pi]!.templateId))[i]!
  return story.direction === 'rtl' ? { ...s, x: PAGE_W - s.x - s.w } : s
}

function size(ratio: number): [number, number] {
  const r = (n: number) => Math.max(256, Math.round(n / 32) * 32)
  return [r(Math.sqrt(PIXELS * ratio)), r(Math.sqrt(PIXELS / ratio))]
}

interface Job { prompt: string; out: string; width: number; height: number; seed: number; refs: string[]; /** Largest reference size; edits need the full picture. */ refPixels?: number }

/** Draws every picture in one go, so the model is loaded once. */
function render(jobs: Job[]) {
  if (!jobs.length) return console.log('nothing to draw; use --only to redraw')
  const file = at('jobs.json')
  fs.writeFileSync(file, JSON.stringify(jobs))
  const r = spawnSync(path.join(HOME, 'venv/bin/python'), [path.join(import.meta.dirname, 'draw.py'), file], { stdio: ['ignore', 'inherit', 'pipe'], encoding: 'utf8' })
  if (r.status !== 0) die(`the image model failed (did setup.sh run?)\n${(r.stderr ?? '').slice(-1500)}`)
  fs.rmSync(file)
  for (const j of jobs) fs.writeFileSync(j.out, forStyle(fs.readFileSync(j.out), style.presetId))
}
const job = (prompt: string, out: string, [width, height]: [number, number], seed: number, refs: string[]): Job => ({ prompt, out, width, height, seed, refs })

/** Redrawing never loses a picture: the old one moves to old/. */
function keepOld(f: string) {
  if (!fs.existsSync(f)) return
  fs.mkdirSync(at('old'), { recursive: true })
  fs.renameSync(f, at('old', `${path.basename(f, '.png')}-${Math.round(fs.statSync(f).mtimeMs)}.png`))
}

const only = opt('only')?.split(',')
const NO_TEXT = 'No text, no lettering, no panel border, no watermark.'
const refsOf = (c: Character) => [at('sheets', `${c.id}-face.png`), at('sheets', `${c.id}-body.png`)]
if (cmd === 'sheet') {
  // Two pictures per character: a large face, then the whole figure drawn from that face. One turnaround
  // sheet holds the face at about 60 pixels, too small for the model to copy.
  fs.mkdirSync(at('sheets'), { recursive: true })
  const todo = cast.filter((c) => (only ? only.includes(c.name) : !refsOf(c).every((f) => fs.existsSync(f))))
  const seed = Number(opt('seed') ?? 7)
  const art = `Style: ${stylePrompt(style.presetId, style.extra)}.`
  todo.forEach((c) => refsOf(c).forEach(keepOld))
  const src = (c: Character) => story.characters.find((x) => x.name === c.name)!
  const own = (c: Character) => (src(c).reference ? [path.resolve(dir, src(c).reference!)] : [])
  for (const c of todo) for (const f of own(c)) if (!fs.existsSync(f)) die(`${c.name}: no picture at ${f}`)
  render(todo.map((c) => job(`${own(c).length ? 'Redraw the person in reference image 1 with the same face, hair and outfit, in the style and colours given below. ' : ''}Character portrait, one person, head and shoulders, facing the viewer, neutral expression, even light, plain white background. ` +
    `${c.look.build}. Hair: ${c.look.hair}. ${src(c).mark ? `Most important: ${src(c).mark}. ` : ''}Wearing ${c.look.outfit}. Colours: ${c.look.colours}.\n${art} ${NO_TEXT}`,
    refsOf(c)[0]!, [640, 640], seed, own(c))))
  render(todo.map((c) => job(`Full body picture of the person in reference image 1, same face and hair, standing, front view, head to shoes visible, plain white background, even light. ` +
    `${src(c).mark ? `${src(c).mark}. ` : ''}Outfit: ${c.look.outfit}. Colours: ${c.look.colours}.\n${art} One person only. ${NO_TEXT}`,
    refsOf(c)[1]!, [448, 896], seed, [refsOf(c)[0]!])))
}
/** Panelsmith's panel prompt, reworded for two reference pictures per character, with each character's mark repeated. */
function promptFor(p: Panel, chars: Character[]): string {
  let t = panelPrompt(p, chars, { style }, chars)
  chars.forEach((c, i) => {
    const mark = story.characters.find((x) => x.name === c.name)!.mark
    t = t.replace(`${c.name} is the person in reference image ${i + 1}: copy their face, hair, build and outfit exactly from it.`,
      `${c.name} is one person, shown in reference image ${2 * i + 1} (face) and reference image ${2 * i + 2} (body and outfit): copy the face, hair and outfit exactly.${mark ? ` ${c.name} always has ${mark}.` : ''}`)
  })
  return `${t}\nOne single full-bleed picture that fills the whole frame, no border, no split panels.`
}
if (cmd === 'draw') {
  fs.mkdirSync(at('art'), { recursive: true })
  const jobs: Job[] = []
  pages.forEach((pg, pi) => pg.panels.forEach((p, i) => {
    const key = `${pi + 1}.${i + 1}`
    const f = at('art', `${p.id}.png`)
    if (only ? !only.includes(key) : fs.existsSync(f)) return
    const chars = p.characterIds.map((id) => cast.find((c) => c.id === id)!)
    const refs = chars.flatMap(refsOf)
    for (const r of refs) if (!fs.existsSync(r)) die(`missing ${r}: run "sheet" first`)
    const [rw, rh] = p.aspect.split(':').map(Number) as [number, number]
    const slot = webtoon ? { w: rw, h: rh } : slotOf(pi, i)
    keepOld(f)
    jobs.push(job(promptFor(p, chars), f, size(slot.w / slot.h), Number(opt('seed') ?? story.pages[pi]!.panels[i]!.seed ?? 100 + i), refs))
  }))
  render(jobs)
}
if (cmd === 'fix') {
  // Edits the finished picture instead of drawing a new one, so the pose and background stay.
  const say = opt('say') ?? die('say what to change: --say "..."')
  if (only?.length !== 1) die('name one panel, for example --only 1.4')
  const [a, b] = only![0]!.split('.').map(Number) as [number, number]
  const p = pages[a - 1]?.panels[b - 1] ?? die(`there is no panel ${only![0]}`)
  const f = at('art', `${p.id}.png`), src = at('art', `${p.id}.before.png`)
  if (!fs.existsSync(f)) die(`missing ${f}: run "draw" first`)
  fs.copyFileSync(f, src)
  const png = fs.readFileSync(f)
  keepOld(f)
  render([{ refPixels: 1_000_000, ...job(`Edit reference image 1: ${say}. Keep everything else in the picture exactly the same: same person, pose, face, clothes, background, lighting, line art and framing. ${NO_TEXT}`,
    f, [png.readUInt32BE(16), png.readUInt32BE(20)], Number(opt('seed') ?? 1), [src]) }])
  fs.rmSync(src)
}

// ---- finishing: tone, effects, lettering ----

const n1 = (n: number) => String(Math.round(n * 10) / 10)
const box = (s: PxRect) => `x="${n1(s.x)}" y="${n1(s.y)}" width="${n1(s.w)}" height="${n1(s.h)}"`

/** Real screentone: near-black becomes ink, near-white paper, and the greys a 45-degree dot grid. */
function screentone(png: Buffer, w: number): Buffer {
  const src = decodePng(png)
  if (!src) return png
  const h = Math.round((src.height * w) / src.width)
  const data = Buffer.alloc(w * h * 3)
  const lum = (x: number, y: number) => src.data[(Math.min(src.height - 1, y) * src.width + Math.min(src.width - 1, x)) * src.channels]! / 255
  const cell = 9
  const c = Math.SQRT1_2
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const fx = Math.max(0, ((x + 0.5) * src.width) / w - 0.5), fy = Math.max(0, ((y + 0.5) * src.height) / h - 0.5)
    const x0 = Math.floor(fx), y0 = Math.floor(fy), tx = fx - x0, ty = fy - y0
    const l = (lum(x0, y0) * (1 - tx) + lum(x0 + 1, y0) * tx) * (1 - ty) + (lum(x0, y0 + 1) * (1 - tx) + lum(x0 + 1, y0 + 1) * tx) * ty
    let v: number
    if (l > 0.86) v = 1
    else if (l < 0.2) v = 0
    else {
      const u = (((x + y) * c) / cell) % 1, k = ((((x - y) * c) / cell) % 1 + 1) % 1
      const t = 0.5 + (Math.cos(2 * Math.PI * u) + Math.cos(2 * Math.PI * k)) / 4
      v = Math.min(1, Math.max(0, (l - 0.2) / 0.66 - (t - 0.5) * 0.9 > 0.5 ? 1 : 0.5 + ((l - 0.2) / 0.66 - (t - 0.5) * 0.9 - 0.5) * 6))
    }
    // Keep a little of the drawing under the dots so faces and fine lines stay clean.
    const o = Math.round(255 * (0.72 * v + 0.28 * l))
    data.fill(o, (y * w + x) * 3, (y * w + x) * 3 + 3)
  }
  return encodePng({ width: w, height: h, channels: 3, data })
}

/** Small repeatable random numbers, so a page renders the same every time. */
function rng(seed: number) { return () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648) }

function effectSvg(p: StoryPanel, s: PxRect, bw: boolean): string {
  if (!p.effect) return ''
  const r = rng(Math.round(s.x + s.y * 7 + s.w))
  const [ex, ey] = p.effectAt ?? [0.5, 0.45]
  const fill = bw ? '#000' : '#fff'
  let d = ''
  if (p.effect === 'focus-lines') {
    const cx = s.x + s.w * ex, cy = s.y + s.h * ey, R = Math.hypot(s.w, s.h)
    for (let i = 0; i < 150; i++) {
      const a = r() * Math.PI * 2, w = 0.002 + r() * 0.007, clear = 0.72 + r() * 0.4
      const ix = cx + Math.cos(a) * s.w * 0.5 * clear, iy = cy + Math.sin(a) * s.h * 0.5 * clear
      d += `M${n1(ix)} ${n1(iy)}L${n1(cx + Math.cos(a - w) * R)} ${n1(cy + Math.sin(a - w) * R)}L${n1(cx + Math.cos(a + w) * R)} ${n1(cy + Math.sin(a + w) * R)}Z`
    }
  } else {
    for (let i = 0; i < 70; i++) {
      const v = r(), y = s.y + s.h * v
      if (Math.abs(v - ey) < 0.22) continue
      const len = s.w * (0.08 + r() * 0.24), left = r() < 0.5, t = 1 + r() * 5
      const x0 = left ? s.x : s.x + s.w, x1 = left ? x0 + len : x0 - len
      d += `M${n1(x0)} ${n1(y - t)}L${n1(x1)} ${n1(y)}L${n1(x0)} ${n1(y + t)}Z`
    }
  }
  return `<path d="${d}" fill="${fill}" fill-opacity="${bw ? 1 : 0.75}"/>`
}

/** One line of lettering as path data. opentype.js's own toPathData can print "NaN" for tiny numbers, which silently drops the rest of the line. */
function textPath(font: ReturnType<typeof loadFont>, text: string, x: number, y: number, size: number): string {
  const d = font.getPath(text, x, y, size).commands.map((c) => {
    if (c.type === 'Z') return 'Z'
    const end = `${n1(c.x)} ${n1(c.y)}`
    if (c.type === 'C') return `C${n1(c.x1)} ${n1(c.y1)} ${n1(c.x2)} ${n1(c.y2)} ${end}`
    return c.type === 'Q' ? `Q${n1(c.x1)} ${n1(c.y1)} ${end}` : `${c.type}${end}`
  }).join('')
  if (d.includes('NaN')) die(`could not letter "${text}"`)
  return d
}

function bubbleSvg(b: PlacedBubble, bw: boolean): string {
  if (b.overflow) console.error(`warning: "${b.bubble.text}" does not fit; shorten it or give it a "box"`)
  const font = loadFont(b.font === 'dialogue' ? 'dialogueBold' : b.font) // bold reads better on a phone
  const lh = b.fontSize * LINE_HEIGHT
  const cx = b.boxPx.x + b.boxPx.w / 2, top = b.boxPx.y + b.boxPx.h / 2 - (b.lines.length * lh) / 2
  const shift = ((font.ascender + font.descender) / 2 / font.unitsPerEm) * b.fontSize
  const d = b.lines.map((l, i) => textPath(font, l, cx - textWidth(font, l, b.fontSize) / 2, top + lh * (i + 0.5) + shift, b.fontSize)).join('')
  if (b.bubble.kind === 'sfx') {
    const tilt = `transform="rotate(-8 ${n1(cx)} ${n1(top + lh / 2)})"`
    return `<g ${tilt}><path d="${d}" fill="none" stroke="#000" stroke-width="${n1(b.fontSize * 0.24)}" stroke-linejoin="round"/>` +
      `<path d="${d}" fill="${bw ? '#fff' : '#ffd23c'}" /></g>`
  }
  let paths = b.paths
  if (b.bubble.kind === 'shout') paths = [burst(b)]
  return paths.map((p) => `<path d="${p}" fill="#fff" stroke="#000" stroke-width="5" stroke-linejoin="round"/>`).join('') + `<path d="${d}" fill="#111"/>`
}

/** Spiky shout balloon, with one long spike toward the speaker. */
function burst(b: PlacedBubble): string {
  const { x, y, w, h } = b.boxPx
  const cx = x + w / 2, cy = y + h / 2, n = 22, r = rng(Math.round(w * 13 + h))
  const aim = b.tail ? Math.atan2((b.tail.tip.y - cy) / h, (b.tail.tip.x - cx) / w) : null
  const near = aim === null ? -1 : Math.round((((aim + 2 * Math.PI) % (2 * Math.PI)) / (2 * Math.PI)) * n) % n
  let d = ''
  for (let i = 0; i < n; i++) {
    const a = (2 * Math.PI * i) / n, a2 = a + Math.PI / n, k = 1.1 + r() * 0.16
    const px = i === near ? b.tail!.tip.x : cx + (w / 2) * k * Math.cos(a), py = i === near ? b.tail!.tip.y : cy + (h / 2) * k * Math.sin(a)
    d += `${i ? 'L' : 'M'}${n1(px)} ${n1(py)}L${n1(cx + (w / 2) * 0.96 * Math.cos(a2))} ${n1(cy + (h / 2) * 0.96 * Math.sin(a2))}`
  }
  return d + 'Z'
}

function panelSvg(p: Panel, src: StoryPanel, s: PxRect, bw: boolean): string {
  const f = at('art', `${p.id}.png`)
  if (!fs.existsSync(f)) die(`missing ${f}: run "draw" first`)
  let png = fs.readFileSync(f)
  const w = png.readUInt32BE(16), h = png.readUInt32BE(20)
  // The picture is cropped to fill its panel, so move the head boxes from picture to panel space.
  const k = Math.max(s.w / w, s.h / h), ox = (s.w - w * k) / 2, oy = (s.h - h * k) / 2
  const fit = (v: number, total: number, o: number, side: number) => Math.min(1, Math.max(0, (v * total * k + o) / side))
  p.check!.heads = p.check!.heads.map((q) => {
    const b = q.box!
    const x0 = fit(b.x, w, ox, s.w), y0 = fit(b.y, h, oy, s.h), x1 = fit(b.x + b.w, w, ox, s.w), y1 = fit(b.y + b.h, h, oy, s.h)
    return { ...q, x: fit(q.x, w, ox, s.w), y: fit(q.y, h, oy, s.h), box: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } }
  })
  if (bw && story.screentone) png = screentone(png, Math.round(w * k))
  // Panelsmith letters at 38 px; a little larger reads better on a phone, and a strip is shown at phone width.
  const placed = placeBubbles({ ...p, bubbles: p.bubbles.map((b) => ({ ...b, fontSize: b.fontSize ?? (b.kind === 'sfx' ? 130 : b.kind === 'shout' ? 66 : 50) * (webtoon ? 1.5 : 1) })) },
    s, { dir: story.direction ?? 'ltr', upper: true })
  const id = `c-${p.id}`
  return `<clipPath id="${id}"><rect ${box(s)}/></clipPath><g clip-path="url(#${id})">` +
    `<image href="data:image/png;base64,${png.toString('base64')}" ${box(s)} preserveAspectRatio="xMidYMid slice"/>${effectSvg(src, s, bw)}</g>` +
    `<rect ${box(s)} fill="none" stroke="#000" stroke-width="${BORDER + 2}"/>` +
    `<g transform="translate(${n1(s.x)} ${n1(s.y)})">${placed.map((b) => bubbleSvg(b, bw)).join('')}</g>`
}
const svg = (h: number, bg: string, body: string) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${PAGE_W}" height="${n1(h)}" viewBox="0 0 ${PAGE_W} ${n1(h)}"><rect width="${PAGE_W}" height="${n1(h)}" fill="${bg}"/>${body}</svg>`

if (cmd === 'page') {
  if (webtoon) die('this story.json is a webtoon ("tall" panels): use "webtoon"')
  fs.mkdirSync(at('out'), { recursive: true })
  const bw = style.presetId === 'manga-bw'
  const pdf = await PDFDocument.create()
  for (const [pi, pg] of pages.entries()) {
    const body = pg.panels.map((p, i) => panelSvg(p, story.pages[pi]!.panels[i]!, slotOf(pi, i), bw)).join('')
    const png = exportPng(svg(PAGE_H, '#fff', body))
    const f = at('out', `page-${pi + 1}.png`)
    fs.writeFileSync(f, png)
    const im = await pdf.embedPng(png)
    pdf.addPage([480, 720]).drawImage(im, { x: 0, y: 0, width: 480, height: 720 })
    console.log(f)
  }
  fs.writeFileSync(at('out', 'manga.pdf'), await pdf.save())
}
if (cmd === 'webtoon') {
  if (!webtoon) die('give the panels a "tall" shape (for example "3:4") and leave "direction" out')
  fs.mkdirSync(at('out', 'panels'), { recursive: true })
  const bw = style.presetId === 'manga-bw'
  for (const [pi, pg] of pages.entries()) for (const [i, p] of pg.panels.entries()) {
    const src = story.pages[pi]!.panels[i]!
    const [rw, rh] = p.aspect.split(':').map(Number) as [number, number]
    const gap = src.gap ?? 120, m = 60
    const s = { x: m, y: gap, w: PAGE_W - 2 * m, h: ((PAGE_W - 2 * m) * rh) / rw }
    const f = at('out', 'panels', `${p.id}.png`)
    fs.writeFileSync(f, exportPng(svg(gap + s.h + 20, story.background ?? '#fff', panelSvg(p, src, s, bw))))
    console.log(f)
  }
}
