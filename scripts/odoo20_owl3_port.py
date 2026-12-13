#!/usr/bin/env python3
"""Portage mécanique Owl 2 (Odoo 17/18/19) → Owl 3 (Odoo 20) d'un module : JS + templates XML.

    python3 scripts/odoo20_owl3_port.py addons/<module>/static/src

JS   : useState→proxy, useRef("x")→signal.ref() (+ t-ref="this.xRef"), static props→props = useProps({t.…}),
       useEffect(fn, deps)→useOnChange(deps, fn, {initialRun:false}), this.render() retiré, import @odoo/owl recalculé.
XML  : t-esc→t-out, préfixe « this. » devant les membres du composant dans les expressions (Owl 3 ne résout plus les
       identifiants nus sur l'instance), variables de boucle / t-set laissées telles quelles.
Relire ensuite à la main : effets qui touchent le DOM (initialRun), props héritées, slots, t-ref.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1])
TYPE_MAP = {"String": "t.string()", "Number": "t.number()", "Boolean": "t.boolean()", "Function": "t.function()",
            "Object": "t.any()", "Array": "t.array(t.any())", "Date": "t.any()"}
KEYWORDS = {"true", "false", "null", "undefined", "typeof", "new", "this", "in", "of", "instanceof", "window",
            "document", "Math", "JSON", "Object", "Array", "String", "Number", "Date", "console", "Boolean", "parseInt",
            "parseFloat", "isNaN", "Promise", "Set", "Map", "arguments", "ev", "event"}
SKIP_ATTRS = {"t-name", "t-inherit", "t-inherit-mode", "t-as", "t-set", "t-set-slot", "t-slot", "t-translation",
              "owl", "position", "expr", "t-call", "t-ref", "t-key", "t-model", "t-component", "t-tag"}


def match_paren(src, start):
    depth, i, in_str, esc = 0, start, None, False
    while i < len(src):
        c = src[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == in_str:
                in_str = None
        elif c in "\"'`":
            in_str = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("parenthèse non fermée")


def split_args(inner):
    args, depth, cur, in_str, esc = [], 0, "", None, False
    for c in inner:
        if in_str:
            cur += c
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == in_str:
                in_str = None
            continue
        if c in "\"'`":
            in_str = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            args.append(cur)
            cur = ""
        else:
            cur += c
    if cur.strip():
        args.append(cur)
    return [a.strip() for a in args]


def port_props(block):
    out = []
    for line in block.splitlines():
        m = re.match(r"^(\s*)(\w+):\s*(.+?),?\s*$", line)
        if not m:
            out.append(line)
            continue
        indent, key, val = m.groups()
        val = val.rstrip(",").strip()
        opt = re.match(r"^\{\s*optional:\s*true\s*,\s*type:\s*(\w+)\s*\}$", val) or re.match(r"^\{\s*type:\s*(\w+)\s*,\s*optional:\s*true\s*\}$", val)
        if opt and opt.group(1) in TYPE_MAP:
            new = TYPE_MAP[opt.group(1)] + ".optional()"
        elif val in TYPE_MAP:
            new = TYPE_MAP[val]
        else:
            new = val
        out.append(f"{indent}{key}: {new},")
    return "\n".join(out)


def port_js(path, refs):
    src = path.read_text()
    orig = src
    src = src.replace("useState(", "proxy(")
    # useRef("name") → signal.ref() ; mémorise name → attribut pour les templates
    def repl_ref(m):
        refs[m.group(2)] = m.group(1)
        return f"this.{m.group(1)} = signal.ref()"
    src = re.sub(r'this\.(\w+)\s*=\s*useRef\(\s*"([^"]+)"\s*\)', repl_ref, src)
    # .el d'une ref → appel
    for attr in set(refs.values()):
        src = re.sub(rf"this\.{attr}\.el\b", f"this.{attr}()", src)
    def repl_props(m):
        return f"{m.group(1)}props = useProps({{{port_props(m.group(2))}}});"
    src = re.sub(r"^(\s*)static props = \{(.*?)\};", repl_props, src, flags=re.S | re.M)
    if "useProps(" not in src:
        src = re.sub(r"^(export )?class \w+ extends Component \{", lambda m: m.group(0) + "\n    props = useProps();", src, count=1, flags=re.M)
    pos = 0
    while True:
        i = src.find("useEffect(", pos)
        if i < 0:
            break
        end = match_paren(src, i + len("useEffect"))
        args = split_args(src[i + len("useEffect("):end - 1])
        if len(args) == 2:
            indent = re.search(r"([ \t]*)$", src[:i]).group(1)
            new = f"useOnChange(\n{indent}  {args[1]},\n{indent}  {args[0]},\n{indent}  {{ initialRun: false }},\n{indent})"
            src = src[:i] + new + src[end:]
            pos = i + len(new)
        else:
            pos = end
    src = re.sub(r"\n[ \t]*this\.render\(\);[ \t]*(//[^\n]*)?", "", src)
    names = ["Component", "markup", "onMounted", "onWillStart", "onWillUnmount", "onWillUpdateProps", "onWillRender",
             "onRendered", "onPatched", "onWillDestroy", "onError", "proxy", "signal", "status", "t", "toRaw",
             "useOnChange", "useEffect", "useProps", "useSubEnv", "useChildSubEnv", "useComponent", "useEnv", "xml"]
    body = re.sub(r'^import\s*\{[^}]*\}\s*from "@odoo/owl";\n', "", src, flags=re.M | re.S)
    used = [n for n in names if re.search(rf"(?<![\w.]){re.escape(n)}\b", body) and (n != "t" or re.search(r"\bt\.(string|number|boolean|function|any|array|object)\(", body))]
    src = re.sub(r'^import\s*\{[^}]*\}\s*from "@odoo/owl";', f'import {{ {", ".join(used)} }} from "@odoo/owl";', src, count=1, flags=re.M | re.S)
    if src != orig:
        path.write_text(src)
        return True
    return False


def collect_members(js_files):
    members = set()
    for p in js_files:
        s = p.read_text()
        members |= set(re.findall(r"this\.(\w+)\s*=", s))
        members |= set(re.findall(r"^\s{2,4}(?:async\s+)?(?:get\s+)?(\w+)\s*\([^)]*\)\s*\{", s, flags=re.M))
        members |= set(re.findall(r"^\s{2,4}(\w+)\s*=\s*", s, flags=re.M))
    members |= {"props", "state", "env"}
    members -= {"constructor", "setup", "if", "for", "while", "switch", "return", "function", "static", "render", "super"}
    return members


def fix_expr(expr, members, locals_):
    def repl(m):
        name = m.group(1)
        if name in members and name not in locals_ and name not in KEYWORDS:
            return "this." + name
        return name
    out = []
    for part in re.split(r"""('[^']*'|"[^"]*"|`[^`]*`)""", expr):
        if part[:1] in "'\"`":
            out.append(part)
        else:
            out.append(re.sub(r"(?<![\w.$])([A-Za-z_$]\w*)(?![\w$]|\s*:(?!:))", repl, part))
    return "".join(out)


