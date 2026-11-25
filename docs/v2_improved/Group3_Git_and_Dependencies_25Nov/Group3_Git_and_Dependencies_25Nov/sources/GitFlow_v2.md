# Git Rules: Branches, Pull Requests and Tags

**Version 2, 25 November 2026.** Replaces the first GitFlow sheet. **Applies to.** Ace (Ayes in the kit), Ecie and Andre, for every change to the thesis code until the code freeze at 18:00 on Friday 4 December. **Model.** GitHub Flow: one shared `main` branch, short-lived work branches, pull requests, and tags for milestones.

**How this sheet relates to the kit.** It follows doc 19 (Workflow), doc 00 (Engineering Rules) and doc 21 (Notifications), and changes three things in them. Branch names gain a type prefix (`feature/s1.3-intake` instead of `s1.3-intake`). Merging is squash only, where doc 19 lets the reviewer choose. And a branch must be up to date with `main` before it can merge. Everything else in those documents still applies.

## The short version

1. **`main` is the only shared branch.** It always passes its tests, and nobody pushes to it directly.
1. **Start every piece of work from a fresh `main`** on a new branch, such as `feature/s1.4-cleaning` or `fix/s1.4-ledger-count`.
1. **Update your branch only from `main`.** Never branch from, pull from or merge a teammate's branch.
1. **Push your branch and open a draft pull request early**, with your plan in it, and post N2, the "started" message.
1. **A pull request merges only when its tests pass on top of the latest `main` and its reviewer approves.** GitHub enforces both.
1. **The reviewer squash-merges, tags the commit and posts N4**, the "merged" message, in the group chat. The branch is deleted automatically.
1. **Milestones are tags, not branches:** `s1-g1` when Stage 1 passes its gate, `defense-50` at the code freeze.
1. **Data, keys and reports never enter git.** CodeRabbit and CI read every pull request, so anything committed leaves your laptop.

Work can finish in any order. Rules 3 and 5 are what keep it compatible (Section 4).

## 1. What changed from version 1, and why

Version 1 had a branch per stage (`feature/stageONE`, `feature/stageTWO`, `feature/stageFIFTYpercent`) and asked members to align with "the recent or previous branch". Both cause the compatibility problems the group wants to avoid.

Stage branches drift apart. A Stage 1 bug found during Stage 2 has to be fixed in two places, and the 50 percent branch has to be rebuilt from the others. Branching from a teammate's branch drags their unreviewed code into yours, and once their branch is squashed on merge, your copy of it no longer matches `main`. Git then reports conflicts in code you never touched.

One shared branch with tags removes both problems. Everyone builds on the same `main`, and a tag marks the exact state of the code at each milestone. Nothing has to be merged twice.

| Version 1 | Version 2 |
|---|---|
| `main` holds final code; stage branches collect work | `main` collects all reviewed work; tags mark milestones |
| `feature/stage1.1` | `feature/s1.1-core` (kit ID plus a few words) |
| `feature/stageONE`, `feature/stageTWO` | Tags `s1-g1` and `s2-g2` |
| `feature/stageFIFTYpercent` | Tag `defense-50` |
| Align with the recent or previous branch | Update from `main` only |
| PR types Feature, Fix, Check | Branch prefixes and labels `feature`, `fix`, `docs`; the PR title starts with the increment ID; problems go in a GitHub Issue |
| Ace integrates | Reviewers merge; Ace owns the repository settings and milestone tags |
| CodeRabbit reviews | CodeRabbit gives a first pass; a teammate still approves |

## 2. Branches

### 2.1 `main`

`main` is where every reviewed change lands. It must pass its tests at every commit, because everyone starts their next piece of work from it. It is protected: changes arrive only through pull requests, force pushes and deletion are blocked, and a pull request cannot merge while its checks are red or out of date. The "final thesis code" is `main` at a milestone tag, such as `defense-50`.

### 2.2 Work branches

| Prefix | Use it for | Examples |
|---|---|---|
| `feature/` | A planned increment from the stage SPEC | `feature/s1.4-cleaning`, `feature/s2.1c-gate-harness` |
| `fix/` | A bug in code that is already on `main` | `fix/s1.4-ledger-count` |
| `docs/` | Documentation only: contracts, increment notes, HANDOVER rows | `docs/stage1-frame-contracts` |

**Naming rules.** Lower case. Start with the kit's increment ID, including the letter of a split increment (`s1.8a`, `s2.1c`). Add two or three words joined by hyphens. No spaces and no people's names. Custodian runs (C1, C2) and gate reviews get no branch, because they change no code.

