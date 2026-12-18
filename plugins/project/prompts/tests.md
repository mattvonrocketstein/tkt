# Project Testing

It's time to look at validation and verification.  Some things to think about are that:

* This project may or may not already have a test-suite: consult AGENTS.md and/or your relevant skills while you consider how to handle things. 
* There are many ways to write tests, but it's always best to be clear: Units?  Integration?  Smoke-testing? BDD?  TDD?  Mutation? Perf and profiling?
* Besides being clear about the testing *paradigm*, suites have other ways to slice by topics, tags, platforms, and so on.

If you're writing tests or running them, BE ORGANIZED.  State your clear intent.  Are you exercising a mechanism or a contract?  Do you need a mock?  Are you debugging?  If you're running tests, describe an ETA.

| | Lens | Asks |
| --- | --- | --- |
| L1 | intent | what behavior does each test pin, and is that stated |
| L2 | coverage | which behaviors have no test |
| L3 | targets | which suite, label or marker runs it |
| L4 | isolation | does it touch real state, the network or another test's leftovers |
| L5 | signal | would it fail for the right reason, and say why |

- **Tests pin behavior.** A test that only demos or documents is misplaced.
- **Name the missing case.** A gap is a concrete input and its expected result.
