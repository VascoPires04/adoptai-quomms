// The three Quantum explainers, under the lookup (Amendment 14, brief D4; page fixes of 2026-12-03).
// Each explainer is one full-width row: text on the left, its animation on the right; stacked on narrow screens.
// Text and link lines: docs/context/lab-explainers.md ("Text (on the page)" and "Link line").
import type { ReactNode } from 'react'
import { CatQubitAnim } from './CatQubitAnim'
import { GroverAnim } from './GroverAnim'
import { SieveEnumAnim } from './SieveEnumAnim'

function Row({ title, children, anim, link }: { title: string; children: ReactNode; anim: ReactNode; link: ReactNode }) {
  return <div className="ax">
    <div className="ax-l">
      <h3>{title}</h3>
      <div className="lb">{children}</div>
      <p className="ax-k">{link}</p>
    </div>
    <div className="ax-r">{anim}</div>
  </div>
}

/** `groverMore`: the formulas block ("Reading the result"), built in learn.tsx with its formula helpers. */
export function Explainers({ groverMore }: { groverMore?: ReactNode }) {
  return <div className="axs">
    <Row title="What Grover does" anim={<GroverAnim />} link={<>In the lookup, this count is <b>Grover steps per search</b>.</>}>
      <p>Grover's algorithm is a quantum way to search a list for marked items. In the attack, the list holds candidate vectors and the marked items are the good partners.</p>
      <p>A classical computer checks the items one by one: with <i>N</i> items and <i>M</i> marked ones, it needs about <i>N</i>/<i>M</i> checks. Grover starts with every item at once, all with the same weight.</p>
      <p>Each Grover step does two things. It flips the sign of the marked items, then it reflects every weight around the average, which moves weight towards them. After about √(<i>N</i>/<i>M</i>) steps, a measurement gives a marked item with high probability.</p>
      {groverMore}
    </Row>
    <Row title="Sieving and enumeration" anim={<SieveEnumAnim />}
      link={<>In the lookup, the sieve rows are <b>the sieve search card</b> (sieve NV or Gauss, hashing plain to LSF). Enumeration is the separate, smaller <b>enumeration search card</b>, for all 12 parameter sets: an estimate, not a bound.</>}>
      <p>The best known attack on these schemes, called BKZ, improves the lattice basis one block at a time. For each block it needs a short vector, and a sieve finds it.</p>
      <p>A sieve keeps a long list of vectors and subtracts pairs that point the same way, which gives shorter vectors. Finding a good partner for one vector is a search, and Grover can do that search.</p>
      <p>Hashing is a classical trick that sorts the vectors into buckets, so Grover searches a much shorter list. Hashing cuts the number of Grover steps and leaves the cost of one step almost unchanged.</p>
      <p>Enumeration is a different method: it walks a tree of candidates. In this model it needs no quantum memory. The enumeration search card prices one Grover iteration of that search and multiplies it by a published count of steps.</p>
    </Row>
    <Row title="Cat qubits, as modelled in Alice & Bob's estimator" anim={<CatQubitAnim />}
      link={<>In the lookup, all the cat qubits of such a chip are <b>Physical qubits</b> (Alice &amp; Bob's estimator, anb-estimator 0.4.0, free quantum memory on the sieve search card and none on the enumeration search card, default hardware assumed).</>}>
      <p>A cat qubit stores 0 and 1 as two opposite states of a microwave resonator. A constant drive holds the resonator in this pair of states. The bigger the cat, the rarer a flip between 0 and 1 becomes.</p>
      <p>The other kind of error, a phase flip, still happens, so the chip must correct it. A line of cat qubits with checks between neighbours corrects phase flips; this is a repetition code. A longer line protects better, and it grows in one direction only.</p>
      <p>One line is one logical qubit; factories next to the lines make the special states that Toffoli gates need.</p>
      <p>This rests on an assumption: flips must stay rare as the cats grow, which the authors call experimentally challenging.</p>
    </Row>
  </div>
}
