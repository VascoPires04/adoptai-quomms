// "How it works": the explanation under each Lab tool.
import type { ReactNode } from 'react'

const C = { ac: '#9BB27C', ac2: '#C9A15B', sr: '#7FA7B0', mu: '#87928D', ln: '#26303A', ln2: '#3A4752', tx: '#DDE2DE' }

interface Reading { t: string; by: string; href: string }
interface Topic { lead: string; parts: [string, ReactNode][]; fig?: ReactNode; cap?: string; read: Reading[] }

const T = (p: { x: number; y: number; a?: 'start' | 'middle' | 'end'; c?: string; s?: number; children: ReactNode }) =>
  <text x={p.x} y={p.y} textAnchor={p.a ?? 'start'} fill={p.c ?? C.mu} fontSize={p.s ?? 10}>{p.children}</text>

// ---- formulas

const V = ({ children }: { children: ReactNode }) => <i>{children}</i>
const Fr = ({ n, d }: { n: ReactNode; d: ReactNode }) => <span className="fr"><span>{n}</span><span>{d}</span></span>
/** One formula per row: what it is, the formula, what it means. */
function Eqs({ rows }: { rows: [string, ReactNode, ReactNode][] }) {
  return <div className="eqs">{rows.map(([name, eq, why]) =>
    <div className="eq" key={name}><span className="en">{name}</span><span className="ef">{eq}</span><span className="ew">{why}</span></div>)}</div>
}

// ---- figures (illustrations, not results: no numbers on the axes)

function FigG6K() {
  const steps = [10, 15, 20, 25, 30, 35, 40, 41, 42, 43, 44, 45, 46, 47, 48]
  const X = (i: number) => 50 + i * 23, Y = (b: number) => 180 - (b - 5) * 3.3
  const hit = 12
  return <svg viewBox="0 0 420 230" width="100%">
    <line x1={44} x2={400} y1={190} y2={190} stroke={C.ln2} /><line x1={44} x2={44} y1={18} y2={190} stroke={C.ln2} />
    <line x1={44} x2={400} y1={Y(47)} y2={Y(47)} stroke={C.ac2} strokeDasharray="4 4" />
    <T x={52} y={Y(47) - 7} c={C.ac2}>block size the estimator predicts</T>
    <path d={steps.map((b, i) => `${i ? 'L' : 'M'}${X(i)},${Y(b)} L${X(i) + 23},${Y(b)}`).join(' ')} fill="none"
      stroke={C.sr} strokeWidth="1.6" strokeOpacity=".55" />
    <path d={steps.slice(0, hit + 1).map((b, i) => `${i ? 'L' : 'M'}${X(i)},${Y(b)} L${X(i) + 23},${Y(b)}`).join(' ')} fill="none" stroke={C.sr} strokeWidth="1.8" />
    <circle cx={X(hit) + 11} cy={Y(steps[hit])} r="5.5" fill={C.ac} />
    <line x1={X(hit) + 11} x2={X(hit) + 11} y1={Y(steps[hit]) + 7} y2={190} stroke={C.ac} strokeDasharray="3 4" />
    <T x={X(hit) + 4} y={164} a="end" c={C.ac}>secret found: measured β</T>
    <T x={222} y={212} a="middle">BKZ tours, block size growing →</T>
    <T x={36} y={104} a="end">β</T>
  </svg>
}

