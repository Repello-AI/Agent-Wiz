"""Tests for the LangGraph AST mapper.

The mapper only parses source code, so none of these tests need ``langgraph``
to be installed.
"""

import json
import textwrap

import pytest

from repello_agent_wiz.frameworks.langgraph.mapper import extract_langgraph_graph


def run_mapper(tmp_path, source, name="graph.py"):
    """Write ``source`` to a temp project, run the mapper, return parsed JSON."""
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    (project / name).write_text(textwrap.dedent(source), encoding="utf-8")
    output = tmp_path / "out" / "graph.json"
    extract_langgraph_graph(str(project), str(output))
    return json.loads(output.read_text(encoding="utf-8"))


def node_names(graph):
    return {n["name"] for n in graph["nodes"]}


def edge_set(graph, edge_type=None):
    return {
        (e["source"], e["target"])
        for e in graph["edges"]
        if edge_type is None or e["condition"]["type"] == edge_type
    }


def node_by_name(graph, name):
    return next(n for n in graph["nodes"] if n["name"] == name)


PREAMBLE = """
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
"""


def test_nodes_and_static_edges_with_start_end(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def researcher(state):
    return state

def writer(state):
    return state

g = StateGraph(dict)
g.add_node("researcher", researcher)
g.add_node("writer", writer)
g.add_edge(START, "researcher")
g.add_edge("researcher", "writer")
g.add_edge("writer", END)
""",
    )
    assert node_names(graph) == {"Start", "End", "researcher", "writer"}
    assert edge_set(graph, "static") == {
        ("Start", "researcher"),
        ("researcher", "writer"),
        ("writer", "End"),
    }
    assert node_by_name(graph, "Start")["node_type"] == "Special"
    assert graph["metadata"] == {"framework": "Langgraph"}


def test_add_node_with_function_only_uses_function_name(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def summarize(state):
    return state

g = StateGraph(dict)
g.add_node(summarize)
g.add_edge(START, "summarize")
""",
    )
    assert "summarize" in node_names(graph)
    assert node_by_name(graph, "summarize")["function_name"] == "summarize"


def test_entry_and_finish_points(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

g = StateGraph(dict)
g.add_node("a", a)
g.set_entry_point("a")
g.set_finish_point("a")
""",
    )
    assert ("Start", "a") in edge_set(graph, "entry_point")
    assert ("a", "End") in edge_set(graph, "finish_point")
    assert {"Start", "End"} <= node_names(graph)


def test_conditional_edges_with_dict_path_map(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def agent(state):
    return state

def tools(state):
    return state

def should_continue(state):
    return "continue"

g = StateGraph(dict)
g.add_node("agent", agent)
g.add_node("tools", tools)
g.add_conditional_edges(
    "agent", should_continue, {"continue": "tools", "stop": END}
)
""",
    )
    conditional = {
        (
            e["source"],
            e["target"],
            e["condition"]["value"],
            e["condition"]["condition_function"],
        )
        for e in graph["edges"]
        if e["condition"]["type"] == "conditional_map"
    }
    assert conditional == {
        ("agent", "tools", "continue", "should_continue"),
        ("agent", "End", "stop", "should_continue"),
    }


def test_conditional_edges_with_path_map_variable(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

def b(state):
    return state

def pick(state):
    return "go"

ROUTES = {"go": "b", "halt": END}

g = StateGraph(dict)
g.add_node("a", a)
g.add_node("b", b)
g.add_conditional_edges("a", pick, ROUTES)
""",
    )
    assert edge_set(graph, "conditional_map") == {("a", "b"), ("a", "End")}


def test_conditional_edges_with_list_path_map(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

def pick(state):
    return "b"

g = StateGraph(dict)
g.add_node("a", a)
g.add_conditional_edges("a", pick, ["b", "c"])
""",
    )
    assert edge_set(graph, "conditional_map_list") == {("a", "b"), ("a", "c")}


