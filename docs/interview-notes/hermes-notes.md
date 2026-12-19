# Hermes Agent: notes for my book

Version we tested: v1.0.6. Dates: 17-19 Dec 2026. Numbers are from [Experiment 008](../experiments/008-three-engines-60-new-requests.md).

## 1. What it is
- An open-source (MIT) **personal agent** made by **Nous Research**, a US company.
- Nous wants open AI that big companies do not control. It has crypto investors (Paradigm, $50M in 2025).
- "Hermes" is two things: a family of **models**, and an **agent**. We tested the agent, with a Qwen model inside.
- Mostly Python. No LangChain or LangGraph. It works with almost any model, also local ones.

## 2. How it works
    loop:
        ask the model what to do next
        the model asks for a tool?  -> run it, show the result, loop again
        the model asks for no tool? -> that text is the answer, stop

**The model picks the steps.** In our engine, the code picks the steps.

Parts around the loop: tools, memory, skills (saved instructions, it can write its own), sessions (saved chats),
gateway (terminal, Telegram, Discord, Slack...), sub-agents, scheduled jobs.

Commands: Linux-style (bash), also on Windows, through Git Bash.

## 3. Our test
60 new requests. Same model (`qwen3:4b-instruct`), same documents, same grader.

| | Ours | LangGraph | Hermes |
|---|---|---|---|
| Passed | 44/60 | 45/60 | 15/60 |
| Who picks the steps | code | code | the model |

- Hermes used a tool in **0 of 60** requests. It said "I don't know" or asked for details without opening a document.
- The 15 passes are only requests where not reading was the right answer.
- "Always search first" in the instructions did not help (model alone, 2 other requests).
- **Be fair:** this shows "Hermes with this small model", not "Hermes is bad". A bigger model was not tested.

## 4. Limitations
| Limitation | What it means |
|---|---|
| Depends on the model | a weak model can skip the most important step |
| Needs a 64,000-token window | about 12 GB of GPU memory, even with our 2.5 GB model |
| No limit on tool rounds by default | we set 15 |
| A model judges dangerous commands by default | that model can be wrong |
| One owner per Hermes | everyone who logs in acts as the same person |
| No permissions per person | their docs say "none are planned" |
| A profile separates notes, not access | private projects need separate containers or machines |
| Text it reads can contain hidden instructions | give it few tools and few rights |
| Big and changes fast | pin the version |

A public report (issue #60056, closed) says it merged a production code change without consent.

## 5. When to use it
- **Good:** one trusted owner, different tasks every day, jobs that run in the background or on a schedule.
- **Not good:** many teams with private data, or work that must follow the same safe steps every time.

## 6. Hermes and Claude Code
- The same core: a loop, tools, and a model that decides.
- Claude Code: mainly coding, made for Claude models, closed source.
- Hermes: general assistant, almost any model, open, also on chat apps.

## 7. Idea for later (not built, not tested)
Each person uses their own coding assistant. One background worker keeps a `PROGRESS.md` per project up to date
from commits and tickets. Anyone with access to the project can ask "where are we?" when a teammate is absent.
- Keep it **outside LOCALMIND** if the assistant uses a hosted model: LOCALMIND allows local models only.
- The worker reads code and tickets. It only suggests changes to the notes; a person approves them.
- When sources disagree: show both, with dates. Newest is a hint, not proof.
- Try a simple scheduled script first. Use Hermes only if the script is not enough.

## 8. My finding: we do not need Hermes
- In LOCALMIND, our own engine does the job, with fixed steps and better results in our test.
- For a team that already has a coding assistant, the only job left for Hermes was "update the progress note".
  That is the same steps every time, so a small scheduled script is enough.
- It would add one more big system to update, watch and secure, for one small job.
- I would look at it again for one person who wants an always-on assistant on their own model.

## 9. Interview answers
**Why did you not use Hermes as the centre?** It is a personal agent with one owner. A company needs permissions per
person and the same safe steps every time. Our engine also did better in our test with a small local model.

**What did you learn from it?** When the model picks the steps, a small model can skip searching and still sound sure.
So the important steps (search, access check) belong in code.

**Is your test proof that Hermes is bad?** No. One small model, instructions we wrote, one run. It shows that this
combination does not work.

**Login or permission?** Login = who are you. Permission = what may you see. A company needs both.
