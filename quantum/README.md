# Quantum attacks: two Grover searches for short lattice vectors

The brief asks teams to implement known quantum attacks in simulation and to assess their real quantum
cost. We did this for the quantum attack that the mentors named as the most relevant to ML-KEM: Grover's
algorithm speeding up the search for short lattice vectors inside the best classical attacks. We built
two such searches as complete circuits, checked them exactly in simulation, and priced them against
classical search:
- the **sieve search** reads its candidates from a stored list, so it needs quantum memory (QRAM);
- the **enumeration search** computes its candidates inside the circuit, so it needs none. The code
  calls it "tag search" (`tags.py`, `tag_oracle.py`, `m6_tag_*.py` to `m9_tag_*.py`).

Each figure is labelled **measured**, **sourced** or **estimated**, as in the rest of the repository.
A gain of one bit means the attack does half the work.

## Verdict

- **Grover's gain stays small in both of our circuits.** In the sieve search it is capped by the cost of
  reading memory. In the enumeration search no memory is read, but against the best classical search the
  gain is 0 bits (median).
- **The larger quantum gains published for ML-KEM all assume free quantum memory.** Depending on the
  model, they save 6 to 19 bits for ML-KEM-512 and 19 to 32 bits for ML-KEM-1024 (sourced, M5). Every one
  of them assumes that quantum memory (QRAM) can be read at unit cost. The sieve search shows that this
  assumption decides the result.
- **On Alice & Bob's 2026–2034 roadmap the searches barely fit (estimated).** For the enumeration search,
  only Neon (2034) fits any instance: the two at d = 28 (M10). For the sieve search, every priced memory
  stops at N = 2^7 to 2^27 on Oxygen and Neon; only QRAM at unit cost fits every N, and only with the
  list in a QRAM outside the machine (M12). Doriguello's sieves at ML-KEM sizes fit no generation (M11).
- **These are toy circuits.** They work on lattices of dimension up to 56. An attack on ML-KEM runs
  BKZ with block size 406 to 874. We do not extrapolate the toys to ML-KEM: the ML-KEM figures come
  from published cost models.

## The two searches

