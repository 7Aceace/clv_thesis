# The panel's comments of 17 December 2026

Entered by Ayes on 23 December 2026, from the panel's list. The words in the second and third columns of the first table are the panel's. The IDs PC-1 to PC-15 are the group's.

**No comment asks for a change to a rule, formula, threshold or model.** Stage 1 and Stage 2 stay as they are, so the recorded runs of 26 and 27 December do not wait for a code change. Andre and Ecie confirm this reading, because the recorded freezes wait for it.

## 1. The comments

| ID | About | Recommendation |
|---|---|---|
| PC-1 | Appendix | Provide a screenshot of conversation on any platforms with the partnered sellers regarding reaching out. Everything that like meet up, giving of dataset and include all that in the appendix. |
| PC-2 | Peak window and sealed holdout | Provide a way to check sealed holdout. |
| PC-3 | Data Collection | Provide a way to check synthetic export collection. |
| PC-4 | Peak window and sealed holdout | Include the peak window visualization in the documentation. |
| PC-5 | Appendix | Fix UREC. |
| PC-6 | Preprocessing, Initial Experiment Results | Include the slides in the documentation. |
| PC-7 | Program | Need to check the program and the dataset. |
| PC-8 | Appendix | Provide UREC and communication to the owner. |
| PC-9 | Appendix | Include in the appendix any related conversation you had with the sellers. |
| PC-10 | Front-end | On the dashboard, add a button for filtering or sorting the customers as well as the Gamma-Gamma. |
| PC-11 | Peak window and sealed holdout | Include in the document the numbers per month in order to see the peak windows. |
| PC-12 | Initial Experiment Results | Make changes in a way that the panel can check the program and see the actual flow or changes in the dataset when it goes through the five steps of preprocessing. |
| PC-13 | Preprocessing, Initial Experiment Results | Include the code snippets in the document presented in the presentation. |
| PC-14 | Preprocessing, Initial Experiment Results | Email the code snippets shown in the presentation to the panel. |
| PC-15 | Initial Experiment Results | Share to the panel the stage 1 and stage 2. May include stages 3 and 4 if those are available. |

## 2. The answer to each

The owners and dates are proposed. "Works today" was run on synthetic data, seed 11, on 23 December.

**State on 2 January, 13:45: 3 of 15 are done** (PC-2, PC-3 and PC-12). The program part of most others is ready. What is left is mostly work in the manuscript, which lives outside the repository, so GitHub cannot show its progress. Each owner reports it.

| Still open | Why | What closes it | Owner | Due |
|---|---|---|---|---|
| PC-10 | The filter and sort are on `main`, but the viewer has no table of the predicted spend and CLV per customer yet | RD-6c merges, with `validate` and `deploy` | Ecie | Sat 2 Jan |
| PC-4, PC-11 | `trace peak` makes the chart and the monthly table. They are not reported as placed in the manuscript | Both stand in the document, with a page number | Andre | Sat 2 Jan |
| PC-13 | All the code is on `main`. The snippets are not reported as placed in the manuscript | The code stands in the document as text | Andre | Sat 2 Jan |
| PC-6 | Andre has yet to confirm which version of the slides was shown on 17 December | The slides stand in the appendix, with no row about one customer | Andre | Sat 2 Jan |
| PC-8 | The UREC papers and the letters to the owners are not reported as collected. A letter also needs the seller's written yes (SD-129) | The papers and the letters stand in the appendix | Ayes | Sat 2 Jan |
| PC-1, PC-9 | The NDAs cover the conversations (Ayes), but SD-129 also asks for each seller's own written yes, and none is recorded | One message from each seller, then the screenshots with personal details covered | Ayes | Sat 2 Jan |
| PC-5 | The comment does not say what is wrong with UREC. The adviser is asked, and no answer is recorded | The adviser's answer, then the correction | Ayes | Tue 5 Jan |
| PC-14 | Nothing blocks it. The group moved the email to 5 January | The email is sent | Ayes | Tue 5 Jan |
| PC-7, PC-15 | The package is made from the locked version, which does not exist before the tag | RD-12 after the tag. The panel checks the program on 8 January | Andre | Wed 6 Jan |

