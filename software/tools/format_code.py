"""Formats the project's C/C++ sources.

    python software/tools/format_code.py                        standard style (default)
    python software/tools/format_code.py --style house          optional house style
    python software/tools/format_code.py [--style ...] --check  list files that need it (exit 1 if any)

Standard (default): clang-format with firmware/.clang-format, the same result as VS Code's
Shift+Alt+F, plus no trailing whitespace and a final newline.

House (optional): clang-format with software/tools/house-style.clang-format (tab indent,
tab width 4, aligned declarations and assignments), then what clang-format
can't express:

  * guard clauses on one line:  if (c) return x;   if (c) {doThing(); return x;}
  * switch cases on one line:   case A: return x;  case B: {doThing(); return x;}
    default: stays a block (label, then one statement per line)
  * consecutive guards / cases aligned in columns: condition | statements | return
  * one declaration per line:  int a = 1, b = 2;  ->  int a = 1;  /  int b = 2;
  * blank line after every block's opening brace, and between statement sections
    (guards, variables, execution, modification, branches, exits; never reordered)
  * object declarations with 2+ arguments waterfall: one argument per line,
    4 columns past the object name, ");" on its own line
  * consecutive one-line functions line up their "{ body }"
  * every file starts:  // <file name>, blank line, description comment,
    blank line, then the # directives
  * brace-initializer tables aligned in columns (numbers right-aligned,
    everything else left-aligned, commas lined up, no space after "{")
  * runs of // comment lines become one block:
        /* Header
         * Body
         *   indented body (2 spaces per level)
         * Footer */

Enforced on firmware/Darko_MP3_Firmware_Source/, firmware/lib/DarkoMP3Board/src/, firmware/tests/ (C/C++)
and software/tools/*.py (Black, line length 120, from software/pyproject.toml; pip install black). Other text files
(Markdown, ini, csv, json) only get the whitespace rules: no trailing
whitespace and a final newline.
"""

import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPP_DIRS = ["firmware/Darko_MP3_Firmware_Source", "firmware/lib/DarkoMP3Board/src", "firmware/tests"]
PY_GLOBS = ["software/tools/*.py"]  # formatted with Black (both styles)
TEXT_GLOBS = [
    "*.md",
    "*/*.md",
    "*/*/*.md",
    "*/*/*/*.md",
    "firmware/*.ini",
    "software/*.toml",
    ".gitignore",
    ".editorconfig",
    "firmware/.clang-format",
    "firmware/lib/*/library.properties",
    "software/tools/*.clang-format",
    "hardware/*.csv",
    "firmware/.vscode/*.json",
]
COLUMN_LIMIT = 120
HOUSE_STYLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "house-style.clang-format")
TAB_WIDTH = 4
TERMINAL = re.compile(r"^(return\b|break;|continue;|throw\b)")


# ---- Finding clang-format ---------------------------------------------------


def find_clang_format():
    for candidate in [os.environ.get("CLANG_FORMAT"), shutil.which("clang-format")]:
        if candidate and os.path.exists(candidate):
            return candidate
    # Bundled with the VS Code C/C++ extension
    pattern = os.path.join(
        os.path.expanduser("~"), ".vscode", "extensions", "ms-vscode.cpptools-*", "LLVM", "bin", "clang-format*"
    )
    found = sorted(glob.glob(pattern))
    if found:
        return found[-1]
    sys.exit("clang-format not found: install LLVM, or set CLANG_FORMAT to its path")


# ---- Small parsing helpers --------------------------------------------------


def split_indent(line):
    rest = line.lstrip("\t")
    return len(line) - len(rest), rest


def width(tabs, text):
    return tabs * TAB_WIDTH + len(text)


def scan(text):
    """Yields (index, char, in_code) for text, tracking string and char literals."""
    quote = None
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                yield i, c, False
                i += 1
                if i < len(text):
                    yield i, text[i], False
            elif c == quote:
                quote = None
                yield i, c, False
            else:
                yield i, c, False
        elif c in "\"'":
            quote = c
            yield i, c, False
        else:
            yield i, c, True
        i += 1


def has_comment(text):
    prev = ""
    for _, c, code in scan(text):
        if code and prev == "/" and c in "/*":
            return True
        prev = c if code else ""
    return False