def port_xml(path, members, refs):
    s = path.read_text()
    orig = s
    s = s.replace("t-esc=", "t-out=")
    for name, attr in refs.items():
        s = s.replace(f't-ref="{name}"', f't-ref="this.{attr}"')
    locals_ = set(re.findall(r't-as="(\w+)"', s)) | set(re.findall(r't-set="(\w+)"', s)) | set(re.findall(r't-set-slot="(\w+)"', s))
    locals_ |= {l + suf for l in list(locals_) for suf in ("_index", "_first", "_last", "_value")}

    def tag_repl(m):
        tag, attrs = m.group(1), m.group(2)
        comp = tag[:1].isupper()

        def attr_repl(mm):
            name, q, val = mm.group(1), mm.group(2), mm.group(3)
            if name in SKIP_ATTRS or not (name.startswith("t-") or comp):
                return mm.group(0)
            if name.startswith("t-attf-"):
                new = re.sub(r"(\{\{|#\{)(.*?)(\}\}|\})", lambda x: x.group(1) + fix_expr(x.group(2), members, locals_) + x.group(3), val)
            else:
                new = fix_expr(val, members, locals_)
            return f"{name}={q}{new}{q}"
        return f"<{tag}" + re.sub(r"([\w:.-]+)=([\"'])(.*?)\2", attr_repl, attrs, flags=re.S)
    s = re.sub(r"<([A-Za-z][\w.-]*)((?:\s+[\w:.-]+=(?:\"[^\"]*\"|'[^']*')|\s)*)", tag_repl, s, flags=re.S)
    if s != orig:
        path.write_text(s)
        return True
    return False


js_files = [p for p in ROOT.rglob("*.js") if "/lib/" not in str(p)]
xml_files = [p for p in ROOT.rglob("*.xml") if "/lib/" not in str(p)]
refs = {}
n_js = sum(port_js(p, refs) for p in sorted(js_files))
members = collect_members(js_files)
n_xml = sum(port_xml(p, members, refs) for p in sorted(xml_files))
print(f"JS modifiés : {n_js}/{len(js_files)} | templates modifiés : {n_xml}/{len(xml_files)} | refs : {refs} | membres : {len(members)}")
