"""Archive the validation and asset identity for one completed QA pass."""
from pathlib import Path
from hashlib import sha256
import json, sys, shutil

qa=Path('qa')
out=qa/('pass-'+sys.argv[1])
def digest(p):
    return sha256(p.read_bytes()).hexdigest().upper()
def snapshot(folder, pattern):
    return [dict(Algorithm='SHA256',Hash=digest(p),Path=str(p.absolute()))
            for p in sorted(Path(folder).glob(pattern)) if p.is_file()]
def save(path, value):
    path.write_text(json.dumps(value,indent=2),encoding='utf8')
before=json.loads((qa/'sprint-base-before.json').read_text())
after=snapshot('base','*.vrm')
assert len(after)==3
assert {Path(i['Path']).name:i['Hash'] for i in before}=={Path(i['Path']).name:i['Hash'] for i in after}
save(qa/'sprint-base-after.json',after)
assets=snapshot('blender','azure_magus_vroid.*')+snapshot('blender','azure_magus_vroid_navy.*')
assets=[i for i in assets if Path(i['Path']).suffix in {'.vrm','.glb','.blend'}]
assert len(assets)==5
save(qa/'assets.sha256.json',assets)
for n in ('macro','acceptance','turnaround','navy_detail','studio_live'):
    f='qa_vroid_'+n+'.png'
    assert digest(out/f)==digest(qa/f)
for f in ('validation.json','native-face.json','runtime.json','blender.json','assets.sha256.json','sprint-base-after.json'):
    shutil.copy2(qa/f,out/f)
print('Archived',out, 'all three source hashes identical')
