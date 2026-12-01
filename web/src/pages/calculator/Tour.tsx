// Guided tour of the Calculator: a spotlight on one element at a time, the rest of the page
// dimmed, and a short card with Back / Next / Skip. Opens by itself on the first visit
// (remembered in localStorage) and again from the Tutorial button.
import { useEffect, useRef, useState } from 'react'

export interface TourStep {
  sel: string                    // CSS selector of the element to light up
  title: string
  text: string
  before?: () => void | (() => void)   // prepare the page; may return a cleanup
}

const KEY = 'quomms.tour.v1'
export const tourSeen = (): boolean => { try { return localStorage.getItem(KEY) === '1' } catch { return true } }
const markSeen = () => { try { localStorage.setItem(KEY, '1') } catch { /* private mode: ignore */ } }

const PAD = 6, CARD_W = 280, GAP = 14

export function Tour({ steps, open, onClose }: { steps: TourStep[]; open: boolean; onClose: () => void }) {
  const [i, setI] = useState(0)
  const [rect, setRect] = useState<DOMRect | null>(null)
  const stepsRef = useRef(steps)
  stepsRef.current = steps
  const nextRef = useRef<HTMLButtonElement>(null)

  useEffect(() => { if (open) setI(0) }, [open])

  // prepare the page for this step, bring the element into view, then follow it
  useEffect(() => {
    if (!open) return
    const step = stepsRef.current[i]
    const cleanup = step.before?.()
    let raf = 0
    const t = window.setTimeout(() => {
      const el = document.querySelector(step.sel)
      if (!el) { setRect(null); return }
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      const follow = () => { setRect(el.getBoundingClientRect()); raf = requestAnimationFrame(follow) }
      follow()
    }, 120)
    nextRef.current?.focus({ preventScroll: true })
    return () => { clearTimeout(t); cancelAnimationFrame(raf); if (typeof cleanup === 'function') cleanup() }
  }, [open, i])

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
  const close = () => { markSeen(); onClose() }
  const next = () => (i < steps.length - 1 ? setI(i + 1) : close())
  const s = steps[i]

  // card placement: beside the element when there is room, else below or above it; on
  // phones always across the bottom (or the top when the element sits low)
  const vw = window.innerWidth, vh = window.innerHeight, phone = vw < 640
  let card: React.CSSProperties
  if (!rect) card = { left: (vw - CARD_W) / 2, top: vh / 2 - 80 }
  else if (phone) card = rect.top + rect.height / 2 > vh * 0.55 ? { left: 12, right: 12, top: 12 } : { left: 12, right: 12, bottom: 12 }
  else if (rect.right + GAP + CARD_W < vw - 12) card = { left: rect.right + PAD + GAP, top: Math.max(12, Math.min(rect.top, vh - 200)) }
  else if (rect.left - GAP - CARD_W > 12) card = { left: rect.left - PAD - GAP - CARD_W, top: Math.max(12, Math.min(rect.top, vh - 200)) }
  else if (rect.bottom + 190 < vh) card = { left: Math.max(12, Math.min(rect.left, vw - CARD_W - 12)), top: rect.bottom + PAD + GAP }
  else card = { left: Math.max(12, Math.min(rect.left, vw - CARD_W - 12)), top: Math.max(12, rect.top - PAD - GAP - 170) }

  return <>
    <div className="tour-block" onClick={(e) => e.stopPropagation()} />
    {rect && <div className="tour-spot" style={{ left: rect.left - PAD, top: rect.top - PAD, width: rect.width + 2 * PAD, height: rect.height + 2 * PAD }} />}
    <div className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-t" style={phone ? card : { ...card, width: CARD_W }}>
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
