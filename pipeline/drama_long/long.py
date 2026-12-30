import sys,json,os,re,subprocess,cv2,numpy as np
sys.path.insert(0,"/home/claude/work/lf"); sys.path.insert(0,"/home/claude/war-shorts-3d/pipeline")
from story import S
R0="/home/claude/war-shorts-3d/episodes/drama-long1-"; RAW="/home/claude/rawrepo/ep"; FPS=30; W,H,CH=1920,1080,608
W0="/home/claude/work/lf/"
GAP=.28
LONG={"세상을 떠났습니다.":.7,"와 있었던 겁니다.":.6,"마지막 인사였습니다.":1.0,"나는 벌써 먹었어.":.8,"비어 있었습니다.":.7,"끝이 났습니다.":.7,"하염없이 쌓였습니다.":1.2,"아들이 아닐까?":.7,"딱 한마디를 했습니다.":.6,"밥은 먹었나?":1.6,"벌써 먹었다.":.9,"못 알아볼까 봐.":1.2,"아들 할게요.":.9,"한 줄이었습니다.":.6,"밥 해 놓았다.":1.6,"저 왔습니다.":.7,"안 춥습니다.":.9,"미안해하게.":1.3,"사람입니다.":.7,"마중 나온 것처럼요.":1.5,"예쁘다.":1.0,"해 주세요.":.6,"어떨까요?":1.0}
TAG={("a",0):"2020년",("b",0):"1950년 | 가을",("c",2):"1950년 | 겨울",("e",0):"1975년 | 겨울",("g",1):"1983년 | 겨울",("h",0):"2020년"}
import subs as SB
from story import disp
def blocks(k,ls,tm):
    says=[x for x,_ in ls]; ct=SB.fill_gaps(SB.char_times_from_alignment(R0+k,says),tm["lines"]); out=[]
    for i,x in enumerate(says):
        t=disp(x); w=SB.display_word_times(t,x,ct[i]); cur=[]
        for q in w:
            cur.append(q)
            if re.search(r"[.?!]$",q[0]):
                for g in SB.chunk_line(cur," ".join(z for z,_ in cur)): out.append({"line":i,"start":g[0][1][0]-.05,"end":g[-1][1][1]+.25,"text":re.sub(r"(?<!\d)[.,]|[.,](?!\d)","",(" ".join(z for z,_ in g)))})
                cur=[]
        assert not cur,x
    return out
def timeline():
    segs=[];aud=[];subs=[];tags=[];cards=[];T=0.0;ch=[]
    for k,title,ls in S:
        tm=json.load(open(R0+k+"/timing.json"));L=tm["lines"];bl=blocks(k,ls,tm)
        if k=="b": segs.append((T,T+5.0,"01/c3 2 8",k,-1));cards.append((T+.4,T+4.6,"부치지 못한 편지","main"));T+=5.0
        ch.append((T,title)); pre=.25 if k=="a" else 3.0
        c0=T
        if k!="a": cards.append((T+.3,T+2.9,title,"ch"))
        T+=pre
        for i,(s,cs) in enumerate(ls):
            a=0 if i==0 else (L[i-1]["end"]+L[i]["start"])/2; b=(L[i]["end"]+L[i+1]["start"])/2 if i+1<len(L) else tm["audio_sec"]
            off=T-a; ex=GAP+max([v for q,v in LONG.items() if s.endswith(q)] or [0])
            aud.append((k,a,b,T)); 
            for x in bl:
                if x["line"]==i: subs.append([x["start"]+off,x["end"]+off,x["text"].replace("\\N"," ")])
            s0=c0 if i==0 else T-.05; T+=b-a+ex; e0=T-.05
            if i+1==len(ls): e0=T=T+(.5 if k!="h" else 2.5)
            n=len(cs); 
            for j,c in enumerate(cs): segs.append((s0+(e0-s0)*j/n,s0+(e0-s0)*(j+1)/n,c,k,i))
            if (k,i) in TAG: tags.append((max(s0+.2,T-(b-a+ex)),TAG[(k,i)]))
    segs=[(a,(segs[i+1][0] if i+1<len(segs) else b),c,k,l) for i,(a,b,c,k,l) in enumerate(segs)]
    return segs,aud,subs,tags,cards,T,ch

