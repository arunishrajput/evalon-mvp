# EVALON — Demo Runbook

The build is half the score. This is the other half.

---

## 1. Pre-demo checklist

**The night before (or T-2h if there is no night before)**
- [ ] `git tag v1.0-demo` pushed. Working tree clean.
- [ ] Full cold run from a fresh clone: `make up && make migrate && make seed` — timed. Five services, not seven; Ollama is a host process.
- [ ] Both models pulled and warm. `make model-status` green.
- [ ] Demo repos cloned once already so DNS and GitHub are warm.
- [ ] Screenshots saved — insurance if anything dies mid-demo.
- [ ] `LLM_PROVIDER=ollama` confirmed. Not `fake`. Check twice.

**T-15 minutes**
- [ ] Services up, one submission already evaluated so the dashboard isn't empty.
- [ ] Model warm — run one throwaway generation so the first live one isn't a cold load.
- [ ] Browser: two tabs (participant, admin), zoom 110%, bookmarks bar hidden, notifications off.
- [ ] Terminal ready with the degradation drill command, **not** yet run.
- [ ] Phone hotspot ready if venue wifi is unreliable.
- [ ] Laptop plugged in. Thermal throttling on battery will visibly slow inference.

---

## 2. The pitch — 45 seconds, before you touch anything

> A judge at a 200-team hackathon gets about four minutes per project. In four minutes you can't clone a repo, read the architecture, or check whether the tests exist. So judging collapses onto pitch quality. And participants get one number back — no idea what they did well, no idea what to fix.
>
> Evalon reads every submission the way a senior engineer would, and shows its working.
>
> The rule we built everything around: **every score has to trace back to evidence in the repository.** Not "good code quality, 8 out of 10" — *"12 functions exceed cyclomatic complexity 10, zero docstring coverage in core modules."* The AI never invents a number. Static analysis measures, the AI explains, and you can check both.

Then start the demo. Don't explain the architecture yet — show it working first, explain when they ask.

---

## 3. The demo — three acts, under 4 minutes

### Act 1 — Submit and watch *(90s)*

Participant tab. Paste a pre-vetted repo URL. Submit.

Land on the evaluation page. The progress stream is running. **Narrate over it:**

> It's cloning shallow, running static analysis — radon for complexity, docstring coverage, structural checks — and now three AI agents are running. Sequentially, under a single lock, because loading a 7-billion-parameter model twice on a laptop just OOMs. That constraint drove most of the architecture.

Point at the model queue indicator in the corner while the agents run. That's the hardest engineering in the project and it's the only place it's visible.

### Act 2 — The evidence *(90s)*

Score resolves. Radar draws.

> Two overlays — this submission against the field average, so you see immediately where you're strong.

**Hover a criterion axis. The popover opens.**

> This is the whole product. Every score is bound to the two findings that produced it. Not a summary — specific, measured, checkable against the repo. Scroll down and every one has a file reference.

Scroll to "How You Compare." Switch to the admin tab: live dashboard, histogram, tech stack frequency, top 5.

> The organizer sees the whole field in one view, updating live over SSE.

### Act 3 — The kill shot *(45s)*

This is the part they'll remember. **Say what you're about to do before you do it.**

> One more thing. Every AI system demo you'll see today assumes the model works. Let me break ours on purpose.

Terminal, in view:

```bash
# stop the model host mid-evaluation
pkill ollama
```

Submit again from the participant tab.

> The agents can't reach the model, so they abstain. They don't crash — they hand back to the deterministic scorer, which computes from the static analysis it already has, using a published formula that's in our architecture doc. You get a real score, in amber, with the evidence still attached, and an honest banner saying the AI layer was unavailable.

The evaluation completes. Amber banner. Abstained badges. A real number.

> Partial results beat no results. This is designed degradation, not a lucky catch — there's a resilience wrapper on every agent node and a test that asserts no exception can escape one.

Restart Ollama. Done.

**Rehearse Act 3 at least three times.** If it doesn't work reliably, cut it entirely and end on Act 2 — a failed kill shot is worse than no kill shot.

---

## 4. Judge questions — answers ready

**"How do you know the scores are right?"**
> We don't claim they're right. We claim they're **consistent, transparent, and auditable** — three things four-minute human judging isn't. Every number traces to a measurement you can re-run yourself. And Evalon is decision support for judges, not a replacement.

**"Can't the AI just hallucinate findings?"**
> Structurally, mostly no. The AI never produces the numbers — static analysis does, and the AI interprets them. Every prompt says to describe only what's directly observable in the provided material. And when it returns something unparseable we retry once, then abstain and fall back to the deterministic scorer.

**"What if someone submits malicious code?"**
> We never execute anything. No install, no build, no scripts. Repos are read as text, cloned shallow into a per-submission directory, with every path resolved and containment-checked before any read.

**"Why local models instead of GPT-4?"**
> Cost at scale, data control — organizers may not want submissions leaving their infrastructure — and it forced better engineering. The resource constraint is why the whole system has a proper degradation story. ADR-006 has the full reasoning including what it cost us.

**"Why sequential agents? Isn't that slow?"**
> Barely. Inference dominates every branch, so parallelism buys little. And parallel branches mean concurrent model loads, which means OOM on the hardware people actually have. ADR-006.

**"What would you build next?"**
> Everything's in FUTURE_SCOPE.md with the reason it was cut. Top three: private repo support via OAuth, a security agent with full Semgrep and Trivy, and a proper multi-tenant deployment. *(Then name the specific things you cut this weekend — showing you know what you deferred and why reads better than pretending nothing was cut.)*

**"How long did this take?"**
> Name the hours honestly and mention what the architecture would need to go to production. Nobody believes "we built all this in 30 hours" without a caveat, and offering the caveat yourself is more credible than being asked for it.

---

## 5. Failure drills — rehearse these

| It breaks | Do this |
|---|---|
| Ollama dies for real | Perfect — pivot to Act 3 early. It's the same demo. |
| Evaluation takes too long | Switch to a pre-seeded completed submission and say so: "this one's already evaluated, let me show you the report." |
| Clone fails on wifi | Have a second, smaller repo ready. Don't retry the same one live. |
| Frontend crashes | Refresh once. Then screenshots. Keep talking — the story survives without the screen. |
| Whole machine dies | Screenshots and the architecture doc. You can still explain the design well. |
| A judge finds a real bug | "Good catch — that's genuinely a bug." Then move on. Do not debug live. Ever. |

**The rule that saves you:** if something breaks, name it in one sentence and keep moving. Judges forgive breakage; they do not forgive four minutes of silent tabbing between terminals.

---

## 6. If you're asked to leave it running

Set `LLM_PROVIDER=ollama`, seed with `--with-evaluations` so nothing looks empty, and leave the dashboard on the admin view. Put the repo URL and the README on screen behind it. The README's first line is the thesis — let it do the talking while you're not there.
