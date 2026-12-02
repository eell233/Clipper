import sys, os, glob
from PIL import Image, ImageDraw, ImageFont
d=sys.argv[1]; out=sys.argv[2]; cols=int(sys.argv[3]) if len(sys.argv)>3 else 8
files=sorted(glob.glob(os.path.join(d,'*.png')))
if len(sys.argv)>4: files=[f for f in files if int(os.path.basename(f)[:5]) in set(map(int,sys.argv[4].split(',')))]
w,h=216,384
rows=(len(files)+cols-1)//cols
S=Image.new('RGB',(cols*w,rows*(h+18)),'black'); dr=ImageDraw.Draw(S)
sys.path.insert(0,os.path.dirname(__file__)); import timeline as TL
for i,f in enumerate(files):
    im=Image.open(f).convert('RGB').resize((w,h)); x,y=(i%cols)*w,(i//cols)*(h+18)
    S.paste(im,(x,y+18)); fr=int(os.path.basename(f)[:5])
    dr.text((x+3,y+3),f"{fr} {TL.shot_at(fr)['name']} {fr/30:.1f}s",fill='white')
S.save(out); print(out, S.size)
