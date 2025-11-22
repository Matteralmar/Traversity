import pygraphviz as pgv
from textwrap import wrap
from IPython.display import SVG, display
from typing import Dict, Any
import html

class ITRoadmapper:
    """
    Render a roadmap graph (nodes/edges JSON) to SVG using Graphviz (pygraphviz).

    Notes
    -----
    The expected input structure in `build_roadmap` is:

    - roadmap_json_data : dict with keys:
        - "meta": any metadata object (unused by renderer)
        - "nodes": list of nodes, each with:
            - "id": str (unique node identifier)
            - "label": str (display name)
            - "type": str ("role" or "skill")
            - "topics": list[str] (optional, only for skill nodes)
            - "tools": list[str] (optional, only for skill nodes)
        - "edges": list of edges, each with:
            - "source": str (node id)
            - "target": str (node id)
    """

    def __init__(self):
        pass

    def build_roadmap(
        self,
        roadmap_json_data: Dict[str, Any],
        roadmap_direction: str,
        edge_line_color: str,
        edge_line_width: float,
        edge_line_style: str,
        edge_arrow_size: float,
        node_shape: str,
        role_node_fill_color: str,
        role_node_border_color: str,
        skill_node_fill_color: str,
        skill_node_border_color: str,
        background_color: str,
        text_size: int,
        text_font: str,
        text_color: str,
        draw: bool,
        save_path: str | None
    ) -> dict:
        """
        Render the given roadmap JSON to an SVG and return both SVG and source data.

        Parameters
        ----------
        roadmap_json_data : dict
            Roadmap data with {"meta","nodes","edges"}; see class docstring.
        roadmap_direction : {'LR','RL','TB','BT'}
            Graph orientation (Left-to-Right, Right-to-Left, Top-to-Bottom, Bottom-to-Top).
        edge_line_color : str
            Edge color (e.g., '#000000').
        edge_line_width : float
            Edge stroke width (e.g., 1.5).
        edge_line_style : {'ortho','spline','line','polyline'}
            Edge routing style used by Graphviz.
        edge_arrow_size : float
            Arrowhead size (e.g., 0.5–1.5).
        node_shape : str
            Graphviz node shape (e.g., 'folder', 'box', 'ellipse').
        role_node_fill_color : str
            Fill color for nodes with type 'role'.
        role_node_border_color : str
            Border color for nodes with type 'role'.
        skill_node_fill_color : str
            Fill color for nodes with type 'skill'.
        skill_node_border_color : str
            Border color for nodes with type 'skill'.
        background_color : str
            Graph background color.
        text_size : int
            Base font size for node labels.
        text_font : str
            Font family for node text (e.g., 'Helvetica').
        text_color : str
            Font color for node text.
        draw : bool
            If True, display the SVG inline (e.g., in Jupyter) via `IPython.display`.
        save_path : str or None
            If provided, also write the SVG to this file path.
        
        Returns
        -------
        dict
            Dict with 2 keys:
            - "svg_str" : str
                SVG markup of the rendered graph.
            - "roadmap_json" : dict
                Source object roadmap_json_data.

        """
        def _html_label(node: Dict[str, Any]) -> str:
            """
            Build an HTML-like label for a node (title + optional topics/tools).

            Parameters
            ----------
            node : dict
                Single node object with fields 'label', 'type', optional 'topics', 'tools'.

            Returns
            -------
            str
                HTML-like label string suitable for Graphviz.
            """
            def wrap_left(s: str) -> str:
                lines = wrap(s, break_long_words=False, replace_whitespace=False)
                return "<BR ALIGN=\"LEFT\"/>".join(html.escape(x) for x in lines)

            title = wrap_left(node["label"])
            body_pt = max(8, text_size - 2)

            rows = [f'<TR><TD ALIGN="CENTER"><B>{title}</B></TD></TR>']

            if node.get("type") == "skill":
                topics = [x for x in (node.get("topics") or []) if x]
                tools  = [x for x in (node.get("tools")  or []) if x]

                if topics:
                    rows.append(
                        f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}"><I>Topics:</I></FONT></TD></TR>'
                    )
                    for t in topics:
                        rows.append(
                            f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}">{wrap_left(t)}</FONT></TD></TR>'
                        )
                if tools:
                    tools_line = " / ".join(tools)
                    rows.append(
                        f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}"><I>Tools:</I> {wrap_left(tools_line)}</FONT></TD></TR>'
                    )

            table = '<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0">' + "".join(rows) + "</TABLE>"
            return f"<{table}>"

        graph = pgv.AGraph(directed=True, strict=False)
        graph.graph_attr.update(
            rankdir=roadmap_direction,
            splines=edge_line_style,
            nodesep="0.45",
            ranksep="0.65",
            bgcolor=background_color
        )
        graph.node_attr.update(
            shape=node_shape,
            style="rounded,filled",
            fontsize=text_size,
            fontname=text_font,
            fontcolor=text_color
        )
        graph.edge_attr.update(
            arrowsize=edge_arrow_size,
            penwidth=edge_line_width,
            color=edge_line_color,
            arrowhead="vee"
        )

        # Add nodes
        for node in roadmap_json_data["nodes"]:
            is_role = (node.get("type") == "role")
            attrs = {
                "fillcolor": role_node_fill_color if is_role else skill_node_fill_color,
                "color": role_node_border_color if is_role else skill_node_border_color
            }
            graph.add_node(node["id"], label=_html_label(node), **attrs)

        # Add edges
        for edge in roadmap_json_data["edges"]:
            graph.add_edge(edge["source"], edge["target"])

        # Layout and render
        graph.layout(prog="dot")
        svg_bytes = graph.draw(format="svg", prog="dot")
        svg_str = svg_bytes.decode("utf-8")

        if draw:
            display(SVG(svg_str))
        if save_path:
            graph.draw(save_path, prog="dot")

        return {"svg_str": svg_str, "roadmap_json": roadmap_json_data}