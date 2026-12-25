import sys; sys.argv=["x"]
src=open("/tmp/claude-0/s/317301363201/scratchpad/sheet.py").read().split("character(\"da\"")[0]; exec(src)
D="/tmp/claude-0/s/317301363201/scratchpad/sets"
bg=paper(1400,1830); d=ImageDraw.Draw(bg); text(d,700,70,"場景和特寫",60)
for i,(k,n) in enumerate((("front","酒館正面"),("back","酒館另一側"),("hearth","酒館布幕"),("forest","回家的路"),("fist","達叔的手（握）"),("open","小菜的手（開）"))):
    im=Image.open(f"{D}/{k}.png").convert("RGBA").resize((420,747),Image.LANCZOS); x,y=45+445*(i%3),140+840*(i//3)
    bg.alpha_composite(im,(x,y)); text(d,x+210,y+785,n,32)
bg.convert("RGB").save(f"{D}/sets.jpg",quality=93)
