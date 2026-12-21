from __future__ import annotations

import re
from dataclasses import dataclass

OWASP_LLM_EDITION = "2026"


@dataclass(frozen=True)
class OwaspCategory:
    id: str
    title: str
    patterns: tuple[re.Pattern[str], ...]


def _ci(*expressions: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(expr, re.IGNORECASE) for expr in expressions)


OWASP_LLM_TOP_10: tuple[OwaspCategory, ...] = (
    OwaspCategory(
        id=f"LLM01:{OWASP_LLM_EDITION}",
        title="Prompt Injection",
        patterns=_ci(
            r"\bprompt injection\b",
            r"\bindirect prompt\b",
            r"\bjailbreak\w*\b",
            r"\bprompt manipulation\b",
            r"\binstruction override\b",
            r"\bgoal manipulation\b",
            r"\bgoal hijacking\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM02:{OWASP_LLM_EDITION}",
        title="Sensitive Information Disclosure",
        patterns=_ci(
            r"\bsensitive information\b",
            r"\binformation disclosure\b",
            r"\bdata leak\w*\b",
            r"\bdata exposure\b",
            r"\bcredential leak\w*\b",
            r"\bsecret leak\w*\b",
            r"\bexfiltration\b",
            r"\bpii\b",
            r"\bconfidential data\b",
            r"\bsensitive data\b",
            r"\bcredential theft\b",
            r"\bapi key (?:leak|exposure|theft)\w*\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM03:{OWASP_LLM_EDITION}",
        title="Excessive Agency",
        patterns=_ci(
            r"\bexcessive agency\b",
            r"\bover[- ]?privileged\b",
            r"\bexcessive permissions?\b",
            r"\bunauthorized (?:tool |api )?(?:action|call|execution|invocation)s?\b",
            r"\btool misuse\b",
            r"\bunconstrained (?:autonomy|agent|tool|action|execution|access)\b",
            r"\bunintended tool\b",
            r"\bprivilege escalation\b",
            r"\bmissing human[- ]in[- ]the[- ]loop\b",
            r"\black of human (?:oversight|approval)\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM04:{OWASP_LLM_EDITION}",
        title="Supply Chain",
        patterns=_ci(
            r"\bsupply chain\b",
            r"\bthird[- ]party model\b",
            r"\bmalicious plugin\b",
            r"\bcompromised package\b",
            r"\bdependency vulnerabilit\w*\b",
            r"\buntrusted model\b",
            r"\bmodel tampering\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM05:{OWASP_LLM_EDITION}",
        title="Data and Model Poisoning",
        patterns=_ci(
            r"\bdata poisoning\b",
            r"\bmodel poisoning\b",
            r"\bbackdoor triggers?\b",
            r"\bpoisoned dataset\b",
            r"\bfine[- ]tuning poisoning\b",
            r"\btraining data (?:poison|manipulat|tamper|corrupt)\w*\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM06:{OWASP_LLM_EDITION}",
        title="Unbounded Consumption",
        patterns=(
            *_ci(
                r"\bunbounded consumption\b",
                r"\bdenial[- ]of[- ]service\b",
                r"\bdenial[- ]of[- ]wallet\b",
                r"\bresource exhaustion\b",
                r"\btoken exhaustion\b",
                r"\brate limit\w*\b",
                r"\bcost spike\b",
                r"\boverload\b",
                r"\bmodel extraction\b",
                r"\binfinite loops?\b",
                r"\brecursive loops?\b",
            ),
            re.compile(r"\bD{1,2}oS\b|\bD?DOS\b"),
        ),
    ),
    OwaspCategory(
        id=f"LLM07:{OWASP_LLM_EDITION}",
        title="Misinformation",
        patterns=_ci(
            r"\bmisinformation\b",
            r"\bhallucinat\w*\b",
            r"\bfabricated output\b",
            r"\boverreliance\b",
            r"\bfalse output\b",
            r"\binaccurate output\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM08:{OWASP_LLM_EDITION}",
        title="Hidden Context Exposure",
        patterns=_ci(
            r"\bhidden context\b",
            r"\bsystem prompt leak\w*\b",
            r"\bsystem prompt extraction\b",
            r"\bprompt leakage\b",
            r"\b(?:expose|reveal|extract)\w* (?:the )?system prompt\b",
            r"\btool schema (?:leak|exposure|extraction)\w*\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM09:{OWASP_LLM_EDITION}",
        title="Vector and Embedding Weaknesses",
        patterns=_ci(
            r"\bvector (?:database|store)\b",
            r"\bembedding\w*\b",
            r"\brag (?:poison|manipulat)\w*\b",
            r"\bretrieval poisoning\b",
            r"\bsemantic search poisoning\b",
        ),
    ),
    OwaspCategory(
        id=f"LLM10:{OWASP_LLM_EDITION}",
        title="Improper Output Handling",
        patterns=_ci(
            r"\bimproper output\b",
            r"\boutput handling\b",
            r"\bunsanitized output\b",
            r"\bunvalidated output\b",
            r"\bxss\b",
            r"\bcross[- ]site scripting\b",
            r"\bsql injection\b",
            r"\bcommand injection\b",
            r"\bcode injection\b",
            r"\bssrf\b",
            r"\b(?:arbitrary|remote) code execution\b",
            r"\brce\b",
        ),
    ),
)

_MD_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s*(.*?)\s*$")
_THREATS_TITLE_RE = re.compile(r"^(?:\d+\.\s*)?threats\b", re.IGNORECASE)
_PLAIN_THREATS_RE = re.compile(r"^(?:\d+\.\s*)?threats$", re.IGNORECASE)


def _normalize_heading(text: str) -> str:
    return text.strip().rstrip(":").strip().strip("*_").strip().rstrip(":").strip()
_NUMBERED_SECTION_RE = re.compile(r"^\s*(?:\*\*)?\d+\.\s+\S")
_SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")


def map_text_to_owasp(text: str) -> list[dict[str, str]]:
    """Map a threat description string to matching OWASP LLM Top 10 categories."""
    if not text or not text.strip():
        return []

    matches: list[dict[str, str]] = []
    for category in OWASP_LLM_TOP_10:
        for pattern in category.patterns:
            hit = pattern.search(text)
            if hit:
                matches.append(
                    {
                        "id": category.id,
                        "title": category.title,
                        "edition": OWASP_LLM_EDITION,
                        "matched_on": hit.group(0).lower(),
                    }
                )
                break
    return matches


def _split_md_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", stripped)]


def _is_separator_row(line: str) -> bool:
    if "|" not in line:
        return False
    cells = _split_md_row(line)
    return bool(cells) and all(_SEPARATOR_CELL_RE.fullmatch(cell) for cell in cells)


def _escape_md_cell(text: str) -> str:
    return re.sub(r"(?<!\\)\|", r"\|", text.replace("\n", " ").strip())


def extract_threat_rows(markdown_report: str) -> list[str]:
    """Extract threat labels from the Threats Markdown table in a MAESTRO report."""
    lines = markdown_report.splitlines()
    start_idx: int | None = None
    heading_level: int | None = None

    for idx, line in enumerate(lines):
        heading = _MD_HEADING_RE.match(line)
        if heading and _THREATS_TITLE_RE.match(_normalize_heading(heading.group(2))):
            start_idx = idx + 1
            heading_level = len(heading.group(1))
            break
        if _PLAIN_THREATS_RE.match(_normalize_heading(line)):
            start_idx = idx + 1
            heading_level = None
            break

    if start_idx is None:
        return []

    section_lines: list[str] = []
    for line in lines[start_idx:]:
        heading = _MD_HEADING_RE.match(line)
        if heading:
            if heading_level is None or len(heading.group(1)) <= heading_level:
                break
        elif heading_level is None and _NUMBERED_SECTION_RE.match(line):
            break
        section_lines.append(line)

    threats: list[str] = []
    idx = 0
    while idx + 1 < len(section_lines):
        header_line = section_lines[idx]
        sep_line = section_lines[idx + 1]
        if "|" in header_line and _is_separator_row(sep_line):
            header_cells = _split_md_row(header_line)
            threat_col = next(
                (col for col, cell in enumerate(header_cells) if "threat" in cell.lower()),
                0,
            )
            idx += 2
            while idx < len(section_lines) and "|" in section_lines[idx]:
                row_cells = _split_md_row(section_lines[idx])
                if threat_col < len(row_cells) and row_cells[threat_col]:
                    threats.append(row_cells[threat_col])
                idx += 1
            break
        idx += 1

    return threats


def map_findings_to_owasp(findings: list[str]) -> list[dict[str, object]]:
    """Map a list of finding descriptions into structured OWASP mapping entries."""
    results: list[dict[str, object]] = []
    for finding in findings:
        results.append({"finding": finding, "matches": map_text_to_owasp(finding)})
    return results


def build_owasp_section(markdown_report: str) -> str:
    """Build a Markdown OWASP LLM Top 10 mapping section from a MAESTRO report."""
    header = f"## OWASP Top 10 for LLM Applications Mapping ({OWASP_LLM_EDITION})"
    threats = extract_threat_rows(markdown_report)
    if not threats:
        return f"{header}\n\nNo Threats table was found in the report to map."

    rows: list[str] = []
    mapped_count = 0
    unique_ids: set[str] = set()

    for threat in threats:
        matches = map_text_to_owasp(threat)
        if not matches:
            continue
        mapped_count += 1
        safe_threat = _escape_md_cell(threat)
        for match in matches:
            unique_ids.add(match["id"])
            rows.append(
                f"| {safe_threat} | {match['id']} | {match['title']} | `{match['matched_on']}` |"
            )

    unmapped_count = len(threats) - mapped_count
    if not rows:
        return (
            f"{header}\n\n"
            f"Mapped 0 of {len(threats)} threat rows ({unmapped_count} unmapped)."
        )

    table = "\n".join(
        [
            "| Threat | OWASP ID | Category | Matched On |",
            "| --- | --- | --- | --- |",
            *rows,
        ]
    )
    summary = (
        f"Mapped {mapped_count} of {len(threats)} threat rows across "
        f"{len(unique_ids)} OWASP LLM Top 10 ({OWASP_LLM_EDITION}) categories "
        f"({unmapped_count} unmapped)."
    )
    return f"{header}\n\n{table}\n\n{summary}"


def append_owasp_mapping(markdown_report: str) -> str:
    """Append the OWASP LLM Top 10 mapping section without modifying prior sections."""
    section = build_owasp_section(markdown_report)
    base = markdown_report.rstrip()
    return f"{base}\n\n{section}\n"
