import re, cv2, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from PIL import Image, ImageDraw, ImageFont
S='/tmp/claude-1000/s/517795220007/scratchpad'
FB='/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf'; FR='/usr/share/fonts/truetype/nanum/NanumGothic.ttf'
fm.fontManager.addfont(FR); fm.fontManager.addfont(FB); plt.rcParams['font.family']='NanumGothic'
full="1.10:77 1.30:31 1.50:30* 1.70:15* 1.90:0* 2.10:1* 2.30:15* 2.50:4 2.70:33 2.90:33* 3.10:24* 3.30:16* 3.50:13* 3.70:7* 3.90:53* 4.10:16* 4.30:35* 4.50:0* 4.70:6* 4.90:1"
trim="5.10:0 5.30:0 5.50:0 5.70:0 5.90:2 6.10:17 6.30:25 6.50:23* 6.70:34* 6.90:36* 7.10:55* 7.30:68* 7.50:81* 7.70:109* 7.90:145* 8.10:143* 8.30:149* 8.50:144* 8.70:151* 8.90:146* 9.10:153* 9.30:153* 9.50:154* 9.70:152* 9.90:152* 10.10:154* 10.30:154* 10.50:154* 10.70:154* 10.90:153* 11.10:153* 11.30:153* 11.50:153* 11.70:154* 11.90:152* 12.10:154* 12.30:151* 12.50:152* 12.70:154* 12.90:153* 13.10:154* 13.30:154* 13.50:153* 13.70:153* 13.90:154* 14.10:154* 14.30:153* 14.50:152* 14.70:154* 14.90:154* 15.10:154* 15.30:154* 15.50:154* 15.70:154* 15.90:154* 16.10:154* 16.30:154* 16.50:154* 16.70:153* 16.90:153* 17.10:153* 17.30:151* 17.50:0* 17.70:13* 17.90:11* 18.10:26* 18.30:152* 18.50:154* 18.70:154* 18.90:153* 19.10:153* 19.30:154* 19.50:147* 19.70:153* 19.90:153* 20.10:154* 20.30:153* 20.50:154* 20.70:153* 20.90:153* 21.10:153* 21.30:154* 21.50:154* 21.70:152* 21.90:154* 22.10:154* 22.30:154* 22.50:154* 22.70:154* 22.90:154* 23.10:154* 23.30:154* 23.50:154* 23.70:154* 23.90:154* 24.10:154*"
def P(s): return [(float(a),int(b.rstrip('*')),b.endswith('*')) for a,b in (x.split(':') for x in s.split())]
INK='#16213A'; OR='#E0662B'; GR='#8A93A3'; BL='#2F6FD6'
def chart(data, name, x0, x1, fa=None):
    fig,ax=plt.subplots(figsize=(16.64,5.8),dpi=200)
    t=[d[0] for d in data]; a=[d[1] for d in data]
    ax.plot(t,a,color=INK,lw=2.2,zorder=3)
    # 확정 경보 구간 음영
    segs=[]; st=None
    for i,(tt,_,c) in enumerate(data):
        if c and st is None: st=tt
        if (not c) and st is not None: segs.append((st,data[i-1][0])); st=None
    if st is not None: segs.append((st,data[-1][0]))
    for s0,s1 in segs: ax.axvspan(s0-0.1,s1+0.1,color=OR,alpha=0.16,lw=0,zorder=1)
    ax.axhline(8.8,color=OR,lw=2,ls='--',zorder=2)
    ax.text(x1-0.15,8.8+3,'경보 문턱 A = 8,800 px',color=OR,fontsize=15,ha='right',va='bottom',fontweight='bold')
    ax.axvspan(19,20,color=BL,alpha=0.18,lw=0,zorder=1)
    ax.text(19.5,166,'카메라 앞 도착',color=BL,fontsize=15,ha='center',va='bottom',fontweight='bold')
    ax.annotate('6.5초 확정 경보 시작',xy=(6.5,23),xytext=(8.3,48),fontsize=16,color=OR,fontweight='bold',arrowprops=dict(arrowstyle='-',color=OR,lw=1.8))
    ax.annotate('17.5초: 기차가 ROI를 꽉 채워\n넓이가 순간 0 (확정은 유지)',xy=(17.5,0),xytext=(13.2,60),fontsize=14,color=INK,arrowprops=dict(arrowstyle='-',color=GR,lw=1.5))
    if fa: ax.text(3.1,90,'1.5~4.7초\n기차 없는데 확정 경보\n(오경보)',fontsize=15,color=OR,ha='center',fontweight='bold')
    else: ax.text(5.5,14,'기차 없음: 0~2천 px',fontsize=14,color=GR,ha='center')
    ax.set_xlim(x0,x1); ax.set_ylim(-4,182); ax.set_yticks([0,50,100,150]); ax.set_yticklabels(['0','5만','10만','15만'])
    ax.set_xlabel('영상 시각 (초)',fontsize=16,color=INK); ax.set_ylabel('ROI 움직임 넓이 (px)',fontsize=16,color=INK)
    ax.tick_params(labelsize=15,colors=INK,length=0); ax.grid(axis='y',color='#E6E1D6',lw=1)
    for k in ('top','right','left'): ax.spines[k].set_visible(False)
    ax.spines['bottom'].set_color('#C9C2B3')
    ax.text(x0+0.1,176,'주황 띠 = 확정 경보 구간',fontsize=14,color=OR,va='top')
    fig.tight_layout(); fig.savefig(f'{S}/fig/{name}.png'); plt.close(fig)
chart(P(trim),'area_trim',4.8,24.3)
chart(P(full)+P(trim),'area_full',0.8,24.3,fa=True)
# ROI 전/후 그림
import glob
fs=sorted(glob.glob('/home/bim-tram/railcam/recordings/rec_1204_190006/*.jpg'))
im=cv2.imread(fs[40]); print(im.shape)
def box(im,r,col,th): cv2.rectangle(im,(r[0],r[1]),(r[2],r[3]),col,th)
box(im,(960,685,1120,805),(214,111,47),8); box(im,(1169,629,1623,969),(43,102,224),10)
pil=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)); d=ImageDraw.Draw(pil); f=ImageFont.truetype(FB,54)
def lab(x,y,s,c):
    w=d.textlength(s,font=f); d.rectangle((x-12,y-8,x+w+12,y+70),fill=(255,255,255)); d.text((x,y),s,font=f,fill=c)
lab(640,600,'이전 160×120',(47,111,214)); lab(1169,985,'변경 454×340',(224,102,43))
pil.resize((1014,760),Image.LANCZOS).save(f'{S}/fig/roi_change.jpg',quality=90)