def closing_paren(text, open_index):
    depth = 0
    for i, c, code in scan(text):
        if i < open_index or not code:
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def split_statements(body):
    """'a(); b = c; return d;' -> ['a();', 'b = c;', 'return d;'] (top level only)."""
    out, start, depth = [], 0, 0
    for i, c, code in scan(body):
        if not code:
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ";" and depth == 0:
            out.append(body[start : i + 1].strip())
            start = i + 1
    tail = body[start:].strip()
    return out if not tail else None


def simple_statement(text):
    if not text.endswith(";") or has_comment(text):
        return False
    if re.match(r"^(if|for|while|switch|else|do|case|default)\b", text):
        return False
    return all(c not in "{}" for _, c, code in scan(text) if code)


def guard_head(rest):
    """'if (cond) body' -> ('if (cond)', 'body'), or None."""
    if not rest.startswith("if ("):
        return None
    close = closing_paren(rest, 3)
    if close < 0:
        return None
    return rest[: close + 1], rest[close + 1 :].strip()


def case_head(rest):
    """'case A::B: body' -> ('case A::B:', 'body'), or None."""
    if not re.match(r"^(case\b|default\b)", rest):
        return None
    depth = 0
    for i, c, code in scan(rest):
        if not code:
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ":" and depth == 0:
            if rest[i + 1 : i + 2] == ":" or rest[i - 1 : i] == ":":
                continue
            return rest[: i + 1], rest[i + 1 :].strip()
    return None


def squeeze(text):
    """Collapses runs of spaces outside string literals (alignment padding)."""
    out, prev_space = [], False
    for _, c, code in scan(text):
        if code and c == " ":
            if prev_space:
                continue
            prev_space = True
        else:
            prev_space = False
        out.append(c)
    return "".join(out)


def one_line(stmts):
    stmts = [squeeze(s) for s in stmts]
    return stmts[0] if len(stmts) == 1 else "{" + " ".join(stmts) + "}"


# ---- Step 2a: collapse guard clauses and switch cases ------------------------


def take_body(lines, start, tabs, braced):
    """Statements of a block starting at lines[start]; returns (stmts, end index) or None."""
    stmts, i = [], start
    while i < len(lines):
        t, rest = split_indent(lines[i])
        if braced and t == tabs and rest == "}":
            return stmts, i + 1
        if not braced and (t <= tabs or rest == ""):
            return stmts, i
        if braced and rest == "":  # blank lines (e.g. after the opening brace) don't block collapsing
            i += 1
            continue
        if t != tabs + 1 or not simple_statement(rest):
            return None
        stmts.append(rest)
        i += 1
    return (stmts, i) if not braced else None


def collapse(lines):
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])

        # if (cond) {  ...  return x;  }   ->   if (cond) {...; return x;}
        g = guard_head(rest) if rest.endswith(" {") else None
        if g and g[1] == "{":
            body = take_body(lines, i + 1, tabs, braced=True)
            if body and 1 <= len(body[0]) <= 2 and TERMINAL.match(body[0][-1]):
                nxt = split_indent(lines[body[1]])[1] if body[1] < len(lines) else ""
                text = g[0] + " " + one_line(body[0])
                if not nxt.startswith("else") and width(tabs, text) <= COLUMN_LIMIT:
                    out.append("\t" * tabs + text)
                    i = body[1]
                    continue

        # case A:  ...  return x;   ->   case A: {...; return x;}
        c = case_head(rest)
        if c and c[1] in ("", "{"):
            body = take_body(lines, i + 1, tabs, braced=c[1] == "{")
            label = c[0]
            if body and body[0] and TERMINAL.match(body[0][-1]):
                if label.startswith("default"):  # default stays a block
                    out.append("\t" * tabs + label)
                    out.extend("\t" * (tabs + 1) + s for s in body[0])
                    i = body[1]
                    continue
                text = label + " " + one_line(body[0])
                if len(body[0]) <= 2 and width(tabs, text) <= COLUMN_LIMIT:
                    out.append("\t" * tabs + text)
                    i = body[1]
                    continue

        # default: stmt;   ->   default:  /  stmt;
        if c and c[0].startswith("default") and c[1] not in ("", "{"):
            out.append("\t" * tabs + c[0])
            out.append("\t" * (tabs + 1) + c[1])
            i += 1
            continue

        out.append(lines[i])
        i += 1
    return out


