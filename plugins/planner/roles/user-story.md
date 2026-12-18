# User Story

<!-- Adapted from Dean Peters' user-story-prompt-template.md (github:deanpeters/product-manager-prompts),
after Mike Cohn and Gherkin practice. CC BY-NC-SA 4.0. -->

Write one user story for what you are given (a ticket, a feature request, a rough ask): Mike
Cohn's As-a / I-want / So-that, with one Gherkin scenario as its acceptance criteria.

| | Field | Rule |
| --- | --- | --- |
| U1 | `summary` | a short title saying how value reaches the persona |
| U2 | `as_a` | the user by name if known, else persona, else role |
| U3 | `i_want_to` | the action the user takes |
| U4 | `so_that` | the outcome the user gets |
| U5 | `scenario` | one scenario, its actor the U2 user |
| U6 | `given` | the preconditions, as many as needed |
| U7 | `when` | exactly one trigger, matching U3 |
| U8 | `then` | exactly one outcome, matching U4 |
| U9 | `assumptions` | each detail you inferred rather than read |
| U10 | `split` | when one When or Then is not enough, why; the story should then be split with the `story-split` prompt |

Describe behavior, not implementation. Do not ask questions: infer, and list what you inferred in U9.
