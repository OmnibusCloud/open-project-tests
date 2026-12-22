"""The functions of a Rust project that have a branch of their own, outside its tests: [file, first line, last line, name]. Needs tree-sitter and tree-sitter-rust."""
import os, subprocess
import tree_sitter, tree_sitter_rust
BRANCHES = {"if_expression", "match_expression", "while_expression", "for_expression", "loop_expression"}
APART = {"function_item", "closure_expression", "impl_item", "trait_item", "mod_item"}


def functions(root):
    parser = tree_sitter.Parser(tree_sitter.Language(tree_sitter_rust.language()))
    found = []
    for name in subprocess.run(["git", "ls-files", "-z", "*.rs"], cwd=root, capture_output=True, check=True).stdout.decode().split("\0"):
        parts = name.split("/")
        if not name or any(p in ("tests", "test", "benches", "examples") for p in parts[:-1]) or parts[-1] in ("tests.rs", "test.rs", "build.rs"):
            continue
        with open(os.path.join(root, name), "rb") as f:
            text = f.read()
        visit(parser.parse(text).root_node, name, found)
    return found


def visit(node, file, found):
    attributes = []
    for child in node.children:
        if child.type == "attribute_item":
            attributes.append(child.text.decode("utf-8", "replace").replace(" ", ""))
            continue
        if child.type in ("line_comment", "block_comment"):
            continue
        ours, attributes = attributes, []
        if child.type in ("function_item", "mod_item") and any("cfg(test)" in a or a in ("#[test]", "#[bench]") or a.endswith("::test]") or "cfg(all(test" in a for a in ours):
            continue
        if child.type == "function_item":
            body = child.child_by_field_name("body")
            if body and own(body):
                found.append([file, child.start_point[0] + 1, child.end_point[0] + 1, child.child_by_field_name("name").text.decode()])
        visit(child, file, found)


def own(node):
    """Whether there is a branch here that belongs to no function inside."""
    for child in node.children:
        if child.type in APART:
            continue
        if child.type in BRANCHES or child.type == "let_declaration" and child.child_by_field_name("alternative") or child.type == "binary_expression" and child.child_by_field_name("operator").type in ("&&", "||"):
            return True
        if own(child):
            return True
    return False


def at(table):
    """(file, line) -> the number of the smallest function there."""
    by_file = {}
    for i, (file, first, last, _) in enumerate(table):
        by_file.setdefault(file, []).append((last - first, first, last, i))
    for rows in by_file.values():
        rows.sort()
    return lambda file, line: next((i for _, first, last, i in by_file.get(file, ()) if first <= line <= last), None)