def test_conditional_edges_infer_targets_from_router_returns(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def agent(state):
    return state

def tools(state):
    return state

def route(state):
    if state.get("tool_calls"):
        return "tools"
    return "review"

g = StateGraph(dict)
g.add_node("agent", agent)
g.add_node("tools", tools)
g.add_conditional_edges("agent", route)
""",
    )
    assert edge_set(graph, "conditional_func_return") == {
        ("agent", "tools"),
        ("agent", "review"),
    }


@pytest.mark.parametrize("end_expr", ["END", "langgraph.graph.END", '"__end__"'])
def test_router_returning_end_creates_edge_to_end(tmp_path, end_expr):
    graph = run_mapper(
        tmp_path,
        f"""
import langgraph.graph
from langgraph.graph import StateGraph, END

def agent(state):
    return state

def tools(state):
    return state

def route(state):
    if state:
        return "tools"
    return {end_expr}

g = StateGraph(dict)
g.add_node("agent", agent)
g.add_node("tools", tools)
g.add_conditional_edges("agent", route)
""",
    )
    assert edge_set(graph, "conditional_func_return") == {
        ("agent", "tools"),
        ("agent", "End"),
    }
    assert "End" in node_names(graph)


def test_command_goto_creates_dynamic_edges(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def supervisor(state):
    if state:
        return Command(goto="worker")
    return Command(goto=END)

def worker(state):
    return state

g = StateGraph(dict)
g.add_node("supervisor", supervisor)
g.add_node("worker", worker)
""",
    )
    assert ("supervisor", "worker") in edge_set(graph, "dynamic_goto")
    assert ("supervisor", "End") in edge_set(graph, "exit_point")


def test_add_sequence_with_name_function_tuples(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def load(state):
    return state

def clean(state):
    return state

def save(state):
    return state

g = StateGraph(dict)
g.add_sequence([("load", load), ("clean", clean), ("save", save)])
""",
    )
    assert {"load", "clean", "save"} <= node_names(graph)
    assert "_" not in node_names(graph)
    assert edge_set(graph, "sequence") == {("load", "clean"), ("clean", "save")}
    assert node_by_name(graph, "clean")["function_name"] == "clean"


def test_add_sequence_with_bare_callables_uses_function_names(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def step_one(state):
    return state

def step_two(state):
    return state

g = StateGraph(dict)
g.add_sequence([step_one, step_two])
""",
    )
    assert edge_set(graph, "sequence") == {("step_one", "step_two")}


def test_non_stategraph_calls_are_ignored(tmp_path):
    graph = run_mapper(
        tmp_path,
        """
class Other:
    def add_node(self, name, fn): ...
    def add_edge(self, a, b): ...

o = Other()
o.add_node("x", print)
o.add_edge("x", "y")
""",
    )
    assert graph["nodes"] == []
    assert graph["edges"] == []


def test_aliased_stategraph_import_is_detected(tmp_path):
    graph = run_mapper(
        tmp_path,
        """
from langgraph.graph import StateGraph as SG

def a(state):
    return state

g = SG(dict)
g.add_node("a", a)
""",
    )
    assert node_names(graph) == {"a"}


@pytest.mark.parametrize(
    "node_name, expected_type",
    [
        ("tools", "ToolExecutor"),
        ("router", "Router"),
        ("planner", "Planner"),
        ("agent", "Agent"),
        ("search", "Search/Retriever"),
    ],
)
def test_node_classification_by_name(tmp_path, node_name, expected_type):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + f"""
def {node_name}(state):
    return state

g = StateGraph(dict)
g.add_node("{node_name}", {node_name})
""",
    )
    assert node_by_name(graph, node_name)["node_type"] == expected_type


def test_docstring_is_captured(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + '''
def writer(state):
    """Drafts the final answer."""
    return state

g = StateGraph(dict)
g.add_node("writer", writer)
''',
    )
    assert node_by_name(graph, "writer")["docstring"] == "Drafts the final answer."


def test_source_location_is_recorded(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

g = StateGraph(dict)
g.add_node("a", a)
""",
    )
    location = node_by_name(graph, "a")["source_location"]
    assert location["file"].endswith("graph.py")
    assert location["line"] > 0


def test_identical_edges_are_deduplicated(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

g1 = StateGraph(dict)
g1.add_node("a", a)
g1.add_edge(START, "a")

g2 = StateGraph(dict)
g2.add_node("a", a)
g2.add_edge(START, "a")
""",
    )
    matching = [
        e for e in graph["edges"] if (e["source"], e["target"]) == ("Start", "a")
    ]
    assert len(matching) == 1


