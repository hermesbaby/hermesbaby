"""Normalize where each document's toctree appears in the rendered page."""

from typing import List

from docutils import nodes
from sphinx.addnodes import toctree as toctree_node
from sphinx.transforms import SphinxTransform


def _movable_node(node: nodes.Node) -> nodes.Node:
    parent = node.parent
    if isinstance(parent, nodes.compound) and "toctree-wrapper" in parent.get(
        "classes", []
    ):
        return parent
    return node


class NormalizeToctreePlacement(SphinxTransform):
    """Move toctrees to immediately before the first top-level section."""

    default_priority = 200

    def apply(self, **kwargs) -> None:
        doctree = self.document
        seen = set()
        nodes_to_move: List[nodes.Node] = []
        for node in doctree.findall(toctree_node):
            movable = _movable_node(node)
            if id(movable) not in seen:
                seen.add(id(movable))
                nodes_to_move.append(movable)

        if not nodes_to_move:
            return

        root_section = next(
            (child for child in doctree.children if isinstance(child, nodes.section)),
            None,
        )
        container = root_section if root_section is not None else doctree
        for node in nodes_to_move:
            node.parent.remove(node)

        insert_index = next(
            (
                index
                for index, child in enumerate(container.children)
                if isinstance(child, nodes.section)
            ),
            len(container.children),
        )
        for offset, node in enumerate(nodes_to_move):
            container.insert(insert_index + offset, node)
