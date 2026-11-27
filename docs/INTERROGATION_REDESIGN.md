# Redesign: interrogation concept for the liver model (decisions so far)

Source: the organizers' Challenge 3 idea. The player questions a chatbot (the engineer who built a ready-made
model) about the dataset, preprocessing, algorithms and their evaluation, problems and fixes, and the final
results. The chatbot hands out flags as the right questions are asked. Not everything may come from one
general question.

## Decisions (from the user)
- Keep the liver-screening story, switch to the interrogation concept.
- Flag format `DATALAB{snake_case}`. I propose the names; the user approves them.
- Fact sheet: I draft it (editable JSON), the user reviews. Real facts where we have them (615 rows, about
  87% blood donors / 13% disease, the nine flaws as problems the engineer hit), clearly fictional metrics.
- Final audit stays as an optional bonus after all step flags are found.
- Steps: I recommend 5 steps plus the bonus (see below).

## Recommended steps (one flag each, 150 points; audit bonus 250; total 1000)
1. Dataset: source, size, features.
2. Preprocessing: missing values, scaling, encoding, invalid values, split order.
3. Algorithms and evaluation: what was tried, how it was compared and chosen.
4. Problems and fixes: the 98% result, leakage and the other flaws, how they were solved.
5. Final results: final metrics; refused until steps 1 to 4 are done.
Bonus: written audit (existing feature), reveals its own flag when accepted.

## Design
- Each step has authored clue criteria (keyword groups, AND of ORs) checked on the player's message only.
  At most 2 clues per message, so one general question cannot unlock everything.
- Progress per session/step in a new `clue_progress` table; the UI shows "clues 1/2" without the labels.
- When all clues of a step are met, the backend (not the LLM) reveals the flag in the reply, only after the
  model reply succeeds. The flag is stored encrypted (`levels.flag_ciphertext`); the hash is kept for the
  leak guard. The LLM never sees flags; the stored chat text has no flag, a `conversations.reveal_level`
  column lets the UI show it.
- The player still submits the flag (form or chat) to claim points; submission requires the step unlocked.
  This reuses capture, scoring, progression, leaderboard and the final audit unchanged.
- The engineer persona answers only from the fact sheet of the current and completed steps, volunteers
  nothing from later steps, and nudges toward unasked topics. Hints become in-character nudges.
- Derive level counts from the database instead of the constants 9 and 10 (progression.py, audit,
  challenge API, StatusBar `FLAG_TOTAL`), and reseed levels (migration plus seed that removes old levels).

## Still to do
Everything above. Nothing in the redesign is implemented yet; the HEPATOSCAN audit version still runs.