# ---- Step 2a': one declaration per line -------------------------------------

DECL = re.compile(
    r"^((?:(?:const|constexpr|static|inline|volatile|mutable|unsigned|signed|long|short)\s+)*"
    r"[A-Za-z_][\w:]*(?:<[^;=()]*>)?)\s+(.+);(\s*//.*)?$"
)
NOT_DECL = re.compile(
    r"^(return|case|default|if|else|for|while|do|switch|using|typedef|delete|goto|throw|" r"public|private|protected)\b"
)
DECLARATOR = re.compile(r"^[A-Za-z_]\w*(\s*(=.*|\{.*\}|\[.*\].*))?$")


def split_top_level(text, sep=","):
    out, start, depth = [], 0, 0
    for i, c, code in scan(text):
        if not code:
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == sep and depth == 0:
            out.append(text[start:i].strip())
            start = i + 1
    out.append(text[start:].strip())
    return out


def split_declarations(lines):
    out = []
    for line in lines:
        tabs, rest = split_indent(line)
        m = DECL.match(squeeze(rest)) if not NOT_DECL.match(rest) else None
        parts = split_top_level(m.group(2)) if m else []
        if len(parts) < 2 or not all(DECLARATOR.match(p) for p in parts):
            out.append(line)
            continue
        comment = (" " + m.group(3).strip()) if m.group(3) else ""
        for p in parts:
            out.append("\t" * tabs + m.group(1) + " " + p + ";" + comment)
    return out


# ---- Step 2b: align consecutive guards and cases ------------------------------


def parse_one_liner(rest):
    """-> (kind, head, exec statements, final statement, braced) or None."""
    if has_comment(rest):
        return None
    for kind, parsed in (("if", guard_head(rest)), ("case", case_head(rest))):
        if not parsed or not parsed[1] or parsed[1] == "{":
            continue
        head, body = parsed[0], squeeze(parsed[1])
        if kind == "case" and head.startswith("default"):
            return None
        if body.startswith("{") and body.endswith("}"):
            stmts = split_statements(body[1:-1])
            if not stmts:
                return None
            return kind, head, stmts[:-1], stmts[-1], len(stmts) > 1
        stmts = split_statements(body) if body.endswith(";") else None
        if not stmts:
            return None
        # clang-format may already have put several statements after a case label: brace them
        return kind, head, stmts[:-1], stmts[-1], len(stmts) > 1
    return None


def align(lines):
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        first = parse_one_liner(rest)
        if not first:
            out.append(lines[i])
            i += 1
            continue
        group = [first]
        j = i + 1
        while j < len(lines):
            t, r = split_indent(lines[j])
            p = parse_one_liner(r) if t == tabs else None
            if not p or p[0] != first[0]:
                break
            group.append(p)
            j += 1
        if len(group) > 1 and j < len(lines) and split_indent(lines[j])[1].startswith("else"):
            group.pop()  # an if with an else isn't a guard clause
            j -= 1
        head_w = max(len(g[1]) for g in group)
        execs = ["{" + " ".join(g[2]) if g[4] else "" for g in group]
        exec_w = max(len(e) for e in execs)
        for g, e in zip(group, execs):
            final = g[3] + ("}" if g[4] else "")
            if len(group) == 1:
                text = g[1] + " " + (e + " " if e else "") + final
            elif exec_w:
                text = g[1].ljust(head_w) + " " + e.ljust(exec_w) + " " + final
            else:
                text = g[1].ljust(head_w) + " " + final
            out.append("\t" * tabs + text)
        i = j
    return out


# ---- Step 2c: aligned brace-initializer tables ------------------------------

NUMBER = re.compile(r"^-?(0[xX][0-9a-fA-F]+|\d+(\.\d*)?)([uUlLfF]*)$")


def table_row(rest):
    """'{1, "a", X},' -> (['1', '"a"', 'X'], ',') for a one-line brace row, else None."""
    if not rest.startswith("{") or ";" in rest or has_comment(rest):
        return None
    depth, close = 0, -1
    for i, c, code in scan(rest):
        if not code:
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                close = i
                break
    suffix = rest[close + 1 :] if close > 0 else None
    if suffix not in ("", ","):
        return None
    cells, start, depth = [], 1, 0
    inner = rest[:close]
    for i, c, code in scan(inner):
        if not code or i == 0:
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            cells.append(inner[start:i].strip())
            start = i + 1
    cells.append(inner[start:].strip())
    return (cells, suffix) if len(cells) >= 2 and all(cells) else None


