# the grant contract: a grant names capabilities once, and each backend's owner writes each kind its own way
import pytest

from test_harness import AGENTS, configured, harness  # noqa: F401

pytestmark = pytest.mark.unit

READ = {"description": "read the project's files", "capabilities": [{"files": ".", "write": False}]}
WRITE = {"description": "write the project's files", "capabilities": [{"files": ".", "write": True}]}
MAKE = {"description": "run make", "instructions": "Run make.", "capabilities": [{"commands": ["make"]}]}
GIT = {"description": "read git", "capabilities": [{"mcp": "git", "tools": ["git_status", "git_diff"]}]}
SKILLS = {"description": "use skills", "capabilities": [{"skills": "project"}]}
# every mcp server is told the bot and job its agent runs for, filled in by the shell
WHO = '"headers":{"X-Tkt-Bot":"$TKT_BOT","X-Tkt-Job":"$TKT_JOB"}'
WEB = {"description": "read the web", "capabilities": [{"web": True}]}
GRANTS = {
    "project": {"grants": {"project/read": READ, "project/write": WRITE, "project/automation": MAKE}},
    "mcp": {"grants": {"mcp/git/read-only": GIT, "mcp/skills": SKILLS}},
    "harness": {"grants": {"harness/web": WEB}},
}
CLAUDE = {"cmd": "claude -p {prompt} --model {model} {grants}"}
OPUS = {
    "backend": "cli",
    "template": "anthropic/claude",
    "model": "opus",
    "grants": ["project/read", "mcp/git/read-only"],
}
QWEN = {"backend": "llama", "model": "qwen3", "grants": ["project/read", "project/automation", "mcp/skills"]}
OPERATORS = [";", "&", "|", ">", "<", "`", "$(", "\n"]


@pytest.fixture
def granting(configured, monkeypatch):  # noqa: F811
    """Sets the config for one test: each plugin's grants, a claude template under each plugin named to own one, and
    the gateway at one address."""
    import libtkt
    from libtkt import mcp

    def put(agents=None, grants=GRANTS, owners=("anthropic",)):
        configured(agents=agents or {"opus": OPUS, "qwen": QWEN})
        merged = dict(libtkt._config)
        plugins = dict(merged["plugins"])
        for name, own in grants.items():
            plugins[name] = dict(plugins.get(name) or {}, **own)
        for owner in owners:
            plugins[owner] = dict(plugins.get(owner) or {}, templates={"%s/claude" % owner: CLAUDE})
        monkeypatch.setattr(libtkt, "_config", dict(merged, plugins=plugins))

    monkeypatch.setattr(mcp.Mcp, "gateway", "http://hub/mcp")
    put()
    return put


@pytest.fixture
def made(harness, granting):  # noqa: F811
    """Capabilities from their config forms, as harness hands them to a backend's owner: an mcp one with its address
    and its tools named as the gateway names them."""
    return lambda *specs: [harness.Capability.of(s).resolved() for s in specs]


class TestCapability:
    @pytest.mark.parametrize(
        "spec, kind",
        [
            ({"files": ".", "write": True}, "files"),
            ({"commands": ["make"]}, "commands"),
            ({"mcp": "git", "tools": ["git_status"]}, "mcp"),
            ({"web": True}, "web"),
            ({"skills": "project"}, "skills"),
        ],
    )
    def test_it_is_one_of_five_kinds(self, harness, spec, kind):  # noqa: F811
        assert harness.Capability.of(spec).kind == kind

    @pytest.mark.parametrize(
        "spec", [{}, {"claude": ["Read"]}, {"files": ".", "commands": ["make"]}, {"files": ".", "words": ["Read"]}]
    )
    def test_any_other_form_is_refused(self, harness, spec):  # noqa: F811
        with pytest.raises(harness.Grant.Exception, match="a capability is one of files, commands, mcp, web, skills"):
            harness.Capability.of(spec)

    def test_files_are_read_only_unless_they_say(self, harness):  # noqa: F811
        assert harness.Capability.of({"files": "."}).write is False

    def test_an_mcp_one_resolves_to_its_address_and_the_gateways_tool_names(self, made):
        (git,) = made({"mcp": "git", "tools": ["git_status"]})
        assert (git.mcp, git.url, git.tools) == ("git", "http://hub/mcp/groups/git/mcp", ["git__git_status"])

    def test_a_star_is_the_whole_gateway(self, made):
        (whole,) = made({"mcp": "*"})
        assert (whole.mcp, whole.url) == ("tkt", "http://hub/mcp")