function FigQuantum() {
  // N = 8 with M = 3 partners, as in the default run: P(partner) = sin²((2k+1)θ), sin θ = √(3/8).
  // One round reaches the peak; a second round overshoots and the probability falls again.
  const th = Math.asin(Math.sqrt(3 / 8)), PART = [1, 4, 6]
  return <svg viewBox="0 0 420 230" width="100%">
    {[0, 1, 2].map((k) => {
      const p = Math.sin((2 * k + 1) * th) ** 2, each = p / 3, rest = (1 - p) / 5, x0 = 20 + k * 136
      return <g key={k}>
        <line x1={x0} x2={x0 + 120} y1={170} y2={170} stroke={C.ln2} />
        {Array.from({ length: 8 }, (_, j) => {
          const part = PART.includes(j), h = Math.max(1.5, (part ? each : rest) * 330)
          return <rect key={j} x={x0 + 4 + j * 14.5} y={170 - h} width="10" height={h} fill={part ? C.ac : C.ln2} />
        })}
        <T x={x0 + 60} y={190} a="middle" c={C.tx}>{`k = ${k}`}</T>
        <T x={x0 + 60} y={206} a="middle">{k === 0 ? 'all equal' : k === 1 ? 'peak' : 'overshoot'}</T>
      </g>
    })}
    <T x={20} y={22}>probability of each of the 8 bucket entries, 3 partners</T>
  </svg>
}

function FigLink() {
  const pk = [0, 1, 2, 3]
  return <svg viewBox="0 0 420 230" width="100%">
    <T x={20} y={24} c={C.tx}>one message, cut into packets</T>
    {pk.map((i) => {
      const x = 20 + i * 96, last = i === 3, w = last ? 44 : 78
      return <g key={i}><rect x={x} y={36} width="12" height="26" fill={C.mu} opacity=".7" />
        <rect x={x + 12} y={36} width={w} height="26" fill={C.sr} opacity=".8" /></g>
    })}
    <T x={20} y={80}>h = header</T><T x={116} y={80}>P = payload</T><T x={400} y={80} a="end">last: partly filled</T>
    <T x={20} y={124} c={C.tx}>time for that message</T>
    <rect x={20} y={136} width="110" height="18" fill={C.ln2} />
    <rect x={130} y={136} width="230" height="18" fill={C.ac2} opacity=".8" />
    <rect x={360} y={136} width="40" height="18" fill={C.ac2} opacity=".35" />
    <T x={75} y={172} a="middle">one-way delay</T><T x={245} y={172} a="middle">airtime: bits ÷ rate</T>
    <T x={380} y={172} a="middle">resends</T>
    <T x={20} y={206}>time to key: sum over messages until the key is confirmed</T>
  </svg>
}

function FigMosca() {
  const X0 = 30, s = 13
  return <svg viewBox="0 0 420 230" width="100%">
    <line x1={X0} x2={400} y1={150} y2={150} stroke={C.ln2} />
    <line x1={X0} x2={X0} y1={60} y2={158} stroke={C.tx} /><T x={X0} y={174} a="middle" c={C.tx}>today</T>
    <rect x={X0} y={88} width={6 * s} height="20" fill={C.ac2} opacity=".85" /><T x={X0 + 3 * s} y={80} a="middle">Y: migration</T>
    <rect x={X0 + 6 * s} y={88} width={12 * s} height="20" fill={C.sr} opacity=".85" /><T x={X0 + 6 * s + 4} y={126}>X: secret life</T>
    <line x1={X0 + 15 * s} x2={X0 + 15 * s} y1={50} y2={158} stroke={C.ac} strokeWidth="2" />
    <T x={X0 + 15 * s} y={42} a="middle" c={C.ac}>Z: quantum threat (your assumption)</T>
    <rect x={X0 + 15 * s} y={116} width={3 * s} height="8" fill={C.ac} opacity=".5" />
    <T x={X0 + 18 * s + 6} y={124}>overlap: X + Y {'>'} Z</T>
    <T x={X0} y={206}>data sent at the end of Y must stay secret X more years</T>
  </svg>
}

// ---- content

