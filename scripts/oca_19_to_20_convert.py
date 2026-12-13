"""Conversion mécanique OCA 19.0 -> Odoo 20 : ir.model.access.csv + ir.rule -> security/ir.access.csv,
manifest 20.0, t-esc -> t-out, report_file retiré."""
import ast, csv, io, pathlib, re, sys
import xml.etree.ElementTree as ET

ADDONS = pathlib.Path(sys.argv[1])
MODULES = sys.argv[2:]
CORE_MODELS = {'account.move', 'account.journal', 'account.analytic.line', 'account.analytic.plan', 'res.partner',
               'sale.order', 'sale.order.line', 'project.project', 'project.task', 'product.template', 'product.product'}

# modèles définis par les modules portés
models = set(CORE_MODELS)
for m in MODULES:
    for py in (ADDONS / m).rglob('*.py'):
        if '/tests/' in str(py):
            continue
        for n in re.findall(r'_name\s*=\s*["\']([\w.]+)["\']', py.read_text()):
            models.add(n)
XMLID2MODEL = {n.replace('.', '_'): n for n in models}

def model_from_ref(ref):
    ref = ref.split('.')[-1]
    assert ref.startswith('model_'), ref
    key = ref[len('model_'):]
    assert key in XMLID2MODEL, 'modèle inconnu pour %s' % ref
    return XMLID2MODEL[key]

def op_from_perms(r, w, c, u):
    return ''.join(x for x, f in (('c', c), ('r', r), ('u', w), ('d', u)) if str(f).strip() in ('1', 'True'))

for m in MODULES:
    mod = ADDONS / m
    rows = []  # dict(id,name,model,group,op,domain)
    sec = mod / 'security'
    csvf = sec / 'ir.model.access.csv'
    if csvf.exists():
        for r in csv.DictReader(io.StringIO(csvf.read_text())):
            rows.append({'id': r['id'], 'name': r['name'], 'model': model_from_ref(r['model_id:id']),
                         'group': r['group_id:id'], 'op': op_from_perms(r['perm_read'], r['perm_write'], r['perm_create'], r['perm_unlink']),
                         'domain': ''})
        csvf.unlink()
    rules = []
    removed_files = []
    for xf in sorted(sec.glob('*.xml')) if sec.exists() else []:
        tree = ET.parse(xf)
        root = tree.getroot()
        changed = False
        for rec in list(root):
            if rec.tag != 'record':
                continue
            if rec.get('model') == 'ir.model.access':
                f = {c.get('name'): c for c in rec}
                rows.append({'id': rec.get('id'), 'name': f['name'].text, 'model': model_from_ref(f['model_id'].get('ref')),
                             'group': f['group_id'].get('ref') if 'group_id' in f else '',
                             'op': op_from_perms(*(f.get(k).get('eval') if f.get(k) is not None else '0' for k in ('perm_read', 'perm_write', 'perm_create', 'perm_unlink'))),
                             'domain': ''})
                root.remove(rec); changed = True
            elif rec.get('model') == 'ir.rule':
                f = {c.get('name'): c for c in rec}
                groups = re.findall(r"ref\('([\w.]+)'\)", f['groups'].get('eval')) if 'groups' in f else []
                dom = ' '.join((f['domain_force'].text or '').split())
                rules.append({'id': rec.get('id'), 'name': f['name'].text, 'model': model_from_ref(f['model_id'].get('ref')),
                              'groups': groups, 'domain': dom})
                root.remove(rec); changed = True
        if changed:
            remaining = [c for c in root if c.tag in ('record', 'function', 'template', 'menuitem')]
            if remaining:
                tree.write(xf, encoding='utf-8', xml_declaration=True)
            else:
                xf.unlink(); removed_files.append('security/' + xf.name)
    # fusion des règles
    for rule in rules:
        if rule['domain'].replace(' ', '') in ("[(1,'=',1)]", '[]'):
            rule['domain'] = ''
        if not rule['groups']:
            rows.append({'id': rule['id'], 'name': rule['name'], 'model': rule['model'], 'group': '', 'op': 'crud', 'domain': rule['domain']})
            continue
        for g in rule['groups']:
            match = [r for r in rows if r['model'] == rule['model'] and r['group'] == g]
            if match:
                for r in match:
                    r['domain'] = rule['domain']
            else:
                same_model = [r for r in rows if r['model'] == rule['model'] and r['group']]
                op = same_model[0]['op'] if same_model else 'r'
                rows.append({'id': rule['id'] + ('_' + g.split('.')[-1] if len(rule['groups']) > 1 else ''), 'name': rule['name'],
                             'model': rule['model'], 'group': g, 'op': op, 'domain': rule['domain']})
    if rows:
        sec.mkdir(exist_ok=True)
        out = io.StringIO()
        w = csv.writer(out, lineterminator='\n')
        w.writerow(['id', 'name', 'model_id', 'group_id/id', 'operation', 'domain'])
        for r in rows:
            w.writerow([r['id'], r['name'], r['model'], r['group'], r['op'], r['domain']])
        (sec / 'ir.access.csv').write_text(out.getvalue())
    # manifest
    mf = mod / '__manifest__.py'
    d = ast.literal_eval(mf.read_text())
    txt = mf.read_text()
    txt = re.sub(r'"version":\s*"19\.0\.([\d.]+)"', r'"version": "20.0.\1"', txt)
    data = [x for x in d.get('data', []) if x not in removed_files]
    data = [x.replace('ir.model.access.csv', 'ir.access.csv') for x in data]
    if rows and not any(x.endswith('ir.access.csv') for x in data):
        data.insert(0, 'security/ir.access.csv')
    # réécriture simple de la liste data
    txt = re.sub(r'"data":\s*\[.*?\]', '"data": [\n' + ''.join('        "%s",\n' % x for x in data) + '    ]', txt, flags=re.S)
    if 'web.assets_tests' in txt:
        txt = re.sub(r'\s*"web\.assets_tests":\s*\[.*?\],?', '', txt, flags=re.S)
    mf.write_text(txt)
    # templates
    for xf in mod.rglob('*.xml'):
        t = xf.read_text()
        t2 = t.replace('t-esc=', 't-out=').replace('insivible=', 'invisible=')
        t2 = re.sub(r'\s*<field name="report_file">[^<]*</field>', '', t2)
        if t2 != t:
            xf.write_text(t2)
    print('%-26s accès %3d (dont règles %d) ; fichiers retirés %s ; data %d' % (m, len(rows), len(rules), removed_files, len(data)))
