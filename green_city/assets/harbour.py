"""Distant harbour silhouettes in metres. All geometry is render-only."""
from .geometry import PALETTE


def dress_port(asset, rng):
    for i, color in enumerate(((.17,.22,.24),(.20,.27,.31),(.27,.33,.35))):
        PALETTE[f'marine_{i}'] = (color,.81,0.)
    panes, faces = [], []
    for i in range(30):
        x = -100 + 5.7*i
        high = rng.uniform(3,11)
        shade = f'marine_{i%3}'
        asset.box(f'/Asset/Shore_{i}',(x,101,high/2),(rng.uniform(3,6),8,high),shade)
        for floor in range(int(high/2.5)):
            for bay in (-1,0,1):
                a,b = x+bay*1.04,1.1+floor*2.5
                k = len(panes)
                panes.extend([(a-.29,96.97,b),(a+.29,96.97,b),(a+.29,96.97,b+.72),(a-.29,96.97,b+.72)])
                faces.append((k,k+1,k+2,k+3))
        if i%5==0:
            asset.cylinder(f'/Asset/Silo_{i}',(x+1,94,5.5),1.75,11,shade)
            asset.cylinder(f'/Asset/SiloCap_{i}',(x+1,94,11.1),1.88,.25,'steel')
    asset.mesh('/Asset/ShoreWindows',panes,faces,'glass')
    for i in range(18):
        x,y=-52+(i%9)*3.9,57+(i//9)*2.1
        h=1.8 if i%4 else 3.6
        asset.box(f'/Asset/Freight_{i}',(x,y,.7+h/2),(3.6,1.8,h),('marine_0','wood','marine_2')[i%3])
    for i in range(4):
        x,y=-26+i*2.6,35+i%2*1.6
        pts=[(x+dx,y+dy,z) for z,w,l in ((-.21,.34,1.55),(.39,.80,2.25))
             for dx,dy in ((0,l),(-w,.7),(-w,-l),(w,-l),(w,.7))]
        faces=[(j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5)]
        asset.mesh(f'/Asset/Skiff_{i}',pts,faces+[tuple(range(5,10))],'paint')
        asset.box(f'/Asset/SkiffSeat_{i}',(x,y,.45),(1.31,.32,.12),'wood')
