import { StrictMode, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { api, getCode, setCode, type ToolsInfo } from './api'
import './lab.css'
import { Handshake, Link, Mosca } from './tools/Browser'
import { Estimator } from './tools/Estimator'
import { G6K } from './tools/G6K'
import { Quantum } from './tools/Quantum'

type ToolFn = () => { side: ReactNode; main: ReactNode }
interface Mod { id: string; n: string; t: string; path: string; speed: string; server: boolean; d: string; fn: ToolFn }

const MODS: Mod[] = [
  { id: 'estimator', n: '01', t: 'Lattice estimator', path: 'lattice-estimator · estimator/run_custom.py', speed: 'seconds to minutes', server: true, fn: Estimator,
    d: 'Your LWE or Module-LWE parameters: dimension, modulus, secret and error distributions. Every attack under the cost models you choose, in bits.' },
  { id: 'g6k', n: '02', t: 'Classical attack', path: 'G6K · kyberlike/g6k_kyberlike.py', speed: 'seconds to hours', server: true, fn: G6K,
    d: 'Actually breaks a small instance of your parameters with G6K and measures the block size, to check the estimator against a real attack.' },
  { id: 'quantum', n: '03', t: 'Quantum', path: 'Qiskit · quantum/run_custom.py', speed: 'seconds to minutes', server: true, fn: Quantum,
    d: 'Builds and simulates the Grover circuit for one sieve step on your setting, and counts its qubits and gates.' },
  { id: 'handshake', n: '04', t: 'Handshake', path: 'handshake/messages.py', speed: 'instant', server: false, fn: Handshake,
    d: 'Bytes per message for the studied protocols, or the message sizes of your own protocol.' },
  { id: 'link', n: '05', t: 'Link', path: 'link/model.py', speed: 'instant', server: false, fn: Link,
    d: 'Turns those bytes into packets, airtime and time to key on the link you describe. Also solves backwards: the minimum rate for a time limit.' },
  { id: 'mosca', n: '06', t: 'Mosca', path: 'Mosca inequality', speed: 'instant', server: false, fn: Mosca,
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
    {info && !down ? <>Server · connected<span style={{ color: 'var(--mu)' }}>· {info.cpus} cores · {info.max_running} run at a time</span></> : down ? 'Server · not reachable' : 'Server · checking…'}
    {info?.access_code_required && <input type="text" placeholder="access code" value={code} onChange={(e) => { setC(e.target.value); setCode(e.target.value) }} />}
  </div>
}

function Home() {
  return <>
    <div className="top"><div><h1>Lab</h1><p>Each card is a tool you run on your own parameters. The server tools run on our machine and show their log live; the others run in your browser. Every result carries its evidence label and the command to rerun it yourself.</p></div><Backend /></div>
    <div className="grid">{MODS.map((m) => <button className="cd" key={m.id} onClick={() => { location.hash = m.id }}>
      <div className="n"><span>{m.n}</span><span className={`tg ${m.server ? 't-s' : 't-m'}`}>{m.server ? 'runs on the server' : 'runs in browser'}</span></div>
      <h3>{m.t}</h3><p>{m.d}</p><code>{m.path}</code><div className="ft"><span className="tg t-a">{m.speed}</span></div></button>)}</div>
  </>
}

function ToolView({ m }: { m: Mod }) {
  const { side, main } = m.fn()
  return <>
    <div className="crumb"><a onClick={() => { location.hash = '' }}>← Lab</a><span>/</span><span style={{ color: 'var(--tx)' }}>{m.n} {m.t}</span>
      <span className={`tg ${m.server ? 't-s' : 't-m'}`}>{m.server ? 'runs on the server' : 'runs in browser'}</span>
      <span style={{ flex: 1 }} />{m.server && <Backend />}</div>
    <div className="app"><aside><div className="hl"><i>{m.n}</i>{m.t}</div>{side}</aside><div className="res">{main}</div></div>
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

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