MAN={"03/c2 0 5":(880,980),"03/c2 3.5 8":(960,960),"01/c8 0 4.5":(1150,1150),"01/c8 4.5 8":(1150,1100),"03/c3 0 5":(1050,950),"03/c3 4 8":(950,1000),"01/c3 2 8":(780,1000),"01/c3 0 8":(780,1150),
"04/c2 0 8":(620,1380),"04/c2 5 8":(1400,1380),"08/c4 0.6 5":(1000,1000),"08/c6 3.2 8":(1230,1250),"08/c7 0 6":(1230,1230),"06/c2 0 8":(1000,1200),"06/c5 0 7":(1130,1130),"01/c2 0 4":(1250,1250),"01/c2 4 8":(1250,1250),
"09/c4 0 6":(1000,980),"09/c6 0.5 7":(1080,1080),"09/c6 4.5 6.9":(1100,1100),"09/c7 0 6":(870,1010),"10/c8b 0 4":(1470,1440),"10/c8b 0 5":(1150,720),"10/c8b 5 8":(720,720),"02/c2 0 5":(1000,1000),"02/c2 4.5 8":(950,1050),
"04/c3 0 7":(820,1150),"04/c3 4 8":(900,900),"01/c7 0 8":(850,1300),"07/c2 0 7":(1250,1250),"05/c2 0 8":(700,1170),"05/c8 0 5":(1250,1250),"06/c7 0 8":(1050,1150),"07/c8 0 6":(1380,1380),"02/c4 0 6":(1100,1100),"02/c5 0 8":(1130,1130),
"02/c8 0 8":(1080,1080),"10/c6 0.3 8":(1130,1050),"03/c7 0 6":(1080,1080),"03/c5 0 5":(640,680),"03/c5 4.5 8":(850,1330),"04/c5 0 7":(950,1080),"04/c7 0 8":(1080,1100),"03/c8 0 8":(1300,1200),"03/c6 0 3.6":(1250,680),"03/c6 4 8":(640,850),
"05/c5 0 7":(920,930),"06/c3 0 8":(930,920),"06/c8 0 7":(780,900),"04/c6 0 4":(620,640),"04/c6 4 8":(900,1500),"04/c1 0 8":(1250,670),"04/c8 0 8":(860,640),"09/c2 0 8":(1350,760),"09/c2b 0 7":(1250,700),"09/c1 2 7":(800,900),"09/c3 2.1 7":(800,820),
"09/c5 0 8":(980,850),"08/c2 0 4":(800,750),"10/c2 0 7":(720,740),"02/c6 0 7":(740,860),"01/c5 0 5":(620,640),"03/c4 0 7":(850,850),"10/c1 0 3.5":(800,800),"10/c1 3.5 7":(780,740),"08/c8 0 8":(780,790)}
FC=json.load(open(W0+"faces.json"))
CH=810; PW=1440; MX=(W-PW)//2
def center(c):
    if c in MAN: return MAN[c]
    r=FC[c]; x=[p[0] for p in r];y=[p[1] for p in r];
    if len(r)<4: print("위치 없음",c); return (960,960)
    m,b=np.polyfit(x,y,1); o=lambda q:20+float(np.clip((q-450)*.3,0,95)); return (b+o(r[0][2]),b+m+o(r[-1][2]))
_a=np.zeros((H,W),np.float32);_a[:,MX:MX+PW]=1
ramp=np.clip((np.arange(W)-MX)/90,0,1)*np.clip((MX+PW-1-np.arange(W))/90,0,1); A=(ramp*ramp*(3-2*ramp)).astype(np.float32)[None,:,None]
Yv=(1-.35*np.clip(np.abs(np.arange(W)-W/2)-PW/2+60,0,None)/300)[None,:,None].astype(np.float32)
import importlib.util as _u
def soft(f,x0,x1,y0,y1,k):
    r=f[y0:y1,x0:x1]; m=cv2.medianBlur(r,k); m=cv2.GaussianBlur(cv2.erode(m,np.ones((9,9))),(0,0),6)
    a=np.zeros(r.shape[:2],np.float32); a[14:-14,14:-14]=1; a=cv2.GaussianBlur(a,(0,0),6)[...,None]
    f=f.copy(); f[y0:y1,x0:x1]=(r*(1-a)+m*a).astype(np.uint8); return f
def fixsrc(src,f):
    if src=="10/c8a": return soft(f,370,710,345,475,61)
    if src=="10/c8b": return soft(f,520,690,478,575,41)
    if src=="10/c2": return cv2.resize(f[0:1728,108:1080],(1080,1920),interpolation=cv2.INTER_CUBIC)
    return f
