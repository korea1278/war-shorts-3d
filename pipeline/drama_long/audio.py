import subprocess,numpy as np,json
from long import *
SR=48000; AU="/home/claude/war-shorts-3d/assets/audio/"
def load(p,ch=2):
    r=subprocess.run(["ffmpeg","-v","error","-i",p,"-ac",str(ch),"-ar",str(SR),"-f","f32le","-"],capture_output=True).stdout; return np.frombuffer(r,np.float32).reshape(-1,ch).copy()
segs,aud,subs,tags,cards,T,ch=timeline(); n=int(T*SR)
nar=np.zeros((n,2),np.float32); C={}
for k,a,b,t in aud:
    if k not in C:
        x=load(R0+k+"/audio/narration.mp3",1); 
        # 부마다 목소리 크기 맞춤
        v=x[np.abs(x)>.02]; C[k]=x*(.12/np.sqrt((v**2).mean()))
    s=C[k][int(a*SR):int(b*SR)].copy(); f=min(480,len(s)//4); s[:f]*=np.linspace(0,1,f)[:,None]; s[-f:]*=np.linspace(1,0,f)[:,None]
    i=int(t*SR); s=s[:n-i]; nar[i:i+len(s)]+=s
# 배경음악 두 곡을 번갈아 이어 붙임
m=[load(AU+"somber.mp3"),load(AU+"drone.mp3")]; bg=np.zeros((n,2),np.float32); i=j=0; X=5*SR
while i<n:
    s=m[1 if j%3==1 else 0].copy(); s[:X]*=np.linspace(0,1,X)[:,None]; s[-X:]*=np.linspace(1,0,X)[:,None]; s=s[:n-i]; bg[i:i+len(s)]+=s; i+=len(m[1 if j%3==1 else 0])-X; j+=1
# 바람: 눈·바깥 장면만
w=load(AU+"sfx_wind.mp3"); w=np.tile(w,(n//len(w)+1,1))[:n]; env=np.zeros(n,np.float32)
OUT={"01/c1":1,"01/c2":.7,"01/c3":1,"01/c4":1,"01/c6":1,"02/c2":.5,"02/c7":.4,"03/c1":.7,"03/c5":.7,"04/c3":.8,"05/c1":.5,"05/c2":.7,"05/c3":.7,"05/c4":.7,"05/c5":.7,"05/c6":.6,"05/c7":.4,"06/c1":.7,"06/c2":.8,"06/c3":.5,"06/c5":.9,"08/c8":.5,"09/c1":1,"09/c3":1,"09/c4":.8,"09/c5":1,"09/c6":.8,"09/c7":1,"10/c8a":.5,"10/c8b":.5,"04/c2":.15,"08/c4":.3,"08/c7":.3,"08/c1":.2,"08/c2":.2,"03/c2":.3,"01/c8":.3}
for a,b,c,k,l in segs: env[int(a*SR):int(b*SR)]=OUT.get(c.split()[0],0)
z=SR//10; e=env[::z]; e=np.convolve(np.pad(e,8,mode="edge"),np.ones(17)/17,"valid")[:len(e)]; env=np.interp(np.arange(n),np.arange(len(e))*z,e).astype(np.float32)
# 말할 때 배경음악 살짝 낮춤
p=np.abs(nar[:,0])[:n//z*z].reshape(-1,z).max(1); p=np.convolve((p>.02).astype(float),np.ones(9)/9,"same"); d=np.interp(np.arange(n),np.arange(len(p))*z,1-.38*np.clip(p*1.5,0,1)).astype(np.float32)
db=lambda x:10**(x/20)
mix=nar+bg*d[:,None]*db(-17.5)+w*env[:,None]*db(-17)
fo=int(4*SR); mix[-fo:]*=np.linspace(1,0,fo)[:,None]**.7; mix[:SR//2]*=np.linspace(0,1,SR//2)[:,None]
print("나레이션/배경 비율",20*np.log10(np.sqrt((nar[np.abs(nar)>.02]**2).mean())),20*np.log10(np.sqrt((bg**2).mean()))-17.5-4)
mix.astype(np.float32).tofile("mix.f32")
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar","48000","-ac","2","-i","mix.f32","-af","loudnorm=I=-14.5:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.85:level=0","-c:a","aac","-b:a","192k","mix.m4a"],check=True)