| | Sieve search | Enumeration search |
|---|---|---|
| What the circuit does | Grover inside a lattice sieve: search a stored list for a vector that shortens a given one | Grover over candidates the circuit computes itself (Ludwig's quantum search, 2003 and 2005), so there is no stored list |
| Needs quantum memory (QRAM) | yes, to read the list | no |
| Oracle checked exactly (measured) | 160 circuits, all 1,664 inputs, 0 errors | 160 circuits, 2,426,523 inputs, 0 errors |
| Full Grover run simulated (measured) | 74 and 98 qubits; matches ideal Grover to 10⁻⁶ | 1,976 to 2,617 qubits (d = 36 to 48); finds a vector with ‖v‖ ≤ 1.05·GH with probability 0.69 to 0.9999 |
| Largest circuit built (measured) | 320 qubits | 3,487 qubits, 171,519 Toffolis per Grover iteration (d = 56) |
| Gain over the same search run classically (estimated) | capped: at most 4.3 bits with standard lookups, 5.4 to 8.3 bits with select-swap lookups that need millions of extra qubits; it keeps growing only if memory reads are free | grows at Grover's rate, with no ceiling: 0.48 bits per bit of classical work (ideal 0.5); 9.6 bits on our largest instance |
| Gain over the best classical search (estimated) | not compared (one search step only) | median 0.0 bits, cheaper on 15 of 30 instances by at most 1.3 bits; if the success probability is not known in advance, median −2.0 bits and cheaper on none; no sign of a crossover up to d = 56 |
| Write-up | [docs/sieve-search.md](docs/sieve-search.md) | [docs/enumeration-search.md](docs/enumeration-search.md) |

**Why the gain stops.**
- *Sieve search.* Every Grover step must read the list. Reading one entry out of N costs about N gates
  unless quantum memory is free, and that cost eats the square-root saving.
- *Enumeration search.* Computing the candidates removes the memory, but each Grover step rebuilds a whole
  candidate from scratch. At d = 56, one step costs about 1,300 times the gates of one step of classical
  enumeration, which shares work between neighbouring candidates.

## The experiments (M1 to M12)

The numbers M1 to M12 give the order in which we ran the experiments, and they appear in file names, so
they stay. Both searches went through the same steps, so the experiments come in pairs:

| Step | Sieve search | Enumeration search |
|---|---|---|
| Check the oracle exactly | **M1** oracle check | **M6** oracle check, with the **M9 mass check** |
| Simulate a full Grover run | **M2** Grover run | **M7** Grover run |
| Count the circuit's qubits and gates | **M3** circuit size | **M8** circuit size |
| Price it against classical search | **M4** memory models | **M9** against classical enumeration |
| Fit it to Alice & Bob's roadmap | **M12** sieve search on the roadmap | **M10** enumeration search on the roadmap |

Three more pieces work at ML-KEM sizes, from published models rather than our circuits:

| Experiment | What it gives | Label | Write-up |
|---|---|---|---|
| **M5** published models | bits saved by the quantum version of each published sieving cost model, for ML-KEM | sourced | [docs/mlkem.md](docs/mlkem.md) |
| **M11** Doriguello sieves on the roadmap | Doriguello et al.'s Grover sieves at the block sizes of ML-KEM, AFS-MLKEM, Maul and FrodoKEM, on Alice & Bob's estimator | estimated | [docs/hardware.md](docs/hardware.md) |
| `model/` Part A and Part B | the Chailloux–Loyer ceiling on the quantum gain (Part A) and Doriguello et al.'s costing with surface codes (Part B) | estimated | [docs/mlkem.md](docs/mlkem.md) |

The hardware experiments (M10, M11, M12) are on one page, [docs/hardware.md](docs/hardware.md), because they
answer one question: could a machine on Alice & Bob's roadmap run this?

**M13** prices one Grover iteration of the enumeration search at the block sizes of the 12 scheme
parameter sets, from the circuit's gate formulas and published node-count fits (estimated):
[docs/enumeration-search.md](docs/enumeration-search.md#m13-the-enumeration-search-at-scheme-block-sizes-estimated).

## Part 3: QAOA, and why we use Grover (measured)

SVP written as an energy minimisation and solved with QAOA on toy lattices (d = 4 to 6, 8 to 12 qubits,
measured). One shot returns the shortest vector 6 to 10 % of the time (median), after 6,000 to 35,000
training evaluations per lattice. Grover on the same register succeeds with at least 99.5 % in 4 to 12
iterations, without training. QAOA suits noisy near-term machines; Quomms sizes attacks for error-corrected
ones, so the attacks here use Grover. This is the brief's third bullet (variational methods); at this size it
cannot measure the scaling that matters at cryptographic sizes. Write-up: [`QAOA.md`](QAOA.md).

## Beyond our circuits (sourced)

Detail and sources: [docs/mlkem.md](docs/mlkem.md).

- **Stronger quantum enumeration.** Bindel, Bonnetain, Tiepelt and Virdia (CRYPTO 2024) find quantum
  backtracking "unlikely to affect larger parameters sets for lattice-based schemes" under a depth limit; for
  smaller sets an effect "cannot be fully excluded".
- **Attacks on the algebraic structure (Shor's family).** A different kind of attack, untouched by our
  searches. Anthropic's algorithm for module lattices (30 November 2026, not yet peer-reviewed) is "not
  practical for the parameter sets of ML-KEM and ML-DSA", in its authors' words, and does not treat plain LWE
  (FrodoKEM).

## Limits and credit

- Gate counts only for M1 to M9: no error correction, no clock speed, Clifford gates not priced. A logical
  Toffoli costs far more than a classical gate, so every such figure favours the quantum side. M10 to M12
  add Alice & Bob's error-correction model, but no classical time to compare with.
- The classical baseline is fplll's enumeration with its default pruner. Better tuning would only
  strengthen the classical side.
- The algorithms are not new. Grover inside sieves comes from Laarhoven, Mosca and van de Pol (2015), and the
  enumeration search from Ludwig (2003 paper, 2005 thesis). What is ours: the verified circuits, their
  measured comparison with classical search, and the enumeration search's non-uniform sampling weights.

## Pages

| Page | What is in it |
|---|---|
| [docs/sieve-search.md](docs/sieve-search.md) | the sieve search: circuit, M1 to M4, prior work, limits |
| [docs/enumeration-search.md](docs/enumeration-search.md) | the enumeration search: idea, circuit, M6 to M9, prior work, limits |
| [docs/hardware.md](docs/hardware.md) | M10, M11 and M12 on Alice & Bob's cat-qubit estimator and roadmap |
| [docs/mlkem.md](docs/mlkem.md) | what is known at ML-KEM sizes: M5, the `model/` cost models, backtracking, variational methods |
| [QAOA.md](QAOA.md) | part 3: QAOA on SVP at toy sizes, compared with Grover, and why the attacks use Grover |
| [docs/running.md](docs/running.md) | how to run every experiment, and where each result file comes from |
| [docs/corrections.md](docs/corrections.md) | results we corrected or withdrew, and why |
| [`results/quantum_band_limits.md`](../results/quantum_band_limits.md) | full scope and limits of the `model/` cost models |
| [`dashboard/quantum_tag_search.html`](../dashboard/quantum_tag_search.html) | the enumeration search's dashboard |
