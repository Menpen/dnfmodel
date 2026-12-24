"""分阶段存取 conditioning / latent, 让文本编码器、扩散模型、VAE 不在同一进程里同时占内存"""
import torch, comfy.nested_tensor
def cpu(o):
    if torch.is_tensor(o): return o.detach().cpu().clone()
    if isinstance(o,dict): return {k:cpu(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return type(o)(cpu(v) for v in o)
    return o
class A:
    @classmethod
    def IS_CHANGED(c,**k): return float('nan')
class H3SaveCond(A):
    @classmethod
    def INPUT_TYPES(c): return {'required':{'cond':('CONDITIONING',),'latent':('LATENT',),'path':('STRING',{})}}
    RETURN_TYPES=();FUNCTION='go';OUTPUT_NODE=True;CATEGORY='h3'
    def go(s,cond,latent,path): torch.save(dict(cond=cpu(cond),lat=[cpu(t) for t in latent['samples'].tensors]),path); return {}
class H3LoadCond(A):
    @classmethod
    def INPUT_TYPES(c): return {'required':{'path':('STRING',{})}}
    RETURN_TYPES=('CONDITIONING','LATENT');FUNCTION='go';CATEGORY='h3'
    def go(s,path): d=torch.load(path,weights_only=False); return d['cond'],{'samples':comfy.nested_tensor.NestedTensor(tuple(d['lat']))}
class H3SaveLat(A):
    @classmethod
    def INPUT_TYPES(c): return {'required':{'latent':('LATENT',),'path':('STRING',{})}}
    RETURN_TYPES=();FUNCTION='go';OUTPUT_NODE=True;CATEGORY='h3'
    def go(s,latent,path): torch.save([cpu(t) for t in latent['samples'].tensors],path); return {}
class H3LoadLat(A):
    @classmethod
    def INPUT_TYPES(c): return {'required':{'path':('STRING',{})}}
    RETURN_TYPES=('LATENT','LATENT');FUNCTION='go';CATEGORY='h3'
    def go(s,path): v,a=torch.load(path); return {'samples':v},{'samples':a}
NODE_CLASS_MAPPINGS={k.__name__:k for k in(H3SaveCond,H3LoadCond,H3SaveLat,H3LoadLat)}
