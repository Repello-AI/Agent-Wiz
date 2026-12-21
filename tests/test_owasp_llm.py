import json
import os
from pathlib import Path
import sys
import tempfile
import types
from unittest import mock
import unittest

from repello_agent_wiz.analyzers.owasp_llm import (
    OWASP_LLM_EDITION,
    OWASP_LLM_TOP_10,
    append_owasp_mapping,
    extract_threat_rows,
    map_findings_to_owasp,
    map_text_to_owasp,
)

SAMPLE_REPORT = """# MAESTRO Analysis of Agentic Workflow

## 1. Mission
Runs a multi-agent workflow.

## 5. Threats
| Threat | Likelihood | Impact | Risk Score |
| --- | --- | --- | --- |
| Indirect prompt injection via tool output | High | High | High |
| Data poisoning via backdoor trigger | Low | High | Medium |
| Excessive agency from over-privileged tools | High | High | High |
| Unbounded consumption and DDoS overload | Medium | High | Medium-High |
| Physical theft of server hardware | Low | High | Medium |

## 6. Risks
Risk summary here.
"""


class TestOwaspLlmMapping(unittest.TestCase):
    def test_catalog_has_ten_unique_ids(self):
        ids = [cat.id for cat in OWASP_LLM_TOP_10]
        self.assertEqual(len(ids), 10)
        self.assertEqual(len(set(ids)), 10)
        self.assertTrue(all(cat_id.endswith(f":{OWASP_LLM_EDITION}") for cat_id in ids))

    def test_maps_all_ten_categories(self):
        cases = {
            "Indirect prompt injection via tool output": "LLM01:2026",
            "Credential leakage and PII exfiltration": "LLM02:2026",
            "Excessive agency with over-privileged tool access": "LLM03:2026",
            "Compromised package in supply chain": "LLM04:2026",
            "Data poisoning through backdoor trigger": "LLM05:2026",
            "DoS attack causing resource exhaustion": "LLM06:2026",
            "Hallucinated output spreading misinformation": "LLM07:2026",
            "Hidden context exposure via system prompt extraction": "LLM08:2026",
            "RAG poisoning in the vector database": "LLM09:2026",
            "Improper output handling leading to XSS": "LLM10:2026",
        }
        for text, expected_id in cases.items():
            matched_ids = [m["id"] for m in map_text_to_owasp(text)]
            self.assertIn(expected_id, matched_ids, msg=f"Failed on: {text}")

    def test_avoids_obvious_false_positives(self):
        self.assertEqual(map_text_to_owasp("Physical theft of server hardware"), [])
        self.assertEqual(map_text_to_owasp("dos and don'ts guide"), [])
        poison_ids = [
            m["id"] for m in map_text_to_owasp("Training data exposure in public bucket")
        ]
        self.assertNotIn("LLM05:2026", poison_ids)
        self.assertIn("LLM02:2026", poison_ids)

    def test_extracts_threats_from_markdown_table(self):
        threats = extract_threat_rows(SAMPLE_REPORT)
        self.assertEqual(len(threats), 5)
        self.assertEqual(threats[0], "Indirect prompt injection via tool output")

    def test_appends_owasp_section_without_changing_existing_content(self):
        updated = append_owasp_mapping(SAMPLE_REPORT)
        self.assertTrue(updated.startswith(SAMPLE_REPORT.rstrip()))
        self.assertIn("## OWASP Top 10 for LLM Applications Mapping (2026)", updated)
        self.assertIn("LLM01:2026", updated)
        self.assertIn("LLM03:2026", updated)
        self.assertIn("LLM05:2026", updated)
        self.assertIn("LLM06:2026", updated)
        self.assertIn("Mapped 4 of 5 threat rows", updated)
        self.assertIn("(1 unmapped)", updated)

    def test_handles_report_without_threats_table(self):
        updated = append_owasp_mapping("# Empty Report\n\nNothing here.\n")
        self.assertIn("No Threats table was found", updated)

    def test_map_findings_helper(self):
        results = map_findings_to_owasp(["Prompt injection", "Unrelated issue"])
        self.assertEqual(len(results[0]["matches"]), 1)
        self.assertEqual(results[1]["matches"], [])


    def test_extracts_threats_with_bold_colon_headings_and_intro_notes(self):
        report = """## **5. Threats:**
1. Ratings assume internet-facing deployment.

| Threat | Likelihood | Impact | Risk Score |
| --- | --- | --- | --- |
| Arbitrary code execution from unvalidated output | High | High | High |
| Infinite loop in agent handoff | Medium | Medium | Medium |

## **6. Risks:**
Details.
"""
        threats = extract_threat_rows(report)
        self.assertEqual(len(threats), 2)
        updated = append_owasp_mapping(report)
        self.assertIn("LLM10:2026", updated)
        self.assertIn("LLM06:2026", updated)

    def test_generate_report_respects_include_owasp_flag(self):
        from repello_agent_wiz.analyzers.threat_modelling import (
            generate_maestro_analysis_report,
        )

        fake_openai = types.ModuleType("openai")

        class _FakeClient:
            def __init__(self, api_key=None):
                self.chat = types.SimpleNamespace(
                    completions=types.SimpleNamespace(
                        create=lambda **kwargs: types.SimpleNamespace(
                            choices=[
                                types.SimpleNamespace(
                                    message=types.SimpleNamespace(content=SAMPLE_REPORT)
                                )
                            ]
                        )
                    )
                )

        fake_openai.OpenAI = _FakeClient
        fake_config = types.ModuleType("repello_agent_wiz.config")
        fake_config.OPENAI_API_KEY = "test-key"

        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            graph_path = Path(tmpdir) / "graph.json"
            graph_path.write_text(json.dumps({"metadata": {"framework": "langgraph"}}))
            try:
                os.chdir(tmpdir)
                with mock.patch.dict(
                    sys.modules,
                    {"openai": fake_openai, "repello_agent_wiz.config": fake_config},
                ):
                    generate_maestro_analysis_report(str(graph_path), include_owasp=False)
                    without_owasp = (Path(tmpdir) / "langgraph_report.md").read_text()
                    self.assertNotIn("OWASP Top 10", without_owasp)

                    generate_maestro_analysis_report(str(graph_path), include_owasp=True)
                    with_owasp = (Path(tmpdir) / "langgraph_report.md").read_text()
                    self.assertIn("LLM01:2026", with_owasp)
            finally:
                os.chdir(orig_cwd)

    def test_extracts_threats_with_colon_outside_bold_and_short_separators(self):
        report = """**5. Threats**:
ID | Threat | Likelihood | Impact
-- | -- | -- | --
T1 | Indirect prompt injection | High | High

## 6. Risks
Details.
"""
        self.assertEqual(extract_threat_rows(report), ["Indirect prompt injection"])

if __name__ == "__main__":
    unittest.main()
