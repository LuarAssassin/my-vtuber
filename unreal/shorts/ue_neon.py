"""Use the current local UE 5.9 editor to preview the animated robot.glb in its own map.

Run 'python ue_neon.py stage', then 'import', 'place', and 'verify'.
This client only addresses the running AzureMagus project on localhost.
"""
import argparse
import base64
import json
from pathlib import Path
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work' / 'short'
PROJECT = ROOT / 'AzureMagus' / 'AzureMagus.uproject'
MAP = '/Game/NeonGuard/NeonGuard'
API = 'EditorToolset.EditorAppToolset.'
CAP = 'SceneCaptureToolset.SceneCaptureToolset.'
PY = 'editor_toolset.toolsets.python_scripting.PythonScriptingTools.execute_python'


def dispatch(client, name, **params):
    group, tool = name.rsplit('.', 1)
    for i in range(12):
        reply = client.call('call_tool', dict(toolset_name=group, tool_name=tool,
                                             arguments=params))
        if not reply.get('isError'):
            return reply
        msg = reply['content'][0].get('text', 'MCP error')
        if 'Not run: the Unreal Editor is running a slow task' not in msg:
            raise RuntimeError(msg)
        time.sleep(1)
    raise TimeoutError(name)


def read(client, name, **params):
    reply = dispatch(client, name, **params)
    result = reply.get('structuredContent') or json.loads(reply['content'][0]['text'])
    return result['returnValue']


def execute(client, source):
    output = read(client, PY, script=dict(language='Python', content=source))
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return output


def capture(client, name, target, **args):
    reply = dispatch(client, CAP + name, **args)
    data = next(v for v in reply['content'] if v['type'] == 'image')
    (WORK / ('ue_' + target + '.png')).write_bytes(base64.b64decode(data['data']))


def run(c, mode):
    # Verify the instance before doing any work. Level changes fail on unsaved edits.
    info = c.initialize()['_meta']['com.epicgames.unrealengine/instance']
    assert Path(info['projectFile']).resolve() == PROJECT
    assert not read(c, API + 'IsPIERunning')
    level = read(c, 'EditorToolset.LevelToolset.GetCurrentLevel')
    if mode == 'stage' and level != MAP:
        dirty = execute(c, 'import unreal as u\ns=u.EditorLoadingAndSavingUtils\n'
                           'bool(s.get_dirty_content_packages() or s.get_dirty_map_packages())')
        assert dirty is False, 'Save or revert pending edits before switching levels'
        read(c, 'EditorToolset.LevelToolset.CreateLevel', levelPath=MAP, bWorldPartition=False)
    assert read(c, 'EditorToolset.LevelToolset.GetCurrentLevel') == MAP
    if mode in ('import', 'motion'):
        source = (WORK / 'robot.glb').resolve(strict=True)
        revision = mode == 'motion'
        opts = {}
        if revision:
            sk = '/Game/NeonGuard/Robot/robot/SkeletalMeshes/NeonGuard_Skeleton'
            opts['skeleton'] = {'refPath': sk + '.NeonGuard_Skeleton'}
        result = read(c, 'EditorToolset.SkeletalMeshToolset.ImportFile',
                      folderPath='/Game/NeonGuard/Motion' if revision else '/Game/NeonGuard/Robot',
                      assetName='NeonGuardV2' if revision else 'NeonGuard',
                      sourceFile=source.as_posix(), bImportAnimations=True,
                      bImportMaterials=not revision, bImportTextures=not revision,
                      bCreatePhysicsAsset=False, bSave=True, bReplaceExisting=False, **opts)
        (WORK / ('ue_' + mode + '.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
        return result
    script = Path(__file__).with_name('ue_stage.py').read_text('utf-8') + '\n'
    if mode in ('stage', 'place', 'inspect', 'adjust'):
        result = execute(c, script + mode + '()')
        if mode in ('place','adjust'):
            time.sleep(1)
            capture_editor(c, script)
        return result
    if mode == 'capture':
        return capture_editor(c, script)
    if mode in ('verify','final'):
        if mode == 'final':
            print(execute(c, script + 'place()'))
        checks = []
        try:
            read(c, API+'StartPIE', options=dict(bSimulate=False, warmupSeconds=0.85))
            assert read(c, API + 'IsPIERunning')
            world = next(w['world'] for w in read(c, CAP+'ListWorlds') if w['worldType'] == 'PIE')
            for index in range(3):
                if index:
                    time.sleep(2.01)
                capture(c, 'CaptureGameViewport', 'play'+str(index),
                        world=world, maxResolution=1280)
                checks.append(execute(c, script + 'playback()'))
        finally:
            if read(c, API+'IsPIERunning'):
                read(c, API+'StopPIE')
        assert not read(c, API+'IsPIERunning')
        (WORK / 'ue_pie.json').write_text(json.dumps(checks,indent=2), encoding='utf-8')
        return checks


def capture_editor(c, script):
    world = next(w['world'] for w in read(c, CAP+'ListWorlds') if w['worldType'] == 'Editor')
    camera = execute(c, script + 'view()')
    capture(c, 'Capture', 'editor', world=world, camera=camera, mode='Lit',
            options=dict(width=1200, height=675))
    return camera


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage','place','inspect','import','motion','adjust','capture','verify','final'))
    parser.add_argument('--engine', default='D:/UE5/UE_5.9/Engine', type=Path)
    options = parser.parse_args()
    sys.path.insert(0, str(options.engine/'Extras'/'AgentTools'/'mcp'))
    from mcp_smoke import Client
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))
    client = Client('http://127.0.0.1:8590/mcp', timeout=180)
    try:
        print(json.dumps(run(client, options.mode), ensure_ascii=False))
    finally:
        client.close()
