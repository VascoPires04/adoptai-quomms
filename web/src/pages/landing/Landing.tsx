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

/** The ten dependencies on a ring that turns in depth: endless, 10 sits to the left of 1.
 *  Turns by itself every few seconds (not with reduced motion), stops while the pointer is on it;
 *  arrows, drag, swipe, arrow keys, or a click on a side card turn it too. */
function Dependencies() {
  const N = DEP.length, STEP = 360 / N
  const [rot, setRot] = useState(0)          // degrees; card i faces front at rot = -i * STEP
  const [drag, setDrag] = useState(false)
  const [geo, setGeo] = useState({ w: 290, rx: 560, rz: 380 })
  const hold = useRef(false), start = useRef({ x: 0, rot: 0, moved: false })
  const cur = (((Math.round(-rot / STEP)) % N) + N) % N
  const snap = (r: number) => Math.round(r / STEP) * STEP
  const go = useCallback((dir: number) => setRot((r) => snap(r) - dir * STEP), [STEP])
  const to = (i: number) => setRot((r) => { let d = ((-i * STEP - r) % 360 + 540) % 360 - 180; return snap(r + d) })

  useEffect(() => {
    const size = () => {
      // an ellipse: wide across the screen, shallow in depth, so the side cards stay readable
      const vw = window.innerWidth, w = Math.min(300, Math.round(vw * 0.68))
      setGeo({ w, rx: Math.round(Math.max(w * 1.15, Math.min(vw * 0.42, 660))), rz: Math.round(w * 1.3) })
    }
    size(); window.addEventListener('resize', size)
    return () => window.removeEventListener('resize', size)
  }, [N])
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const t = setInterval(() => { if (!hold.current && !document.hidden) go(1) }, 4200)
    return () => clearInterval(t)
  }, [go])

  const down = (e: React.PointerEvent) => { start.current = { x: e.clientX, rot, moved: false }; setDrag(true); (e.target as Element).setPointerCapture?.(e.pointerId) }
  const move = (e: React.PointerEvent) => {
    if (!drag) return
    const dx = e.clientX - start.current.x
    if (Math.abs(dx) > 4) start.current.moved = true
    setRot(start.current.rot + dx * (STEP / geo.w) * 1.6)
  }
  const up = () => { if (!drag) return; setDrag(false); setRot((r) => snap(r)) }

  return <section className="sec">
    <div className="head"><div><div className="eyebrow">THE CHOICE IS NOT ONE NUMBER</div><h2>Ten things the right answer depends on</h2><p className="sub">The same protocol can be a sound choice for one system and a poor one for another.</p></div></div>
    <div className="ringw" tabIndex={0} aria-roledescription="carousel" aria-label="Ten things the right answer depends on"
      onMouseEnter={() => { hold.current = true }} onMouseLeave={() => { hold.current = false; up() }}
      onFocus={() => { hold.current = true }} onBlur={() => { hold.current = false }}
      onKeyDown={(e) => { if (e.key === 'ArrowRight') go(1); if (e.key === 'ArrowLeft') go(-1) }}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      style={{ '--w': geo.w + 'px' } as CSSProperties}>
      <div className={drag ? 'ring drag' : 'ring'}>
        {DEP.map(([t, p, l, src], i) => {
          const th = ((((i * STEP + rot) % 360) + 540) % 360) - 180, d = Math.abs(th), rad = th * Math.PI / 180
          const x = geo.rx * Math.sin(rad), z = geo.rz * (Math.cos(rad) - 1)
          return <div className="dc" key={t} aria-hidden={i !== cur}
            style={{ transform: `translateX(${x.toFixed(1)}px) translateZ(${z.toFixed(1)}px) rotateY(${(-th * 0.55).toFixed(1)}deg)`,
              opacity: d > 95 ? 0 : 1, filter: `brightness(${(1 - 0.5 * Math.min(1, d / 80)).toFixed(2)})`, zIndex: 200 - Math.round(d), pointerEvents: d > 80 ? 'none' : undefined,
              '--d': (-(i * 1.3) % 7) + 's' } as CSSProperties}
            onClick={() => { if (!start.current.moved && i !== cur) to(i) }}>
            <div className="fl"><div className="dn">{String(i + 1).padStart(2, '0')}</div><h4>{t}</h4><p>{p}{src && <> <a className="srcl" href={src} target="_blank" rel="noreferrer">Source</a></>}</p><div className="dl">→ {l}</div></div></div>
        })}
      </div>
    </div>
    <div className="dots">{DEP.map((d, i) => <i key={d[0]} className={i === cur ? 'on' : undefined} onClick={() => to(i)} />)}</div>
    <div className="ctl ctlb">
      <button className="arr" aria-label="Previous" onClick={() => go(-1)}>←</button>
      <span className="cnt">{String(cur + 1).padStart(2, '0')} / {N}</span>
      <button className="arr" aria-label="Next" onClick={() => go(1)}>→</button></div>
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
      <Dependencies />
      <Team />
      <footer>© 2026 Quomms</footer>
    </div>
  </>
}
