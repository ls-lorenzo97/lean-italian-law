"""The hand-written Lean modules, as the build and the axiom audits see them."""
import os
import re

import gen_checks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def source(module):
    parts = module.split(".")
    return read(*parts[:-1], parts[-1] + ".lean")


def hand_written():
    """The modules under ItLaw/, by name."""
    found = []
    for folder, _, files in os.walk(os.path.join(ROOT, "ItLaw")):
        for fn in files:
            if fn.endswith(".lean"):
                found.append(os.path.relpath(os.path.join(folder, fn), ROOT)[:-len(".lean")].replace(os.sep, "."))
    return sorted(found)


def code_of(text):
    """A Lean file without its comments. A block comment, which may hold another, leaves one blank; a line
    comment leaves nothing. A string is not known for one: "/-" inside it opens a comment here."""
    out, depth, i = [], 0, 0
    while i < len(text):
        two = text[i:i + 2]
        if two == "/-":
            depth, i = depth + 1, i + 2
        elif two == "-/" and depth:
            depth, i = depth - 1, i + 2
            if not depth:
                out.append(" ")
        elif depth:
            i += 1
        elif two == "--":
            while i < len(text) and text[i] != "\n":
                i += 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def imports(text):
    """The modules a Lean file imports."""
    return re.findall(r"^import[ \t]+(\S+)", code_of(text), flags=re.M)


def out_of_place(text):
    """The lines that hold the word "theorem", outside the comments, anywhere but at their start with a
    blank after it."""
    return [line.strip() for line in code_of(text).split("\n")
            if len(re.findall(r"\btheorem\b", line)) > line.startswith("theorem ")]


def printed(audit):
    return [line.split()[2] for line in read(audit).splitlines() if line.startswith("#print axioms ")]


def test_what_stands_in_a_comment_is_neither_an_import_nor_a_theorem():
    text = ("/- not yet:\nimport A.B\n/- nor\nimport A.C\n-/\nimport A.D\n-/\n"
            "import C.D  \n-- import E.F /-\nimport G\n")
    assert imports(text) == ["C.D", "G"]
    text = "/-- The\n  theorem of the title. -/\n@[simp]\ntheorem a : True := trivial\n-- private theorem b\n"
    assert out_of_place(text) == []


def test_a_theorem_the_tools_would_not_list_is_found():
    for line in ("private theorem a : True := trivial",
                 "@[simp] theorem a : True := trivial",
                 "@[simp, foo [bar]] theorem a : True := trivial",
                 "  theorem a : True := trivial",
                 "\ttheorem a : True := trivial",
                 "theorem\ta : True := trivial",
                 "/-- The title. -/theorem a : True := trivial",
                 "set_option maxRecDepth 9 in theorem a : True := trivial",
                 "theorem a : True := trivial theorem b : True := trivial"):
        assert len(out_of_place("theorem z : True := trivial\n" + line + "\n")) == 1, line
    assert out_of_place("theorem\n  a : True := trivial\n") == ["theorem"]


def test_the_root_module_reaches_every_hand_written_module():
    # CI builds ItLaw from ItLaw.lean, and Audit.lean and AuditChecks.lean import that root. A module the
    # root does not reach is not compiled there, and an audit that names one of its theorems does not compile.
    seen, todo = set(), ["ItLaw"]
    while todo:
        module = todo.pop()
        if module not in seen and module.split(".")[0] == "ItLaw":
            seen.add(module)
            todo += imports(source(module))
    assert len(hand_written()) > 1
    assert [m for m in hand_written() if m not in seen] == []


def test_no_hand_written_theorem_stands_where_the_tools_do_not_look():
    # tools/generate.py and tools/gen_checks.py list a theorem where a line begins with "theorem" and a blank.
    # One that is indented, or follows "private", an attribute or the end of a comment on its line, would
    # stay out of the audits. Outside the comments, the word stands nowhere else in these files.
    assert {m: out_of_place(source(m)) for m in hand_written() if out_of_place(source(m))} == {}


def test_the_audit_of_the_codes_names_the_theorems_listed_from_the_files():
    # tools/generate.py lists the theorems of Gen/ and ItLaw/ into Audit.lean with a loop of its own.
    # gen_checks.theorems_in reads a file line by line as that loop does; the two part only on a line that
    # is "end" and blanks inside a namespace, where that loop stops with an error. The committed file is
    # the list.
    found = gen_checks.theorems_in([os.path.join(ROOT, "Gen"), os.path.join(ROOT, "ItLaw")])
    assert len(found) > 100
    assert printed("Audit.lean") == found


def test_the_audit_of_the_checks_names_the_theorems_listed_from_the_files():
    # tools/gen_checks.py lists the theorems of GenChecks/ and ItLaw/Checks/ into AuditChecks.lean.
    found = gen_checks.theorems_in([gen_checks.OUT, os.path.join(ROOT, "ItLaw", "Checks")])
    assert len(found) > 100
    assert printed("AuditChecks.lean") == found