| ID | Answer | Works today | Package | Owner | Done by |
|---|---|---|---|---|---|
| ✓ PC-12 | R1 to R5, each with the rows before, removed and after, in the terminal, in Excel and in the viewer | ✓ Terminal and Excel: `trace r1` to `r5`. ✓ Viewer: the count of each rule, and the rows of each step on synthetic data, on `main` since 28 December (86). ✓ The whole path on one screen (91). A seller shows counts only | RD-1, RD-2, RD-6a, RD-6b | Ayes, Ecie | Mon 28 Dec |
| ✓ PC-2 | `trace sealed`: the recorded hash beside the hash of the file now, the rows kept and sealed, and the date of the freeze. The check is Stage 1's own, which hashes the file and never opens it as a database (SD-112) | `stage1 check` prints the match, and fails with exit code 4 when one byte is added. A read before the freeze is refused. ✓ `trace sealed` is on `main` since 27 December (84) | RD-3 | Ayes | Tue 29 Dec |
| ✓ PC-3 | `trace export`: what the builder says it planted beside what Stage 1 read | The builder writes `raw/fixtures/manifest.json`: seed, dates, 1,116 orders, 887 and 910 rows, and every planted case. Stage 1 reads the same 1,797 rows. ✓ `trace export` compares the two, on `main` since 24 December | RD-2 | Ayes | Sun 27 Dec |
| PC-4 | `trace peak` also writes the chart: orders per month, with the peak pair marked. The chart goes into the documentation | ✓ `trace peak` and its chart are on `main` since 27 December (84). Left: the document | RD-3, RD-11 | Ayes, Andre | Tue 29 Dec; in the document Sat 2 Jan |
| PC-11 | `trace peak`: orders per month of each year, and the average of each pair of months. Section 3 shows the table | The numbers can be recomputed from the main file, and equal the averages that Stage 1 recorded. ✓ `trace peak` prints them, on `main` since 27 December (84). Left: the document | RD-3, RD-11 | Ayes, Andre | Tue 29 Dec; in the document Sat 2 Jan |
| PC-10 | Filter and sort controls on the customer tables, the Gamma-Gamma columns (`m_x_amt`, spend, CLV) included. The sellers' tables get them too (UI-24, Closed on 29 December) | ✓ On `main` since 2 January (102): a filter for each column and a sort by one column, on every customer table, `m_x_amt` included. Left: the predicted spend and CLV per customer, which reach the viewer with RD-6c | RD-10 | Ecie | Sat 2 Jan; sellers Sun 3 Jan |
| PC-7 | The panel checks the program at the redefense, by the runbook, and on its own with the package of PC-15 | In part | RD-8, RD-12 | Andre | Wed 6 Jan |
| PC-15 | A package of the locked version: the code, the runbook, the synthetic export and the Stage 1 and Stage 2 reports of the synthetic and public data. No seller data. Stage 3 and Stage 4 follow for the 100 percent defense | No | RD-12, D10 | Andre | Wed 6 Jan, after the tag |
| PC-14 | One email to the panel with the code shown on 17 December, and the file and commit of each piece | All of it is on `main`, the viewer included | RD-11 | Ayes | **Tue 5 Jan**, moved from 28 December |
| PC-13 | The same code in the documentation, as text and not as pictures | All of it is on `main`, the viewer included | RD-11 | Andre | Sat 2 Jan |
| PC-6 | The slides of 17 December as an appendix. A slide with a seller's total may stay: the NDAs cover it (D9, checked by Ayes on 30 December). A row about one customer may not | Not checked: Andre finds the version shown that day | RD-11 | Andre | Sat 2 Jan |
| PC-5 | Correct the UREC part of the appendix. **The comment does not say what is wrong.** Ayes asks the adviser or the panel first | ✓ The adviser is asked (Ayes, 30 December). Left: the correction | RD-11 | Ayes | ✓ Asked; fixed Tue 5 Jan |
| PC-8 | The UREC documents and the letters to the shop owners in the appendix | Not checked: Ayes lists what the group has | RD-11 | Ayes | Sat 2 Jan |
| PC-1, PC-9 | Screenshots of the conversations with both sellers: first contact, meetings, and the handing over of the data, in order of date. They follow D9 (SD-129): the NDAs cover them (Ayes, 30 December), and the seller's own written yes is still to be recorded in Section 26.2 of the Stage 1 `DECISIONS.md` | Not checked: Ayes lists what the group has | RD-11 | Ayes | Sat 2 Jan |

Before the panel list arrived, Ecie reported one comment from the day: "Show the changes per step once the program starts, including the hashing." PC-12 covers it, with `trace hash`.

## 3. The peak window on synthetic data (seed 11)

Orders per month in the reporting calibration, July 2021 to December 2023, after R1 to R5. The table shows what `trace peak` prints:

| Month | 2021 | 2022 | 2023 |
|---|---|---|---|
| January | | 14 | 16 |
| February | | 11 | 15 |
| March | | 14 | 18 |
| April | | 19 | 18 |
| May | | 12 | 16 |
| June | | 38 | 26 |
| July | 11 | 18 | 16 |
| August | 7 | 10 | 19 |
| September | 8 | 20 | 25 |
| October | 15 | 15 | 18 |
| **November** | 48 | **53** | **52** |
| **December** | 49 | **55** | **59** |

The peak window is the pair of neighbouring months with the highest average over the complete years, 2022 and 2023. November and December give (53 + 55 + 52 + 59) / 2 = **109.5** orders. The next pairs are October and November with 69, and December and January with 67. 2021 is not a complete year, so only the pair December and January uses its December. The months of 2024 are in the sealed file and are not counted.

## 4. Decisions these comments needed

D8 to D10 are **Closed** since 29 December, with all three sets of initials (pull request 90). The record holds if this table differs from it.

| # | Question | Decision | Record |
|---|---|---|---|
| ✓ D8 | May the sellers' customers be filtered and sorted (PC-10)? | Yes, on every column, the amounts (`m_x_amt`, spend, CLV) included, for every dataset. A table opens in hash order. The page says how many rows it shows and by what they are sorted. No download for a seller (SD-127 point 8). The text of 23 December kept the amounts out of the sort | UI-24; Section 25.9 for SD-127 point 2 |
| ✓ D9 | What about the sellers may stand in the documentation and the appendix (PC-1, PC-4, PC-6, PC-8, PC-9, PC-11)? The NDA check of SD-127 covers what is shown at the redefense. A document is kept and copied | Monthly totals, the peak chart and any other total of a seller only if the NDA or a written yes covers the document. Conversations and letters only with the seller's written yes, and with names, numbers, addresses, photos, account names and buyers' details covered. Never a row about one customer. None of it goes into the repository | SD-129 |
| ✓ D10 | What does the panel receive (PC-15)? | A `git bundle` of `redefense-lock`, the synthetic export, the public CDNOW file, and the synthetic and public reports, by a channel the adviser accepts. No file from a seller's data folder: the seller results are shown in the room only (SD-116) | SD-130 |

**The NDAs and UREC.** If the UREC papers describe how seller data is used, they have to agree with what SD-127, SD-128 and D9 now allow. Ayes checks this with the adviser while fixing PC-5.
