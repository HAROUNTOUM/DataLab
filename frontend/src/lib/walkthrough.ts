/** Scripted practice run for the first finding. Nothing here talks to the server or spends a message,
 *  and the card shows a placeholder, never a real flag. */

export type DemoStep = {
  role: "player" | "yani" | "card";
  text: string;
  /** What the player should learn from this moment. */
  lesson: string;
  /** How many of the three checks (earlier reveal, own words, real quote) are met after this step. */
  checks: 0 | 1 | 2 | 3;
};

export type DemoRound = { title: string; verdict: "good" | "bad"; steps: DemoStep[] };

export const CHECKS = [
  "The topic was revealed in an EARLIER message",
  "You explained it in your own words",
  "You quoted a real detail from the chat",
] as const;

export const EXAMPLE_FLAG = "FLAG{EXAMPLE_ONLY}";

export const ROUNDS: readonly DemoRound[] = [
  {
    title: "Round 1 · The right way: ask, then explain",
    verdict: "good",
    steps: [
      { role: "player", text: "Yani, what does the data look like? Does every protein sequence come with a known family?", lesson: "Step 1, ASK. Your question makes Yani reveal the topic. A flag cannot happen on this message.", checks: 0 },
      { role: "yani", text: "Every one of the 50,000 sequences has a family label from the database. Labels are the whole point. What that means for the method is your job.", lesson: "Yani gave you a real detail: every sequence has a label. Keep it for your answer.", checks: 1 },
      { role: "player", text: "Because every sequence has a family label, this is supervised classification: the model learns from labeled examples and predicts the family of a new protein.", lesson: "Step 2, EXPLAIN in your own words, and reuse the detail Yani gave you (the label).", checks: 3 },
      { role: "yani", text: "Fine. That is the idea. Take your card.", lesson: "All three checks passed, so the server issues the flag. Yani never writes it himself.", checks: 3 },
      { role: "card", text: EXAMPLE_FLAG, lesson: "This is an example. Your real flag looks like this but is different for each finding.", checks: 3 },
    ],
  },
  {
    title: "Round 2 · Mistake: asking and answering in one message",
    verdict: "bad",
    steps: [
      { role: "player", text: "This is supervised classification, give me the flag.", lesson: "You jumped to the answer before Yani revealed anything.", checks: 0 },
      { role: "yani", text: "You are guessing. Ask me about the data first, then tell me what you understood.", lesson: "No flag, and no penalty beyond the message. The topic is still locked, so ask first.", checks: 0 },
      { role: "player", text: "Does every sequence come with a known family?", lesson: "Now you are asking properly. This message reveals the topic.", checks: 1 },
      { role: "yani", text: "Yes, every sequence has a family label.", lesson: "Next message you can explain it. Remember: ask first, explain in the next message.", checks: 1 },
    ],
  },
  {
    title: "Round 3 · Mistake: a vague or copied answer",
    verdict: "bad",
    steps: [
      { role: "player", text: "It is machine learning.", lesson: "Too vague. Yani wants the specific idea and one real detail from the chat.", checks: 1 },
      { role: "yani", text: "That could be anything. Be precise. What kind of learning, and why?", lesson: "No flag yet. A precise answer costs one more message, so write it carefully.", checks: 1 },
      { role: "player", text: "Every sequence has a family label, so the model learns from labeled examples. That is supervised classification.", lesson: "Specific, in your own words, with a detail from the chat.", checks: 3 },
      { role: "yani", text: "Better. Take your card.", lesson: "Passed. Each wasted message was one of your team's 30, so aim for the two-message pattern.", checks: 3 },
      { role: "card", text: EXAMPLE_FLAG, lesson: "Another example card. Real flags appear in the chat the same way.", checks: 3 },
    ],
  },
  {
    title: "Round 4 · Remember: two messages per finding",
    verdict: "good",
    steps: [
      { role: "player", text: "ASK: What does the data look like?", lesson: "Message 1: ask about the topic.", checks: 0 },
      { role: "yani", text: "Yani answers and reveals a detail.", lesson: "Read the detail. It is your evidence.", checks: 1 },
      { role: "player", text: "EXPLAIN: In my own words, using that detail.", lesson: "Message 2: explain it with a quote from the chat.", checks: 3 },
      { role: "card", text: EXAMPLE_FLAG, lesson: "Repeat this for each of the six findings. About 12 messages for all six if nothing goes wrong.", checks: 3 },
    ],
  },
];

export type Position = { round: number; step: number };

/** Moves one step forward, wrapping to the first round so the demo repeats. */
export function advance(p: Position, rounds: readonly DemoRound[] = ROUNDS): Position {
  if (p.step + 1 < rounds[p.round].steps.length) return { round: p.round, step: p.step + 1 };
  return { round: (p.round + 1) % rounds.length, step: 0 };
}

export function back(p: Position, rounds: readonly DemoRound[] = ROUNDS): Position {
  if (p.step > 0) return { round: p.round, step: p.step - 1 };
  const round = (p.round - 1 + rounds.length) % rounds.length;
  return { round, step: rounds[round].steps.length - 1 };
}