const R = {
  estimator: { t: 'lattice-estimator', by: 'Albrecht et al., open source', href: 'https://github.com/malb/lattice-estimator' },
  aps: { t: 'On the concrete hardness of Learning with Errors', by: 'Albrecht, Player, Scott, 2015', href: 'https://eprint.iacr.org/2015/046' },
  fips: { t: 'FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism', by: 'NIST, 2024', href: 'https://csrc.nist.gov/pubs/fips/203/final' },
  g6k: { t: 'The General Sieve Kernel and New Records in Lattice Reduction', by: 'Albrecht, Ducas, Herold, Kirshanova, Postlethwaite, Stevens, 2019', href: 'https://eprint.iacr.org/2019/089' },
  g6kcode: { t: 'G6K', by: 'open source', href: 'https://github.com/fplll/g6k' },
  grover: { t: 'A fast quantum mechanical algorithm for database search', by: 'Grover, 1996', href: 'https://arxiv.org/abs/quant-ph/9605043' },
  aer: { t: 'Qiskit Aer', by: 'simulator documentation', href: 'https://qiskit.github.io/qiskit-aer/' },
  doriguello: { t: 'On the practicality of quantum sieving algorithms for the shortest vector problem', by: 'Doriguello, Giapitzakis, Luongo, Morolia, 2024', href: 'https://eprint.iacr.org/2024/1692' },
  gouzien: { t: 'Performance analysis of a repetition cat code architecture', by: 'Gouzien, Ruiz, Le Régent, Guillaud, Sangouard, 2023', href: 'https://arxiv.org/abs/2302.06639' },
  mosca: { t: 'Cybersecurity in an era with quantum computers: will we be ready?', by: 'Mosca, 2015', href: 'https://eprint.iacr.org/2015/1075' },
}

