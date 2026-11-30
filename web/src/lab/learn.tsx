// "How it works": the explanation under each Lab tool.
import type { ReactNode } from 'react'

const C = { ac: '#9BB27C', ac2: '#C9A15B', sr: '#7FA7B0', mu: '#87928D', ln: '#26303A', ln2: '#3A4752', tx: '#DDE2DE' }

interface Reading { t: string; by: string; href: string }
interface Topic { lead: string; parts: [string, ReactNode][]; fig: ReactNode; cap: string; read: Reading[] }

const T = (p: { x: number; y: number; a?: 'start' | 'middle' | 'end'; c?: string; s?: number; children: ReactNode }) =>
  <text x={p.x} y={p.y} textAnchor={p.a ?? 'start'} fill={p.c ?? C.mu} fontSize={p.s ?? 10}>{p.children}</text>

// ---- figures (illustrations, not results: no numbers on the axes)

function FigEstimator() {
  const rows: [string, number, boolean][] = [['primal uSVP', 0.34, true], ['primal BDD', 0.41, false], ['dual', 0.58, false], ['dual hybrid', 0.47, false], ['algebraic', 0.9, false]]
  const X = (f: number) => 120 + f * 270
  return <svg viewBox="0 0 420 230" width="100%">
    {rows.map(([n, f, best], i) => {
      const y = 30 + i * 34
      return <g key={n}>
        <T x={110} y={y + 4} a="end" c={best ? C.tx : C.mu}>{n}</T>
        <line x1={120} x2={390} y1={y} y2={y} stroke={C.ln} />
        <line x1={120} x2={X(f)} y1={y} y2={y} stroke={best ? C.ac : C.ln2} strokeWidth="2" />
        <circle cx={X(f)} cy={y} r={best ? 5 : 4} fill={best ? C.ac : C.ln2} />
      </g>
    })}
    <line x1={X(0.34)} x2={X(0.34)} y1={14} y2={190} stroke={C.ac} strokeDasharray="3 4" />
    <T x={X(0.34) + 8} y={20} c={C.ac}>reported: the cheapest</T>
    <line x1={120} x2={390} y1={200} y2={200} stroke={C.ln2} />
    <T x={120} y={218}>cheaper</T><T x={390} y={218} a="end">more expensive (log₂ operations)</T>
  </svg>
}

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
  // N = 8, one partner: P(partner) = sin²((2k+1)θ), sin θ = 1/√8; the other seven share the rest.
  const th = Math.asin(Math.sqrt(1 / 8))
  return <svg viewBox="0 0 420 230" width="100%">
    {[0, 1, 2].map((k) => {
      const p = Math.sin((2 * k + 1) * th) ** 2, rest = (1 - p) / 7, x0 = 20 + k * 136
      return <g key={k}>
        <line x1={x0} x2={x0 + 120} y1={170} y2={170} stroke={C.ln2} />
        {Array.from({ length: 8 }, (_, j) => {
          const v = j === 5 ? p : rest, h = Math.max(1.5, v * 130)
          return <rect key={j} x={x0 + 4 + j * 14.5} y={170 - h} width="10" height={h} fill={j === 5 ? C.ac : C.ln2} />
        })}
        <T x={x0 + 60} y={190} a="middle" c={C.tx}>{`k = ${k}`}</T>
        <T x={x0 + 60} y={206} a="middle">{k === 0 ? 'all equal' : k === 1 ? 'one round' : 'near the peak'}</T>
      </g>
    })}
    <T x={20} y={22}>probability of each of the 8 bucket entries, one partner</T>
  </svg>
}

function FigHandshake() {
  const msgs: [string, number, boolean][] = [['public key', 200, true], ['ciphertext', 190, false], ['key confirmation', 40, true]]
  return <svg viewBox="0 0 420 230" width="100%">
    <T x={70} y={22} a="middle" c={C.tx}>Initiator</T><T x={350} y={22} a="middle" c={C.tx}>Responder</T>
    <line x1={70} x2={70} y1={32} y2={210} stroke={C.ln2} /><line x1={350} x2={350} y1={32} y2={210} stroke={C.ln2} />
    {msgs.map(([n, w, right], i) => {
      const y = 62 + i * 52, a = right ? 70 : 350, b = right ? 350 : 70
      return <g key={n}>
        <line x1={a} x2={b + (right ? -6 : 6)} y1={y} y2={y} stroke={C.sr} strokeWidth="1.4" />
        <path d={right ? `M${b - 8},${y - 4} L${b},${y} L${b - 8},${y + 4}` : `M${b + 8},${y - 4} L${b},${y} L${b + 8},${y + 4}`} fill="none" stroke={C.sr} strokeWidth="1.4" />
        <rect x={210 - w / 2} y={y + 6} width={w} height="7" fill={C.ac2} opacity=".75" />
        <T x={210} y={y - 7} a="middle">{n}</T>
      </g>
    })}
    <T x={210} y={222} a="middle">bar length: bytes carried by each message</T>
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
  mosca: { t: 'Cybersecurity in an era with quantum computers: will we be ready?', by: 'Mosca, 2015', href: 'https://eprint.iacr.org/2015/1075' },
}

