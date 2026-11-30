import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import { Lattice } from '../../shared/Lattice'
import { Nav } from '../../shared/Nav'
import { TEAM } from './team'

// What the right answer depends on: [title, text, where in the tool, source link]
const DEP: [string, string, string, string?][] = [
  ['Operational constraints', 'Bit rate, delay, loss and the hardware on board.', 'Calculator · Link'],
  ['Message sensitivity', 'How long the data must stay confidential.', 'Lab · Mosca'],
  ['Decision-makers', 'Risk appetite, budget and mission lifetime.', 'Calculator · Limits'],
  ['Evaluation model', 'The cost model and the attack set move the answer by 20 to 25 bits.', 'Calculator · Evaluation'],
  ['State of the art', 'A new attack can shift a margin overnight. In July 2026 a key-recovery attack forced HAWK, a lattice-based signature, out of the NIST process.', 'Calculator · Margin', 'https://hawk-sign.info/'],
  ['Quantum assumptions', 'Free QRAM, error correction and hardware decide whether any gain exists.', 'Lab · Quantum'],
  ['Your inputs', 'Every value you set is visible, labelled and editable.', 'Evidence'],
  ['Protocol and keys', 'ML-KEM baseline, DAKE or pMAKE. Static keys sent or pre-installed.', 'Calculator · Protocol'],
  ['Updatability', 'Can the system be updated, and how long does a migration take?', 'Lab · Mosca'],
  ['Policy and standards', 'Level and hybrid requirements set by national agencies.', 'Lab · Handshake'],
]

