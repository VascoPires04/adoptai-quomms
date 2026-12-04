// Guided tour (Calculator and Lab): a spotlight on one element at a time, the rest of the page
// dimmed, and a short card with Back / Next / Skip. Opens by itself on the first visit
// (remembered in localStorage) and again from the Tutorial button.
import { useEffect, useRef, useState } from 'react'
import './tour.css'

export interface TourStep {
  sel: string                    // CSS selector; several matches are lit up as one box
  title: string
  text: string
  before?: () => void | (() => void)   // prepare the page; may return a cleanup
}

export const tourSeen = (key: string): boolean => { try { return localStorage.getItem(key) === '1' } catch { return true } }
const markSeen = (key: string) => { try { localStorage.setItem(key, '1') } catch { /* private mode: ignore */ } }

const PAD = 6, CARD_W = 280, GAP = 14, DUR = 450

export function Tour({ steps, open, onClose, storageKey }: { steps: TourStep[]; open: boolean; onClose: () => void; storageKey: string }) {
  const [i, setI] = useState(0)
  const [, force] = useState(0)                 // re-render when the card side changes
  const stepsRef = useRef(steps)
  stepsRef.current = steps
  const nextRef = useRef<HTMLButtonElement>(null)
  const spotRef = useRef<HTMLDivElement>(null)
  const cardRef = useRef<HTMLDivElement>(null)
  // the spotlight glides: position and size tween together over DUR ms (ease in-out) towards
  // the live target, so it never changes shape first and moves after
  const cur = useRef<{ x: number; y: number; w: number; h: number } | null>(null)
  const from = useRef<{ x: number; y: number; w: number; h: number } | null>(null)
  const t0 = useRef(0)
  const target = useRef<DOMRect | null>(null)
  const elRef = useRef<Element[]>([])
  const clipRef = useRef<Element | null>(null)   // the scrolling panel the elements sit in, if any

  useEffect(() => { if (open) { setI(0); cur.current = null } }, [open])

  useEffect(() => {
    if (!open) return
    const step = stepsRef.current[i]
    const cleanup = step.before?.()
    // the element may appear a moment later (a page change, data loading): look for it a few times
    let tries = 0, t = 0
    const find = () => {
      const els = Array.from(document.querySelectorAll(step.sel))
      if (!els.length && tries++ < 20) { t = window.setTimeout(find, 100); return }
      elRef.current = els
      clipRef.current = els.length ? scrollParent(els[0]) : null
      from.current = cur.current; t0.current = performance.now()
      if (els.length) bring(els, clipRef.current)
      force((n) => n + 1)
    }
    t = window.setTimeout(find, 90)
    nextRef.current?.focus({ preventScroll: true })
    return () => { clearTimeout(t); if (typeof cleanup === 'function') cleanup() }
  }, [open, i])

  // one animation loop for the whole tour
  useEffect(() => {
    if (!open) return
    let raf = 0
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches
    const tick = () => {
      const els = elRef.current.filter((e) => e.isConnected)
      if (els.length) {
        const rs = els.map((e) => e.getBoundingClientRect())
        const l = Math.min(...rs.map((q) => q.left)), tp = Math.min(...rs.map((q) => q.top))
        let rr = { l, t: tp, r: Math.max(...rs.map((q) => q.right)), b: Math.max(...rs.map((q) => q.bottom)) }
        // never light up what is hidden: clip to the scrolling panel and to the window
        const c = clipRef.current?.getBoundingClientRect()
        if (c) rr = { l: Math.max(rr.l, c.left), t: Math.max(rr.t, c.top), r: Math.min(rr.r, c.right), b: Math.min(rr.b, c.bottom) }
        rr = { l: Math.max(rr.l, PAD + 2), t: Math.max(rr.t, PAD + 2), r: Math.min(rr.r, window.innerWidth - PAD - 2), b: Math.min(rr.b, window.innerHeight - PAD - 2) }
        const r = new DOMRect(rr.l, rr.t, Math.max(0, rr.r - rr.l), Math.max(0, rr.b - rr.t))
        target.current = r
        const g = { x: r.left - PAD, y: r.top - PAD, w: r.width + 2 * PAD, h: r.height + 2 * PAD }
        const f = from.current
        const p = reduce || !f ? 1 : Math.min(1, (performance.now() - t0.current) / DUR)
        const e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2
        const n = f && p < 1 ? { x: f.x + (g.x - f.x) * e, y: f.y + (g.y - f.y) * e, w: f.w + (g.w - f.w) * e, h: f.h + (g.h - f.h) * e } : g
        cur.current = n
        const sp = spotRef.current
        if (sp) { sp.style.opacity = '1'; sp.style.transform = `translate(${n.x}px,${n.y}px)`; sp.style.width = n.w + 'px'; sp.style.height = n.h + 'px' }
        const cd = cardRef.current
        if (cd) place(cd, n)
      } else {
        // nothing to light up (the element is not on the page): dim everything, card centred
        cur.current = null
        const sp = spotRef.current, cd = cardRef.current
        if (sp) sp.style.opacity = '0'
        if (cd) place(cd, { x: window.innerWidth / 2 - CARD_W / 2, y: window.innerHeight / 2 - 120, w: 0, h: 0 })
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [open])

  useEffect(() => {
    if (!open) return
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
      else if (e.key === 'ArrowRight') next()
      else if (e.key === 'ArrowLeft') setI((k) => Math.max(0, k - 1))
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })

  if (!open) return null
  const close = () => { markSeen(storageKey); onClose() }
  const next = () => (i < steps.length - 1 ? setI(i + 1) : close())
  const s = steps[i]

  return <>
    <div className="tour-block" onClick={(e) => e.stopPropagation()} />
    <div className="tour-spot" ref={spotRef} style={{ opacity: 0 }} />
    <div className="tour-card" ref={cardRef} role="dialog" aria-modal="true" aria-labelledby="tour-t">
      <b id="tour-t">{s.title}</b>
      <p aria-live="polite">{s.text}</p>
      <div className="tour-ft">
        <span>{`${i + 1} of ${steps.length} · `}<button type="button" className="tour-skip" onClick={close}>Skip</button></span>
        <span className="tour-btns">
          {i > 0 && <button type="button" onClick={() => setI(i - 1)}>Back</button>}
          <button type="button" className="nx" ref={nextRef} onClick={next}>{i === steps.length - 1 ? 'Done' : 'Next'}</button>
        </span>
      </div>
    </div>
  </>
}

const union = (els: Element[]) => {
  const rs = els.map((e) => e.getBoundingClientRect())
  const top = Math.min(...rs.map((q) => q.top)), bottom = Math.max(...rs.map((q) => q.bottom))
  return { top, bottom, height: bottom - top }
}

function scrollParent(el: Element): Element | null {
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const o = getComputedStyle(p).overflowY
    if ((o === 'auto' || o === 'scroll') && p.scrollHeight > p.clientHeight + 1) return p
  }
  return null
}

// scroll so the whole group is visible: first inside its panel, then the page if needed
function bring(els: Element[], panel: Element | null) {
  const u = union(els), M = 16, vh = window.innerHeight
  let top = u.top, bottom = u.bottom
  if (panel) {
    const c = panel.getBoundingClientRect()
    let d = 0
    if (u.height > c.height - 2 * M || u.top < c.top + M) d = u.top - c.top - M
    else if (u.bottom > c.bottom - M) d = u.bottom - c.bottom + M
    if (d) panel.scrollBy({ top: d, behavior: 'smooth' })
    top = Math.max(u.top - d, c.top); bottom = Math.min(u.bottom - d, c.bottom)
  }
  let w = 0
  if (bottom - top > vh - 2 * M || top < M) w = top - M
  else if (bottom > vh - M) w = bottom - vh + M
  if (w) window.scrollBy({ top: w, behavior: 'smooth' })
}

// card placement, following the spotlight: beside it when there is room, else below or
// above; on phones across the bottom (or the top when the spotlight sits low)
function place(cd: HTMLDivElement, n: { x: number; y: number; w: number; h: number }) {
  const vw = window.innerWidth, vh = window.innerHeight, ch = cd.offsetHeight || 170
  const st = cd.style
  if (vw < 640) {
    st.width = 'auto'; st.left = '12px'; st.right = '12px'
    if (n.y + n.h / 2 > vh * 0.55) { st.top = '12px'; st.bottom = 'auto' } else { st.top = 'auto'; st.bottom = '12px' }
    return
  }
  st.width = CARD_W + 'px'; st.right = 'auto'; st.bottom = 'auto'
  let x: number, y: number
  if (n.x + n.w + GAP + CARD_W < vw - 12) { x = n.x + n.w + GAP; y = n.y }
  else if (n.x - GAP - CARD_W > 12) { x = n.x - GAP - CARD_W; y = n.y }
  else if (n.y + n.h + GAP + ch < vh - 12) { x = n.x; y = n.y + n.h + GAP }
  else { x = n.x; y = n.y - GAP - ch }
  st.left = Math.max(12, Math.min(x, vw - CARD_W - 12)) + 'px'
  st.top = Math.max(12, Math.min(y, vh - ch - 12)) + 'px'
}

// ---------------------------------------------------------------- hint arrow
// A small arrow that bobs above the Tutorial button and fades out after about 4 s.
// It never blocks clicks. Shown on the first visit to a Lab tool, and right after a tour ends.
export function Hint({ sel, text, run, onDone }: { sel: string; text: string; run: number; onDone?: () => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const [on, setOn] = useState(false)
  useEffect(() => {
    if (!run) return
    const el = document.querySelector(sel)
    if (!el) return
    setOn(true)
    let raf = 0
    const follow = () => {
      const h = ref.current, r = el.getBoundingClientRect()
      if (h) {
        // keep the label inside the window; the arrow stays over the button. When there is
        // no room above (the top menu), sit below the button and point up. Hidden during a tour.
        const cx = r.left + r.width / 2, w = h.offsetWidth
        const left = Math.max(8, Math.min(cx - w / 2, window.innerWidth - w - 8))
        const below = r.top - h.offsetHeight - 4 < 56
        h.classList.toggle('below', below)
        h.style.opacity = document.querySelector('.tour-card') ? '0' : ''
        h.style.left = left + 'px'; h.style.top = (below ? r.bottom + 4 : r.top - h.offsetHeight - 4) + 'px'
        const a = h.querySelector<HTMLElement>('.tour-hint-a')
        if (a) a.style.marginLeft = (cx - left - 11) + 'px'
      }
      raf = requestAnimationFrame(follow)
    }
    raf = requestAnimationFrame(follow)
    const t = window.setTimeout(() => { setOn(false); onDone?.() }, 4300)
    return () => { cancelAnimationFrame(raf); clearTimeout(t) }
  }, [run])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null
  return <div className="tour-hint" ref={ref} aria-hidden="true"><span>{text}</span>
    <i className="tour-hint-a"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 4v15M6 13l6 6 6-6" /></svg></i></div>
}
