import '../shared/fonts'
import { StrictMode, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { api, getCode, setCode, type ToolsInfo } from './api'
import '../shared/nav.css'
import './lab.css'
import { Nav } from '../shared/Nav'
import { Handshake, Link, Mosca } from './tools/Browser'
import { Estimator } from './tools/Estimator'
import { G6K } from './tools/G6K'
import { Quantum } from './tools/Quantum'
import { Info, Learn } from './learn'

type ToolFn = () => { side: ReactNode; main: ReactNode }
interface Mod { id: string; n: string; t: string; speed: string; server: boolean; d: string; fn: ToolFn }

const MODS: Mod[] = [
  { id: 'estimator', n: '01', t: 'Lattice estimator', speed: 'seconds to minutes', server: true, fn: Estimator,
    d: 'Your LWE or Module-LWE parameters: dimension, modulus, secret and error distributions. Every attack under the cost models you choose, in bits.' },
  { id: 'g6k', n: '02', t: 'Classical attack', speed: 'seconds to hours', server: true, fn: G6K,
    d: 'Actually breaks a small instance of your parameters with G6K and measures the block size, to check the estimator against a real attack.' },
  { id: 'quantum', n: '03', t: 'Quantum', speed: 'seconds to minutes', server: true, fn: Quantum,
    d: 'Builds and simulates the Grover circuit for one sieve step on your setting, and counts its qubits and gates.' },
  { id: 'handshake', n: '04', t: 'Handshake', speed: 'instant', server: false, fn: Handshake,
    d: 'Bytes per message for the studied protocols, or the message sizes of your own protocol.' },
  { id: 'link', n: '05', t: 'Link', speed: 'instant', server: false, fn: Link,
    d: 'Turns those bytes into packets, airtime and time to key on the link you describe. Also solves backwards: the minimum rate for a time limit.' },
  { id: 'mosca', n: '06', t: 'Mosca', speed: 'instant', server: false, fn: Mosca,
    d: 'Your secrecy lifetime plus your migration time against the threat horizon you believe in. Shows the gap, gives no verdict.' },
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

const GROUPS: [string, string, boolean][] = [
  ['Security analyses', 'Run on the server with the research tools. Seconds to hours.', true],
  ['Link and planning', 'Computed in your browser, instantly.', false],
]

function Home() {
  return <>
    <div className="top"><div><h1>Lab</h1><p>Run the analyses on your own parameters.</p></div><Backend /></div>
    {GROUPS.map(([title, sub, server]) => <section className="grp" key={title}>
      <div className="gh"><h2>{title}</h2><p>{sub}</p></div>
      <div className="grid">{MODS.filter((m) => m.server === server).map((m) => <button className="cd" key={m.id} onClick={() => { location.hash = m.id }}>
        <h3>{m.t}</h3><p>{m.d}</p><div className="ft"><span className="tg t-a">{m.speed}</span></div></button>)}</div>
    </section>)}
  </>
}

function ToolView({ m }: { m: Mod }) {
  const { side, main } = m.fn()
  const [inOpen, setInOpen] = useState(false)
  return <>
    <div className="crumb"><a onClick={() => { location.hash = '' }}>← Lab</a><span>/</span><span style={{ color: 'var(--tx)' }}>{m.t}</span>
      <span style={{ flex: 1 }} /><a className="how" onClick={() => document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' })}><Info />How it works</a>
      {m.server && <Backend />}</div>
    <div className="app"><aside className={inOpen ? 'open' : undefined}>
      {/* phones: the inputs fold behind one bar, so the results come first */}
      <button className="intog" aria-expanded={inOpen} onClick={() => setInOpen(!inOpen)}>
        <span><b>Inputs</b>{inOpen ? 'Tap to hide' : 'Tap to change the parameters'}</span><i>{inOpen ? '−' : '+'}</i></button>
      <div className="hl"><i>{m.n}</i>{m.t}</div>{side}</aside><div className="res">{main}</div></div>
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
  return <div className="wrap">{m ? <ToolView key={m.id} m={m} /> : <Home />}</div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><Nav page="lab" /><App /></StrictMode>)
