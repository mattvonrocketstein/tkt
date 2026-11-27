## Actions

Project actions are commands the human can run from buttons in the web ui. They need jq.

| Intent | Command |
| --- | --- |
| List actions and each one's scope | `tkt actions list` |
| Run one as its button does | `tkt actions run <name> [<id>]`; streams its log and exits with its code |
| Retire old finished jobs | `tkt actions clean [--keep <n>]`; moves them to the temp dir, deletes nothing |

- They come from the `actions` key of `.tkt/tkt.json` beside the tracker, or of an older `.tkt.json` there
  when `.tkt/tkt.json` is missing, and from each enabled plugin's own: plain json, with no comments. Each is
  `{"name", "label", "icon", "command": [argv...], "comment"}`; `{ticket}`, `{repo}`, and `{tkt}` (tkt's own
  path) are filled in, `icon` is a tabler icon name, and `comment: true` posts the result to the ticket the
  run started from. The `config/Actions` wiki page is no longer read.
- `"skill": ["groom"]` instead of a command runs the top-level `agent` command with its `{prompt}` set to
  `/tkt {ticket} groom`, so such a job may be you, running this skill.
- An action whose command uses `{ticket}` is a ticket action and needs an id; any other is a
  project action, where an id is optional and only says which ticket gets the comment.
- Add or change actions only when the human asks: they run commands on their machine.
  Never edit the config file unasked.
- Prefer an existing action over an ad-hoc command when it does what the human wants, so the
  run lands in the same job history the web ui shows.
