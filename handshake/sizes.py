"""Size constants for the handshake module. Constants only, no logic.

Units: bytes. Security levels are NIST categories, keys 1 / 3 / 5
(1 = ML-KEM-512, 3 = ML-KEM-768, 5 = ML-KEM-1024).

Excluded everywhere: protocol headers, certificates, transport framing.
Identities are counted PER PAPER:
  AFS-KEM Table 1 omits identities (fn.4, p.6).
  DAKE Table 3 counts the initiator identity id_A in msg 1 (Fig. 1, p.3).

Small-item rule is PER PAPER, so the two conventions have separate constants:
  AFS-KEM Table 1 : 2 items of 32 B for every protocol (L1, L3, L5):
                    MAC tags (fn.1-2) or seed encryptions cseed (pMAKE, fn.4).
  DAKE Table 3    : one 2*lambda/8 = 32 / 48 / 64 B item in each of the
                    3 DAKE messages: msg1 id_A, msg2 tag_R, msg3 tag_I
                    (Fig. 1, p.3). The ML-KEM AKE in the DAKE paper and in
                    external/dake_estimator@883bf0f com_cost.py has none.

Labels: every constant is "sourced" unless its comment says "estimated".
"""

# Primitive sizes below (FIPS 203, AFS-KEM Table 2, DAKE Table 5) are per key
# or ciphertext; static-key mode applies only to the protocol totals.
# ---------------------------------------------------------------- FIPS 203
# FIPS 203, Table 3, p.39 (PDF p.48): encapsulation key (pk) bytes.
MLKEM_PK = {1: 800, 3: 1184, 5: 1568}
# FIPS 203, Table 3, p.39 (PDF p.48): ciphertext bytes.
MLKEM_CT = {1: 768, 3: 1088, 5: 1568}

# ------------------------------------------------------------ X25519
# RFC 7748 (not in docs/papers/): public key 32 B. Page not checked here.
X25519_PK = 32

# ---------------------------------------------------- AFS-KEM Table 2
# AFS-KEM (eprint 2026/1581), Table 2, p.25: AFS-MLKEM pk bytes (q = 7681).
AFS_MLKEM_PK = {1: 864, 3: 1280, 5: 1696}
# AFS-KEM (eprint 2026/1581), Table 2, p.25: AFS-MLKEM ct bytes (q = 7681).
AFS_MLKEM_CT = {1: 832, 3: 1216, 5: 1568}

# ------------------------------------------------------ DAKE Table 5
# DAKE (eprint 2025/1755), Table 5, p.20: Maul |pk| bytes (rounded up).
MAUL_PK = {1: 826, 3: 1240, 5: 1691}
# DAKE (eprint 2025/1755), Table 5, p.20: Maul |ct| bytes.
MAUL_CT = {1: 896, 3: 1440, 5: 1856}

# ------------------------------------------------------ DAKE Table 3
# Static-key mode: pre-distributed, not sent (Fig. 1 caption, p.3: public
# parameters include a dictionary mapping identities to public keys).
# DAKE (eprint 2025/1755), Table 3, p.7: DAKE message sizes.
# Fig. 1, p.3: msg1 = id_A + ephemeral Maul pk_R (fresh from KeygenR) +
# ML-KEM ct, msg2 = Maul ct + tag_R, msg3 = tag_I.
# Msg 3 is the optional full-PFS message.
DAKE_MSG1 = {1: 1626, 3: 2376, 5: 3323}
DAKE_MSG2 = {1: 928, 3: 1488, 5: 1920}
DAKE_MSG3 = {1: 32, 3: 48, 5: 64}
# DAKEsigma (Table 3, p.7)
DAKESIGN_MSG1 = {1: 858, 3: 1288, 5: 1755}
DAKESIGN_MSG2 = {1: 3316, 3: 4749, 5: 6483}
DAKESIGN_MSG3 = {1: 32, 3: 48, 5: 64}
# DUAKE (Table 3, p.7)
DUAKE_MSG1 = {1: 858, 3: 1288, 5: 1755}
DUAKE_MSG2 = {1: 928, 3: 1488, 5: 1920}
DUAKE_MSG3 = {1: 32, 3: 48, 5: 64}

# DAKE (eprint 2025/1755), p.6, text under Table 3: "MAC tags, hash outputs,
# and identifiers have a bit-length twice the security parameter" -> 32/48/64 B.
# One item = an identity, a MAC tag or a hash, depending on the message.
DAKE_ITEM_BYTES = {1: 32, 3: 48, 5: 64}

# DAKE (eprint 2025/1755), p.7, text: totals WITHOUT the optional msg 3.
# DAKE L5 "5,243 bytes" (= 3323 + 1920); DUAKE L5 "3,675 bytes" (= 1755 + 1920).
DAKE_TEXT_TOTAL_NO_MSG3 = {5: 5243}
DUAKE_TEXT_TOTAL_NO_MSG3 = {5: 3675}
# DAKE (eprint 2025/1755) text: ML-KEM AKE at L5 "6,272 bytes" (p.6) and
# ML-KEM UAKE at L5 "4,704 bytes" (p.7), no tags, no ids.
# Static-key mode: pre-distributed (1 ephemeral pk + ct only).
DAKE_TEXT_MLKEM_AKE_L5 = 6272
DAKE_TEXT_MLKEM_UAKE_L5 = 4704