**Lifetime.** A work branch is created from a fresh `main`, lives one to three days, and is deleted automatically when it merges. Never keep working on a branch after it has merged. Squash merging rewrites its commits into one new commit on `main`, so further work on the old branch conflicts with itself. New work means a new branch from a fresh `main`.

### 2.3 Milestones are tags

A tag is a permanent name for one commit. It never moves, so it is the right way to say "this is the code we presented".

| Tag | When | Created by |
|---|---|---|
| `s1.1`, `s1.4`, `s2.1`, ... | After each increment merges | The reviewer who merged it |
| `s1-g1` | Stage 1 passes gate G1 | Ace, after Andre signs the gate |
| `defense-50` | Code freeze, 18:00 Friday 4 December (G2-D) | Ace, after Andre signs G2-D |
| `s2-g2` | Stage 2 passes gate G2 | Ace, after Andre signs the gate |

An increment split between two drivers gets one tag after every half has merged: `s1.9` after S1.9a and S1.9b, `s2.1` after S2.1a, S2.1b and S2.1c, `s2.3` after S2.3a and S2.3b, and `s2.4` after S2.4a and S2.4b. `s1.8` goes on after S1.8a and S1.8c, so that Pakistan (a Should item) cannot hold it up. Tags are never moved or deleted. To run the presented code later, check out the tag: `git switch --detach defense-50`.

## 3. The daily loop

The git commands work the same in any terminal. Run the project itself inside Linux, macOS or WSL2, as doc 00 (Section 2) requires.

**Step 1. Start from a fresh `main`.**

```text
git switch main
git pull
git switch -c feature/s1.4-cleaning
```

**Step 2. Commit small and push often.** Add files by name rather than with `git add .`, so nothing unexpected goes in. A commit message starts with the increment ID and says what the change does, in at most 72 characters.

```text
git add src/clvpipe/stage1/clean.py tests/stage1/test_t1_15_ledger_chain.py
git commit -m "S1.4: chain ledger rows from R1 to R4"
git push -u origin feature/s1.4-cleaning
```

After the first push, `git push` alone is enough.

**Step 3. Open a draft pull request after the first push, and post N2.** Put the plan in the description: files, public functions, test IDs and the hand-offs from doc 27 that the increment touches. Your reviewer can read the plan before any code exists; for S1.7, S2.1 and S2.3 the reviewer must approve the plan before you write code (doc 19, step 3). The N2 message uses the doc 21 text with the new branch name, for example `Branch: feature/s1.3-intake`.

**Step 4. Stay current with `main`.** Do this at the start of every work session, and whenever an N4 message says that something you depend on has merged.

```text
git switch main
git pull
git switch feature/s1.4-cleaning
git merge main
git push
```

If the merge reports a conflict, follow Section 7. Clicking **Update branch** on the pull request page does the same merge on GitHub. If you use it, run `git pull` on your branch before you continue working, or your next push is rejected.

**Step 5. Finish.** Run the four checks, in this order. When they pass and CI is green, mark the pull request **Ready for review** and send N3, the "ready for review" message.

```text
conda activate clv-thesis
ruff format --check .
ruff check .
lint-imports
pytest -q -m "not local_data"
```

**Step 6. After the merge.** Return to a fresh `main` and remove the local branch. Git treats a squash-merged branch as unmerged, so `-D` is needed; use it only once the pull request page says **Merged**.

```text
git switch main
git pull
git branch -D feature/s1.4-cleaning
```

## 4. Finishing out of order without breaking anything

The increment numbers are labels, not a queue. The kit's own plan already merges out of numeric order: S1.6 lands on Wednesday 25 November, before S1.4 (Thursday) and S1.5 (Friday), and S1.8c lands before S1.5 as well. Git accepts merges in any order. What keeps the pieces compatible is three conditions, and the first two are enforced by GitHub.

1. **Everyone branches from `main` and updates from `main`.** No branch ever contains another member's unreviewed work.
1. **A pull request merges only when its tests pass on top of the latest `main`.** The repository requires CI to pass and requires the branch to be up to date before the merge button turns green (Section 9). If S1.7 calls Ecie's occasions code before that code has merged, the S1.7 tests fail and S1.7 cannot merge. Wherever one piece truly depends on another, the merge order takes care of itself.
1. **The data passed between members is agreed before anyone codes against it.** The frame and table contracts are the "Agree first" items in doc 27. Tests prove that your code works with the agreed shape; they cannot prove that two members agreed on the same shape.

