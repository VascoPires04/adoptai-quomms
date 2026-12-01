import '../shared/fonts'
import { StrictMode, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { api, getCode, setCode, type ToolsInfo } from './api'
import '../shared/nav.css'
import './lab.css'
import { Nav } from '../shared/Nav'
import { Tour, tourSeen, type TourStep } from '../shared/Tour'
import { Handshake, Link, Mosca } from './tools/Browser'
import { Estimator } from './tools/Estimator'
import { G6K } from './tools/G6K'
import { Quantum } from './tools/Quantum'
import { Info, Learn } from './learn'
import { PREVIEW } from './previews'

type ToolFn = () => { side: ReactNode; main: ReactNode }
interface Mod { id: string; n: string; t: string; speed: string; server: boolean; d: string; fn: ToolFn }

const MODS: Mod[] = [
  { id: 'estimator', n: '01', t: 'Lattice estimator', speed: 'seconds to minutes', server: true, fn: Estimator,
    d: 'Every attack on your parameters, under the cost models you choose, in bits.' },
  { id: 'g6k', n: '02', t: 'Classical attack', speed: 'seconds to hours', server: true, fn: G6K,
    d: 'Breaks a small instance of your parameters with G6K, to check the estimator against a real attack.' },
  { id: 'quantum', n: '03', t: 'Quantum', speed: 'seconds to minutes', server: true, fn: Quantum,
    d: 'Builds and simulates the Grover circuit for one sieve step, and counts its qubits and gates.' },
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
  const { side, main } = m.fn()
  const [inOpen, setInOpen] = useState(false)
  return <>
    <div className="crumb"><a onClick={() => { location.hash = '' }}>← Lab</a><span>/</span><span style={{ color: 'var(--tx)' }}>{m.t}</span>
      <span style={{ flex: 1 }} /><a className="how" onClick={() => document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' })}><Info />How it works</a>
      <button type="button" className="tbtn" onClick={onTour}>Tutorial</button>
      {m.server && <Backend />}</div>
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
  const [tour, setTour] = useState(false)
  useEffect(() => {
    if (hash || tourSeen(TOUR_KEY)) return
    const t = window.setTimeout(() => setTour(true), 700)
    return () => clearTimeout(t)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const start = () => { if (location.hash) location.hash = ''; setTour(true) }
  const home = () => { if (location.hash) location.hash = '' }
  const TOUR: TourStep[] = [
    { sel: '#lab-home', title: 'Welcome to the Lab', text: 'The tools behind every number in the Calculator, open for your own parameters. Six tools in two groups.', before: home },
    { sel: '#grp-srv', title: 'Security analyses', text: 'How hard each scheme is to break. These run on our server with the research tools, so they take seconds to hours.', before: home },
    { sel: '#card-estimator', title: 'Lattice estimator', text: 'The standard tool of the field: every known attack on the parameters you give it, in bits of work.', before: home },
    { sel: '#card-g6k', title: 'Classical attack', text: 'A real attack, run on a small version of your parameters. Checks that the estimates match what actually happens.', before: home },
    { sel: '#card-quantum', title: 'Quantum', text: 'Builds the quantum search circuit for one step of the attack and counts its qubits and gates.', before: home },
    { sel: '#grp-web', title: 'Link and planning', text: 'What the choice costs on your link and in your planning. Computed in your browser, instantly.', before: home },
    { sel: '#card-handshake', title: 'Handshake', text: 'The bytes of every message, for the protocols we studied or for your own design.', before: home },
    { sel: '#card-link', title: 'Link', text: 'How many packets, how long on air, and how long until both sides share a key.', before: home },
    { sel: '#card-mosca', title: 'Mosca', text: 'How long your data must stay secret plus how long migration takes, against the horizon you set.', before: home },
    { sel: '#tool-in', title: 'Inside a tool: your inputs', text: 'Every tool works the same way. Set your values on the left. Here, the Classical attack: the size of a small test instance to break.', before: () => { if (location.hash !== '#g6k') location.hash = 'g6k' } },
    { sel: '#tool-res .warn', title: 'Before you run', text: 'An estimate of how long the run will take, from our own measured runs. Bigger instances take much longer.' },
    { sel: '#tool-res .btn', title: 'Run it', text: 'Starts the attack on our server. A live log and the result appear in this panel, and you can stop the run at any time.' },
    { sel: '.crumb .bk', title: 'Server status', text: 'The analyses need our server. If it is offline, the results we saved are still shown.' },
    { sel: '.crumb a.how', title: 'How it works', text: 'Each tool explains itself below: the idea, the formulas in plain words, and what it does not tell you. Back to all tools from the top left.' },
  ]
  return <div className={m ? 'wrap' : 'wrap home'}>{m ? <ToolView key={m.id} m={m} onTour={start} /> : <Home onTour={start} />}
    <Tour storageKey={TOUR_KEY} steps={TOUR} open={tour} onClose={() => { setTour(false); home() }} /></div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><Nav page="lab" /><App /></StrictMode>)
