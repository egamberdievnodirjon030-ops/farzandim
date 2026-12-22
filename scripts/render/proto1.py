import sys; sys.path.insert(0,'.')
from arch import *
import time
def setup(w,h,spp,look='AgX - Medium High Contrast',exp=0):
    s=bpy.context.scene
    s.render.engine='CYCLES'; s.cycles.samples=spp; s.cycles.use_adaptive_sampling=True; s.cycles.adaptive_threshold=0.03
    s.cycles.use_denoising=True; s.cycles.max_bounces=6; s.cycles.diffuse_bounces=3; s.cycles.transmission_bounces=6; s.cycles.transparent_max_bounces=6
    s.cycles.caustics_reflective=False; s.cycles.caustics_refractive=False; s.cycles.sample_clamp_indirect=6
    s.render.resolution_x=w; s.render.resolution_y=h; s.render.use_persistent_data=False
    s.view_settings.view_transform='AgX'; s.view_settings.look=look; s.view_settings.exposure=exp
    s.render.threads_mode='AUTO'
    return s
out='/tmp/claude-0/s/820011950967/scratchpad/p1.png'
t=time.time()
reset(3)
s=setup(900,900,40)
gradsky([(-0.1,'#e9b98a'),(0.0,'#f3c795'),(0.08,'#efc9a0'),(0.25,'#b9c4cc'),(0.7,'#5f8bb3')],1.0,1.1,None,(35,'#ffb469',0.9,3,10))
sun(9,38,5.0,'#ffc48a',0.8)
terrain(90,90,320,None,sand('#b98d5d','#dcb88a',0.35,0.8),(0,30,0))
uhud((60,900,-8),1700,460,190,4)
house(4.6,4,3.0,(-3.2,9,0),12,1,stairs=False)
house(3.8,3.6,2.6,(1.6,11.5,0),-8,2,windows=1)
house(5,4,3.3,(6.6,14,0),-14,5)
palm(5.4,28,(3.6,6.2,0),5,1,seed=2)
palm(6.6,30,(-6.3,12,0),4,1,seed=3)
palm(4.2,26,(-1.0,15,0),6,1,seed=5)
rocks(120,lambda r:(r.uniform(-9,9),r.uniform(1,12)),0.02,0.13,seed=2)
camera((0.2,-3.0,1.5),(0.2,9,2.1),32,(0,9,1.5),8)
print('build',time.time()-t)
s.render.filepath=out; bpy.ops.render.render(write_still=True); print('total',time.time()-t)
