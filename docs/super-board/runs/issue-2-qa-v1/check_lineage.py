import json,pathlib,hashlib,xml.etree.ElementTree as ET
base=pathlib.Path('/home/mmv/isaac_lab_arena/robot_assets/green')
p=json.loads((base/'provenance.json').read_text()); src=pathlib.Path(p['source_directory'])
for name,sha in p['source_files_sha256'].items():
 assert hashlib.sha256((src/name).read_bytes()).hexdigest()==sha,name
for name,sha in p['mesh_sha256'].items():
 path=base/name
 if not path.exists(): path=base/'meshes'/name
 assert hashlib.sha256(path.read_bytes()).hexdigest()==sha,name
original=ET.parse(src/'green_open.urdf').getroot(); prepared=ET.parse(base/'green_arena.urdf').getroot()
def semantic(node):
 if node is None: return None
 return (node.tag,tuple(sorted(node.attrib.items())),(node.text or '').strip(),tuple(semantic(c) for c in node))
a={j.get('name'):j for j in original.findall('joint')}; b={j.get('name'):j for j in prepared.findall('joint')}
assert set(a)-set(b)=={'floating_base_joint'} and not set(b)-set(a)
for name in b: assert semantic(a[name])==semantic(b[name]),name
a={j.get('name'):j for j in original.findall('link')}; b={j.get('name'):j for j in prepared.findall('link')}
assert set(a)-set(b)=={'world'} and not set(b)-set(a)
for name in b:
 assert semantic(a[name].find('inertial'))==semantic(b[name].find('inertial')),name
# Every visual/collision preserves all semantics after normalizing the documented mesh path rewrite.
for name in b:
 for tag in ('visual','collision'):
  old=a[name].findall(tag); new=b[name].findall(tag); assert len(old)==len(new)
  for x,y in zip(old,new):
   for mesh in x.iter('mesh'):
    mesh.set('filename','meshes/'+pathlib.Path(mesh.get('filename')).name)
   assert semantic(x)==semantic(y),(name,tag)
print(json.dumps(dict(source_files_verified=len(p['source_files_sha256']),mesh_files_verified=len(p['mesh_sha256']),joints_identical=len(prepared.findall('joint')),link_inertials_identical=len(b),visual_collision_semantics='identical after documented mesh path normalization',changes=p['changes']),indent=2))