/** Wide screens: all ten cards in a grid. Narrower screens: the carousel. */
function DependencySection() {
  const q = '(min-width: 1200px)'
  const [wide, setWide] = useState(() => matchMedia(q).matches)
  useEffect(() => {
    const m = matchMedia(q), on = () => setWide(m.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])
  return wide ? <DependencyGrid /> : <Dependencies />
}

function DependencyGrid() {
  return <section className="sec">
    <div className="head"><div><div className="eyebrow">THE CHOICE IS NOT ONE NUMBER</div><h2>Ten things the right answer depends on</h2><p className="sub">The same protocol can be a sound choice for one system and a poor one for another.</p></div></div>
    <div className="dgrid">{DEP.map(([t, p, l, src], i) =>
      <div className="dc" key={t} style={{ '--d': (-(i * 1.3) % 7) + 's' } as CSSProperties}>
        <div className="fl"><div className="dn">{String(i + 1).padStart(2, '0')}</div><h4>{t}</h4><p>{p}{src && <> <a className="srcl" href={src} target="_blank" rel="noreferrer">Source</a></>}</p><div className="dl">→ {l}</div></div></div>)}</div>
  </section>
}

/** Carousel of the ten dependencies: snap scrolling, depth effect, drag with the mouse. */
function Dependencies() {
  const track = useRef<HTMLDivElement>(null)
  const [cur, setCur] = useState(0)

  const cards = () => Array.from(track.current?.children ?? []) as HTMLElement[]
  const idx = useCallback(() => {
    const t = track.current!, m = t.scrollLeft + t.clientWidth / 2
    let b = 0, bd = 1e9
    cards().forEach((c, i) => { const d = Math.abs(c.offsetLeft + c.offsetWidth / 2 - m); if (d < bd) { bd = d; b = i } })
    return b
  }, [])
  const scrollToCard = useCallback((j: number) => {
    const t = track.current!, c = cards()[j]
    t.scrollTo({ left: c.offsetLeft + c.offsetWidth / 2 - t.clientWidth / 2, behavior: 'smooth' })
  }, [])

  useEffect(() => {
    const t = track.current!
    const depth = () => {
      const m = t.scrollLeft + t.clientWidth / 2, w = t.clientWidth
      cards().forEach((c) => {
        const d = Math.min(1, Math.abs(c.offsetLeft + c.offsetWidth / 2 - m) / (w * 0.5)), e = d * d * (3 - 2 * d)
        c.style.setProperty('--s', (1 - 0.1 * e).toFixed(3)); c.style.setProperty('--o', (1 - 0.55 * e).toFixed(3)); c.style.setProperty('--y', (16 * e).toFixed(1) + 'px')
      })
    }
    const upd = () => { depth(); setCur(idx()) }
    t.addEventListener('scroll', upd, { passive: true }); window.addEventListener('resize', upd); upd()
    const raf = requestAnimationFrame(() => { t.scrollLeft = 0; upd() })
    let down = false, sx = 0, sl = 0, moved = false
    const onDown = (e: PointerEvent) => { if (e.pointerType !== 'mouse') return; down = true; moved = false; sx = e.clientX; sl = t.scrollLeft }
    const onMove = (e: PointerEvent) => { if (!down) return; const dx = e.clientX - sx; if (Math.abs(dx) > 4) { moved = true; t.classList.add('drag') } t.scrollLeft = sl - dx }
    const onUp = () => { if (!down) return; down = false; t.classList.remove('drag'); if (moved) scrollToCard(idx()) }
    t.addEventListener('pointerdown', onDown); window.addEventListener('pointermove', onMove); window.addEventListener('pointerup', onUp)
    return () => {
      cancelAnimationFrame(raf); t.removeEventListener('scroll', upd); window.removeEventListener('resize', upd)
      t.removeEventListener('pointerdown', onDown); window.removeEventListener('pointermove', onMove); window.removeEventListener('pointerup', onUp)
    }
  }, [idx, scrollToCard])

  const go = (dir: number) => scrollToCard(Math.max(0, Math.min(DEP.length - 1, idx() + dir)))
  return <section className="sec">
    <div className="head"><div><div className="eyebrow">THE CHOICE IS NOT ONE NUMBER</div><h2>Ten things the right answer depends on</h2><p className="sub">The same protocol can be a sound choice for one system and a poor one for another.</p></div>
      <div className="ctl"><span className="cnt">{String(cur + 1).padStart(2, '0')} / {DEP.length}</span>
        <button className="arr" aria-label="Previous" disabled={cur === 0} onClick={() => go(-1)}>←</button>
        <button className="arr" aria-label="Next" disabled={cur === DEP.length - 1} onClick={() => go(1)}>→</button></div></div>
    <div className="track" ref={track}>{DEP.map(([t, p, l, src], i) =>
      <div className="dc" key={t} style={{ '--d': (-(i * 1.3) % 7) + 's' } as CSSProperties}>
        <div className="fl"><div className="dn">{String(i + 1).padStart(2, '0')}</div><h4>{t}</h4><p>{p}{src && <> <a className="srcl" href={src} target="_blank" rel="noreferrer">Source</a></>}</p><div className="dl">→ {l}</div></div></div>)}</div>
    <div className="dots">{DEP.map((d, i) => <i key={d[0]} className={i === cur ? 'on' : undefined} />)}</div>
  </section>
}

function Team() {
  return <section className="sec team">
    <h2>About us</h2>
    <p className="sub">A team of six in quantum information, cryptography and AI, between Delft, Lisbon and Paris.</p>
    <div className="members">{TEAM.map((m) =>
      <article className="mb" key={m.name}><div className="av"><img src={m.photo} alt={m.name} /><span>{m.initials}</span></div><h4>{m.name}</h4><p>{m.education}</p><p className="role">{m.role}</p>
        <div className="lk"><a href={m.linkedin} target="_blank" rel="noopener">LinkedIn ↗</a><a href={m.github} target="_blank" rel="noopener">GitHub ↗</a></div></article>)}</div>
  </section>
}

export function Landing() {
  return <>
    <Nav page="home" sticky />
    {/* the lattice sits behind the whole page; the content scrolls over it */}
    <Lattice id="cv" className="bgcv" />
    <div className="veil" aria-hidden="true" />
    <div className="fade-top" aria-hidden="true" />
    <div className="wrap">
      <section className="hero">
        <div className="copy">
          <div className="eyebrow">POST-QUANTUM SECURITY ASSESSMENT</div>
          <h1>Which key exchange fits a constrained link, and what does that choice depend on?</h1>
          <p className="lead">An evidence-labelled framework. Bytes on the wire, time on the link, estimated security and the quantum threat, computed from your constraints and your inputs. No verdicts, only margins you can inspect.</p>
          <div className="cta"><a className="btn b1" href="/calculator.html">Open the calculator</a><a className="btn b2" href="/evidence.html">Read the method</a></div>
          <div className="lbls"><span><i style={{ background: 'var(--ac)' }} />Measured</span><span><i style={{ background: 'var(--sr)' }} />Sourced</span><span><i style={{ background: 'var(--ac2)' }} />Estimated</span><span><i style={{ background: 'var(--mu)' }} />Your input</span></div>
        </div>
      </section>
      <DependencySection />
      <Team />
      <footer>© 2026 Quomms</footer>
    </div>
  </>
}
