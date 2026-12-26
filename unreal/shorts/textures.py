"""Copy the seven robot body maps from the locally licensed Fab package. No Unity code is loaded."""
from pathlib import Path
import sys,tarfile
WORK = Path(__file__).resolve().parents[1]/'work'/'short'
def unpack(package):
    out=WORK/'maps'
    out.mkdir(parents=True,exist_ok=True)
    with tarfile.open(package,'r:gz') as archive:
        names={m.name.split('/')[0]:archive.extractfile(m).read().decode() for m in archive if m.name.endswith('/pathname') and m.isfile()}
        for suffix in ('Metallic','Base_color','Roughness','Normal_Unity','Mixed_AO','Emissive','Mask'):
            key=next(k for k,v in names.items() if v==f'Assets/Robot3/Texture/T_Robot3_Body_{suffix}.png')
            rec=archive.getmember(key+'/asset')
            assert rec.isfile() and 0<rec.size<100*1024*1024
            data=archive.extractfile(rec).read()
            assert data.startswith(b'\x89PNG\r\n\x1a\n')
            (out/(suffix+'.png')).write_bytes(data)
            print(suffix, int.from_bytes(data[16:20],'big'),int.from_bytes(data[20:24],'big'))
if __name__=='__main__':
    roots=[Path("E:/FabLibrary"),Path("D:/FabLibrary"),Path.home()/"AppData/Local/com.epicgames.eglv2/FabLibrary"]
    paths=[r/'Robot 3-82a8b003/robot03_2021_unity.unitypackage' for r in roots]
    unpack(Path(sys.argv[1]) if len(sys.argv)>1 else next(v for v in paths if v.is_file()))