# Label: estimated (arithmetic from the sourced DAKE Table 3 columns, p.7).
# Table 3 does not print these sums; only L5 without msg 3 (5,243) appears
# in the p.7 text. Static-key mode: pre-distributed.
DAKE_TABLE3_TOTAL_WITH_MSG3 = {1: 2586, 3: 3912, 5: 5307}
DAKE_TABLE3_TOTAL_NO_MSG3 = {1: 2554, 3: 3864, 5: 5243}

# ---------------------------------------------------- AFS-KEM Table 1
# Setting: post-id. No party holds the peer's static public key before the
# protocol. For pMAKE/pUAKE this is stated on p.17. For the baselines it is the
# AFS authors' post-id adaptation ("post-id DAKE3", "standard ML-KEM-based
# AKEs", p.5; "Extending Prior ... AKEs to the Post-ID Setting", p.6).
# Static-key handling differs per protocol:
#   MLKEM-AKE, DAKE: static keys sent. Inferred from the key counts in fn.1-2,
#          p.6 (3 ML-KEM pk; 2 Maul pk + 1 ML-KEM pk) plus the post-id setting;
#          the footnotes do not say "static". This DAKE is the AFS authors'
#          post-id version, not DAKE Table 3, which pre-distributes static keys
#          and counts id_A (see the DAKE block above).
#   pMAKE: no separate static key sent. Primary source: the Fig. 2 message flow,
#          p.6 (cpkA | cpkB, ctA | idA, ctB, cseedA | idB, cseedB; no pk).
#          Each cpk combines static and ephemeral keys (CombK, Fig. 2); the
#          addition cpk := pk + pk_e is defined on p.8 for the ML-KEM
#          instantiation, the generic CombPK on p.11. Rationale, p.9 (pUAKE;
#          pMAKE composes two instances, p.5): the peer rebuilds pk from cpk and
#          the decrypted seed, which lets the initiator "omit explicitly
#          transmitting its long-term public key".
#          cpk is an ML-KEM-style pk (p.5; p.8; fn.12, p.8). Its byte count is
#          not printed; it equals the Table 2 pk size (p.25) and matches the
#          Table 1 totals.
# AFS-KEM (eprint 2026/1581), Table 1 footnote 4, p.6: each MAC tag = 32 B.
AFS_TAG_BYTES = 32
# AFS-KEM Table 1 footnote 1, p.6: MLKEM-AKE sends two MAC tags; footnote 2:
# DAKE sends one MAC tag plus one additional MAC tag (= 2).
AFS_TAGS_PER_AKE = 2
# AFS-KEM Table 1 footnote 4, p.6: each seed encryption cseed = 32 B.
# pMAKE (Fig. 2, p.6) sends 2 cseed; Table 1 counts them as the 2 x 32 B.
AFS_CSEED_BYTES = 32
AFS_CSEEDS_PER_PMAKE = 2

# Published totals, mutual authentication, post-id setting
# (static-key handling per protocol, see above).
# AFS-KEM (eprint 2026/1581), Table 1, p.6.
AFS_T1_MLKEM_AKE = {1: 4768, 3: 6880, 5: 9472}
AFS_T1_DAKE = {1: 4180, 3: 6256, 5: 8438}
# pMAKE, adapted AFS-MLKEM parameter sets (first value in "a/b").
AFS_T1_PMAKE_AFS = {1: 3456, 3: 5056, 5: 6592}
# pMAKE, original ML-KEM parameter sets (second value in "a/b"; footnote 3).
AFS_T1_PMAKE_MLKEM = {1: 3200, 3: 4608, 5: 6336}

# ------------------------------------------------------- FrodoKEM Table 5
# Levels 1 / 3 / 5 = FrodoKEM-640 / 976 / 1344 (FrodoKEM (Glabush et al.,
# 2025-10-07), Table 1, p.19).
# FrodoKEM (Glabush et al., 2025-10-07), Table 5, p.20: public key bytes.
FRODO_PK = {1: 9616, 3: 15632, 5: 21520}
# FrodoKEM (Glabush et al., 2025-10-07), Table 5, p.20: ciphertext bytes, salted
# FrodoKEM.
FRODO_CT = {1: 9752, 3: 15792, 5: 21696}
# FrodoKEM (Glabush et al., 2025-10-07), Table 5, p.20: ciphertext bytes,
# eFrodoKEM (no salt).
# Check: salted ct minus eFrodo ct = len_salt = 32 / 48 / 64 B (Table 2, p.19).
EFRODO_CT = {1: 9720, 3: 15744, 5: 21632}