| Situation | What to do |
|---|---|
| You need a teammate's code that has not merged yet | Build against the agreed contract, with a small fake version of their output in your tests. Or keep your pull request in draft until their N4. Never pull their branch |
| Something you depend on has just merged | Update from `main` (Step 4), replace your fake with the real import, and rerun the four checks |
| Your pull request is finished but needs one that has not merged | Leave it in draft and write "Waits for S1.5" at the top of the description. The other one merges first |
| Two pull requests change the same file | Whoever merges second updates from `main` and resolves the conflict (Section 7) |
| GitHub says your branch is out of date | Someone else merged first. Update from `main`; CI runs again; the reviewer merges |

## 5. Pull requests

**Title.** The increment ID, a colon, and what the change does. The squash merge turns the title into the commit message on `main`, and doc 19 requires every commit message to start with the increment ID, so the ID always comes first. The type of change is already in the branch prefix; add the matching GitHub label (`feature`, `fix` or `docs`) so the list of pull requests can be filtered.

| Branch | Label | Example title |
|---|---|---|
| `feature/s1.4-cleaning` | `feature` | `S1.4: cleaning rules and ledger` |
| `fix/s1.4-ledger-count` | `fix` | `S1.4: fix ledger count after order-level R4` |
| `docs/stage1-frame-contracts` | `docs` | `S1.3: document the Stage 1 frame contracts` |

Version 1's "Check" type is gone. A problem or a question goes into a GitHub Issue, titled with the increment ID, such as `S1.4: R4 count differs between ledger and report`. A decision that blocks work is an N5 ("decision needed") message in the group chat.

**Body.** Use the template in `.github/pull_request_template.md`: the plan, the files, the test IDs, the hand-offs from doc 27 (H-xx), and the `Basis:` lines for any new rule. No co-author trailers and no "generated with" lines; the hook removes them and CI rejects any that remain.

**Size.** One increment per pull request. A bug found in a teammate's merged code gets its own `fix/` branch, and that teammate reviews it.

**Review.** The assigned reviewer (Section 6) reads the plan and the diff, reruns the four checks on their own machine, and approves. GitHub does not let anyone approve their own pull request.

**CodeRabbit.** CodeRabbit posts a summary on every pull request and, while the trial lasts, a line-by-line review. Treat its comments as suggestions: fix what is right, and reply to say why for the rest. Its review does not replace the teammate's approval. At the defense, every member must be able to explain every line of their own pull requests.

**Merge.** The reviewer clicks **Squash and merge**, the only merge button the repository allows, and checks that the commit title matches the pull request title. GitHub deletes the branch. The reviewer then tags the merge commit and sends N4. The commit ID is shown on the merged pull request page.

```text
git switch main
git pull
git tag s1.4 <commit ID from the merged pull request>
git push origin s1.4
```

The N4 message says what merged, the tag, and who needs to update from `main` because of it.

## 6. Who reviews what

These are the kit's assignments. GitHub requests the right reviewer automatically once `.github/CODEOWNERS` is filled in. Ecie may add herself as a second reviewer on any pull request. Changing an assignment is a group decision (N5).

| Driver | Increments | Reviewer |
|---|---|---|
| Ace | S1.1, S1.9b | Andre |
| Ace | S1.3, S1.7 | Ecie |
| Ace | S2.1c, S2.3b, S2.4a, S2.5 | Andre |
| Ecie | S1.2, S1.4, S1.5, S1.8a, S1.8b | Ace |
| Ecie | S1.9a | Andre |
| Andre | S1.6, S1.8c | Ace |
| Andre | S2.1a, S2.1b, S2.2, S2.3a, S2.4b, and S2.6 if it is built | Ace |

## 7. Conflicts and shared files

A conflict means two merged changes touched the same lines. Git cannot choose between them, so it asks you.

1. Update from `main` (Step 4). Git lists the files in conflict.
1. Open each file. Between the markers `<<<<<<<`, `=======` and `>>>>>>>` are your version and the version on `main`. Keep what both changes need, and delete the markers.
1. If the other side is a teammate's code, ask them before you choose. Never resolve a conflict by keeping only your side to make it go away.
1. Run the four checks, then `git add` the fixed files, `git commit` and `git push`.
1. If you get lost, `git merge --abort` puts your branch back the way it was. Then ask.

A few files are edited by more than one member. Conflicts start there, so these rules apply to them.

| File | Rule |
|---|---|
| HANDOVER code map and handover record, stage CHECKLIST | Edit only your own rows. Update from `main` just before the merge |
| `src/clvpipe/core/schema/stage2.sql` | One owner (doc 27, H-21). Each increment appends its own block under a comment carrying its ID |
| `src/clvpipe/core/errors.py` | Add new classes at the end, and name them at plan review |
| `config/datasets/*.yaml` | One file per dataset. Nobody edits another member's dataset file |
| `stage1/commands.py`, `stage2/commands.py` | One registration line per step, appended |
| `pyproject.toml`, `environment.yml`, `conda-lock.yml` | Any dependency change needs an N5 decision first |