def frame(f,yc):
    y=int(np.clip(yc-CH/2,0,1920-CH)); fr=np.clip(yc-CH/2,0,1920-CH)-y
    M=np.float32([[1/ (PW/1080),0,0],[0,1/(PW/1080),y+fr]])
    p=cv2.warpAffine(f,M,(PW,H),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
    p=cv2.addWeighted(p,1.25,cv2.GaussianBlur(p,(0,0),2),-.25,0)
    s=cv2.resize(p,(PW//8,H//8),interpolation=cv2.INTER_AREA); k=MX//8+12
    e=np.hstack([s[:,:k][:,::-1],s,s[:,-k:][:,::-1]]); 
    e=cv2.GaussianBlur(e,(0,0),5); off=k-MX//8; e=e[:,off:off+W//8]; e=cv2.resize(e,(W,H),interpolation=cv2.INTER_LINEAR)
    o=e.astype(np.float32)*Yv; o[:,MX:MX+PW]=p*A[:,MX:MX+PW]+o[:,MX:MX+PW]*(1-A[:,MX:MX+PW]); return o.astype(np.uint8)
def clip(seg):
    a,b,c,k,l=seg; src,s0,s1=c.split(); s0,s1=float(s0),float(s1); D=b-a; sp=min(1.0,(s1-s0)/D); y0,y1=center(c)
    v=cv2.VideoCapture(RAW+src+".mp4"); fps=v.get(5); i=-1; cur=nx=None; last=int(v.get(7))-1; n=round(b*FPS)-round(a*FPS)+30
    buf={}
    for j in range(n):
        x=min(last-.001,(s0+min(j/FPS*sp,s1-s0+ .3))*fps); w=int(x); fr=x-w
        while i<min(w+1,last):
            if i+1<w: ok=v.grab(); i+=1; continue
            ok,g=v.read(); 
            if not ok: break
            i+=1; buf[i]=fixsrc(src,g); buf.pop(i-2,None)
        f0=buf.get(w,buf[max(buf)]); f1=buf.get(w+1,f0)
        if sp<.97: fr=np.clip((fr-.2)/.6,0,1); f=f0 if fr<.02 else cv2.addWeighted(f0,1-fr,f1,fr,0)
        else: f=f0 if fr<.5 else f1
        u=min(1,j/max(1,n-31)); u=u*u*(3-2*u); yield frame(f,y0+(y1-y0)*u)
def report():
    segs,aud,subs,tags,cards,T,ch=timeline(); print("총",round(T,1),len(segs))
    for a,b,c,k,l in segs:
        q=c.split();sp=(float(q[2])-float(q[1]))/(b-a)
        if sp<.55: print(k,l,c,"필요",round(b-a,1),"속도",round(sp,2))
if __name__=="__main__" and sys.argv[1:]==["sheet"]:
    report(); segs=timeline()[0]; im=[]
    for sg in segs:
        g=list_=None; src,s0,s1=sg[2].split(); v=cv2.VideoCapture(W0+"px/ep"+src.replace("/","_")+".mp4"); L=[]
        while 1:
            ok,f=v.read()
            if not ok:break
            L.append(f)
        y=center(sg[2]); q=[]
        for u in(.1,.9):
            f=L[min(len(L)-1,int((float(s0)+(float(s1)-float(s0))*u)*8))]; f=fixsrc(src,cv2.resize(f,(1080,1920))); q.append(cv2.resize(frame(f,y[0]+(y[1]-y[0])*u),(320,180),interpolation=cv2.INTER_AREA))
        q=np.hstack(q); cv2.putText(q,sg[3]+str(sg[4])+" "+sg[2],(4,14),0,.45,(0,255,255),1); im.append(q)
    while len(im)%4: im.append(im[0]*0)
    R=[np.hstack(im[i:i+4]) for i in range(0,len(im),4)]
    for n in range(0,len(R),10): cv2.imwrite(W0+f"L{n//10}.png",np.vstack(R[n:n+10]))

def ts(t): return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"
def build_ass():
    segs,aud,subs,tags,cards,T,ch=timeline(); subs.sort()
    for i,x in enumerate(subs[:-1]):
        n=subs[i+1][0]
        if n-x[1]<.45: x[1]=n-.01
    o="""[Script Info]
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: S,Pretendard Black,76,&H00FFFFFF,0,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,6,2,2,60,60,58,1
Style: M,Pretendard Black,150,&H00FFFFFF,0,&H00101010,&H90000000,0,0,0,0,100,100,4,0,1,5,4,5,60,60,0,1
Style: C,Pretendard Black,112,&H00FFFFFF,0,&H00101010,&H90000000,0,0,0,0,100,100,2,0,1,5,4,5,60,60,0,1
Style: N,Pretendard Black,52,&H0060D8FF,0,&H00101010,&H90000000,0,0,0,0,100,100,2,0,1,4,2,5,60,60,0,1
Style: T,Pretendard Black,50,&H00101010,0,&H0000D7FF,&H0000D7FF,0,0,0,0,100,100,0,0,3,12,0,7,70,60,60,1
Style: D,Pretendard Black,32,&H00E0E0E0,0,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,3,0,9,60,50,46,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev=lambda a,b,st,t:f"Dialogue: 1,{ts(a)},{ts(b)},{st},,0,0,0,,{t}\n"
    for a,b,t in subs:o+=ev(a,b,"S",t)
    for a,t in tags:o+=ev(a,a+4,"T","{\\fad(250,250)}"+t)
    for a,b,t,m in cards:
        if m=="main":
            o+=ev(a,b,"M","{\\pos(960,500)\\fad(700,600)}"+t)+ev(a+.5,b,"N","{\\pos(960,640)\\fad(700,600)}6·25 가족 드라마 · 1~10편 몰아보기")
        else:
            n,q=t.split(". ");o+=ev(a,b,"N","{\\pos(960,430)\\fad(400,400)}"+n)+ev(a,b,"C","{\\pos(960,530)\\fad(400,400)}"+q)
    o+=ev(.3,6,"D","{\\fad(300,300)}창작 드라마 · AI로 제작한 영상과 목소리")
    o+=ev(T-9.5,T-.3,"N","{\\pos(960,120)\\fad(500,500)}이 이야기는 창작이며 등장인물은 실제 인물이 아닙니다")
    open(W0+"long.ass","w").write(o)
    f=lambda t:f"{int(t//3600):02d}:{int(t%3600//60):02d}:{int(t%60):02d},{int(t%1*1000):03d}"
    open("/home/claude/out/부치지_못한_편지_몰아보기.srt","w").write("".join(f"{i}\n{f(a)} --> {f(b)}\n{t}\n\n" for i,(a,b,t) in enumerate(subs,1)))
def render(k):
    segs,*_r=timeline(); T=_r[4]; mine=[s for s in segs if s[3]==k]; A0=mine[0][0]; n0=round(A0*FPS); N=round(mine[-1][1]*FPS)-n0
    out=W0+f"part_{k}.mp4"
    p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s","1920x1080","-r","30","-i","-","-vf",f"setpts=PTS+{n0/FPS}/TB,ass={W0}long.ass:fontsdir=/home/claude/war-shorts-3d/assets/fonts,setpts=PTS-{n0/FPS}/TB,format=yuv420p","-c:v","libx264","-preset","veryfast","-crf","18","-g","60","-r","30",out],stdin=subprocess.PIPE)
    gi=-1;g=pg=None;XF=12;card=3.0 if k!="a" else 0
    if k=="b": card=5.0
    for n in range(N):
        t=(n+n0)/FPS
        while gi+1<len(mine) and n+n0>=round(mine[gi+1][0]*FPS):
            gi+=1; pg=g; g=clip(mine[gi]); st=n
        f=next(g)
        if pg is not None and n-st<XF:
            try: f=cv2.addWeighted(f,(n-st+1)/(XF+1),next(pg),1-(n-st+1)/(XF+1),0)
            except StopIteration: pass
        e=1.0
        if n<15 and k!="a": e*=n/15
        z=N-n; zz=45 if k=="h" else 15
        if z<zz: e*=z/zz
        u=t-A0
        for q,w in ([(0,5.0),(5.0,8.0)] if k=="b" else [(0,3.0)] if k!="a" else []):
            if q<=u<w: e*=1-.45*min(1,(u-q)/.4 if q or 1 else 1,(w-u)/.5)
        if e<1: f=cv2.convertScaleAbs(f,alpha=max(0,e))
        p.stdin.write(f.tobytes())
    p.stdin.close(); assert p.wait()==0; print(k,N,flush=True)
if __name__=="__main__" and sys.argv[1:2]==["ass"]: report(); build_ass(); print([(f"{int(t//60)}:{int(t%60):02d}",n) for t,n in timeline()[6]])
if __name__=="__main__" and sys.argv[1:2]==["render"]:
    for k in sys.argv[2]: render(k)
