import sys,subprocess,os,math;sys.argv=["x","none"];sys.path.insert(0,"scripts")
import numpy as np, ep1_coin as c, craft
from PIL import Image
from ep1_cut import write
A=130; Z=math.ceil(c.GLOW*24)-1; W,H=720,1280; a0=A/24; cl=c.clinks()
G=lambda d,f: np.asarray(Image.open(f"build/{d}/{f:04d}.png").convert("L").resize((W,H),Image.LANCZOS),np.float32)
y,x=np.mgrid[0:H,0:W].astype(np.float32); r=np.hypot(x-W/2,y-H/2); an=np.arctan2(y-H/2,x-W/2)
ink=1+.10*np.sin(an*3+1)+.07*np.sin(an*7+2)+.04*np.sin(an*13)
c.sound("build/ab_fx.wav")
last=min(f for f in range(A,Z) if f/24>=c.FALL)-1
for v in "A":
    o=f"build/ab_{v}"; os.makedirs(o,exist_ok=True)
    for f in range(A,Z):
        t=f/24; coin=G("ab_coin",f); tab=np.maximum(G("ab_full",min(f,last))-G("ab_coin",min(f,last)),0)
        if v=="A":
            if t>=c.FALL: k=0
            else:
                k=1-.50*c.sm(t,cl[0],c.FALL)
                for q in [min(cl,key=lambda q: t-q if q<=t else 9)]:
                    if t>=q: k*=1-.38*math.exp(-(t-q)/.06)
        else:
            s=(t-c.FALL+1/24)/.25
            k=1 if t<c.FALL else np.clip((r-(40+900*min(s,1)**1.5)*ink)/70,0,1) if s<1 else 0
        im=craft.finish(Image.fromarray(np.clip(coin+tab*k,0,255).astype(np.uint8)),t,(W,H))
        for a,q,s_ in zip(c.AT,c.DUR,c.TXT):
            if a<=t<a+q: im=write(im,s_,45,1027)
        im.save(f"{o}/{f-A:04d}.png")
    subprocess.run(["ffmpeg","-v","error","-y","-framerate","24","-i",f"{o}/%04d.png","-ss",str(a0),"-i","build/ab_fx.wav",*sum([["-i",f"build/rough/s{k:02d}.wav"] for k in c.K[2:4]],[]),"-filter_complex",
     "".join(f"[{i+2}]aresample=48000,adelay={int((a-a0)*1000)}:all=1[v{i}];" for i,a in enumerate(c.AT[2:4]))+"[1][v0][v1]amix=inputs=3:normalize=0:duration=first[a]","-map","0:v","-map","[a]","-t",str((Z-A)/24),"-c:v","libx264","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",f"renders/ep1_fall_{v}.mp4"],check=True)
print("done",last,Z,[round(q,2) for q in cl])
