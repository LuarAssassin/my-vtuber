"""Cross-check the six archived review passes, published artifacts and active Studio."""
import json, hashlib
from pathlib import Path
from urllib.request import urlopen
from PIL import Image

def sha(data):
    return hashlib.sha256(data).hexdigest().upper()
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
qa=Path('qa')
runs={}
for number in range(9,15):
    folder=qa/f'pass-{number:02}'
    val=read(folder/'validation.json')
    capture=read(folder/'playwright.json')
    runtime=read(folder/'runtime.json')
    morph=read(folder/'native-face.json')
    assert len(val)==len(morph)==4
    for n,r in val.items():
        assert not (r['errors'] or r['warnings'])
        if n.endswith('.vrm'):
            assert r['vrmSchemaErrors']==0 and r['native']==56
            assert runtime[Path(n).stem]['frames']==56
        assert morph[n]['targets']==56 and morph[n]['max_morph_delta_error_m']<2e-6
    assert not capture['console_errors'] and not capture['page_errors'] and not capture['bad_requests']
    assert (capture['cornerAlpha'],capture['bodyAlpha'])==(0,255)
    assert not runtime['errors'] and runtime['mock_camera']
    if number>=12:assert capture['smile_alias_and_tracking_match']
    sheets={}
    for n in ('macro','acceptance','turnaround','navy_detail','studio_live'):
        img=folder/('qa_vroid_'+n+'.png')
        with Image.open(img) as a:a.verify()
        sheets[n]=sha(img.read_bytes())
        if number==14:assert sheets[n]==sha((qa/img.name).read_bytes())
    runs[folder.name]=dict(sheets=sheets,triangles=next(iter(val.values()))['triangles'],
                           previewFPS=round(runtime['fps'],2),recordingFPS=round(runtime['fps_from_packet_timestamps'],2))
for n in sheets:assert len({r['sheets'][n] for r in runs.values()})==len(runs)
for item in read(qa/'sprint-base-before.json'):
    assert sha((Path('base')/Path(item['Path']).name).read_bytes())==item['Hash']
for item in read(qa/'assets.sha256.json'):
    f=Path('blender')/Path(item['Path']).name
    assert sha(f.read_bytes())==item['Hash']
    if f.suffix=='.blend':continue
    with urlopen('http://127.0.0.1:5178/model/'+f.name) as response:
        assert sha(response.read())==item['Hash']
    assert sha((Path('studio/dist/model')/f.name).read_bytes())==item['Hash']
(qa/'sprint-check.json').write_text(json.dumps(dict(baseFilesVerified=3,liveAndDistModelsVerified=4,runs=runs),indent=2))
print('OK: 6 passes, 30 unique sheets, 3 unchanged sources, 4 live and built files match')
