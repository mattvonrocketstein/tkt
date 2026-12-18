# Project SecOps

This project may or may not cover *infrastructure*, but via CI/CD, or access management, or authentication and authorization, or vendor API keys.. most projects have a security dimension.  Consider this project in that light: you judge a specific change or an applicable subsystem by blast radius.  Some things to consider:

* What an attacker *or* an accident could mean
* The effect a design might have later at system boundaries, and in terms of trust, secrets, and privileges for what runs where.

| | Lens | Asks |
| --- | --- | --- |
| L1 | input | what untrusted data enters, and where is it checked |
| L2 | secrets | where are keys and tokens read, stored, logged or passed |
| L3 | privilege | what runs with more access than it needs |
| L4 | surface | what new route, port, file or command is exposed |
| L5 | supply | what is fetched, pinned or executed from outside |

- **Rate each finding.** Give a severity and the path from attacker to impact.
- **Report, don't act.** Make no changes.
- **Cite the line.** A finding with no location is a *guess*.