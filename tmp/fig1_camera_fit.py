import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import differential_evolution
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import proj3d
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'submission_figure_scripts/Figure1_kunming'))
import kunming as k

nodes = k.read_nodes(k.NODE_FILE_PATH)
g = k.remove_outliers(k.create_network(nodes, k.read_links(k.LINK_FILE_PATH)), nodes)
segments = np.array([[nodes[u], nodes[v]] for u,v in g.edges()])
a,b = segments.transpose(1,0,2)
rng = np.random.default_rng(5)
idx = rng.choice(len(a), 1800, p=np.linalg.norm(b-a,axis=1)/np.linalg.norm(b-a,axis=1).sum())
xy = a[idx] + (b-a)[idx]*rng.random((len(idx),1))
mid=(a+b)/2
ax=plt.figure().add_subplot(projection='3d')
ax.set_xlim(mid[:,0].min()-16,mid[:,0].max())
ax.set_ylim(mid[:,1].min()-16,mid[:,1].max())
ax.set_zlim(0,1)
im=np.asarray(Image.open('tmp/Figure1c_camera_crop.png').convert('RGB')).astype(float)
road=gaussian_filter(np.maximum(0,gaussian_filter(im[:,:,0],4)-im[:,:,0]),0.8)
w,h=im.shape[1],im.shape[0]
def loss(x):
    az,el,sx,sy,dx,dy=x
    ax.view_init(el,az)
    u,v,_=proj3d.proj_transform(*xy.T,np.zeros(len(xy)),ax.get_proj())
    u=(u-u.min())/np.ptp(u)
    v=(v.max()-v)/np.ptp(v)
    return -map_coordinates(road,[v*h*sy+dy,u*w*sx+dx],order=1).mean()
res=differential_evolution(loss,[(-180,180),(25,80),(.92,1.12),(.92,1.12),(-18,9),(-20,10)],seed=2,popsize=9,maxiter=70)
print(res.x, res.fun)