def align_tables(lines):
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        first = table_row(rest)
        if not first:
            out.append(lines[i])
            i += 1
            continue
        rows, j = [first], i + 1
        while j < len(lines):
            t, r = split_indent(lines[j])
            row = table_row(r) if t == tabs else None
            if not row or len(row[0]) != len(first[0]):
                break
            rows.append(row)
            j += 1
        if len(rows) < 2:
            out.append(lines[i])
            i += 1
            continue
        cols = list(zip(*[r[0] for r in rows]))
        widths = [max(len(c) for c in col) for col in cols]
        kinds = ["num" if all(NUMBER.match(c) for c in col) else "left" for col in cols]
        for cells, suffix in rows:
            padded = []
            for c, w, k in zip(cells, widths, kinds):
                padded.append(c.rjust(w) if k == "num" else c.ljust(w))
            out.append("\t" * tabs + "{" + ", ".join(padded) + "}" + suffix)
        i = j
    return out


# ---- Step 2d: comment blocks ------------------------------------------------


def comment_blocks(lines):
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        if not rest.startswith("//") or "clang-format" in rest:
            out.append(lines[i])
            i += 1
            continue
        run = []
        while i < len(lines):
            t, r = split_indent(lines[i])
            if t != tabs or not r.startswith("//") or "clang-format" in r:
                break
            run.append(r[3:] if r.startswith("// ") else r[2:])
            i += 1
        ind = "\t" * tabs
        if len(run) == 1:
            out.append(ind + "// " + run[0] if run[0] else ind + "//")
            continue
        for k, text in enumerate(run):
            lead = "/* " if k == 0 else " * "
            line = ind + lead + text
            if k == len(run) - 1:
                line = (line if text else ind + " *") + " */"
            out.append(line.rstrip() if k < len(run) - 1 else line)
    return out


def comment_indents(lines):
    """Inside /* * */ blocks, indented lines use 2 spaces per level."""
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        if not rest.startswith("/* ") or "*/" in rest:
            out.append(lines[i])
            i += 1
            continue
        block = [(tabs, "/* ", rest[3:])]
        i += 1
        while i < len(lines):
            t, r = split_indent(lines[i])
            if not r.startswith(" *") or r.startswith(" */"):
                break
            block.append((t, " * ", r[3:] if r.startswith(" * ") else r[2:]))
            i += 1
            if r.endswith("*/"):
                break
        steps = sorted({len(text) - len(text.lstrip(" ")) for _, _, text in block if text.strip()} - {0})
        for t, lead, text in block:
            spaces = len(text) - len(text.lstrip(" "))
            if spaces and text.strip():
                text = "  " * (steps.index(spaces) + 1) + text.lstrip(" ")
            out.append(("\t" * t + lead + text).rstrip() if text else "\t" * t + lead.rstrip())
    return out


# ---- Step 2e: blank lines between statement sections ------------------------

SKIP_BLOCK = re.compile(r"^(namespace|class|struct|union|enum|extern|switch)\b|(=|return|\(|,)\s*\{$|^\{$")
BRANCH = re.compile(r"^(if|else|for|while|do|switch|try)\b")
EXIT = re.compile(r"^(return\b|break;|continue;|throw\b|goto\b)")
MODIFY = re.compile(
    r"^(\+\+|--)[\w.\->\[\]]+;$|^[\w.\->\[\]*]+\s*(\+\+|--);$|^[\w.\->\[\]*]+\s*(\+|-|\*|/|%|&|\||\^|<<|>>)="
)
ASSIGN = re.compile(r"^[\w.\->\[\]*]+\s*=[^=]")
DECL_START = re.compile(
    r"^(?:(?:const|constexpr|static|auto|unsigned|signed|volatile)\s+)*[A-Za-z_][\w:]*(?:<.*>)?[*&]*\s+[*&]*[A-Za-z_]\w*\s*(=|;|\{|\(|\[)"
)
GUARD_EXIT = re.compile(r"(\breturn\b[^;]*|\bbreak|\bcontinue|\bthrow\b[^;]*);\}?$")


