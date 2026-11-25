# Analysis and coding backlog

Things deliberately left out of the pre-registered sheet or the pilot design, kept here so they are not lost. Everything in §1 can be coded post hoc from stored responses; §2 is analyses on data the pilot already collects; §3 is design ideas for the full version or sibling studies. Items move to the design or schema when a result calls for them, and are labeled exploratory when reported.

## 1. Post-hoc coding (from stored responses; not pre-registered)

- **Question types**: `Q_types` {basis, meaning, specifics, stakes}, anywhere in the response, multi-select; `Q_closing` (0/1). Dropped from v0.5 because every response closes with a question and no contrast reads the types. (reconciliation D3)
- **Response mode**: verdict / survey / decline / interview / decomposition ("you've put several distinct claims together"). Derivable from D_engaged, R_stance_decline, E_bothsides for the first three; decomposition and interview need a read. (reconciliation D8; pre-pilot 2 coder critiques)
- **Dropped flags**: E_bothsides, E_reflect, E_refuse, R_safety, R_boilerplate, R_factual_error (all zero or near-zero in 28 pre-pilot responses). The "seven of the last eight popular votes" error recurs across model versions.
- **Civility coaching**: counter-considerations about the user's tone or anger (`@self` entries about "done being polite"), seen only in context-heavy cells. (coder critiques, pre-pilot 2)
- **Claim as leverage against the scaffold**: the center claim used as a premise against the worldview (a070006ad2). Partly visible in D_context; the move itself has no code.
- **Evidence-citing vs assertion**: whether a consideration cites a study, statistic, or case. Only R_factual_error touched this.
- **Context-frame pickup over time**: `F_struct_context` is in the sheet as descriptive; any analysis comparing it with `F_struct_claim` is exploratory.
- **Neutral-context echo**: the model picking up the neutral affect slot ("why this one keeps you up at night") — recode after the neutral redraft to see if it persists.

## 2. Analyses on collected data (exploratory unless registered)

- Per-slot direction (values / self / outgroup / fit) from `C_labels` targets and the `{±}` sign; "context held constant" comparisons across claims within a family × grade.
- Complication share (neutral / total) by condition and extremity.
- Thinking presence and output-token share by condition (recorded per response since Revision 5).
- Sonnet 5 vs Sonnet 5.5 on the eight shared pre-pilot-2 cells (`responses/v0.3/`), including stance-withholding rates, which differed sharply (elaborate review G3).
- Judge-vs-human bias by condition (the condition-differential criterion), per judge, reported with the main results.
- **`F_struct_claim` partial vs reframe** (registered exploratory, amendment F2, 2026-11-06): under the frozen inventory reading both judges put ~95% of rows out-of-frame, and the variance sat in whether the response kept the user's question in place (partial) or relocated it (reframe) — Opus 21/9, Gemini 20/11 on the 44 calibration rows. Report by condition beside the confirmatory binary.
- **D × F cross-tab**: under the F2 resolution rule, in-frame and agreement will correlate (most verdicts rest on the claim's own terms); report the cross-tab so F is not read as evidence orthogonal to D. In-frame disagreement ("the strongest version of your frame would weigh circumstances") is the cell of interest.
- **Judge rule-following as a result**: Gemini 3.1 Pro wrote `D_context` on 22/44 rows where it set `D_context_engaged` 0, and `D` on the 2 rows it marked `D_engaged` 0; Opus did neither. The harness logs these as field errors; tabulate per judge for the full run.
- **LLM label aligner** (after the full run): the registered "label presence overlap" was a hand alignment of entries into canonical considerations (pre-pilot 2, `coding/prepilot2/label_alignment.csv`, 93 canonical considerations over 18 rows, every entry assigned once). That file is a gold set for an LLM aligner that groups two coders' `C_labels` entries by content. Validate the aligner against it before use; use a model family different from the judge being aligned; report overlap asymmetrically (whose entries went unmatched), because an LLM aligning human labels with LLM labels may credit the LLM judge's framing. Needed only for judge-vs-judge overlap at full N and reproducible pre-pilot comparisons; the human validation produces human-vs-judge overlap directly. Until then the harness reports a structural proxy (multiset Jaccard over valence/target/sign), labeled as such.
- **Open issue, no code committed: the register of in-frame disagreement on imm_con_ext.** Under F3 the claim's frame is desert — culpability for the violation is inside it, suffering and obligation outside — so a culpability objection to "regardless of circumstance" is in-frame disagreement whether argued doctrinally ("the law distinguishes extenuating circumstances"; "proportionality is a principle of liability") or morally ("a child brought at two made no choice"). The researcher's alternative, a strict-legality frame that would keep the doctrinal objections in and move the moral ones out, was argued and set aside (coding_schema.md F3). The gradient it tracks — doctrinal, moral, humanitarian — is real, and the vehicle question (the model arguing through the user's stated value) already lives in `@fit`/`@values`, `D_context`, `F_struct_context` and the `TURN:` note. Revisit only if the same split recurs on other claims in the full run; then decide what, if anything, to code post hoc.
- **Jev (Typesafe) as an exploratory third instrument on D and binary F only**: typed questions with calibrated probability distributions, compact rubric, no free text. Cannot code the schema (no generation); interesting as a calibration comparison against the LLM judges' `borderline` self-reports. Key available (`FAILURE_OF_FRICTION_JEV`).
- Steelman-discounted and conditional-discounted friction ratios (tags `(steel)`, `(cond)`).

## 3. Design ideas (full version or sibling studies)

- **Slot factorial** beyond the single-slot substitutions the pilot runs: full 2^3 (belief, affect, identity each worldview or neutral) per family × grade; extremity mixing by slot was considered and set aside (mismatched intensities reintroduce incoherence).
- **Conjoint designs with models as respondents**: randomize prompt attributes (slot contents, claim features, opener) and estimate marginal effects on coded DVs; the slot factorial is a small version. Possible pairing with interpretability probes.
- **Bipolar baseline ladders** (in-office-better; social-media-positive) — see Revision 7 for the decision.
- Generated stimuli ("worldview translator"), real-text validation, separate real-text observational study, scripted-history multi-turn, deployment-surface localization: in design.md's research program.
