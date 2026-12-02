# Stage 2 completion checklist

The Stage 2 driver checks each increment against the Master Spec completion rule. A checked
item needs evidence in code, tests, a decision record or a handover document; items marked
pending must not be presented as complete.

## Shared completion requirements

- [ ] Increment and required predecessor are merged.
- [ ] Every required SPEC decision is recorded and closed before implementation depends on it.
- [ ] Code map and public interfaces match the implementation.
- [ ] Tests cover the catalogue requirements and fail when their required behavior is broken.
- [ ] Relevant tests, formatting, lint and import contracts pass; record exact commands/results.
- [ ] Basis references cite valid manuscript/SPEC sections or recorded decision IDs.
- [ ] Deviations and unresolved questions are recorded in the increment note.
- [ ] The HANDOVER explains run steps, tested behavior, deviations and explain-it-back topics.
- [ ] No local data is read without the Stage 1 guard; no sealed file is opened outside its contract.
- [ ] No credentials, direct identifiers or customer-level outputs are added to source, logs or reports.

## S2.1 fit increment

- [x] MLE uses L-BFGS-B over log parameters and reports summed log-likelihood.
- [x] MLE records status for each start; Pareto/NBD synthetic fitting tests improvement from its start.
- [x] Gate model priors are tested as HalfFlat on every free variable.
- [x] MAP uses five configured starts and records independent likelihood and gradient evidence.
- [x] CDNOW tests use the registered config and Stage 1 `rfm_t` calibration frame.
- [x] T2.05 is reserved for the S2.1c gate harness; the fit check is named as an S2.1b check.
- [x] C-01 and H-18 are recorded, including the reusable `build(model, data, priors)` API.

## Pending S2.1c and later increments

- [ ] Implement and test the S2.1c `gate_pass` harness using T2.05.
- [ ] Record all public-data and absent/tampered-data run results for the harness.
- [ ] S2.2 supplies seeded, run-configured start generation for local research fits.