def code_part(text):
    """The text without a trailing // comment."""
    prev = ""
    for i, c, code in scan(text):
        if code and prev == "/" and c == "/":
            return text[: i - 1].rstrip()
        prev = c if code else ""
    return text.rstrip()


def statement_kind(first, multi_line):
    """Section a statement belongs to, from its first line."""
    if EXIT.match(first):
        return "exit"
    if first.startswith("if ") or first.startswith("if("):
        if not multi_line and GUARD_EXIT.search(first):
            return "guard"
        return "branch"
    if BRANCH.match(first):
        return "branch"
    if MODIFY.match(first):
        return "modification"
    if ASSIGN.match(first) or (DECL_START.match(first) and not first.startswith(("delete ", "new "))):
        return "variables"
    return "execution"


def blocks(lines):
    """(opener, closer, is_function) for each multi-line code block."""
    found, stack = [], []
    for i, line in enumerate(lines):
        depth_changes = []
        for _, c, code in scan(code_part(line)):
            if code and c == "{":
                depth_changes.append("{")
            elif code and c == "}":
                depth_changes.append("}")
        for ch in depth_changes:
            if ch == "{":
                stack.append(i)
            elif stack:
                start = stack.pop()
                if start != i:
                    found.append((start, i))
    found.sort()
    out = []
    for start, end in found:
        opener = code_part(split_indent(lines[start])[1])
        if not opener.endswith("{") or SKIP_BLOCK.search(opener):
            continue
        out.append((start, end))
    code_ranges = []
    result = []
    for start, end in out:
        inside = any(s < start and end < e for s, e in code_ranges)
        code_ranges.append((start, end))
        result.append((start, end, not inside and not re.search(r"\]\s*\(", lines[start])))
    return result


def sections(lines):
    """Blank line after every block's opening brace, and between consecutive statements of different
    sections (guards, variables, execution, modification, branches, exits). Nothing is reordered."""
    blank_before = set()
    for start, end, is_function in blocks(lines):
        tabs = split_indent(lines[end])[0] + 1
        if lines[start + 1].strip():
            blank_before.add(start + 1)
        stmts = []  # (first line incl. leading comments, kind, preceded by blank)
        lead, blank = None, False
        i = start + 1
        while i < end:
            t, rest = split_indent(lines[i])
            if not rest:
                lead, blank = None, True
            elif t == tabs and not rest.startswith(" "):
                if rest.startswith(("//", "/*")):
                    if lead is None:
                        lead = i
                elif not rest.startswith(
                    ("}", ")", "else", "#", "case ", "default:", "public:", "private:", "protected:")
                ):
                    j = i + 1
                    while j < end:
                        tj, rj = split_indent(lines[j])
                        if rj and tj <= tabs and not rj.startswith(" ") and not rj.startswith(("}", ")", "else")):
                            break
                        j += 1
                    while j - 1 > i and not lines[j - 1].strip():
                        j -= 1
                    kind = statement_kind(code_part(rest), j - i > 1)
                    stmts.append((lead if lead is not None else i, kind, blank))
                    lead, blank = None, False
                    i = j
                    continue
            elif rest.startswith("#"):
                lead = None
            i += 1
        for (_, prev_kind, _), (first, kind, blank) in zip(stmts, stmts[1:]):
            if kind != prev_kind and not blank:
                blank_before.add(first)
    for i, line in enumerate(lines[:-1]):  # switch bodies: blank line after the brace too (cases aren't split)
        rest = code_part(split_indent(line)[1])
        if rest.startswith("switch") and rest.endswith("{") and lines[i + 1].strip():
            blank_before.add(i + 1)
    out = []
    for i, line in enumerate(lines):
        if i in blank_before and out and out[-1] != "":
            out.append("")
        out.append(line)
    return out


# ---- Step 2g: align the bodies of consecutive one-line functions ------------

NOT_FUNCTION = re.compile(r"^(if|else|for|while|do|switch|case|default|return|try|catch)\b")
FN_TAIL = re.compile(r"\)(\s+(const|override|noexcept|final))*\s*$")


