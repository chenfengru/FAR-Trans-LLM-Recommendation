# FKN Final Project Feedback - Team 2

Chen Fengru and Xia Yuqi

Draft feedback, not a grade or a defence decision.

## C1 - Make the negative comparison the main result

**Keep:** The feature-only experiment holds the ordered candidate list and numerical inputs fixed. It directly tests whether replacing the deterministic scoring rule with the LLM improves purchase ranking in that setup. It did not. Lead with that result rather than making the paper depend on an improved pipeline that has not yet been tested.

**Revise:** Present the April alias experiment as a separate robustness finding. Changing aliases while leaving the rows fixed shows that the output can depend on how identifiers are assigned. It does not measure row-position bias, and it does not explain why the later ranking result was worse. Likewise, higher candidate recall in the historical retrieval runs does not establish an LLM ranking gain.

**If you pursue the robustness claim:** On development data, compare original versus permuted aliases with row order fixed, then original versus permuted row order with the alias-to-asset mapping fixed. Keep candidate assets, features, and generation settings the same. Decode outputs back to asset IDs before comparing lists. The completed negative ranking comparison can stand without this additional experiment.

## C2 - Use the duplicate-alias case to show what was actually served

The report already identifies a concrete failure: the response finished and listed ten allowed aliases, but only nine were distinct. Show the repeated alias, the parser decision, and the fallback list the evaluator actually scored. This is an invalid ranking response, not an inference crash. Keep the completed run, the proposed robustness experiment, and the historical results not independently replayed clearly labeled.

In Credit, point to one completed artifact for each member: Chen's inference or failure analysis and Xia's independent scoring or source check. For the final run, link the exact commit, settings, command, prediction file, and evaluator output.

Use the new FKN cohort for your final evaluation once it is released.
