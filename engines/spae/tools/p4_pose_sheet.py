# P4 pose sheet: walk cycle, viseme set (procedural + SVG), single-bone aim. Run from engines/spae.
import sys, json, os; sys.path.insert(0,'.')
from spae.gfx.backend import skia
from spae.rig.character import Character
from spae.rig.locomotion import body_bob
from spae.rig.mouth import shape_at
from spae.audio.lang import VISEME_SHAPES
from spae.props import library as L
from spae.svg import registry
from spae.text.overlay import font
spec=json.load(open('examples/second_cup/characters/protagonist.json'))
ch=Character(spec)
W,H=1920,1500
s=skia.Surface(W,H); c=s.getCanvas(); c.clear(skia.Color(250,247,240))
fnt=font("Andika-Bold",28)
def lab(t,x,y): c.drawString(t,x,y,fnt,skia.Paint(Color=skia.Color(23,50,75),AntiAlias=True))
lab("Walk cycle (2-bone leg IK, distance-locked phase) - 8 phases",40,40)
base=ch.face("neutral",0.0)
for i in range(8):
    ph=i/8; amt=1.0; bob=body_bob(ph,amt)
    f=dict(base); f["walk"]=(ph,amt,bob)
    rx=130+i*225; ry=420+bob
    c.save(); c.translate(rx,ry); c.scale(0.55,0.55); c.translate(-rx,-ry)
    ch.draw(c,(rx,ry),f,0.0,dict(target=(rx+60,ry-120)),dict(target=(rx+40,ry-125)),legs=True)
    c.restore()
    c.drawLine(rx-90,420+0.55*ch.prop["leg_length"]+12,rx+90,420+0.55*ch.prop["leg_length"]+12,skia.Paint(Color=skia.Color(180,170,150),StrokeWidth=2))
lab("Visemes: procedural face (top) and TIGER BIJAK SVG with viseme mouth (bottom); rest = original artwork",40,640)
reg=registry.register("tiger",'assets/bijak/tiger_bijak.svg',rig='assets/bijak/rigs/tiger_bijak.rig.json')
names=list(VISEME_SHAPES)
for i,v in enumerate(names):
    x=110+i*205
    sh=dict(VISEME_SHAPES[v])
    f=dict(base); f["mouth_shape"]=sh
    c.save(); c.translate(x,860); c.scale(0.55,0.55); c.translate(-x,-860)
    ch.draw(c,(x-40,1130),f,0.0,dict(target=(x+40,1000)),dict(target=(x+20,1000)),legs=False)
    c.restore()
    lab(v,x-30,900)
    reg.draw(c,x,1060,height=220,mouth_shape=sh if v!="rest" else None)
lab("Aim (single-bone IK): pointer_tip -> red target",40,1220)
for i,(tx,ty) in enumerate([(520,1260),(560,1420),(330,1480),(700,1330)]):
    pass
tg=[(560,1270),(600,1440),(300,1490)]
for i,(tx,ty) in enumerate(tg):
    ox=i*620
    c.drawCircle(tx+ox,ty,14,skia.Paint(Color=skia.Color(220,40,40),AntiAlias=True))
    L.draw(c,"svg",250+ox,1370,0.0,0.0,asset="tiger",height=230,aim={"part":"arm_r","anchor":"pointer_tip"},aim_target=(tx+ox,ty))
    pw=reg.anchor_world("pointer_tip",None,{"arm_r":{"rotate":0}},0.0,x=250+ox,y=1370,height=230)
os.makedirs('tests/svg_fixtures',exist_ok=True)
s.makeImageSnapshot().save('tests/svg_fixtures/_p4_sheet.png')
