import numpy as np
def quad(q):
    q = np.asarray(q,float)
    if q.shape!=(4,2) or not np.isfinite(q).all():
        raise ValueError('需要四个有限坐标')
    e = np.roll(q,-1,axis=0)-q
    f = np.roll(e,-1,axis=0)
    if np.any(e[:,0]*f[:,1]-e[:,1]*f[:,0]<=0):
        raise ValueError('四角需按屏幕左上、右上、右下、左下排列')
    return q