const TOPICS: Record<string, Topic> = {
  estimator: {
    lead: 'Before anyone attacks a lattice scheme, they estimate what the attack would cost. The lattice-estimator is the open-source tool cryptographers use for that, and this tab runs it on the parameters you enter.',
    parts: [
      ['The problem behind ML-KEM', <>ML-KEM rests on Learning with Errors. You are given a random matrix <i>A</i> and <i>b = A·s + e</i> mod <i>q</i>, where <i>s</i> is secret and <i>e</i> is a small random error. Without the error, <i>s</i> falls out of linear algebra; with it, finding <i>s</i> is believed to be hard. How hard depends on the dimension <i>n</i>, the modulus <i>q</i>, and how the secret and the error are distributed. ML-KEM uses the module version of the problem, which the estimator treats as plain LWE of dimension <i>n</i> = 256·<i>k</i>.</>],
      ['What a run does', <>The estimator goes through every attack family it knows. The primal attacks turn the problem into finding one unusually short vector in a lattice; the dual attacks look for short vectors in a related lattice that reveal a bias; hybrids combine guessing part of the secret with lattice reduction. For each, it searches for the cheapest settings and reports the lattice reduction block size β they need. The cost of a block size depends on the cost model: how expensive one shortest-vector search in dimension β is assumed to be, with classical sieving or with quantum speed-ups. Rough mode uses fast closed formulas; full mode searches more carefully and takes longer.</>],
      ['Reading the result', <>Each row is one attack under one cost model, in log₂ of operations: a value of 143 means about 2¹⁴³ operations. The number that matters is the cheapest attack for each model, since an attacker picks the easiest route. Compare parameter sets under the same model; different models answer different questions and are not meant to be subtracted from each other.</>],
      ['What it does not tell you', <>These are estimates of known attacks under stated models, not measurements. A new attack or a better cost model moves them. They also say nothing about how many years a key stays safe.</>],
    ],
    fig: <FigEstimator />, cap: 'Every attack is costed; the cheapest one is the figure that counts. Illustration.',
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
    lead: "Quantum cost models assume Grover's algorithm speeds up one step of lattice sieving. This tab builds that step as a real quantum circuit at toy size, simulates it, and counts what it needs.",
    parts: [
      ['The idea', <>A sieve keeps a list of lattice vectors and keeps looking for pairs whose difference is shorter. For one vector and a bucket of <i>N</i> candidates with <i>M</i> such partners, a classical search checks about <i>N</i>/<i>M</i> candidates. Grover needs about √(<i>N</i>/<i>M</i>) calls to an oracle. The oracle flips the sign of the partners, a diffusion step reflects every amplitude around the average, and each round moves probability towards the partners.</>],
      ['What a run does', <>It runs a small sieve on a random lattice of dimension <i>d</i>, takes one real search problem from it, and rounds the coordinates to <i>b</i> bits. Then it builds the oracle in Qiskit: subtract, square, add up the length, compare. It counts logical qubits, Toffoli gates and depth on the built circuit. If you choose to simulate, Qiskit Aer runs the circuit exactly and measures the probability of getting a partner after each number of iterations <i>k</i>.</>],
      ['Reading the result', <>The dots are the simulated circuit; the dashed curve is ideal Grover, sin²((2<i>k</i>+1)θ) with sin θ = √(<i>M</i>/<i>N</i>). The probability rises to a peak and then falls again, which is why you can run past the optimum and watch it drop. Qubits and Toffolis are counted on the circuit, not taken from a formula.</>],
      ['What it does not tell you', <>These are logical qubits with no error correction, at sizes small enough to simulate. It is one sieve step, not an attack, and the counts should not be scaled up to ML-KEM by hand.</>],
    ],
    fig: <FigQuantum />, cap: 'Grover on a bucket of 8 with one partner: each round shifts probability to the partner.',
    read: [R.grover, R.aer, R.g6k],
  },
  handshake: {
    lead: 'Post-quantum keys and ciphertexts are far larger than elliptic-curve ones. This tab shows how many bytes each message of a key exchange carries.',
    parts: [
      ['The idea', <>A handshake is a short exchange of messages that leaves both sides with the same key. Each message carries public keys, ciphertexts, signatures or authentication tags. With ML-KEM-512 a public key is 800 bytes and a ciphertext 768 bytes, against 32 bytes for an X25519 key. On most networks that is invisible; on constrained links it is the whole cost.</>],
      ['What you can do', <>Pick one of the studied protocols, grouped by setting and authentication, at security level 1, 3 or 5, or enter the message sizes of your own protocol. Everything is computed in your browser.</>],
      ['Reading the result', <>You get the bytes of each message, the total, and which message confirms the key to each side. Compare protocols within one group: groups solve different problems, so comparing across them says little.</>],
      ['What it does not tell you', <>Sizes only. Computation time and the security of each protocol are separate questions.</>],
    ],
    fig: <FigHandshake />, cap: 'Message sizes decide what goes over the link. Illustration.',
    read: [R.fips],
  },
  link: {
    lead: 'On a fast network a few kilobytes are nothing. On a slow radio link they decide how long a device waits for its key. This tab turns message sizes into time.',
    parts: [
      ['The idea', <>Every message is cut into packets of at most <i>P</i> payload bytes, each with <i>h</i> bytes of header. Sending takes the bits divided by the rate, and every message also waits the one-way delay. With packet loss <i>p</i>, lost packets go again: on average each one is sent 1/(1−<i>p</i>) times, or the whole message is resent if any of its packets is lost.</>],
      ['What happens', <>For each message: packets = ⌈bytes / <i>P</i>⌉, airtime = 8 × bytes on the wire ÷ rate × the resend factor, and time = delay + airtime. Time to key adds these up until the message that confirms the key. Backwards mode solves the same formula for the lowest rate that meets your time limit. It runs in your browser, so every slider is instant.</>],
      ['Reading the result', <>Time to key, airtime per day for your rekey rate, and the share of the link that rekeying takes. Your link settings are assumptions; the outputs are estimates from them.</>],
      ['What it does not tell you', <>Waiting for a timeout before resending is not counted, so with loss the real time is longer. Processing time on the devices is not included either.</>],
    ],
    fig: <FigLink />, cap: 'Packets, headers, delay and resends, added up per message.',
    read: [R.fips, { t: 'Calculator', by: 'the same model for every studied protocol', href: '/calculator.html' }],
  },
  mosca: {
    lead: 'Mosca’s inequality is a simple way to ask whether migration should start now. It takes three numbers, and only you can choose them.',
    parts: [
      ['The idea', <><i>X</i> is how long your data must stay confidential. <i>Y</i> is how long migrating to post-quantum cryptography will take. <i>Z</i> is how long you think it will be until a quantum computer can break today’s public-key cryptography. Data sent just before the migration ends must still stay secret for <i>X</i> more years, so the exposure runs to <i>X</i> + <i>Y</i> from now. If that is more than <i>Z</i>, someone who records traffic today could read it while it still matters.</>],
      ['Reading the result', <>A positive gap means migration plus secrecy fit inside the horizon you assumed. A negative gap is the overlap: data that would still be sensitive when it could be broken.</>],
      ['What it does not tell you', <><i>Z</i> is a belief, not a measurement, and nobody knows it. The tool shows the arithmetic for the numbers you choose and gives no verdict.</>],
    ],
    fig: <FigMosca />, cap: 'Migration, then the secrecy lifetime, against the horizon you assume.',
    read: [R.mosca],
  },
}

export function Learn({ id }: { id: string }) {
  const t = TOPICS[id]
  if (!t) return null
  return <section className="learn" id="how">
    <div className="lt">
      <h2>How it works</h2>
      <p className="lead">{t.lead}</p>
      {t.parts.map(([h, body]) => <div key={h} className="lp"><h3>{h}</h3><p>{body}</p></div>)}
    </div>
    <div className="lf">
      <figure>{t.fig}<figcaption>{t.cap}</figcaption></figure>
      <h3>Further reading</h3>
      <ul className="lr">{t.read.map((r) => <li key={r.href}>
        <a href={r.href} target={r.href.startsWith('/') ? undefined : '_blank'} rel="noreferrer">{r.t}</a><span>{r.by}</span></li>)}</ul>
    </div>
  </section>
}
