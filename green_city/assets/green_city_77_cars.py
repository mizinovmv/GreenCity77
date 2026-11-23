"""Original parked sedans, a wagon and a market delivery truck."""
from math import cos, sin, tau

from pxr import UsdGeom

from .green_city_77_details import Details
from .geometry import PALETTE


SEDAN = (
    (-1.47,.69,.80,.08),(-.94,.74,.97,.20),(-.45,.66,1.09,.23),
    (.39,.63,1.10,.22),(.83,.70,.92,.13),(1.07,.73,.81,.055),
)
WAGON = (
    (-1.92,.69,.79,.08),(-1.69,.78,1.025,.255),(-1.38,.74,1.145,.24),
    (.24,.68,1.16,.24),(.74,.72,.96,.18),(1.03,.72,.81,.055),
)
TRUCK = (
    (-.48,.63,.83,.08),(-.40,.71,1.08,.24),(-.25,.68,1.20,.24),
    (.36,.66,1.18,.24),(.79,.68,.95,.19),(1.03,.71,.83,.06),
)


def shell(asset, path, sections, material):
    n = 16
    points = [(x, width*cos(i*tau/n), z+height*sin(i*tau/n))
              for x, width, z, height in sections for i in range(n)]
    faces = [(i+j*n, (i+1)%n+j*n, (i+1)%n+(j+1)*n, i+(j+1)*n)
             for j in range(len(sections)-1) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(len(points)-n, len(points)))]
    mesh = asset.mesh(path, points, faces, material)
    mesh.GetAttribute('subdivisionScheme').Set('catmullClark')
    return mesh


def parked_car(asset, name, x, y, hue, heading, cabin=SEDAN, *, collision=True):
    path = '/Asset/Traffic/'+name
    root = asset.xform(path, (x, y, 0.))
    UsdGeom.Xformable(root).AddRotateZOp().Set(heading)
    if collision:
        asset.box(f'{path}/Collider', (0,0,.51), (4.18,1.83,.98))
    shell(asset,path+'/Coachwork',(
        (-2.19,.58,.59,.18),(-2.06,.83,.61,.22),(-1.66,.93,.58,.26),
        (-.90,.92,.55,.29),(.58,.90,.53,.28),(1.66,.90,.56,.24),
        (2.10,.74,.55,.19),(2.19,.64,.53,.14),
    ),hue)
    shell(asset,path+'/Windows',cabin,'traffic_glass')
    rear = cabin[1][0]
    peak = cabin[2][2]+cabin[2][3]
    shell(asset,path+'/Roof',((rear,.43,peak-.083,.055),(rear+.36,.60,peak-.043,.073),
                             (.27,.58,peak-.043,.064),(.68,.43,peak-.151,.051)),hue)
    detail = Details()
    for dx in (-1.34, 1.27):
        for side in (-1, 1):
            for base, end, radius, material in ((.717,.943,.331,'rubber'),(.936,.966,.213,'steel'),
                                                 (.961,.978,.08,'graphite')):
                detail.tube((dx,base*side,.33),(dx,end*side,.33), radius, material, sides=16)
            for k in range(5):
                a = k*tau/5
                px, pz = dx+.133*cos(a), .33+.133*sin(a)
                detail.tube((px,side*.961,pz),(px,side*.973,pz),.035,'graphite')
    for side in (-1,1):
        detail.box((-2.132,side*.61,.631),(.085,.278,.091),'tail_light')
        detail.box((2.075,side*.57,.632),(.10,.26,.094),'head_light')
        detail.box((.49,side*.81,1.02),(.19,.18,.085),hue)
        detail.box((.50,side*.896,1.023),(.14,.014,.052),'steel')
        detail.tube((-1.94,side*.83,.746),(1.94,side*.83,.704),.012,'steel')
        for dx in ((-.22,.42) if cabin != TRUCK else (.22,)):
            detail.box((dx,side*.855,.748),(.12,.026,.032),'steel')
        detail.box((-.34,side*.860,.60),(.016,.017,.235),'graphite')
    for dx in (-2.15, 2.15):
        detail.box((dx,0,.447),(.12,1.51,.12),'graphite')
        detail.box((dx*1.018,0,.49),(.045,.31,.107),'plate_ivory')
        detail.box((dx*1.028,.123,.49),(.018,.043,.09),'lagoon_paint')
        for j in range(5):
            detail.box((dx*1.029,(j-2)*.041,.49),(.018,.016,.047),'graphite')
    detail.box((2.18,0,.545),(.078,.81,.134),'graphite')
    for k in range(4):
        detail.box((2.224,0,.504+.023*k),(.016,.77,.009),'steel')
    if cabin == TRUCK:
        detail.box((-1.25,0,.80),(1.58,1.33,.095),'shop_wood')
        for side in (-1,1):
            detail.box((-1.25,.681*side,.91),(1.66,.085,.245),hue)
            detail.box((-1.25,.682*side,1.045),(1.66,.09,.035),'steel')
        detail.box((-1.98,0,.94),(.09,1.34,.24),hue)
        for cx, cy, material in ((-1.52,.20,'crate_wood'),(-.95,-.22,'pottery_blue')):
            detail.box((cx,cy,.997),(.49,.39,.28),material)
    detail.write(asset, path+'/Fittings')


def street_traffic(asset):
    PALETTE.update({
        'lagoon_paint': ((.027,.158,.23),.19,.59), 'shell_paint': ((.69,.61,.44),.24,.23),
        'oxblood_paint': ((.43,.027,.033),.22,.40), 'seafoam_paint': ((.15,.39,.32),.22,.27),
        'ochre_paint': ((.68,.34,.064),.25,.24), 'traffic_glass': ((.035,.065,.09),.14,.21),
        'tail_light': ((.39,.026,.015),.26,.08), 'head_light': ((.69,.61,.42),.26,.10),
        'plate_ivory': ((.58,.60,.53),.53,.14),
    })
    parked_car(asset, 'Lagoon', -45.6, -4.15, 'lagoon_paint', 0)
    parked_car(asset, 'Oxblood', -23.4, 3.88, 'oxblood_paint', 180, WAGON)
    parked_car(asset, 'Shell', -5.9, -4.15, 'shell_paint', 0)
    parked_car(asset, 'MarketTruck', -51.21, -4.19, 'seafoam_paint', 0, TRUCK, collision=False)
    parked_car(asset, 'MarinaWagon', -30.35, 3.92, 'ochre_paint', 180, WAGON, collision=False)
