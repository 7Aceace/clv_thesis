"""Demo viewer for the defense: Stage 1 results of synthetic, seller and public datasets.

The viewer is not the Stage 4 dashboard (S4.6) and not Figure 3.8. It has three kinds of page.
The synthetic pages build the synthetic export, run Stage 1 on it and show the report of the
newest succeeded run, the CDNOW gate table when a gate pass exists, and five raw rows beside the
same orders after Stage 1 (UI-13). Every value there is made up by the synthetic builder. The
seller pages run on a custodian laptop (each member's laptop, SD-119): "Seller results" shows
the hashed extract of a seller dataset that the custodian wrote (SD-117, UI-10), and the upload
takes a raw export of `ato` or `joenel` and runs Stage 1 on it after the custodian guard (SD-118,
UI-11, UI-12). The public upload, on any laptop, takes the published file of `online_retail_ii`
or `pakistan`, checked against the hash its config pins, runs Stage 1 on it and shows the report,
the customers by hash prefix and the before-and-after rows (UI-15, UI-16). Everything the viewer
writes goes into the demo's own data folder.

Basis: FX-1 option b; UI-1 to UI-17; SD-117; SD-118; SD-119; Section 3.2.13 (preview only).
"""
