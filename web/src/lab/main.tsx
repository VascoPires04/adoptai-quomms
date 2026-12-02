import '../shared/fonts'
import { StrictMode, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { api, getCode, setCode, type ToolsInfo } from './api'
import '../shared/nav.css'
import './lab.css'
import { Nav } from '../shared/Nav'
import { Hint, Tour, tourSeen, type TourStep } from '../shared/Tour'
import { Handshake, Link, Mosca } from './tools/Browser'
import { Estimator } from './tools/Estimator'
import { G6K } from './tools/G6K'
import { Quantum } from './tools/Quantum'
import { Info, Learn } from './learn'
import { PREVIEW } from './previews'

// server: false hides the backend badge for a tool mode that needs no server (Quantum lookup)
type ToolFn = () => { side: ReactNode; main: ReactNode; server?: boolean }
interface Mod { id: string; n: string; t: string; speed: string; server: boolean; d: string; fn: ToolFn }

const MODS: Mod[] = [
  { id: 'estimator', n: '01', t: 'Lattice estimator', speed: 'seconds to minutes', server: true, fn: Estimator,
    d: 'Every attack on your parameters, under the cost models you choose, in bits.' },
  { id: 'g6k', n: '02', t: 'Classical attack', speed: 'seconds to hours', server: true, fn: G6K,
    d: 'Breaks a small instance of your parameters with G6K, to check the estimator against a real attack.' },
  { id: 'quantum', n: '03', t: 'Quantum', speed: 'instant to minutes', server: true, fn: Quantum,
    d: 'Looks up the cat-qubit cost of one quantum sieve step per scheme, or builds and simulates a toy Grover circuit.' },
  { id: 'handshake', n: '04', t: 'Handshake', speed: 'instant', server: false, fn: Handshake,
    d: 'Bytes per message for the studied protocols or your own, with hybrid X25519 as an option.' },
  { id: 'link', n: '05', t: 'Link', speed: 'instant', server: false, fn: Link,
    d: 'Packets, airtime and time to key on your link, or the minimum rate for a time limit.' },
  { id: 'mosca', n: '06', t: 'Mosca', speed: 'instant', server: false, fn: Mosca,
    d: 'Your secrecy lifetime plus migration time against the horizon you set. No verdict.' },
]

function Backend() {
  const [info, setInfo] = useState<ToolsInfo | null>(null)
  const [down, setDown] = useState(false)
  const [code, setC] = useState(getCode())
  useEffect(() => {
    const check = () => api<ToolsInfo>('/api/tools').then((t) => { setInfo(t); setDown(false) }).catch(() => setDown(true))
    check()
    const t = setInterval(check, 15000)
    return () => clearInterval(t)
  }, [])
  return <div className="bk"><i className={info && !down ? 'ok' : ''} />
    {info && !down ? 'Online' : down ? 'Offline · runs unavailable' : 'Connecting…'}
    {info?.access_code_required && <input type="text" placeholder="access code" value={code} onChange={(e) => { setC(e.target.value); setCode(e.target.value) }} />}
  </div>
}

const TOUR_KEY = 'quomms.labtour.v1'

// ---------------------------------------------------------------- per-tool tours (Tutorial button inside a tool)
// phones: the inputs fold behind one bar; open it before lighting up an input
const openInputs = () => {
  const a = document.getElementById('tool-in')
  if (a && !a.classList.contains('open') && window.innerWidth <= 900) a.querySelector<HTMLButtonElement>('.intog')?.click()
}
const F = (...labels: string[]) => labels.map((l) => `#tool-in .f[data-f="${l}"]`).join(', ')
const inp = (sel: string, title: string, text: string): TourStep => ({ sel, title, text, before: openInputs })
const out = (sel: string, title: string, text: string): TourStep => ({ sel, title, text })
// Quantum has two modes: a step first clicks the mode it describes
const qMode = (label: 'Lookup' | 'Toy circuit') => () => {
  const b = Array.from(document.querySelectorAll<HTMLButtonElement>('#tool-in .f[data-f="Mode"] .seg button')).find((x) => x.textContent === label)
  if (b && !b.classList.contains('on')) b.click()
}
const qStep = (mode: 'Lookup' | 'Toy circuit', input: boolean) => (sel: string, title: string, text: string): TourStep =>
  ({ sel, title, text, before: () => { qMode(mode)(); if (input) openInputs() } })
const qIn = qStep('Lookup', true), qOut = qStep('Lookup', false), tIn = qStep('Toy circuit', true), tOut = qStep('Toy circuit', false)
const TOOL_TOURS: Record<string, TourStep[]> = {
  estimator: [
    inp(F('Start from'), 'Start from', 'Start from a known scheme, ML-KEM or FrodoKEM, or choose Your parameters and type your own.'),
    inp(F('Dimension n', 'Modulus q', 'Samples m'), 'The parameters', 'The size of the problem: dimension n, modulus q and the number of samples m. Leave m empty to use n.'),
    inp(F('Secret distribution', 'Error distribution'), 'Secret and error', 'How the secret and the noise are drawn. ML-KEM uses a centred binomial; FrodoKEM a narrow Gaussian.'),
    inp(F('Mode'), 'Mode', 'Quick runs the main attacks under the ADPS16 cost model in seconds. Every attack runs the full estimator under the models you pick and can take minutes.'),
    inp(F('Classical cost models', 'Quantum cost models (idealised)'), 'Cost models', 'Each model prices the same attack differently. Pick several to see how much the answer moves.'),
    out('#tool-res', 'Run and read', 'Run it. You get the cheapest attack under each model, then every attack in a table, in bits of work.'),
  ],
  g6k: [
    inp(F('LWE dimension n'), 'LWE dimension n', 'The size of the test instance. Real schemes are far too large to break; small ones show how the attack behaves.'),
    inp(F('Samples m', 'Modulus q', 'Secret and error: centered binomial η', 'Instance seed'), 'Modulus, noise and seed', 'The same kind of parameters as ML-KEM, scaled down. The seed picks one random instance, so a run can be repeated.'),
    inp(F('Stop after'), 'Stop after', 'A time limit for the run. Bigger instances grow fast.'),
    out('#tool-res .warn', 'Before you run', 'How long this should take, from our own measured runs.'),
    out('#tool-res .btn', 'Run', 'Starts G6K on our server. A live log shows each step; you can stop it at any time.'),
    out('#tool-res', 'Read the result', 'Whether the secret was recovered, at what block size and how fast. The chart shows the attack closing in, tour by tour.'),
  ],
  quantum: [
    qIn(F('Mode'), 'Two modes', 'Lookup reads precomputed costs for real schemes. Toy circuit builds a tiny Grover circuit on our server. The tour shows the lookup first.'),
    qIn(F('Scheme', 'Level', 'Sieve'), 'Scheme, level and sieve', 'Pick the scheme and level, and the sieve the quantum search runs inside.'),
    qIn(F('Hashing', 'QRAM', 'CX variant'), 'Hashing, QRAM and CX', 'Hashing shortens the search. QRAM is the quantum memory: free, or priced. The CX variant is a sensitivity on the gate count.'),
    qOut('#q-m11', 'The sieving card', 'Qubits, gates, iterations and runtime for one Grover search. Every number has its label. Runtime is a lower bound on attacker cost.'),
    qOut('#q-m11 .q-hash', 'Hashing', 'Hashing changes how many iterations, not the cost of one.'),
    qOut('#q-m10', 'The enumeration card', 'A separate model, ML-KEM only, extrapolated from small runs. Never compare it with the sieving card.'),
    tIn(F('Lattice dimension d', 'Modulus q', 'Bits per coordinate b'), 'Toy: the sieve instance', 'A tiny lattice and how many bits each coordinate gets. This sets the size of the circuit.'),
    tIn(F('Bucket size N (searched by Grover)'), 'Toy: bucket size N', 'How many candidates the quantum search looks through. Grover needs about the square root of N steps.'),
    tIn(F('What to run'), 'Toy: what to run', 'Count the qubits and gates only, or also simulate the circuit to see it work.'),
    tOut('#tool-res .btn', 'Toy: run', 'Builds the circuit on our server and, if you asked, simulates it exactly.'),
    tOut('#tool-res', 'Toy: read the result', 'Qubits and gates per step, how often the circuit finds a partner, and how that compares with a classical search.'),
  ],
  handshake: [
    inp('#tool-in .f[data-f="Protocol"]:has(.seg)', 'Studied or yours', 'See the protocols from the papers, or describe your own message by message.'),
    inp(F('Setting and authentication', 'Level') + ', #tool-in .f[data-f="Protocol"]:has(select)', 'Setting, level and protocol', 'Pick the scenario, the security level and the protocol to inspect.'),
    inp(F('Key exchange'), 'Key exchange', 'Hybrid adds a classical X25519 key next to the post-quantum one, as many agencies ask. You see the extra bytes.'),
    out('#tool-res .kp', 'Totals', 'Total bytes, number of messages and failure rate, each with its source.'),
    out('#tool-res .tw, #tool-res > .note', 'Message by message', 'What each message carries and its share of the total, and which message confirms the key.'),
  ],
  link: [
    inp(F('Setting and authentication', 'Level', 'Key exchange'), 'Setting, level and key exchange', 'Which protocols to compare, as in Handshake.'),
    inp(F('Net bit rate', 'One-way delay', 'Packet loss', 'Payload per packet', 'Header per packet', 'Rekeys per day'), 'Your link', 'Rate, delay, loss and packet size. These turn bytes into seconds.'),
    inp(F('Resend unit', 'Framing'), 'Resend and framing', 'What happens when a packet is lost, and whether packets are padded to full size.'),
    out('#sim', 'Watch the handshake', 'Each message crosses the link and shows what it carries: public keys, ciphertexts, tags. Compare up to four protocols on one clock, or watch one and read every message.'),
    out('#tool-res .tw:not(.h4 ~ .tw)', 'The results table', 'Packets, time to key, full handshake, and how much of your link rekeying uses every day.'),
    out('#tool-res .h4, #tool-res .h4 ~ .tw', 'Backwards', 'Set a time limit and read the slowest link rate that still meets it, protocol by protocol.'),
  ],
  mosca: [
    inp(F('Years the data must stay secret (X)'), 'X, how long data must stay secret', 'How many years what you send today must stay confidential.'),
    inp(F('Years to migrate (Y)'), 'Y, how long migration takes', 'How many years until every system has switched.'),
    inp(F('Threat horizon you assume (Z)'), 'Z, the horizon', 'The year you plan against. Your own assumption: we give no date.'),
    out('#tool-res', 'Read it', 'If X plus Y runs past Z, data sent today could still matter when it can be read. The tool shows the gap, not a verdict.'),
  ],
}
const GROUPS: [string, string, boolean][] = [
  ['Security analyses', 'Run on the server with the research tools. Seconds to hours.', true],
  ['Link and planning', 'Computed in your browser, instantly.', false],
]

function Home({ onTour }: { onTour: () => void }) {
  return <div id="lab-home">
    <div className="top"><div><h1>Lab</h1><p>Run the analyses on your own parameters.</p></div><span className="topr"><button type="button" className="tbtn" onClick={onTour}>Tutorial</button><Backend /></span></div>
    {GROUPS.map(([title, sub, server]) => <section className="grp" id={server ? 'grp-srv' : 'grp-web'} key={title}>
      <div className="gh"><h2>{title}</h2><p>{sub}</p></div>
      <div className="grid">{MODS.filter((m) => m.server === server).map((m) => <button className="cd" id={`card-${m.id}`} key={m.id} onClick={() => { location.hash = m.id }}>
        <div className="pv">{PREVIEW[m.id]}</div>
        <div className="tx"><h3>{m.t}</h3><p>{m.d}</p><div className="ft"><span className="tg t-a">{m.speed}</span></div></div></button>)}</div>
    </section>)}
  </div>
}

function ToolView({ m, onTour }: { m: Mod; onTour: () => void }) {
  const { side, main, server } = m.fn()
  const [inOpen, setInOpen] = useState(false)
  return <>
    <div className="crumb"><a onClick={() => { location.hash = '' }}>← Lab</a><span>/</span><span style={{ color: 'var(--tx)' }}>{m.t}</span>
      <span style={{ flex: 1 }} /><a className="how" onClick={() => document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' })}><Info />How it works</a>
      <button type="button" className="tbtn" onClick={onTour}>Tutorial</button>
      {m.server && server !== false && <Backend />}</div>
    <div className="app"><aside id="tool-in" className={inOpen ? 'open' : undefined}>
      {/* phones: the inputs fold behind one bar, so the results come first */}
      <button className="intog" aria-expanded={inOpen} onClick={() => setInOpen(!inOpen)}>
        <span><b>Inputs</b>{inOpen ? 'Tap to hide' : 'Tap to change the parameters'}</span><i>{inOpen ? '−' : '+'}</i></button>
      <div className="hl"><i>{m.n}</i>{m.t}</div>{side}</aside><div className="res" id="tool-res">{main}</div></div>
    <Learn id={m.id} />
  </>
}

function App() {
  const [hash, setHash] = useState(location.hash.slice(1))
  useEffect(() => {
    const on = () => { setHash(location.hash.slice(1)); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const m = MODS.find((x) => x.id === hash)
  // guided tour: by itself on the first visit to the Lab home, then from the Tutorial buttons
  const [tour, setTour] = useState<false | 'home' | 'tool'>(false)
  useEffect(() => {
    if (hash || tourSeen(TOUR_KEY)) return
    const t = window.setTimeout(() => setTour('home'), 700)
    return () => clearTimeout(t)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const start = () => { if (location.hash) location.hash = ''; setTour('home') }
  const startTool = () => setTour('tool')
  const [hint, setHint] = useState<{ run: number; text: string }>({ run: 0, text: '' })
  const showHint = (text: string) => setHint((h) => ({ run: h.run + 1, text }))
  // first visit to a tool: point at its Tutorial button once
  useEffect(() => {
    if (!m || tourSeen(`quomms.hint.${m.id}`)) return
    try { localStorage.setItem(`quomms.hint.${m.id}`, '1') } catch { /* ignore */ }
    const t = window.setTimeout(() => showHint('New here? A short tour'), 700)
    return () => clearTimeout(t)
  }, [m?.id])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setTour((t) => (t === 'tool' ? false : t)) }, [hash])  // leaving a tool ends its tour
  const home = () => { if (location.hash) location.hash = '' }
  const TOUR: TourStep[] = [
    { sel: '#lab-home', title: 'Welcome to the Lab', text: 'The tools behind every number in the Calculator, open for your own parameters. Six tools in two groups.', before: home },
    { sel: '#grp-srv', title: 'Security analyses', text: 'How hard each scheme is to break. These run on our server with the research tools, so they take seconds to hours.', before: home },
    { sel: '#card-estimator', title: 'Lattice estimator', text: 'The standard tool of the field: every known attack on the parameters you give it, in bits of work.', before: home },
    { sel: '#card-g6k', title: 'Classical attack', text: 'A real attack, run on a small version of your parameters. Checks that the estimates match what actually happens.', before: home },
    { sel: '#card-quantum', title: 'Quantum', text: 'The cost of one quantum step of the attack on a cat-qubit machine, looked up per scheme. A toy mode builds and simulates the circuit.', before: home },
    { sel: '#grp-web', title: 'Link and planning', text: 'What the choice costs on your link and in your planning. Computed in your browser, instantly.', before: home },
    { sel: '#card-handshake', title: 'Handshake', text: 'The bytes of every message, for the protocols we studied or for your own design.', before: home },
    { sel: '#card-link', title: 'Link', text: 'How many packets, how long on air, and how long until both sides share a key.', before: home },
    { sel: '#card-mosca', title: 'Mosca', text: 'How long your data must stay secret plus how long migration takes, against the horizon you set.', before: home },
  ]
  return <div className={m ? 'wrap' : 'wrap home'}>{m ? <ToolView key={m.id} m={m} onTour={startTool} /> : <Home onTour={start} />}
    {tour === 'tool' && m
      ? <Tour key={'tool-' + m.id} storageKey={`quomms.labtool.${m.id}`} steps={TOOL_TOURS[m.id]} open onClose={() => setTour(false)} />
      : <Tour key="home" storageKey={TOUR_KEY} steps={TOUR} open={tour === 'home'} onClose={() => { setTour(false); home(); window.setTimeout(() => showHint('The tour is here any time'), 350) }} />}
    <Hint sel={m ? '.crumb .tbtn' : '#lab-home .tbtn'} text={hint.text} run={hint.run} /></div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><Nav page="lab" /><App /></StrictMode>)
