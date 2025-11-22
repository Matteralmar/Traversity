import openai
import pygraphviz as pgv
from textwrap import wrap
from IPython.display import SVG, display
import json
from typing import Dict, Any
import html
import re, unicodedata
from django.conf import settings

class ITRoadmapper:
    """
    Generate and visualize an IT skill roadmap between a current and target role.

    The class queries an LLM with a strict, human-written system prompt that asks
    for a compact DAG (skill graph), then renders it as an SVG using pygraphviz.

    Parameters
    ----------
    openai_api_key : str
        API key for the OpenAI client.

    Attributes
    ----------
    _MODEL : str
        LLM model name (default: "gpt-5").
    _REASONING_EFFORT : str
        Reasoning effort for the Responses API (default: "minimal").
    _SYSTEM_PROMPT : str
        System prompt that shapes the LLM output format and style.
    """

    _MODEL = "gpt-5"
    _REASONING_EFFORT = "minimal"
    _SYSTEM_PROMPT = """
    You are an advanced intelligent and wise IT carrier Roadmapper.

    INPUT: a JSON describing an employee’s current role, starting skills, and target role.

    TASK: Return ONLY valid JSON that encodes a compact, logical skill graph (DAG) for a left-to-right roadmap.

    OUTPUT SCHEMA (adhere exactly):
    {
        "meta": { "employee_id": int, "current_role": "string", "target_role": "string" },
        "nodes": [
            {
                "id": "string",
                "label": "string",
                "type": "role|skill",
                "topics": ["string", ...],
                "tools":  ["string", ...]
            }
        ],
        "edges": [ { "source": "string", "target": "string" } ]
    }

    RULES
    - Roadmap starts from "current_role" node and ends in "target_role" node. These are ROLE nodes.
    - All intermediate nodes are SKILL nodes.

    - Each SKILL node represents a compact, meaningful skill area or phase — not a single tutorial topic.
        Example scale: "Data Preparation", "Model Deployment", "Experiment Tracking", "System Design".
        Avoid tiny micro-steps like "write unit tests" or "CLI entry points".

    - Each skill node contains:
        - Label — a short name of the skill area (2–5 words, Title Case).
        - Topics — 2–4 concise subskills or learning goals needed to progress to the next phase.
            * Each topic should describe an actionable concept or capability, not a chapter title.
            For example: "feature scaling & encoding", "data versioning & reproducibility",
            "service monitoring & alerting".
        - Tools — optional, 0–3 widely used technologies or frameworks typically applied in this area.
            * Use generic, canonical names only (e.g., "Pandas", "Docker", "PyTorch").
            * If there are no clear common tools, leave this field empty.

    - Each skill node:
        - Is always a destination from at least one previous node.
        - Has at least one outgoing edge toward a more advanced or dependent node.
        - Prefer multiple parallel skill branches at the same level (e.g., "Data", "Modeling", "Deployment")
        instead of a single long linear chain.

    - The roadmap should be short and readable:
        - Total number of skill nodes ≈ 6–10.
        - Longest path from start to target ≤ 8 edges.

    OUTPUT:
    Return only the JSON object with fields {meta, nodes, edges}. No prose, no explanations.
    """

    def __init__(self, openai_api_key: str):
        self._client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

    def _query_llm(self, user_prompt: str) -> Dict[str, Any]:
        """
        Call the LLM and parse the outermost JSON object from the output.

        Parameters
        ----------
        user_prompt : str
            The user message with serialized INPUT JSON.

        Returns
        -------
        dict
            Parsed JSON with keys {meta, nodes, edges}.
        """
        response = self._client.responses.create(
            model=self._MODEL,
            reasoning={'effort': self._REASONING_EFFORT},
            input=[
                {'role': 'system', 'content': self._SYSTEM_PROMPT},
                {'role': 'user', 'content': user_prompt}
            ]
        )
        try:
            return json.loads(response.output_text)
        except Exception:
            raise ValueError("Model returned non-JSON output.")

    def _create_viz(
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
    ):
        """
        Render the roadmap JSON to an SVG using Graphviz.

        Parameters
        ----------
        roadmap_json_data : dict
            Roadmap JSON with keys {meta, nodes, edges}.
        roadmap_direction : str
            Graph orientation (e.g., "LR", "TB").
        edge_line_color : str
            Color for edges (CSS hex or named color).
        edge_line_width : float
            Edge stroke width.
        edge_line_style : str
            Edge routing style (e.g., "ortho", "spline").
        edge_arrow_size : float
            Edge arrowhead size.
        node_shape : str
            Graphviz node shape (e.g., "folder", "box").
        role_node_fill_color : str
            Fill color for role nodes.
        role_node_border_color : str
            Border color for role nodes.
        skill_node_fill_color : str
            Fill color for skill nodes.
        skill_node_border_color : str
            Border color for skill nodes.
        background_color : str
            Graph background color.
        text_size : int
            Base font size.
        text_font : str
            Font family.
        text_color : str
            Font color.
        draw : bool
            Display SVG inline if True.
        save_path : str or None, optional
            File path to save the SVG.
        Returns
        -------
        str
            SVG markup.
        """
        def _html_label(node: Dict[str, Any]) -> str:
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
                    rows.append(f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}"><I>Topics:</I></FONT></TD></TR>')
                    for t in topics:
                        rows.append(f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}">{wrap_left(t)}</FONT></TD></TR>')
                if tools:
                    tools_line = " / ".join(tools)
                    rows.append(f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="{body_pt}"><I>Tools:</I> {wrap_left(tools_line)}</FONT></TD></TR>')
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
        for node in roadmap_json_data["nodes"]:
            is_role = (node.get("type") == "role")
            attrs = {
                "fillcolor": role_node_fill_color if is_role else skill_node_fill_color,
                "color": role_node_border_color if is_role else skill_node_border_color
            }
            graph.add_node(node["id"], label=_html_label(node), **attrs)
        for edge in roadmap_json_data["edges"]:
            graph.add_edge(edge["source"], edge["target"])
        graph.layout(prog="dot")
        svg_bytes = graph.draw(format="svg", prog="dot")
        svg_str = svg_bytes.decode("utf-8")
        if draw: display(SVG(svg_str))
        if save_path: graph.draw(save_path, prog="dot")
        return svg_str

    def build_roadmap(
        self,
        user_prompt: str,
        roadmap_direction: str,
        edge_line_style: str,
        edge_line_color: str,
        edge_line_width: float,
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
        draw: bool = True,
        save_path: str | None = "roadmap.svg",
    ) -> str:
        """
        Build a roadmap with the LLM and render it to SVG.

        Parameters
        ----------
        user_prompt : str
            Input JSON (as a string) with {employee_id, current_role, target_role, skills}.
        roadmap_direction : {"LR","RL","TB","BT"}, optional
            Graph orientation.
        edge_line_style : {"ortho","spline","line","polyline"}, optional
            Edge routing style.
        edge_line_color : str, optional
            Edge color.
        edge_line_width : float, optional
            Edge stroke width.
        edge_arrow_size : float, optional
            Arrowhead size.
        node_shape : str, optional
            Graphviz node shape ("folder", "box", ...).
        role_node_fill_color : str, optional
            Fill color for role nodes.
        role_node_border_color : str, optional
            Border color for role nodes.
        skill_node_fill_color : str, optional
            Fill color for skill nodes.
        skill_node_border_color : str, optional
            Border color for skill nodes.
        background_color : str, optional
            Graph background.
        text_size : int, optional
            Base font size.
        text_font : str, optional
            Font family.
        text_color : str, optional
            Font color.
        draw : bool, optional
            If True, display SVG inline (Jupyter). Default True.
        save_path : str or None, optional
            If not None, also save SVG to this path. Default "roadmap.svg".

        Returns
        -------
        str
            SVG markup.

        Raises
        ------
        ValueError
            If the model output is not valid JSON.
        """
        graph_json = self._query_llm(user_prompt)
        svg = self._create_viz(
            roadmap_json_data=graph_json,
            roadmap_direction=roadmap_direction,
            edge_line_color=edge_line_color,
            edge_line_width=edge_line_width,
            edge_line_style=edge_line_style,
            edge_arrow_size=edge_arrow_size,
            node_shape=node_shape,
            role_node_fill_color=role_node_fill_color,
            role_node_border_color=role_node_border_color,
            skill_node_fill_color=skill_node_fill_color,
            skill_node_border_color=skill_node_border_color,
            background_color=background_color,
            text_size=text_size,
            text_font=text_font,
            text_color=text_color,
            draw=draw,
            save_path=save_path,
        )
        return svg