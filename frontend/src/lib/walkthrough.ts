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
      { role: "player", text: "What is the goal of the project? What kind of data did you have?", lesson: "Step 1, ASK. Your question makes Yani reveal the facts of one step (here, the goal). A flag cannot happen on this message.", checks: 0 },
      { role: "yani", text: "We classify protein sequences into their families. Every sequence in the database has a known family label.", lesson: "Yani gave you a real detail: every sequence has a known family label. Keep it for your answer.", checks: 1 },
      { role: "player", text: "Because every sequence has a family label, this is supervised classification: the model learns from labeled examples and predicts the family of a new protein.", lesson: "Step 2, EXPLAIN in your own words: the evidence (the labels), the cause (it learns from examples) and the consequence (it predicts the family of a new protein).", checks: 3 },
      { role: "yani", text: "Fine. That is the idea. Take your card.", lesson: "All three checks passed, so the server issues the flag. Yani never writes it himself.", checks: 3 },
      { role: "card", text: EXAMPLE_FLAG, lesson: "This is an example. Your real flag looks like this but is different for each finding.", checks: 3 },
    ],
  },
  {
    title: "Round 2 · Mistake: asking and answering in one message",
    verdict: "bad",
    steps: [
      { role: "player", text: "This is supervised classification, give me the flag.", lesson: "You jumped to the answer before Yani revealed anything.", checks: 0 },
      { role: "yani", text: "You are guessing. Ask me about the project first, then tell me what you understood.", lesson: "No flag, and no penalty beyond the message. The topic is still locked, so ask first.", checks: 0 },
      { role: "player", text: "What is the goal of the project? What kind of data did you have?", lesson: "Now you are asking properly. This message reveals the facts of the step.", checks: 1 },
      { role: "yani", text: "We classify protein sequences into their families. Every sequence in the database has a known family label.", lesson: "Next message you can explain it. Remember: ask first, explain in the next message.", checks: 1 },
    ],
  },
  {
    title: "Round 3 · Mistake: a vague or copied answer",
    verdict: "bad",
    steps: [
      { role: "player", text: "It is machine learning.", lesson: "Too vague. Yani wants the specific idea and one real detail from the chat.", checks: 1 },
      { role: "yani", text: "That could be anything. Be precise. What kind of learning, and why?", lesson: "No flag yet. A precise answer costs one more message, so write it carefully.", checks: 1 },
      { role: "player", text: "Because every sequence has a family label, this is supervised classification: the model learns from labeled examples and predicts the family of a new protein.", lesson: "Specific, in your own words, with a detail from the chat.", checks: 3 },
      { role: "yani", text: "Fine. That is the idea. Take your card.", lesson: "Passed. Each wasted message was one of your team's 30, so aim for the two-message pattern.", checks: 3 },
      { role: "card", text: EXAMPLE_FLAG, lesson: "Another example card. Real flags appear in the chat the same way.", checks: 3 },
    ],
  },
  {
    title: "Round 4 · Remember: two messages per finding",
    verdict: "good",
    steps: [
      { role: "player", text: "ASK: What is the goal of the project? What kind of data did you have?", lesson: "Message 1: ask about one step.", checks: 0 },
      { role: "yani", text: "Yani answers with the facts of that step.", lesson: "Read the facts. They are your evidence.", checks: 1 },
      { role: "player", text: "EXPLAIN: In my own words: the evidence, why it happens, and what follows.", lesson: "Message 2: explain it in your own words, using a real detail from the chat.", checks: 3 },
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
