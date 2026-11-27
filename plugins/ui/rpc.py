"""ui's json-rpc methods, which the jsonrpc plugin publishes as ui.<method>. Bare, it lists them."""

import json
import os
import re
import sys

from libtkt import tkt

HEX = re.compile(r"[0-9a-f]{4,64}")
# the fields a change that only comments sets
COMMENT_ONLY = {"icomment", "mimetype"}
# shunning is an administrator's, as it is on fossil's own shun page
CAPS = "as"


def hexid(p, name):
    """A param that is a ticket id or an artifact hash, or a prefix of one; ValueError for anything else."""
    value = str(p.get(name) or "").lower()
    if not HEX.fullmatch(value):
        raise ValueError("%s is not an id: %r" % (name, p.get(name)))
    return value


def rows(ticket, comment=""):
    """A ticket's comments, oldest first, each the hash of the change that added it, its time and who made it."""
    query = (
        "select b.uuid as hash, datetime(c.tkt_mtime) as time, coalesce(c.login,'') as who"
        " from ticketchng c join ticket t on t.tkt_id=c.tkt_id join blob b on b.rid=c.tkt_rid"
        " where t.tkt_uuid like '%s%%' and length(coalesce(c.icomment,''))>0 %s order by c.tkt_mtime"
    ) % (ticket, "and b.uuid like '%s%%'" % comment if comment else "")
    return json.loads(tkt("sql", "--json", query) or "[]")


def m_comments(p):
    """A ticket's comments, oldest first, as its page shows them: each the hash of the change that added it, its time
    and who made it."""
    return rows(hexid(p, "ticket"))


def m_shun(p):
    """Shun one comment of a ticket, by the hash of the change that added it: fossil forgets the change for good and
    refuses it from any sync. Refused for a change that set fields too, since those would go with it."""
    have = os.environ.get("FOSSIL_CAPABILITIES")
    if have is not None and not set(CAPS) & set(have):
        raise PermissionError("shunning needs one of the capabilities %s" % CAPS)
    ticket, comment = hexid(p, "ticket"), hexid(p, "comment")
    found = rows(ticket, comment)
    if len(found) != 1:
        raise LookupError("%s matches no single comment of ticket %s" % (comment, ticket))
    full = found[0]["hash"]
    fields = {line.split()[1].lstrip("+") for line in tkt("run", "artifact", full).splitlines() if line.startswith("J ")}
    if fields - COMMENT_ONLY:
        raise ValueError("that change also set %s, which would be undone with it" % ", ".join(sorted(fields - COMMENT_ONLY)))
    tkt(
        "run",
        "sql",
        "insert or ignore into shun(uuid, mtime, scom) values('%s', strftime('%%s','now'), 'comment shunned from ticket %s');"
        % (full, ticket),
    )
    tkt("run", "rebuild")
    return {"ticket": ticket, "comment": full, "shunned": True}


def m_urns(p):
    """The urn browser's kinds, ticket and each plugin's whose config sets urn_browser, each with its noun and whether
    it resolves; with kind, the ids of that kind this can list, each with a title. Src's folders are listed by ui's
    socket on the hub, not here."""
    from libtkt import config
    from libtkt.urn import Urn

    kind = str(p.get("kind") or "")
    if not kind:
        plugins = {n: c for n, c in (config("plugins") or {}).items() if isinstance(c, dict)}
        shown = {"ticket", "src"} | {c.get("kind") or n for n, c in plugins.items() if c.get("urn_browser")}
        return [{"kind": k, "noun": Urn(k, "x").noun, "resolves": Urn(k, "x").resolves} for k in sorted(shown)]
    query = LISTS.get(kind)
    return json.loads(tkt("sql", "--json", query) or "[]") if query else []


# the ids a kind lists in the urn browser, newest first
LISTS = {
    "ticket": "select substr(tkt_uuid,1,10) as id, coalesce(title,'') as title from ticket order by tkt_mtime desc limit 50",
    "wiki": "select substr(tagname,6) as id, '' as title from tag where tagname like 'wiki-%' order by tagid desc limit 50",
}


def m_resolve(p):
    """What a urn names, as its kind shows it, with the urn in its canonical form."""
    from libtkt.urn import Urn

    urn = Urn.parse(str(p.get("urn") or ""))
    return {"urn": str(urn), "text": urn.resolve()}


METHODS = {"comments": m_comments, "shun": m_shun, "urns": m_urns, "resolve": m_resolve}
READ = {"comments", "urns", "resolve"}
ID = {"type": "string", "description": "the ticket's id, or a prefix of it"}
PARAMS = {
    "comments": {"type": "object", "required": ["ticket"], "properties": {"ticket": ID}},
    "urns": {"type": "object", "properties": {"kind": {"type": "string", "description": "a kind, to list its ids"}}},
    "resolve": {"type": "object", "required": ["urn"], "properties": {"urn": {"type": "string", "description": "a urn in any of its forms"}}},
    "shun": {
        "type": "object",
        "required": ["ticket", "comment"],
        "properties": {
            "ticket": ID,
            "comment": {"type": "string", "description": "the hash of the change that added the comment"},
        },
    },
}


def main(args):
    if not args:
        print(json.dumps(sorted(METHODS)))
        return
    if args[0] == "--describe":
        print(
            json.dumps(
                [
                    {
                        "method": m,
                        "read": m in READ,
                        "bare": False,
                        "doc": " ".join((fn.__doc__ or "").split()),
                        "params": PARAMS[m],
                    }
                    for m, fn in sorted(METHODS.items())
                ]
            )
        )
        return
    fn = METHODS.get(args[0])
    if not fn:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(fn(params if isinstance(params, dict) else {})))
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


main(sys.argv[1:])
