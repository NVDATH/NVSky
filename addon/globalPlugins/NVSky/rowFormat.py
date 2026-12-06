"""
Row templates: plain text with $variables and optional [groups]. Portable leaf module (standard
library only; error texts go through the _() of the host add-on).

  $name or ${name}   a variable; ${name} when letters follow it
  [ ... ]            an optional group, left out when a variable directly inside it is empty
  |                  splits the row into columns (outside groups only)
  \\$ \\[ \\] \\| \\\\   a literal $ [ ] | or backslash

A $ that is not followed by a name is a literal $. Each cell is one line: runs of white space
collapse to one space and the ends are trimmed.
"""
import re
from functools import lru_cache

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class TemplateError(ValueError):
    pass


@lru_cache(maxsize=256)
def compile_template(text):
    """Nodes of a template: ("text", str), ("var", name), ("group", [nodes]) or ("sep", None). Raises TemplateError."""
    pos = 0
    size = len(text)

    def parse(depth):
        nonlocal pos
        nodes = []
        buf = []

        def flush():
            if buf:
                nodes.append(("text", "".join(buf)))
                buf.clear()

        while pos < size:
            ch = text[pos]
            if ch == "\\" and pos + 1 < size and text[pos + 1] in "$[]|\\":
                buf.append(text[pos + 1])
                pos += 2
            elif ch == "$" and text[pos + 1:pos + 2] == "{":
                end = text.find("}", pos)
                name = text[pos + 2:end] if end != -1 else ""
                if end == -1 or not _NAME.fullmatch(name):
                    # Translators: Template error. ${user} is an example of a variable in braces and must stay as is.
                    raise TemplateError(_("Put a variable name between the braces, like ${user}."))
                flush()
                nodes.append(("var", name))
                pos = end + 1
            elif ch == "$" and _NAME.match(text, pos + 1):
                name = _NAME.match(text, pos + 1).group()
                flush()
                nodes.append(("var", name))
                pos += 1 + len(name)
            elif ch == "[":
                pos += 1
                inner = parse(depth + 1)
                flush()
                nodes.append(("group", inner))
            elif ch == "|" and depth == 0:
                flush()
                nodes.append(("sep", None))
                pos += 1
            elif ch == "]":
                if depth == 0:
                    # Translators: Template error.
                    raise TemplateError(_("There is a ] without a [ before it."))
                pos += 1
                flush()
                return nodes
            else:
                buf.append(ch)
                pos += 1
        if depth:
            # Translators: Template error.
            raise TemplateError(_("A [ is not closed with a ]."))
        flush()
        return nodes

    return parse(0)


def variables_used(nodes):
    names = set()
    for kind, data in nodes:
        if kind == "var":
            names.add(data)
        elif kind == "group":
            names |= variables_used(data)
    return names


def _render(nodes, values):
    out = []  # (text, from a variable)
    missing = False
    for kind, data in nodes:
        if kind == "text":
            out.append((data, False))
        elif kind == "var":
            value = values.get(data)
            value = "" if value is None else str(value)
            if not value:
                missing = True
            out.append((value, True))
        else:
            inner, innerMissing = _render(data, values)
            if not innerMissing:
                out.extend(inner)
    return out, missing


_EDGE = " ,;"


def _join(pieces):
    """The text of a cell. Template text left at either end next to an empty variable is dropped when it holds only spaces, commas and semicolons."""
    pieces = [list(p) for p in pieces]
    for end in (0, -1):
        while pieces:
            text, fromVariable = pieces[end]
            if fromVariable:
                if text.strip():
                    break
                pieces.pop(end)
                continue
            text = text.lstrip(_EDGE) if end == 0 else text.rstrip(_EDGE)
            if text:
                pieces[end][0] = text
                break
            pieces.pop(end)
    return "".join(text for text, _fromVariable in pieces)


def split_columns(template):
    """The nodes of each column (columns are split at |). A template with an error gives []."""
    try:
        nodes = compile_template(template)
    except TemplateError:
        return []
    columns = [[]]
    for node in nodes:
        if node[0] == "sep":
            columns.append([])
        else:
            columns[-1].append(node)
    return columns


def sole_variable(column):
    """The name when the column is one variable and nothing else (white space around it ignored), else None."""
    parts = [n for n in column if not (n[0] == "text" and not n[1].strip())]
    return parts[0][1] if len(parts) == 1 and parts[0][0] == "var" else None


def render_cells(template, values):
    """One text per column (columns are split at |); empty columns stay, so positions line up. A template with an error gives []."""
    cells = []
    for column in split_columns(template):
        pieces, _missing = _render(column, values)
        cells.append(" ".join(_join(pieces).split()))
    return cells


def render(template, values, separator="; "):
    """The whole row as one text: the non-empty columns joined, as a screen reader reads them."""
    return separator.join(cell for cell in render_cells(template, values) if cell)


def validate(template, known):
    """None when the template is fine, else the problem in words. `known`: the variable names allowed."""
    try:
        nodes = compile_template(template)
    except TemplateError as e:
        return str(e)
    unknown = sorted(variables_used(nodes) - set(known))
    if unknown:
        # Translators: Template error. {} is a comma-separated list of unknown variables such as $foo, $bar.
        return _("Unknown variable: {}.").format(", ".join("$" + n for n in unknown))
    return None
