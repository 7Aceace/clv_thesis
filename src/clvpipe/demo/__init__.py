"""Demo viewer for the defense: Stage 1 report fields of the synthetic dataset, read-only.

The viewer is not the Stage 4 dashboard (S4.6) and not Figure 3.8. It reads the report of the
newest succeeded Stage 1 run of `synthetic`, and the CDNOW gate table when a gate pass exists.
Every value on the two synthetic steps is made up by the synthetic builder. The "Seller results"
page shows the hashed extract of a seller dataset that the custodian wrote (SD-117, UI-10), and
the "Seller upload" page takes a raw export of a local dataset on a custodian laptop (each
member's laptop, SD-119) and runs Stage 1 on it after the custodian guard (SD-118, UI-11).

Basis: FX-1 option b; UI-1 to UI-11; SD-117; SD-118; Section 3.2.13 (preview only).
"""