const TOPICS: Record<string, Topic> = {
  estimator: {
    lead: 'Before anyone attacks a lattice scheme, they estimate what the attack would cost. The lattice-estimator is the open-source tool cryptographers use for that, and this tab runs it on the parameters you enter.',
    parts: [
      ['The problem behind ML-KEM', <>ML-KEM rests on Learning with Errors. You are given a random matrix <i>A</i> and <i>b = A·s + e</i> mod <i>q</i>, where <i>s</i> is secret and <i>e</i> is a small random error. Without the error, <i>s</i> falls out of linear algebra; with it, finding <i>s</i> is believed to be hard. How hard depends on the dimension <i>n</i>, the modulus <i>q</i>, and how the secret and the error are distributed. ML-KEM uses the module version of the problem, which the estimator treats as plain LWE of dimension <i>n</i> = 256·<i>k</i>.</>],
      ['What a run does', <>The estimator goes through every attack family it knows. The primal attacks turn the problem into finding one unusually short vector in a lattice; the dual attacks look for short vectors in a related lattice that reveal a bias; hybrids combine guessing part of the secret with lattice reduction. For each, it searches for the cheapest settings and reports the lattice reduction block size β they need. The cost of a block size depends on the cost model: how expensive one shortest-vector search in dimension β is assumed to be, with classical sieving or with quantum speed-ups. Quick mode costs the main attacks with fast closed formulas under the ADPS16 model; Every attack mode runs each attack under the cost models you pick and takes longer.</>],
      ['The formulas', <>
        <p>For the primal attack, the one behind most of the figures:</p>
        <Eqs rows={[
          ['Attack succeeds', <><V>σ</V>·√<V>β</V> ≤ <V>δ</V><sub>β</sub><sup>2β − d</sup>·<V>q</V><sup>m/d</sup></>, <>Lattice reduction with block size <V>β</V> makes the basis good enough for the short secret (spread <V>σ</V>) to stand out. The estimator looks for the smallest such <V>β</V>; <V>d</V> is the lattice dimension, <V>m</V> the number of samples.</>],
          ['Cost, classical', <>2<sup>0.292·<V>β</V></sup></>, <>Core-SVP: one shortest-vector search in dimension <V>β</V> with classical sieving. For ML-KEM-512, <V>β</V> ≈ 400 gives the 117 bits in the Calculator.</>],
          ['Cost, quantum', <>2<sup>0.265·<V>β</V></sup></>, <>The same search with an idealised quantum speed-up, assuming free quantum memory access.</>],
          ['Bits', <>bits = log₂(operations)</>, <>Every extra bit doubles the work.</>],
        ]} /></>],
      ['Cost models', <>The same attack, priced differently. Models disagree on what one search in dimension <i>β</i> costs, for instance whether memory is counted, so the answer moves by a few bits. Compare parameter sets under one model.</>],
      ['ML-KEM and FrodoKEM', <>The tool works for any LWE parameters. ML-KEM draws its secret and error from a centred binomial and has module structure. FrodoKEM draws them from a narrow, Gaussian-like table and has no structure, so it needs a larger dimension for the same hardness: <i>n</i> = 640 against 512 at level 1.</>],
      ['Reading the result', <>Each row is one attack under one cost model, in log₂ of operations: a value of 143 means about 2¹⁴³ operations. The number that matters is the cheapest attack for each model, since an attacker picks the easiest route. Compare parameter sets under the same model; different models answer different questions and are not meant to be subtracted from each other.</>],
      ['What it does not tell you', <>These are estimates of known attacks under stated models, not measurements. A new attack or a better cost model moves them. They also say nothing about how many years a key stays safe.</>],
    ],
    read: [R.estimator, R.aps, R.fips],
  },
  g6k: {
    lead: 'The estimator predicts. This tab checks the prediction by actually breaking a small LWE instance with G6K, the fastest open-source lattice sieving library, and recording the point at which it succeeds.',
    parts: [
      ['The idea', <>The primal attack writes the LWE samples as a lattice that contains one vector much shorter than the rest: the secret and the error side by side, <i>(e, s, 1)</i>. Lattice reduction with BKZ makes the basis shorter one block at a time. Larger blocks give shorter vectors but cost exponentially more. The attack works once the block size β is large enough for the planted vector to come out first.</>],
      ['What a run does', <>It generates a random instance with your dimension <i>n</i>, modulus <i>q</i> and centered binomial η for the secret and the error, as in ML-KEM. It builds the lattice and reduces it in tours of growing block size: fpylll for small blocks, then G6K's sieving from block size 51. After every tour it checks whether the first basis vector is the planted one. It stops when the secret is found or when your time limit runs out.</>],
      ['Reading the result', <>The measured β is the block size of the tour that found the secret. Put it next to the β the estimator predicts for the same parameters: when they agree, the model holds at that size. The table lists every tour with its wall-clock time on this server.</>],
      ['What it does not tell you', <>Real ML-KEM sizes are far beyond any computer; the point is to test the model at small dimensions, where it can be tested. Times depend on the machine and on the random instance.</>],
    ],
    fig: <FigG6K />, cap: 'Block size grows tour by tour until the planted vector appears. Illustration.',
    read: [R.g6k, R.g6kcode, R.aps],
  },
  quantum: {
    lead: "A quantum computer could speed up one step of the best known attack on lattice schemes. This tab looks up what that step would cost on a cat-qubit machine, as modelled by Alice & Bob's estimator, for each scheme and level.",
    parts: [
      ['The idea', <>The attack, called sieving, keeps a long list of lattice vectors and keeps looking for pairs whose difference is shorter. Each look is a search. A classical search through <i>N</i> candidates with <i>M</i> good ones checks about <i>N</i>/<i>M</i> of them. Grover's quantum search needs about √(<i>N</i>/<i>M</i>) rounds. Each round flips the sign of the good candidates, then reflects every amplitude around the average, which moves probability towards them.</>],
      ['Where the numbers come from', <>The circuits for one Grover search are the published designs of Doriguello et al. (2024/1692, Sec 8.1). Their logical qubit and gate counts go into Alice &amp; Bob's estimator (anb-estimator 0.4.0), which returns physical cat qubits, code distance and a serial runtime per round. Years are that runtime times the number of rounds, divided by 3.156 × 10<sup>7</sup> seconds. Nothing runs when you change a control: every row was computed beforehand.</>],
      ['Reading the result', <>
        <p>Grover's success probability after <V>k</V> rounds follows a known curve, so the number of rounds is set in advance:</p>
        <Eqs rows={[
          ['After k rounds', <>P = sin²((2<V>k</V> + 1) θ)</>, <>Probability of finding a good candidate after <V>k</V> rounds.</>],
          ['Angle', <>sin θ = √<Fr n={<V>M</V>} d={<V>N</V>} /></>, <>Set by the share of good candidates: <V>M</V> out of <V>N</V>.</>],
        ]} />
        <p>Hashing is a classical trick that makes the list to search shorter. Fewer rounds, almost the same cost per round.</p>
      </>],
      ['What it does not tell you', <>The years are for one search inside one sieve step, not for a whole attack, which needs very many of them. They are a lower bound on attacker time, not a security level and not a date. Quantum memory (QRAM) is taken as free; when it is priced, the estimator cannot give a number at all.</>],
    ],
    fig: <FigQuantum />, cap: 'Grover on 8 candidates with 3 good ones: one round reaches the peak, a second overshoots. Illustration.',
    read: [R.doriguello, R.gouzien, R.grover],
  },
  handshake: {
    lead: 'Post-quantum keys and ciphertexts are far larger than elliptic-curve ones. This tab shows how many bytes each message of a key exchange carries.',
    parts: [
      ['The idea', <>A handshake is a short exchange of messages that leaves both sides with the same key. Each message carries public keys, ciphertexts, signatures or authentication tags. With ML-KEM-512 a public key is 800 bytes and a ciphertext 768 bytes, against 32 bytes for an X25519 key. On most networks that is invisible; on constrained links it is the whole cost.</>],
      ['What you can do', <>Pick one of the studied protocols, grouped by setting and authentication, at security level 1, 3 or 5, or enter the message sizes of your own protocol. Everything is computed in your browser.</>],
      ['Hybrid with X25519', <>Several European agencies ask for hybrid key exchange during the transition: a classical X25519 exchange next to the post-quantum one, so the key stays safe if either holds. Switching it on adds one 32-byte X25519 public key (RFC 7748) to the first message from each side, the way TLS 1.3 hybrid key shares carry it. Static keys stay post-quantum only. Where the paper gives no split per message, the 64 bytes are added to the total.</>],
      ['Reading the result', <>You get the bytes of each message, the total, and which message confirms the key to each side. Compare protocols within one group: groups solve different problems, so comparing across them says little.</>],
      ['What it does not tell you', <>Sizes only. Computation time and the security of each protocol are separate questions.</>],
    ],
    read: [R.fips],
  },
  link: {
    lead: 'On a fast network a few kilobytes are nothing. On a slow radio link they decide how long a device waits for its key. This tab turns message sizes into time.',
    parts: [
      ['The idea', <>Every message is cut into packets of at most <i>P</i> payload bytes, each with <i>h</i> bytes of header. Sending takes the bits divided by the rate, and every message also waits the one-way delay. With packet loss <i>p</i>, lost packets go again: on average each one is sent 1/(1−<i>p</i>) times, or the whole message is resent if any of its packets is lost.</>],
      ['What happens', <>
        <p>The tool works message by message. Take one message of <V>B</V> bytes:</p>
        <Eqs rows={[
          ['Packets', <><V>n</V> = <span className="br">⌈</span><Fr n={<V>B</V>} d={<V>P</V>} /><span className="br">⌉</span></>, <>Cut it into pieces of at most <V>P</V> bytes. Round up: the last piece is only partly full.</>],
          ['Bytes sent', <><V>W</V> = <V>B</V> + <V>n</V>·<V>h</V></>, <>Every packet carries its own header of <V>h</V> bytes. With fixed framing every packet is padded to full size: <V>W</V> = <V>n</V>·(<V>P</V> + <V>h</V>).</>],
          ['Resends', <><V>s</V> = <Fr n="1" d={<>1 − <V>p</V></>} /></>, <>With loss <V>p</V>, each packet goes out this many times on average. If a lost packet means resending the whole message, it becomes 1 / (1 − <V>p</V>)<sup><V>n</V></sup>.</>],
          ['Airtime', <><V>a</V> = <Fr n={<>8 · <V>W</V> · <V>s</V></>} d={<V>R</V>} /></>, <>Bytes times 8 gives bits; divided by the rate <V>R</V> in bit/s gives seconds on the air.</>],
          ['Message time', <><V>T</V> = <V>t</V><sub>p</sub> + <V>a</V></>, <>Add the one-way delay <V>t</V><sub>p</sub>: the time for the signal to arrive.</>],
          ['Time to key', <><V>T</V><sub>key</sub> = <V>T</V><sub>1</sub> + <V>T</V><sub>2</sub> + …</>, <>Add up the messages in order, up to the one that confirms the key.</>],
        ]} />
        <p>Backwards mode turns the same sum around and solves for the lowest rate <V>R</V> that meets your time limit. With hybrid switched on, each side's first message carries 32 more bytes for its X25519 key. Everything runs in your browser, so the sliders answer instantly.</p>
      </>],
      ['Reading the result', <>Time to key, airtime per day for your rekey rate, and the share of the link that rekeying takes.</>],
      ['What it does not tell you', <>Waiting for a timeout before resending is not counted, so with loss the real time is longer. Processing time on the devices is not included either.</>],
    ],
    fig: <FigLink />, cap: 'Packets, headers, delay and resends, added up per message.',
    read: [R.fips, { t: 'Calculator', by: 'the same model for every studied protocol', href: '/calculator.html' }],
  },
  mosca: {
    lead: 'Mosca’s inequality is a simple way to ask whether migration should start now. It takes three numbers, and only you can choose them.',
    parts: [
      ['The idea', <><i>X</i> is how long your data must stay confidential. <i>Y</i> is how long migrating to post-quantum cryptography will take. <i>Z</i> is how long you think it will be until a quantum computer can break today’s public-key cryptography. Data sent just before the migration ends must still stay secret for <i>X</i> more years, so the exposure runs to <i>X</i> + <i>Y</i> from now. If that is more than <i>Z</i>, someone who records traffic today could read it while it still matters.
        <Eqs rows={[['Problem if', <><V>X</V> + <V>Y</V> {'>'} <V>Z</V></>, <>Secrecy plus migration outlast the time you assume is left.</>]]} /></>],
      ['Reading the result', <>A positive gap means migration plus secrecy fit inside the horizon you assumed. A negative gap is the overlap: data that would still be sensitive when it could be broken.</>],
      ['What it does not tell you', <><i>Z</i> is a belief, not a measurement, and nobody knows it. The tool shows the arithmetic for the numbers you choose and gives no verdict.</>],
    ],
    fig: <FigMosca />, cap: 'Migration, then the secrecy lifetime, against the horizon you assume.',
    read: [R.mosca],
  },
}

export function Info() {
  return <svg className="info" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
    <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.3" />
    <circle cx="8" cy="4.9" r="0.95" fill="currentColor" /><rect x="7.3" y="6.8" width="1.4" height="5" rx=".5" fill="currentColor" />
  </svg>
}

export function Learn({ id }: { id: string }) {
  const t = TOPICS[id]
  if (!t) return null
  return <section className="learn" id="how">
    <div className="lt">
      <h2><Info />How it works</h2>
      <p className="lead">{t.lead}</p>
      {t.parts.map(([h, body]) => <div key={h} className="lp"><h3>{h}</h3><div className="lb">{body}</div></div>)}
    </div>
    <div className="lf">
      {t.fig && <figure>{t.fig}<figcaption>{t.cap}</figcaption></figure>}
      <h3>Further reading</h3>
      <ul className="lr">{t.read.map((r) => <li key={r.href}>
        <a href={r.href} target={r.href.startsWith('/') ? undefined : '_blank'} rel="noreferrer">{r.t}</a><span>{r.by}</span></li>)}</ul>
    </div>
  </section>
}
