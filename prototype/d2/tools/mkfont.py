import sys
from fontTools.ttLib import TTCollection, newTable
from fontTools.subset import Subsetter, Options
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
text=open(sys.argv[1],encoding='utf-8').read()
chars=set(text)|set(chr(c) for c in range(32,127))
for src,out in [('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','jp-regular.ttf'),('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc','jp-bold.ttf')]:
    f=TTCollection(src).fonts[0]
    o=Options(); o.layout_features=['*']; o.name_IDs=['*']; o.notdef_outline=True
    s=Subsetter(o); s.populate(text=''.join(chars)); s.subset(f)
    if 'CFF ' in f:
        gs=f.getGlyphSet(); glyf={}
        for name in f.getGlyphOrder():
            pen=TTGlyphPen(gs); gs[name].draw(Cu2QuPen(pen,1.0,reverse_direction=True)); glyf[name]=pen.glyph()
        t=newTable('glyf'); t.glyphOrder=f.getGlyphOrder(); t.glyphs=glyf; f['glyf']=t
        f['loca']=newTable('loca'); del f['CFF ']
        if 'VORG' in f: del f['VORG']
        mp=f['maxp']; mp.tableVersion=0x00010000
        for a in ['maxZones','maxTwilightPoints','maxStorage','maxFunctionDefs','maxInstructionDefs','maxStackElements','maxSizeOfInstructions','maxComponentElements','maxPoints','maxContours','maxCompositePoints','maxCompositeContours','maxComponentDepth']: setattr(mp,a,0)
        mp.maxZones=1
        f['head'].glyphDataFormat=0
        f['post'].formatType=3.0
        f.sfntVersion='\x00\x01\x00\x00'
    f.save(out)
    print(out)