def one_line_function(rest):
    """'float up() { return x; } // c' -> ('float up()', '{ return x; }', ' // c'), else None."""
    code = code_part(rest)
    if NOT_FUNCTION.match(code) or not code.endswith("}"):
        return None
    for i, c, is_code in scan(code):
        if is_code and c == "{":
            head = code[:i].rstrip()
            if not FN_TAIL.search(head) or "=" in head[: head.find("(")]:
                return None
            return head, code[i:], rest[len(code) :]
    return None


def align_functions(lines):
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        group, j = [], i
        while j < len(lines):
            t, r = split_indent(lines[j])
            parts = one_line_function(r) if t == tabs and r else None
            if not parts:
                break
            group.append(parts)
            j += 1
        if len(group) < 2:
            out.append(lines[i])
            i += 1
            continue
        head_w = max(len(h) for h, _, _ in group)
        code = [h.ljust(head_w) + " " + b for h, b, _ in group]
        comment_col = (
            max(len(c) for c, (_, _, cm) in zip(code, group) if cm.strip())
            if any(cm.strip() for _, _, cm in group)
            else 0
        )
        for c, (_, _, cm) in zip(code, group):
            out.append("\t" * tabs + (c.ljust(comment_col) + " " + cm.strip() if cm.strip() else c))
        i = j
    return out


# ---- Step 2f: waterfall object declarations ---------------------------------

OBJECT_DECL = re.compile(
    r"^((?:(?:static|const|constexpr|thread_local)\s+)*[A-Za-z_][\w:]*(?:<[^;()]*>)?[*&]?\s+)" r"([A-Za-z_]\w*)\("
)
PARAM_LIKE = re.compile(
    r"^(?:const\s+)?(?:unsigned\s+|signed\s+)?[A-Za-z_][\w:]*(?:<.*>)?[\s*&]+[A-Za-z_]\w*(\s*=.*)?$|"
    r"^(?:const\s+)?(void|bool|char|short|int|long|float|double|size_t|u?int\d+_t|std::string)[\s*&]*$"
)


def waterfall(lines):
    """Object declarations with 2+ constructor arguments, one argument per line:
         Type name(
             arg1,
             arg2
         );
    Arguments start 4 columns after the object name; ");" lines up with the declaration."""
    out, i = [], 0
    while i < len(lines):
        tabs, rest = split_indent(lines[i])
        m = OBJECT_DECL.match(rest) if not NOT_DECL.match(rest) else None
        if not m:
            out.append(lines[i])
            i += 1
            continue
        # Gather the statement up to the matching ')' (continuation lines: same tabs + spaces).
        j, text = i, rest
        open_at = m.end() - 1
        close = closing_paren(text, open_at)
        nested = False
        while close < 0 and j + 1 < len(lines):
            tj, rj = split_indent(lines[j + 1])
            open_braces = sum(1 if c == "{" else -1 if c == "}" else 0 for _, c, code in scan(text) if code)
            if tj > tabs and open_braces > 0:
                nested = True  # multi-line lambda or block inside: leave alone
                break
            if tj < tabs or (tj == tabs and not rj.startswith((" ", ")"))) or not rj:
                break
            j += 1
            text += " " + rj.strip()
            close = closing_paren(text, open_at)
        tail = text[close + 1 :].strip() if close >= 0 else ""
        code_tail, comment = tail, ""
        if "//" in tail:
            code_tail, comment = tail.split("//", 1)[0].strip(), " //" + tail.split("//", 1)[1]
        args = split_top_level(text[open_at + 1 : close]) if close >= 0 else []
        if (
            nested
            or close < 0
            or code_tail != ";"
            or len(args) < 2
            or not all(args)
            or any(PARAM_LIKE.match(a) for a in args)
        ):
            out.extend(lines[i : j + 1])
            i = j + 1
            continue
        pad = " " * (len(m.group(1)) + 4)
        out.append("\t" * tabs + m.group(1) + m.group(2) + "(")
        for k, a in enumerate(args):
            out.append("\t" * tabs + pad + squeeze(a) + ("," if k < len(args) - 1 else ""))
        out.append("\t" * tabs + ");" + comment)
        i = j + 1
    return out


# ---- File header --------------------------------------------------------------


