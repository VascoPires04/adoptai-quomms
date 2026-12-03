import { useState, type ReactNode } from 'react'
import { Lattice } from '../../shared/LatticeView'
import { Nav } from '../../shared/Nav'

type L = 'm' | 's' | 'e' | 'a'
const LNAME: Record<L, string> = { m: 'Measured', s: 'Sourced', e: 'Estimated', a: 'Your input' }

const LABELS: { k: L; text: string; example: string }[] = [
  { k: 'm', text: 'We ran it and counted: a real attack, a simulated circuit, a counted gate.', example: 'Our G6K attack recovered the secret at block size 53 for n = 130, in all three seeds, with 12 extra dimensions for free (57 to 59 without them)' },
  { k: 's', text: 'Printed in a cited standard or paper, with the table or page. Copied, not recomputed.', example: 'ML-KEM-768 ciphertext, 1,088 bytes (FIPS 203)' },
  { k: 'e', text: 'Computed by a model from other numbers. As good as the model and its inputs.', example: 'Core-SVP of ML-KEM-512, 117 bits (the cheaper of the primal and dual attacks)' },
  { k: 'a', text: 'Set by you for your system: link parameters, rekey rate, how long data must stay secret, the threat horizon.', example: 'A 2.4 kbps link with 270 ms one-way delay' },
]

const SOURCES: { icon: 'std' | 'pap'; title: string; href: string; by: string; kind: string; where: [string, string]; feeds: string; label: L }[] = [
  { icon: 'std', title: 'FIPS 203, ML-KEM', href: 'https://csrc.nist.gov/pubs/fips/203/final', by: 'NIST', kind: 'Standard', where: ['Table 3, p. 39', 'Table 1, p. 15'], feeds: 'Key and ciphertext sizes, decapsulation failure rate', label: 's' },
  { icon: 'pap', title: 'AFS-KEM, pMAKE and pUAKE', href: 'https://eprint.iacr.org/2026/1581', by: 'Zhao et al.', kind: 'Paper', where: ['ePrint 2026/1581', 'Tables 1–2, pp. 6, 25'], feeds: 'Message flow, handshake bytes, failure rate, AFS-MLKEM parameters', label: 's' },
  { icon: 'pap', title: 'DAKE, Maul', href: 'https://eprint.iacr.org/2025/1755', by: 'Beguinet et al.', kind: 'Paper', where: ['ePrint 2025/1755', 'Tables 3, 5, pp. 7, 20'], feeds: 'Per-message sizes, Maul failure rate, Hint-MLWE parameters', label: 's' },
  { icon: 'std', title: 'FrodoKEM', href: 'https://frodokem.org/', by: 'Glabush et al.; ISO/IEC 18033-2 Amd 2', kind: 'Standard', where: ['Specification, 2025-10-07', 'Tables 1, 3–6, pp. 19–25'], feeds: 'Key and ciphertext sizes, failure rate, LWE parameters, the authors\' own security estimate', label: 's' },
  { icon: 'pap', title: 'Quantum sieving', href: 'https://eprint.iacr.org/2021/570', by: 'Chailloux, Loyer', kind: 'Paper', where: ['ePrint 2021/570', 'Thm. 6, Fig. 5, p. 25'], feeds: 'Exponents of the idealised quantum sieve, the quantum ceiling', label: 'e' },
  { icon: 'pap', title: 'Cat-qubit architecture, Alice & Bob', href: 'https://arxiv.org/abs/2302.06639', by: 'Gouzien et al.', kind: 'Paper', where: ['arXiv:2302.06639', 'Repetition cat code'], feeds: 'The machine model inside the Alice & Bob estimator: cat qubits, repetition code, magic-state factories', label: 'e' },
  { icon: 'pap', title: 'Alice & Bob roadmap', href: 'https://alice-bob.com/roadmap/', by: 'Alice & Bob', kind: 'Roadmap', where: ['alice-bob.com/roadmap', 'Accessed 2 Dec 2026'], feeds: 'Qubit counts of each machine generation, Helium 2026 to Neon 2034', label: 's' },
  { icon: 'pap', title: 'Quantum sieve resources', href: 'https://eprint.iacr.org/2024/1692', by: 'Doriguello et al.', kind: 'Paper', where: ['ePrint 2024/1692', 'Sec. 3, 8, Table 3, p. 38'], feeds: 'Qubits and Toffolis of one Grover search, surface-code costs', label: 'e' },
]