def test_same_pair_with_different_condition_types_is_kept(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def a(state):
    return state

def b(state):
    return state

def pick(state):
    return "b"

g = StateGraph(dict)
g.add_node("a", a)
g.add_node("b", b)
g.add_edge("a", "b")
g.add_conditional_edges("a", pick, {"b": "b"})
""",
    )
    types = {
        e["condition"]["type"]
        for e in graph["edges"]
        if (e["source"], e["target"]) == ("a", "b")
    }
    assert types == {"static", "conditional_map"}


def test_output_is_sorted_deterministically(tmp_path):
    graph = run_mapper(
        tmp_path,
        PREAMBLE + """
def z(state): return state
def m(state): return state
def a(state): return state

g = StateGraph(dict)
g.add_node("z", z)
g.add_node("m", m)
g.add_node("a", a)
g.add_edge("z", "a")
g.add_edge("a", "m")
""",
    )
    names = [n["name"] for n in graph["nodes"]]
    assert names == sorted(names)
    pairs = [(e["source"], e["target"]) for e in graph["edges"]]
    assert pairs == sorted(pairs)


def test_mapper_does_not_leak_debug_output(tmp_path, capsys):
    run_mapper(
        tmp_path,
        PREAMBLE + '''
def helper(state):
    """Doc."""
    return state

g = StateGraph(dict)
g.add_node("helper", helper)
g.add_node("other", helper)
''',
    )
    out = capsys.readouterr().out
    assert "<ast." not in out
    assert "Doc." not in out


def test_walks_subdirectories_and_skips_ignored_dirs(tmp_path):
    project = tmp_path / "project"
    (project / "pkg").mkdir(parents=True)
    (project / "venv").mkdir()
    (project / ".hidden").mkdir()
    body = PREAMBLE + "\ng = StateGraph(dict)\ng.add_node('{n}', print)\n"
    (project / "pkg" / "graph.py").write_text(body.format(n="kept"), encoding="utf-8")
    (project / "venv" / "graph.py").write_text(
        body.format(n="venv_node"), encoding="utf-8"
    )
    (project / ".hidden" / "graph.py").write_text(
        body.format(n="hidden_node"), encoding="utf-8"
    )

    output = tmp_path / "out.json"
    extract_langgraph_graph(str(project), str(output))
    graph = json.loads(output.read_text(encoding="utf-8"))
    assert node_names(graph) == {"kept"}


def test_file_with_syntax_error_is_skipped(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "broken.py").write_text("def oops(:\n", encoding="utf-8")
    (project / "good.py").write_text(
        PREAMBLE + "\ng = StateGraph(dict)\ng.add_node('ok', print)\n", encoding="utf-8"
    )
    output = tmp_path / "out.json"
    extract_langgraph_graph(str(project), str(output))

    graph = json.loads(output.read_text(encoding="utf-8"))
    assert node_names(graph) == {"ok"}
    assert "SyntaxError" in capsys.readouterr().err


def test_empty_project_produces_empty_graph(tmp_path):
    graph = run_mapper(tmp_path, "x = 1\n")
    assert graph["nodes"] == []
    assert graph["edges"] == []
    assert graph["metadata"]["framework"] == "Langgraph"


def test_invalid_directory_exits(tmp_path):
    with pytest.raises(SystemExit) as exc:
        extract_langgraph_graph(str(tmp_path / "missing"), str(tmp_path / "out.json"))
    assert exc.value.code == 1


def test_bundled_example_extracts_cleanly(tmp_path):
    """Smoke test against the example shipped in the repo."""
    from pathlib import Path

    example_dir = (
        Path(__file__).resolve().parents[1] / "examples" / "code" / "langgraph"
    )
    if not example_dir.is_dir():
        pytest.skip("examples directory not available")
    output = tmp_path / "example.json"
    extract_langgraph_graph(str(example_dir), str(output))
    graph = json.loads(output.read_text(encoding="utf-8"))

    assert {"Start", "End", "assistant", "primary_assistant"} <= node_names(graph)
    assert len(graph["edges"]) == len(
        {
            (e["source"], e["target"], json.dumps(e["condition"], sort_keys=True))
            for e in graph["edges"]
        }
    )
