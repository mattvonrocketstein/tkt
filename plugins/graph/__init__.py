"""The graph json this plugin's page draws, the contract of OpenWiki's graph: Graph, Node and Edge are its WikiGraph,
WikiNode and WikiEdge, field for field. Whoever makes a graph builds it with these; the page reads it by url."""

import dataclasses

from libtkt.util import now


@dataclasses.dataclass
class Edge:
    """A directed link from the node source to the node target, and what joins them where the maker says; written
    only when given, so a graph without relations is OpenWiki's as it was."""

    source: str
    target: str
    relation: str = ""

    def json(self) -> dict:
        return {k: v for k, v in dataclasses.asdict(self).items() if v or k != "relation"}


@dataclasses.dataclass
class Node:
    """One node: a stable id, its display title, the type that colors it, a one-line description, tags for search,
    a markdown body for the reader, and the size that scales its radius, the body's length unless given."""

    id: str
    title: str
    type: str
    description: str = ""
    tags: list = dataclasses.field(default_factory=list)
    body: str = ""
    size: int = None
    # the microscope's records of where its graph's center meets it, as they are stored; written only when given
    points: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Graph:
    """The whole graph: its root's name, when it was made, and its nodes and edges. Its types, and each node's links
    and backlinks, follow from those when it is written."""

    root: str
    nodes: list = dataclasses.field(default_factory=list)
    edges: list = dataclasses.field(default_factory=list)
    generatedAt: str = ""

    def json(self) -> dict:
        """The graph as the visualizer reads it: types sorted, links and backlinks from the edges in their order."""
        links, backlinks = {n.id: [] for n in self.nodes}, {n.id: [] for n in self.nodes}
        for e in self.edges:
            links[e.source].append(e.target)
            backlinks[e.target].append(e.source)
        return {
            "root": self.root,
            "generatedAt": self.generatedAt or now(),
            "types": sorted({n.type for n in self.nodes}),
            "nodes": [
                {
                    k: v
                    for k, v in dict(
                        dataclasses.asdict(n),
                        tags=list(n.tags),
                        size=len(n.body) if n.size is None else n.size,
                        links=links[n.id],
                        backlinks=backlinks[n.id],
                    ).items()
                    if v or k != "points"
                }
                for n in self.nodes
            ],
            "edges": [e.json() for e in self.edges],
        }

    @classmethod
    def load(cls, doc: dict) -> "Graph":
        """A graph from its json; its types, links and backlinks are left to be made again."""
        fields = {f.name for f in dataclasses.fields(Node)}
        return cls(
            doc["root"],
            [Node(**{k: v for k, v in n.items() if k in fields}) for n in doc["nodes"]],
            [Edge(e["source"], e["target"], e.get("relation", "")) for e in doc["edges"]],
            doc.get("generatedAt", ""),
        )
