# PROTEUS v2: more steps, more questions

Status: plan only, nothing built. Builds on [PROTEUS_PLAN.md](PROTEUS_PLAN.md) (decisions D1 to D41).

## 1. Goal
Today a team interviews Yani about six findings and has 30 messages. We want a longer, richer path through the
whole modeling pipeline (more steps, more questions) without breaking what works: one Yani call per message, the
backend alone verifies passes, flags are issued only by code, players have no accounts.

## 2. Recommended shape (decisions to confirm are marked **?**)

### 2.1 From 6 to 10 findings, in two tiers
Keep the current six as the **core** tier and add four **advanced** findings. Any order, as today.

| # | Tier | Pipeline step | Finding the player must explain | Needs topic |
|---|------|---------------|----------------------------------|-------------|
| 1 | core | Problem formulation | Supervised classification (labels exist) | problem |
| 2 | core | Data understanding | Class imbalance and why accuracy can hide it | data |
| 3 | core | Data representation | Sequences must become numbers (frequencies, k-mers, length) | features |
| 4 | core | Evaluation design | Near-duplicates on both sides of a random split inflate the test score (leakage) | split |
| 5 | core | Performance diagnosis | 100% train vs 62% unseen families = memorization (overfitting) | results |
| 6 | core | Methodology improvement | Cluster similar sequences first, whole groups to one set | split |
| 7 | advanced | **Data cleaning** | Duplicates, unknown letters (X, B, Z) and very short or very long sequences must be handled before features | **cleaning** (new) |
| 8 | advanced | **Metric choice** | Accuracy is the wrong headline; use per-class recall and macro-F1 because of imbalance | **metrics** (new) |
| 9 | advanced | **Error analysis** | Look at which families fail (confusion matrix): errors concentrate in rare and in closely related families | **errors** (new) |
| 10 | advanced | **Tuning and honesty** | Tune on validation only, touch the test set once; tuning on test is leakage too | **tuning** (new) |

Optional later ideas (not in v2): feature importance and interpretability, class weights or resampling,
deployment and drift monitoring.

### 2.2 More questions: the depth follow-up
After a flag, Yani asks one short **follow-up question** about that finding (for example after finding 4: "So what
do you do about it?"). A correct answer in the player's own words earns a **+25 depth bonus**, never a flag.
It reuses the same single judged call: the model sets `depth_pass`, the backend verifies the evidence quote and
that the finding was solved earlier. Score becomes 100 per flag, +25 per depth, minus hints. Max 1,250 for ten.
**?** Skip the depth bonus if we want only more flags.

### 2.3 Budget and pacing
Ten findings need at least 20 messages if nothing goes wrong, and teams waste messages.
Recommendation: **45 messages** for ten findings (`MESSAGE_LIMIT=45`, already a setting). Alternative: keep 30
and treat advanced findings as a bonus round that only opens after four core flags. **?** pick one.

### 2.4 Ranking
Rank by score, then by time of the last flag (already the rule). Add a tier badge on the board: core flags
x/6, advanced x/4. Tie-break unchanged.

## 3. Content work (no code)
All in `backend/app/data/proteus/`:
- `levels.json`: add levels 7 to 10 with criteria written like the existing ones (what must be explained, what is
  not enough).
- `notes.json`: add topics `cleaning`, `metrics`, `errors`, `tuning` with the facts Yani may state and the
  fingerprints (numbers and terms) the output guard blocks until revealed. Suggested facts to invent consistently:
  3.1% duplicate sequences; 740 sequences with unknown letters; lengths from 28 to 4,100; macro-F1 about 0.41
  on unseen families against 62% accuracy; 70% of errors in the smallest 100 families; hyperparameters tuned
  against the test set in the first experiments.
- `hints.json`: two tiers for each new level (costs stay 10 and 20).
- `cards.json`: one lesson card per new finding.
- `yani_prompt.md`: extend the topics list and the `pass.level` range to 1 to 10. Keep the rules unchanged.
- `clarifications.md` and `glossary.md`: add the new terms (macro-F1, confusion matrix, validation vs test).
- `yani_lines.json`: no change. Flag file: four more `FLAG{...}` values (gitignored local file, Render secret).
- Story text and the walkthrough: "six" becomes "ten".

## 4. Code touchpoints (small)
- `schemas.py`: `LevelKey` literal to "1".."10"; `Topic` enum gains the four topics.
- `api/play.py`: `TOTAL_LEVELS` from the loaded levels instead of the constant 6.
- `turn.py`: parse `pass.level` up to 10; add optional `depth_pass`.
- `engine.py`: verify the depth bonus the same way as a pass; record it in a small `PDepth` table (one Alembic
  migration) or reuse `PSolved` with a `kind` column.
- `sessions.py`: score = flags x 100 + depth x 25 - hints.
- Frontend: flags total comes from the API (remove the hard-coded 6 in the admin page and the walkthrough text),
  sidebar shows core and advanced progress, board shows the tier badge.
- Existing sessions: new levels simply start unsolved; nothing to migrate for current teams.

## 5. Token and prompt budget
Prompt today is about 1,270 tokens. Four topics and four levels add roughly 350. Mitigations already in place:
the guard blocks unrevealed facts, and notes stay short. Add: send only the notes for revealed topics plus the
topic names (saves about 200 tokens). Re-run `scripts.measure_prompt` and keep the prompt under 1,700.

## 6. Security and anti-abuse
- The attack corpus and guard are content-independent; add fingerprints for the new topics so Yani cannot leak
  them early (tested by the existing "compromised model" test across all attacks).
- Depth follow-up questions must not become a hint channel: Yani asks, never answers.
- New levels need the same evidence rule: quote must appear in the player's recent messages, topic revealed in an
  earlier turn.

## 7. Build order (each step shippable)
1. Make `TOTAL_LEVELS`, `LevelKey` and the UI counts data-driven. Tests stay green with six levels.
2. Content for levels 7 to 10 (levels, notes, hints, cards, clarifications) plus the prompt update. Content
   tests (`test_proteus_content`) extend to ten.
3. Engine and engine tests: passes for 7 to 10, guard fingerprints, compromised-model test over ten levels.
4. Depth bonus (optional): schema, migration, scoring, UI.
5. Budget and pacing decision, ranking tier badge, walkthrough text.
6. Playtest with two real teams, measure messages used per flag, adjust budget and hints.

## 8. Risks
- A longer game raises token use and the free models' latency. Keep replies to 45 words and the prompt lean.
- More topics make the "any order" rule harder for Yani to judge. Keep each criterion to one sentence.
- The depth bonus adds a second way to cheat on scoring; it needs the same evidence check, so it is cut first
  if time is short.

## 9. Open decisions
1. Ten findings in two tiers, or a different count and list?
2. Depth follow-up bonus: yes or no?
3. Budget: 45 messages for everything, or 30 with the advanced tier as a locked bonus round?
