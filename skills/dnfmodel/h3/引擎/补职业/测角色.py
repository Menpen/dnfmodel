"""建一个测试角色, 用原版默认装当占位定妆图, 只为看控制图; 不录制、不打包、不进成品.  用法: 测角色.py 职业 角色名(必须以 _测_ 开头)
之后: 新工艺.cmd 定妆画布 角色名 / 新工艺.cmd 准备 角色名. 建好的测试角色不会自动删"""
from 共用 import *
def main(a):
    J=职业(a[0]); n=a[1]
    if not n.startswith('_测_'): raise 人话('测试角色名要以 _测_ 开头')
    d=WORK/'角色配置'/n
    if d.exists(): print('已有',rel(d)); return
    d.mkdir(parents=True); t=jload(ROOT/'引擎/模板/角色模板/角色.json'); t.update(职业=J.名,包名='_test_only',版本='v00',说明='补职业资料时看控制图用的测试角色，占位定妆图是原版默认装，不录制不打包，可以删'); jsave(d/'角色.json',t)
    jsave(d/'描述.json',{'外观':'PLACEHOLDER, control image test only.','X':'She' if J.名[0]=='女' else 'He','who':'character','keep':'PLACEHOLDER.','动作':{}})
    s=WORK/n/'定妆'; s.mkdir(parents=True,exist_ok=True); o=J.原版(J.J['待机帧']); b=bb(o[...,3]>0); [Image.fromarray(o[b[1]:b[3],b[0]:b[2]]).save(s/f'{x}.png') for x in('正面','背面')]; print('建好',rel(d))
if __name__=='__main__': main(sys.argv[1:])