// logo: file in web/public/logos/ (shown when present, else the monogram)
const TOOLS: { mono: string; logo: string; name: string; href: string; text: string; pin: string; full?: string; label?: L }[] = [
  { mono: 'LE', logo: 'lattice-estimator', name: 'lattice-estimator', href: 'https://github.com/malb/lattice-estimator', text: 'Attack costs for every parameter set under several cost models', pin: '7d59f86', full: '7d59f866655362ea8eab803dbc833710c2bc362a', label: 'e' },
  { mono: 'SE', logo: 'security-estimates', name: 'security-estimates', href: 'https://github.com/pq-crystals/security-estimates', text: 'Core-SVP, classical and quantum, and failure rates', pin: '75c2694', full: '75c26949a902ca297b181375bfb7cfaf22cce784', label: 'e' },
  { mono: 'DK', logo: 'dake-estimator', name: 'dake_estimator', href: 'https://github.com/tlegavre/dake_estimator', text: 'Hint-MLWE security of the Maul parameters', pin: '883bf0f', full: '883bf0f0ae7a227d9ed3cd7dd3574411077d1ce1', label: 'e' },
  { mono: 'FK', logo: 'pqcrypto-lweke', name: 'FrodoKEM authors\' scripts', href: 'https://github.com/microsoft/PQCrypto-LWEKE', text: 'The FrodoKEM authors\' own security estimates, run to check ours against their Table 6', pin: 'e1edeb3', full: 'e1edeb3af1fae0d5727683bd2f5465280ec2437a', label: 'e' },
  { mono: 'AB', logo: 'alice-bob.png', name: 'anb-estimator (Alice & Bob)', href: 'https://arxiv.org/abs/2302.06639', text: 'Physical cat qubits, code distance and run time of one Grover search; the link goes to the paper behind its model', pin: 'v0.4.0 · 6aa0608', full: '6aa0608275b90a70ab197dc13526351d06d6521b', label: 'e' },
  { mono: 'G6', logo: 'g6k', name: 'G6K', href: 'https://github.com/fplll/g6k', text: 'The classical attack, run on small instances', pin: 'c71e084', full: 'c71e084dd003e1ffbfe8c91a7211b0ce9da22245', label: 'm' },
  { mono: 'QA', logo: 'qiskit', name: 'Qiskit Aer', href: 'https://github.com/Qiskit/qiskit-aer', text: 'Exact simulation of the Grover circuits', pin: '2.6.2 · Aer 0.18.4', label: 'm' },
  { mono: 'SM', logo: 'sagemath', name: 'SageMath', href: 'https://www.sagemath.org', text: 'Runs the estimator scripts', pin: '10.10 · Python 3.12' },
]

const PINS: [string, string][] = [
  ['Base image', 'Ubuntu 24.04, by digest'], ['SageMath', '10.10 · Python 3.12'], ['Qiskit', '2.6.2 · Aer 0.18.4'],
  ['lattice-estimator', '7d59f86'], ['security-estimates', '75c2694'], ['G6K', 'c71e084'], ['dake_estimator', '883bf0f'], ['FrodoKEM scripts', 'e1edeb3'], ['anb-estimator', 'v0.4.0 · 6aa0608'],
]

const Dot = ({ k }: { k: L }) => <span className={`dot ${k}`}>{LNAME[k]}</span>

function Mark({ mono, logo }: { mono: string; logo: string }) {
  const [state, setState] = useState<'try' | 'ok' | 'none'>('try')
  return <div className={`mk${state === 'ok' ? ' has-img' : ''}`}><span>{mono}</span>
    {state !== 'none' && <img src={`/logos/${logo.includes('.') ? logo : logo + '.svg'}`} alt="" onLoad={() => setState('ok')} onError={() => setState('none')} />}</div>
}

function Section({ title, aside, children }: { title: string; aside: string; children: ReactNode }) {
  return <section><div className="head"><h2>{title}</h2><p>{aside}</p></div>{children}</section>
}

export function Evidence() {
  const narrow = typeof window !== 'undefined' && window.innerWidth < 640
  return <>
    <Nav page="evidence" sticky />
    <Lattice id="cv" className="bgcv" cx={narrow ? 0.5 : 0.7} cy={0.5} scale={narrow ? 0.85 : 1} />
    <div className="veil" aria-hidden="true" />
    <div className="fade-top" aria-hidden="true" />
    <header className="hero">
      <div className="wrap copy">
        <h1>Where every number comes from</h1>
        <p className="lead">Each number carries one of four labels and a source, and can be rebuilt from the repository with pinned tools.</p>
        <div className="scale" aria-label="Labels from strongest to weakest">{(['m', 's', 'e', 'a'] as L[]).map((k) => <span key={k} className={k}>{LNAME[k]}</span>)}</div>
        <div className="scale-cap"><span>stronger</span><span>weaker</span></div>
      </div>
    </header>
    <main className="wrap">
      <Section title="Four labels, one rule" aside="A result inherits the weakest label of what it uses.">
        <div className="labels">{LABELS.map((l) =>
          <article key={l.k} className={`lb ${l.k}`}><h3><i />{LNAME[l.k]}</h3><p>{l.text}</p><div className="ex"><span>Example</span>{l.example}</div></article>)}</div>
      </Section>
      <Section title="Standards and papers" aside="What each one feeds.">
        <div className="tw"><table className="src">
          <thead><tr><th>Source</th><th>Kind</th><th>Where</th><th>Feeds</th><th>Label</th></tr></thead>
          <tbody>{SOURCES.map((s) => <tr key={s.title}>
            <td><span className={`ic ${s.icon}`} /><a href={s.href} target="_blank" rel="noopener">{s.title}</a><small>{s.by}</small></td>
            <td>{s.kind}</td>
            <td className="mono">{s.where[0]}<span className="sep"> · </span><br />{s.where[1]}</td>
            <td>{s.feeds}</td><td><Dot k={s.label} /></td></tr>)}</tbody>
        </table></div>
      </Section>
      <Section title="Tools" aside="Each pinned to an exact version.">
        <div className="tools">{TOOLS.map((t) =>
          <a key={t.name} className="tool" href={t.href} target="_blank" rel="noopener"><Mark mono={t.mono} logo={t.logo} />
            <div><h3>{t.name}</h3><p>{t.text}</p><code title={t.full}>{t.pin}</code>{t.label && <Dot k={t.label} />}</div></a>)}</div>
      </Section>
      <section className="rebuild">
        <div>
          <h2>Rebuild any number</h2>
          <p className="lead small">Everything runs in one container built from a base image pinned by digest. The repository has the command behind every number.</p>
          <a className="gh" href="https://github.com/VascoPires04/adoptai-quomms" target="_blank" rel="noopener">Open the repository on GitHub <span>↗</span></a>
        </div>
        <div className="pins">{PINS.map(([k, v]) => <div key={k}><span>{k}</span><code>{v}</code></div>)}</div>
      </section>
    </main>
    <footer className="wrap">Every result in this tool carries a label and the versions of the software that produced it.</footer>
  </>
}