## 8. What never goes into git

- Raw exports, database files, model files, keys, `.env` files, and anything under `~/thesis-data` or `~/thesis-secrets`.
- Stage 1 and Stage 2 reports for Ato or Joenel, and any output that holds their customer rows or aggregates. These stay under the NDA and the Real Data Protocol.
- Personal editor and assistant settings folders. List them in your own `.git/info/exclude`, not in the shared `.gitignore`.
- Local-dataset figures, in any form. They never go into pull request text, issues, review comments or commit messages either (doc 21, Section 1).

The pre-commit hook refuses data files, but it is a safety net, not a permission. Every pull request is read by GitHub Actions and by CodeRabbit, which runs outside the university. Anything committed has left your laptop, even if a later commit deletes it.

## 9. One-time setup

### 9.1 Ace, as repository owner

1. **Make sure the branch rules can actually be enforced.** GitHub enforces rulesets on private repositories only for GitHub Pro, Team or Enterprise accounts; on a free account they apply to public repositories only. Claim free GitHub Pro through the GitHub Student Developer Pack, verified with the Silliman email. Without it, the rules below are honour rules and nothing stops a bad merge.
1. **Protect `main`.** Settings, Rules, Rulesets, New branch ruleset, target the default branch:
    - Require a pull request before merging, with 1 required approval.
    - Require status checks to pass: add the CI check, and tick **Require branches to be up to date before merging**. The CI check appears in the list after CI has run once.
    - Block force pushes, and restrict deletions.
    - Leave the bypass list empty.
1. **Protect the tags.** A second ruleset, for tags, targeting all tags: restrict updates and restrict deletions.
1. **Set the merge buttons.** Settings, General, Pull Requests: allow squash merging only, with the pull request title as the default commit message. Untick merge commits and rebase merging. Tick **Always suggest updating pull request branches** and **Automatically delete head branches**.
1. **Same line endings on every laptop.** Commit a `.gitattributes` file containing `* text=auto eol=lf` as part of S1.0. Without it, a checkout on Windows and one on Linux hash the same model files differently, and the CDNOW gate record fails on the other laptop (doc 27, K-6).
1. **Request reviewers automatically.** Copy `.github/CODEOWNERS.example` to `.github/CODEOWNERS` and put in each reviewer's GitHub username.
1. **CodeRabbit.** Install it on this repository only. On a private repository the free plan gives pull request summaries; line-by-line reviews come with the trial, so start the trial now so that it lasts past 4 December.

### 9.2 Every member, once

These are the doc 00 (Section 2) steps, plus your name and email for commits. Run them inside Linux, macOS or WSL2.

```text
git clone <repository URL> clv-thesis
cd clv-thesis
git config core.hooksPath .githooks
git config user.name "Your Name"
git config user.email "you@su.edu.ph"
conda env create -f environment.yml
conda activate clv-thesis
pip install -e . --no-deps
pytest -q -m "not local_data"
```

Clone outside `~/thesis-data`. The hooks path setting turns on the kit's pre-commit and commit-message hooks.

## 10. When something goes wrong

| What happened | What to do |
|---|---|
| You committed on `main` by mistake, before pushing | `git switch -c feature/<name>` moves the commits to a new branch. Then `git switch main` and `git reset --hard origin/main` |
| Your push is rejected ("fetch first" or "non-fast-forward") | Your branch changed on GitHub, usually through Update branch. Run `git pull`, rerun the checks, then `git push`. Never use `--force` |
| CI fails but the tests pass on your laptop | CI is the reference. The usual causes are a file you never added, line endings, or a path that exists only on your machine. Fix it on your branch |
| `main` turns red after a merge | Send N7 ("main is broken") at once. Whoever merged last fixes it, or clicks **Revert** on that pull request, within two hours |
| A merged change turns out to be wrong | Open a `fix/` pull request, or use **Revert** on the merged pull request. Never rewrite the history of `main` |
| Data or a key was committed or pushed | Stop. Send N10 and call the group, as the Real Data Protocol (doc 22) says. Deleting it in a new commit leaves it in the history. The history has to be cleaned and the key replaced |
| You are lost in a merge conflict | `git merge --abort`, then ask the owner of the other change |
| `git branch -d` refuses after a merge | Squash merges look unmerged to git. Check that the pull request says **Merged**, then use `git branch -D` |
