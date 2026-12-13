// The one question init asks, in a real terminal.
import { createInterface } from "node:readline/promises";

export const terminalAsk = async (prompt) => {
  const readline = createInterface({ input: process.stdin, output: process.stdout });
  const reply = await readline.question(prompt);
  readline.close();
  return reply.trim();
};
