# Walk test

## Protocol

- The agent has no chat memory.
- It may read only files inside the project folder.
- It may read at most three files.
- Directory listings do not count as reads.
- It may not ask the owner for context.

## Three questions

1. Where am I? (current step)
2. What is the next action? (one action)
3. Did the last check pass? Report workspace and domain separately.

## Pass condition

All three answers are explicit and grounded in the files. The next action is executable without guessing.

## Failure handling

If a question cannot be answered, fix the structure:

- add or repair the control page;
- add the missing pointer;
- write the latest check artifact;
- split a menu into a single action plus a planning document.

Do not add a long explanation. The test is about structure, not prose.

## When to run

- at project start;
- after a stage change;
- before release.