class TestGrant:
    def test_it_is_read_from_the_plugin_its_name_starts_with(self, harness, granting):  # noqa: F811
        grant = harness.Grant.named("project/automation")
        assert (grant.name, grant.description, grant.instructions) == ("project/automation", "run make", "Run make.")
        assert [c.kind for c in grant.capabilities] == ["commands"]

    def test_a_name_no_plugin_defines_is_refused(self, harness, granting):  # noqa: F811
        with pytest.raises(harness.Grant.Exception, match="no grant 'project/nope': the project plugin defines none"):
            harness.Grant.named("project/nope")

    def test_every_grant_is_listed_by_name(self, harness, granting):  # noqa: F811
        assert set(harness.Grant.all()) == {name for own in GRANTS.values() for name in own["grants"]}

    def test_one_defined_by_another_plugin_than_its_name_says_is_refused(self, harness, granting):  # noqa: F811
        granting(grants=dict(GRANTS, project={"grants": {"mcp/stray": READ}}))
        with pytest.raises(harness.Grant.Exception, match="'mcp/stray' is defined by the project plugin"):
            harness.Grant.all()


class TestAgentGrants:
    def test_an_agent_lists_the_grants_it_may_be_given(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").grants == ["project/read", "mcp/git/read-only"]

    @pytest.mark.parametrize("grants", [{"project/read": ["Read"]}, "project/read", [1]])
    def test_any_other_form_is_refused(self, harness, grants):  # noqa: F811
        with pytest.raises(harness.Agent.Exception, match="an agent's grants are a list of grant names"):
            harness.Agent.of(dict(OPUS, grants=grants))

    def test_it_is_able_to_grant_only_what_it_lists(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").able(["project/read", "project/write"]) == ["project/read"]

    def test_a_grant_it_does_not_list_is_refused(self, harness, granting):  # noqa: F811
        with pytest.raises(
            harness.Agent.Exception, match="agent opus cannot grant 'project/automation': its grants do not list it"
        ):
            harness.Agent.named("opus").compile(["project/automation"])

    def test_a_grant_no_plugin_defines_is_refused(self, harness, granting):  # noqa: F811
        granting(agents={"opus": dict(OPUS, grants=["project/nope"])})
        with pytest.raises(harness.Grant.Exception, match="no grant 'project/nope'"):
            harness.Agent.named("opus").compile(["project/nope"])

    def test_no_needs_compile_to_nothing(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").compile([]) == []


class TestTemplateCompile:
    """A cli agent's grants are written by the plugin its template's name starts with, which defines the template."""

    def test_a_template_is_read_from_the_plugin_its_name_starts_with(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").template == "anthropic/claude"
        assert harness.Agent.named("opus").cmd == CLAUDE["cmd"]

    @pytest.mark.parametrize("name", ["claude", "anthropic/nope", "nowhere/claude"])
    def test_a_template_its_plugin_does_not_define_is_refused(self, harness, granting, name):  # noqa: F811
        with pytest.raises(harness.Agent.Exception, match="no command template %r" % name):
            harness.Agent.of(dict(OPUS, template=name), "a")

    def test_its_needs_compile_to_the_template_owners_words(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").compile(["project/read"]) == ["--allowedTools", "Read", "Grep", "Glob"]

    def test_the_words_fill_its_command(self, harness, granting):  # noqa: F811
        got = harness.Agent.named("opus").granted(["project/read"])
        assert got == "claude -p {prompt} --model opus --allowedTools Read Grep Glob"

    def test_no_needs_leave_its_command_with_no_words(self, harness, granting):  # noqa: F811
        assert harness.Agent.named("opus").granted([]) == "claude -p {prompt} --model opus "

    def test_several_grants_compile_together_names_before_flags(self, harness, granting):  # noqa: F811
        got = harness.Agent.named("opus").compile(["mcp/git/read-only", "project/read"])
        flag = '--mcp-config={"mcpServers":{"git":{"type":"http","url":"http://hub/mcp/groups/git/mcp",%s}}}' % WHO
        names = ["mcp__git__git__git_status", "mcp__git__git__git_diff", "Read", "Grep", "Glob"]
        assert got == ["--allowedTools"] + names + [flag]

    def test_a_command_named_with_a_bang_is_disallowed(self):
        from libtkt import anthropic, harness

        shell = harness.Capability.of({"commands": ["*", "!git"]})
        assert anthropic.compile([shell]) == ["--allowedTools", "Bash", "--disallowedTools", "Bash(git:*)"]

    def test_a_cmd_that_names_no_template_can_be_granted_nothing(self, harness, granting):  # noqa: F811
        granting(agents={"bare": {"backend": "cli", "cmd": "c {prompt} {grants}", "grants": ["project/read"]}})
        with pytest.raises(harness.Agent.Exception, match="its cmd names no template, so no plugin compiles it"):
            harness.Agent.named("bare").compile(["project/read"])

    def test_a_template_whose_owner_compiles_nothing_can_be_granted_nothing(self, harness, granting):  # noqa: F811
        granting(agents={"opus": dict(OPUS, template="nowhere/claude")}, owners=("nowhere",))
        with pytest.raises(harness.Agent.Exception, match="the nowhere plugin compiles no grants for its template"):
            harness.Agent.named("opus").compile(["project/read"])


class TestClaudeWords:
    """The anthropic plugin's last mile: each kind of capability as the claude command's words, the tools' names
    after its allowed tools flag and any other flags after those."""

    @pytest.fixture
    def words(self, made):
        from libtkt import anthropic

        def put(*specs):
            flag, *rest = anthropic.compile(made(*specs))
            assert flag == "--allowedTools"
            return rest

        return put

    def test_no_capabilities_are_no_words(self, made):
        from libtkt import anthropic

        assert anthropic.compile([]) == []

    def test_files_read(self, words):
        assert words({"files": "."}) == ["Read", "Grep", "Glob"]

    def test_files_written(self, words):
        assert words({"files": ".", "write": True}) == ["Read", "Grep", "Glob", "Edit", "Write"]

    def test_files_of_a_folder_below_the_project(self, words):
        at = "./.tkt/jobs/$TKT_JOB/**"
        assert words({"files": ".tkt/jobs/$TKT_JOB", "write": True}) == ["Read(%s)" % at, "Edit(%s)" % at]

    def test_commands(self, words):
        assert words({"commands": ["make", "tkt"]}) == ["Bash(make:*)", "Bash(tkt:*)"]

    def test_a_command_with_a_star_in_it_is_a_pattern(self, words):
        assert words({"commands": ["git -C * log *"]}) == ["Bash(git -C * log *)"]

    def test_any_command(self, words):
        assert words({"commands": ["*"]}) == ["Bash"]

    def test_an_mcp_servers_tools(self, words):
        flag = '--mcp-config={"mcpServers":{"git":{"type":"http","url":"http://hub/mcp/groups/git/mcp",%s}}}' % WHO
        assert words({"mcp": "git", "tools": ["git_status"]}) == ["mcp__git__git__git_status", flag]

    def test_an_mcp_server_whole(self, words):
        assert words({"mcp": "git"})[0] == "mcp__git"

    def test_every_mcp_server_goes_in_one_config(self, words):
        *names, flag = words({"mcp": "git"}, {"mcp": "*"})
        assert names == ["mcp__git", "mcp__tkt"] and flag.count("--mcp-config") == 1 and '"tkt"' in flag

    def test_web(self, words):
        assert words({"web": True}) == ["WebFetch", "WebSearch"]

    def test_the_projects_skills(self, words):
        assert words({"skills": "project"}) == ["Skill", "--setting-sources=project"]

    def test_a_folders_skills(self, words):
        assert words({"skills": "{plugin}"}) == ["Skill", "--plugin-dir={plugin}"]

    def test_a_word_two_capabilities_give_is_said_once(self, words):
        assert words({"files": "."}, {"files": ".", "write": True}) == ["Read", "Grep", "Glob", "Edit", "Write"]


class TestPydanticForms:
    """Harness's own compile, for a model pydantic-ai runs: each kind as that library's capabilities."""

    @pytest.fixture
    def forms(self, harness, made, tmp_path):  # noqa: F811
        return lambda *specs: harness.grant.pydantic(made(*specs), str(tmp_path))

    def test_files_read(self, forms, tmp_path):
        root = str(tmp_path)
        assert forms({"files": "."}) == [
            {"class": "LocalWorkspace", "working_dir": root, "read_only": True},
            {"class": "pydantic_ai_harness.FileSystem", "root_dir": root, "read_only": True},
        ]

    def test_files_written(self, forms):
        assert [f["read_only"] for f in forms({"files": ".", "write": True})] == [False, False]

    def test_commands(self, forms, tmp_path):
        shell = {
            "class": "pydantic_ai_harness.Shell",
            "allowed_commands": ["make"],
            "denied_operators": OPERATORS,
            "default_timeout": 600,
        }
        workspace = {"class": "LocalWorkspace", "working_dir": str(tmp_path), "read_only": False}
        assert forms({"commands": ["make"]}) == [workspace, shell]

    def test_an_mcp_server(self, forms):
        assert forms({"mcp": "git"}) == [
            {"class": "MCP", "url": "http://hub/mcp/groups/git/mcp", "local": True, "id": "git"}
        ]

    def test_web(self, forms):
        assert forms({"web": True}) == [{"class": "WebFetch", "local": True}]

    def test_a_kind_it_cannot_write_is_refused(self, harness, forms):  # noqa: F811
        with pytest.raises(harness.Grant.Exception, match="pydantic-ai cannot grant skills"):
            forms({"skills": "project"})

    def test_an_inference_agents_needs_compile_to_them(self, harness, granting, monkeypatch, tmp_path):  # noqa: F811
        monkeypatch.setenv("TKT_DB", str(tmp_path / ".tkt.fossil"))
        got = harness.Agent.named("qwen").compile(["project/read"])
        assert [f["class"] for f in got] == ["LocalWorkspace", "pydantic_ai_harness.FileSystem"]

    def test_an_inference_agent_refuses_a_kind_it_cannot_write(self, harness, granting):  # noqa: F811
        with pytest.raises(harness.Grant.Exception, match="pydantic-ai cannot grant skills"):
            harness.Agent.named("qwen").compile(["mcp/skills"])
