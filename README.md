# tkt

`tkt` is an alternative front-end to [fossil](https://fossil-scm.org/): an opinionated, local-first tracker for bugs, kanban, project docs and project actions, made for agents as well as humans.

<p align="center"><a href="https://mattvonrocketstein.github.io/tkt/gallery/"><img src="docs/img/shots/dboard-dark.png" width="80%" alt="The default dashboard"></a></p>

**Documentation: <https://mattvonrocketstein.github.io/tkt/>**

|                                                                   |                                                |
| ----------------------------------------------------------------- | ---------------------------------------------- |
| [Why](https://mattvonrocketstein.github.io/tkt/but-why/)          | what it adds to fossil                         |
| [Distributions](https://mattvonrocketstein.github.io/tkt/distro/) | slim, omnibus, containers and compose          |
| [Config](https://mattvonrocketstein.github.io/tkt/config/)        | where the tracker lives, environment variables |
| [Plugins](https://mattvonrocketstein.github.io/tkt/plugins/)      | the bundled plugins and writing your own       |
| [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/)      | screenshots and videos                         |
| [Dev](https://mattvonrocketstein.github.io/tkt/dev/)              | building and testing from a clone              |

## Install

The omnibus is one portable file with fossil, bash, jq and python inside; it needs nothing else on the host.

```bash
curl -fsSL -o ~/.local/bin/tkt \
  https://github.com/mattvonrocketstein/tkt/releases/latest/download/tkt
chmod +x ~/.local/bin/tkt
```

The slim distribution is the bare script, and needs fossil and bash on the host.

```bash
curl -fsSL -o ~/.local/bin/tkt \
  https://github.com/mattvonrocketstein/tkt/releases/latest/download/tkt-slim
chmod +x ~/.local/bin/tkt
```

From a clone, `make install` builds and installs the omnibus, and `make install.slim` installs the script.
