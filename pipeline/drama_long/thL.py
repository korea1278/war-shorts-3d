import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageEnhance
F="assets/fonts/Pretendard-Black.otf";W,H=1920,1080;R="/home/claude/rawrepo/ep"
def fr(p,t):
    c=cv2.VideoCapture(R+p+".mp4");n=int(t*24)
    for _ in range(n):c.grab()
    return c.read()[1]
def put(cv,f,crop,x,w,l=0,r=0):
    x0,y0,cw=crop;ch=int(cw*H/w);im=cv2.resize(f[y0:y0+ch,x0:x0+cw],(w,H),interpolation=cv2.INTER_LANCZOS4);im=cv2.addWeighted(im,1.3,cv2.GaussianBlur(im,(0,0),3),-.3,0).astype(np.float32)
    m=np.ones(w,np.float32)
    if l:m[:l]=np.linspace(0,1,l)
    if r:m[-r:]=np.minimum(m[-r:],np.linspace(1,0,r))
    m=m[None,:,None];cv[:,x:x+w]=cv[:,x:x+w]*(1-m)+im*m
def fin(cv,lines,badge,out,g0=560):
    g=np.clip((np.arange(H)-g0)/200,0,1)[:,None,None]*.86;cv=cv*(1-g)
    im=Image.fromarray(np.clip(cv,0,255).astype(np.uint8)[:,:,::-1]);im=ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(1.1)).enhance(1.15)
    d=ImageDraw.Draw(im);y=1050
    for parts in reversed(lines):
        s=60;tx="".join(t for t,_ in parts)
        while d.textlength(tx,font=ImageFont.truetype(F,s+2))<1780 and s<215:s+=2
        f=ImageFont.truetype(F,s);x=(W-d.textlength(tx,font=f))/2;y-=int(s*1.08)
        for t,c in parts:
            d.text((x+6,y+8),t,font=f,fill="black",stroke_width=int(s*.1),stroke_fill="black");d.text((x,y),t,font=f,fill=c,stroke_width=int(s*.085),stroke_fill="black");x+=d.textlength(t,font=f)
    f=ImageFont.truetype(F,74);w=d.textlength(badge,font=f);d.rounded_rectangle((36,30,96+w,138),18,fill="#E01010");d.text((66,84),badge,font=f,fill="white",anchor="lm")
    im.convert("RGB").save(out,quality=93)
Wt,Y,Rd="#FFFFFF","#FFD800","#FF2A2A"
cv=np.zeros((H,W,3),np.float32)
put(cv,fr("09/c5",7.4),(0,170,1080),0,1010);put(cv,fr("10/c4",5.0),(90,330,900),900,1020,l=160)
m=np.zeros((H,W),np.uint8);cv2.ellipse(m,(496,488),(15,26),0,0,360,255,-1);cv=cv2.inpaint(cv.astype(np.uint8),m,5,cv2.INPAINT_TELEA).astype(np.float32)
fin(cv,[[("70년 못 부친 편지",Y)],[("답장이 ",Wt),("와 있었다",Rd)]],"1~10편 몰아보기","../out/몰아보기_썸네일_A.jpg")
cv=np.zeros((H,W,3),np.float32)
put(cv,fr("09/c3",6.5),(150,130,800),0,700);put(cv,fr("10/c7",4.2),(250,460,620),1240,680);put(cv,fr("07/c1",5.5),(110,170,900),600,740,l=110,r=110)
fin(cv,[[("25년 기다린 ",Wt),("어머니",Y)],[("찾아온 건 ",Wt),("낯선 남자",Rd)]],"1~10편 몰아보기","../out/몰아보기_썸네일_B.jpg")