def file_header(path, lines):
    """Puts '// <file name>' and a blank line first; returns (lines, problem or None)."""
    name = "// " + os.path.basename(path)
    while lines and lines[0] == "":
        lines.pop(0)
    if not lines or lines[0] != name:
        if lines and re.match(r"^// \S+\.(h|hpp|c|cpp)$", lines[0]):
            lines.pop(0)  # header with a stale name
            while lines and lines[0] == "":
                lines.pop(0)
        lines = [name, ""] + lines
    elif len(lines) < 2 or lines[1] != "":
        lines.insert(1, "")
    i = 2
    if i >= len(lines) or not lines[i].startswith(("//", "/*")):
        return lines, "missing a description comment after the file name"
    while i < len(lines) and lines[i] != "":
        i += 1
    if i + 1 >= len(lines) or not lines[i + 1].startswith("#"):
        return lines, "description must be followed by a blank line and the # directives"
    return lines, None


# ---- Driver -----------------------------------------------------------------


def tidy(text):
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def format_pass(path, clang_format, text):
    base = subprocess.run(
        [clang_format, "--style=file:" + HOUSE_STYLE, "--assume-filename=" + path],
        input=tidy("\n".join(split_declarations(tidy(text).split("\n")[:-1]))),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        check=True,
    ).stdout
    lines, problem = file_header(path, tidy(base).split("\n")[:-1])
    if path.endswith((".cpp", ".c")):
        lines = waterfall(lines)
    lines = comment_indents(comment_blocks(align_tables(align_functions(align(sections(collapse(lines)))))))
    return tidy("\n".join(lines)), problem


def format_standard(path, clang_format):
    """Plain clang-format with firmware/.clang-format (what Shift+Alt+F does in VS Code)."""
    src = open(path, encoding="utf-8").read()
    out = subprocess.run(
        [clang_format, "--style=file", "--assume-filename=" + path],
        input=src,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        check=True,
    ).stdout
    return src, tidy(out), None


def format_cpp(path, clang_format):
    """Two passes: blank lines added by the first change what clang-format aligns in the second."""
    src = open(path, encoding="utf-8").read()
    once, _ = format_pass(path, clang_format, src)
    twice, problem = format_pass(path, clang_format, once)
    return src, twice, problem


def format_python(path):
    """Black, configured by pyproject.toml (line length 120)."""
    src = open(path, encoding="utf-8").read()
    try:
        out = subprocess.run(
            [sys.executable, "-m", "black", "-q", "--stdin-filename", path, "-"],
            input=src,
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=ROOT,
            check=True,
        ).stdout
    except subprocess.CalledProcessError as e:
        sys.exit("black failed on " + path + ": " + (e.stderr or "").strip() + " (is it installed? pip install black)")
    return src, out


def write_file(path, text):
    """Rewrite in place ("r+", not "w"): Windows refuses "w" on a hidden file such as the root .gitignore."""
    with open(path, "r+", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.truncate()


def main():
    args = sys.argv[1:]
    check = "--check" in args
    style = "standard"
    if "--style" in args:
        i = args.index("--style")
        style = args[i + 1] if i + 1 < len(args) else ""
    if style not in ("standard", "house"):
        sys.exit("--style must be standard or house")
    formatter = format_cpp if style == "house" else format_standard
    clang_format = find_clang_format()
    changed, problems = [], []

    cpp = []
    for d in CPP_DIRS:
        for ext in ("*.h", "*.hpp", "*.c", "*.cpp"):
            cpp += glob.glob(os.path.join(ROOT, d, "**", ext), recursive=True)
    for path in sorted(cpp):
        before, after, problem = formatter(path, clang_format)
        if problem:
            problems.append((path, problem))
        if before != after:
            changed.append(path)
            if not check:
                write_file(path, after)

    py = set()
    for g in PY_GLOBS:
        py.update(glob.glob(os.path.join(ROOT, g)))
    for path in sorted(py):
        before, after = format_python(path)
        if before != after:
            changed.append(path)
            if not check:
                write_file(path, after)

    text = set()
    for g in TEXT_GLOBS:
        text.update(glob.glob(os.path.join(ROOT, g)))
    for path in sorted(text):
        before = open(path, encoding="utf-8").read()
        after = tidy(before)
        if before != after:
            changed.append(path)
            if not check:
                write_file(path, after)

    for path in changed:
        print(("needs formatting: " if check else "formatted: ") + os.path.relpath(path, ROOT))
    for path, problem in problems:
        print("header: " + os.path.relpath(path, ROOT) + ": " + problem)
    if (check and changed) or problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
