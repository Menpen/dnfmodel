"""把一个测试角色的控制图叠成几页一起看(上排原版默认装, 下排真正给模型看的人偶).  用法: 叠控制图.py 角色名 [每页段数=5]"""
from 共用 import *
def main(a):
    d=WORK/a[0]/'审图'; k=int(a[1]) if len(a)>1 else 5; fs=sorted(d.glob('控制_??.png'));
    for p in range(0,len(fs),k):
        q=[Image.open(f).convert('RGB') for f in fs[p:p+k]]; q=[x.resize((x.width*2//3,x.height*2//3),Image.LANCZOS) for x in q]; S=Image.new('RGB',(max(x.width for x in q),sum(x.height+26 for x in q)),(40,44,50)); D=ImageDraw.Draw(S); y=0
        for f,x in zip(fs[p:p+k],q): D.text((6,y+2),f.stem,font=font(18),fill=(255,255,0)); S.paste(x,(0,y+24)); y+=x.height+26
        o=d/f'叠_{p//k+1}.png'; S.save(o); print(rel(o),S.size)
if __name__=='__main__': main(sys.argv[1:])
