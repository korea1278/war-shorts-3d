import cv2,numpy as np,subprocess
C="/home/claude/cuts10/"; H=1920
def up(f,n):
    b=cv2.GaussianBlur(cv2.flip(f[H-n:],0),(0,0),14); return np.vstack([f[n:],b])
def frames(src,a,dur,speed,fn):
    c=cv2.VideoCapture(src);r=c.get(5);i=-1;f=None
    for k in range(round(dur*30)):
        w=int((a+k/30*speed)*r)
        while i<w:
            ok,g=c.read()
            if not ok:break
            f=g;i+=1
        yield fn(f.copy())
def write(dst,parts,x=12):
    p=subprocess.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt bgr24 -s 1080x1920 -r 30 -i - -c:v libx264 -crf 10 -preset veryfast -pix_fmt yuv420p {dst}".split(),stdin=subprocess.PIPE)
    tail=[]
    for n,g in enumerate(parts):
        fr=list(g); 
        for j,t in enumerate(tail): a=(j+1)/(len(tail)+1); fr[j]=cv2.addWeighted(fr[j],a,t,1-a,0)
        tail=fr[-x:] if n<len(parts)-1 else []
        for f in fr[:len(fr)-len(tail)]: p.stdin.write(f.tobytes())
    p.stdin.close();p.wait()
def soft(f,x0,x1,y0,y1,k=61):
    r=f[y0:y1,x0:x1]; m=cv2.medianBlur(r,k); m=cv2.GaussianBlur(cv2.erode(m,np.ones((9,9))),(0,0),6)
    a=np.zeros(r.shape[:2],np.float32); a[14:-14,14:-14]=1; a=cv2.GaussianBlur(a,(0,0),6)[...,None]
    f[y0:y1,x0:x1]=(r*(1-a)+m*a).astype(np.uint8); return f
idf=lambda f:f
crop=lambda w,h,x,y:(lambda f:cv2.resize(f[y:y+h,x:x+w],(1080,1920),interpolation=cv2.INTER_CUBIC))
if __name__=="__main__":
    write(C+"c5x.mp4",[frames(C+"c3.mp4",6.0,2.2,.9,lambda f:up(f,200)),frames(C+"c5.mp4",.2,4.8,1,crop(608,1080,235,680))])
    write(C+"c6x.mp4",[frames(C+"c6.mp4",.3,7.9,.97,lambda f:up(f,200))])
    write(C+"c8x.mp4",[frames("/home/claude/rawrepo/ep04/c3.mp4",1.5,3.4,1,idf),frames(C+"c8a.mp4",2.2,3.9,1,lambda f:soft(f,370,710,345,475)),frames(C+"c8b.mp4",.5,6.4,1,lambda f:soft(f,520,690,478,575,41))])
