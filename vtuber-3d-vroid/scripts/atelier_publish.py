"""Package local QA images, synchronized A/B footage and verified export metadata."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
QA = ROOT / 'qa' / 'atelier'


def ffmpeg(*args):
    return subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-y', *args],
                          check=True, stdout=subprocess.PIPE).stdout


def read(file):
    return json.loads(file.read_bytes())


def save(file, data):
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def image_sheet(files, file, width, cols=3):
    sources = [s for p in files for s in ('-i', p)]
    filters = ';'.join(f'[{i}:v]scale={width}:{width}:flags=lanczos,format=rgb24[s{i}]'
                       for i in range(len(files)))
    slots = '|'.join(f'{i%cols*(width+2)}_{i//cols*(width+2)}' for i in range(len(files)))
    videos = ''.join(f'[s{i}]' for i in range(len(files)))
    ffmpeg(*sources, '-filter_complex', f'{filters};{videos}xstack=inputs={len(files)}:layout={slots}:fill=0x172341',
           '-frames:v', '1', file)


def make_stills():
    large = WORK / 'print'
    for source, target in [('star','cover'),('cover','portrait')]:
        ffmpeg('-i', large/f'{source}.png', '-vf', 'scale=1080:1080:flags=lanczos,format=rgb24',
               '-frames:v', '1', QA/f'{target}.png')
    before = WORK / 'before'
    if not (before/'stage.json').exists():
        before = WORK / 'atelier_previous'
    after = WORK / 'atelier_final'
    assert read(before/'stage.json')['shots']['cover'] == read(after/'stage.json')['shots']['cover']
    image_sheet([before/'cover.png',after/'cover.png'],QA/'comparison.png',720,2)
    image_sheet([large/f'{n}.png' for n in ['cover','hello','ponder','joy','bowTilt','star']],
                QA/'actions.png',440)
    image_sheet([large/f'{n}.png' for n in ['leftStudy','frontStudy','rightStudy','ivoryStudy','full','rearStudy']],
                QA/'turns.png',512)
    image_sheet([large/f'{n}.png' for n in ['pinStudy','knots','broochStudy']],QA/'details.png',512)
    if (WORK/'blend_views'/'hero.png').is_file():
        image_sheet([WORK/'blend_views'/f'{n}.png' for n in ['hero','front','back','left','right','top']],
                    QA/'blender-views.png',360)
    # The reviewer's pick is zero-based frame 73, at 2.433 seconds.
    ffmpeg('-i',QA/'star.mp4','-vf',r'select=eq(n\,73)','-frames:v','1',QA/'vertical-cover.png')


def geometry_checks():
    framing={}
    for camera in ('portrait','bust'):
        for aspect in ('square','tall'):
            stats=read(WORK/f'frame_{camera}'/f'{aspect}.json')
            assert set(stats)=={'wave','think','cheer','cast','bow'}
            assert all(p[k][0]>0 for p in stats.values() for k in ['hold','left','right']),stats
            framing[camera+'_'+aspect]=stats
    save(QA/'framing.json',framing)
    return {k:min(s[k][0] for views in framing.values() for s in views.values())
            for k in ('hold','left','right')}


def video_meta(file,width,height,count=None):
    alpha=file.suffix=='.webm'
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_name,width,height:stream_tags=alpha_mode:frame=pts_time', '-of','json',file]))
    stream,=probe['streams']
    assert (stream['width'],stream['height'])==(width,height),file
    assert stream['codec_name']==('vp9' if alpha else 'h264')
    times=np.array([float(frame['pts_time']) for frame in probe['frames']])
    gaps=np.diff(times)
    assert len(gaps)>0 and np.all(gaps>0)
    if count is not None:
        assert len(times)==count and np.allclose(gaps,1/30,atol=.0011),file
    details=dict(size=[width,height],codec=stream['codec_name'],frames=len(times),
                 meanFPS=round(1/gaps.mean(),2),maxGapMs=round(float(gaps.max()*1000),2))
    if alpha:
        assert {k.lower():v for k,v in stream['tags'].items()}['alpha_mode']=='1'
        raw=ffmpeg('-c:v','libvpx-vp9','-i',file,'-vf','scale=180:180,setpts=N/(FRAME_RATE*TB)',
                   '-fps_mode','passthrough','-pix_fmt','rgba','-f','rawvideo','pipe:1')
        rgba=np.frombuffer(raw,dtype=np.uint8).reshape(-1,180,180,4)
        assert len(rgba)==len(times)
        corner=int(rgba[:,::179,::179,3].max())
        center=int(rgba[:,90,90,3].min())
        r,g,b,a=np.moveaxis(rgba[:,32:129,:84],-1,0)
        gold=int(((r>219)&(g>122)&(b<125)&(a>180)).sum(axis=(1,2)).max())
        assert corner<=12 and center>=241 and gold>14,(corner,center,gold)
        details.update(cornerMax=corner,centerMin=center,goldMax=gold)
    else:
        ffmpeg('-i',file,'-f','null','-')
    return details


def main():
    make_stills()
    edges=geometry_checks()
    # Re-play both models in the current camera and assert every filtered
    # expression and head sample matches before putting the clips side by side.
    source=WORK/'original-motion.mp4'
    original=read(WORK/'original-motion.json')
    current=read(WORK/'motion.json')
    assert original['stats']['springs']==20 and current['stats']['springs']==35
    assert original['poses']==current['poses'] and len(current['poses'])==156
    for file in (source,QA/'motion.mp4'):
        video_meta(file,800,800,156)
    ffmpeg('-i',source,'-i',QA/'motion.mp4','-filter_complex','hstack=inputs=2',
           '-pix_fmt','yuv420p','-c:v','libx264','-threads','4','-crf','16',
           '-movflags','+faststart',QA/'compare.mp4')
    ffmpeg('-i',QA/'compare.mp4','-vf',r'select=eq(n\,39)','-frames:v','1',QA/'compare-cover.png')
    ffmpeg('-c:v','libvpx-vp9','-i',QA/'star-cutout.webm','-vf',r'select=eq(n\,56),format=rgba',
           '-frames:v','1',QA/'cutout-cover.png')
    sizes={'showcase.mp4':(1080,1080,432),'star.mp4':(720,1280,114),
           'motion.mp4':(800,800,156),'compare.mp4':(1600,800,156),
           'star-alpha.webm':(720,720),'star-cutout.webm':(1080,1080,114)}
    videos={name:video_meta(QA/name,*params) for name,params in sizes.items()}
    models={}
    for name,checks in read(QA/'validation.json').items():
        assert checks['errors']==checks['warnings']==checks.get('vrmSchemaErrors',0)==0
        src=ROOT/'studio'/'public'/'model'/'atelier'/name
        assert src.read_bytes()==(ROOT/'studio'/'dist'/'model'/'atelier'/name).read_bytes()
        models[name]=dict(bytes=src.stat().st_size,sha256=sha256(src.read_bytes()).hexdigest())
    assert len(models)==3
    assert not read(QA/'runtime.json')['errors']
    save(QA/'release.json',dict(videos=videos,models=models,handClearance=edges,
              matchingPoseSamples=len(original['poses'])))
    print('Checked',len(models),'models and',len(videos),'videos. Hand clearance',edges)
    print('Alpha',videos['star-cutout.webm'])


if __name__=='__main__':
    main()
