"""Offline calibration test. Run from the package root, with a fresh output directory."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

scripts = Path(__file__).resolve().parents[1] / 'scripts'

def make(folder):
    folder.mkdir(parents=True, exist_ok=False)
    plate = Image.new('RGB', (480, 480), '#101010')
    d = ImageDraw.Draw(plate)
    d.rectangle((140, 60, 339, 419), fill='white')
    d.ellipse((233, 68, 247, 82), fill='#111111')
    d.rectangle((300, 200, 359, 231), fill='#303030')
    plate.save(folder/'base.png')
    page = Image.new('RGB', (200, 360), 'white')
    d = ImageDraw.Draw(page)
    points = [(32, 55), (154, 106), (70, 278)]
    for x, y in points:
        d.rectangle((x-9, y-9, x+8, y+8), fill='red')
    for x in range(40, 136, 12):
        d.rectangle((x, 170, x+4, 193), fill='black')
    page.save(folder/'page.png')
    anchors = [dict(name=str(i), box=[x-16, y-16, x+16, y+16], kind='red', level=15)
               for i, (x,y) in enumerate(points)]
    job = dict(id='T01', source='synthetic test pattern', scope='screen only', risks='geometry test only',
               device='test', state='chart', base='base.png', ux='page.png', canvas=[480,480],
               native=[200,360], basis='known pixel edges', imageCorners=[[140,60],[340,60],[340,420],[140,420]],
               aperture=dict(radii=[8]*4, inset=2, soft=2, holes=[[100,15,7]]),
               hardware='present', occlusion='present',
               foreground=[dict(points=[[300,200],[360,200],[360,232],[300,232]], soft=.4)],
               optics=dict(mode='clean', paper=[255]*3, whiteTop=[255]*3, whiteBottom=[255]*3, black=[0]*3, sampling=2),
               qa=dict(threshold=122, minEdgeSamples=35, edgeLimit=1, limit=1, anchors=anchors,
                       text={'bars':[32,162,141,202]}, minCorrelation=.88))
    (folder/'job.json').write_text(json.dumps(job, indent=2), encoding='utf8')
    for task, name in [('job.json','first'), ('first/replay.json','again')]:
        subprocess.run(['node', scripts/'still.cjs', 'build', task, name], check=True, cwd=folder)
        ref = [] if name == 'first' else ['--reference','first/still.png']
        with (folder/(name+'.json')).open('xb') as report:
            subprocess.run([sys.executable, '-X', 'utf8', scripts/'audit_still.py', name, *ref],
                           cwd=folder, stdout=report, check=True)
    print('Passed. See', folder/'first/still.png', 'and', folder/'again.json')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    make(parser.parse_args().out)
