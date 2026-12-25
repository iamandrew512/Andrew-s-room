S=/tmp/claude-0/s/317301363201/scratchpad; V=$S/venv/bin/python; cd /home/user/Andrew-s-room
i=0; for a in "inn $1 0 45 90 135 low" "inn $1 180 225 270 315 high" "road $1 0 45 90 135 low" "road $1 180 225 270 315 high"; do i=$((i+1)); $V $S/bg.py $a > $S/bg/log$i 2>&1 & done; wait
grep -hE "Error|line [0-9]" $S/bg/log? | grep -v CUEW
$V - <<'PY'
exec(open("/tmp/claude-0/s/317301363201/scratchpad/sheet.py").read().split("def character")[0])
D="/tmp/claude-0/s/317301363201/scratchpad/bg/"
for k,t in (("inn","酒館 360 度"),("road","回家的路 360 度")):
    bg=paper(2000,1610); d=ImageDraw.Draw(bg); text(d,1000,65,t,60)
    for i,(v,n) in enumerate((("0","正面 0°"),("45","45°"),("90","90°"),("135","135°"),("low","低角度往上"),("180","180°"),("225","225°"),("270","270°"),("315","315°"),("high","高角度往下"))):
        im=Image.open(D+f"{k}_{v}.png").convert("RGBA").resize((372,661),Image.LANCZOS); x,y=30+392*(i%5),125+740*(i//5); bg.alpha_composite(im,(x,y)); text(d,x+186,y+692,n,32)
    bg.convert("RGB").save(D+f"{k}.jpg",quality=93)
a,b=(Image.open(D+k+".jpg") for k in ("inn","road")); c=Image.new("RGB",(2000,3230)); c.paste(a,(0,0)); c.paste(b,(0,1620)); c.save(D+"check.jpg")
PY
