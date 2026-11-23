"""Market stalls and waterfront props built without physics schemas."""
from math import cos, pi, radians, sin, tau
from random import Random

from pxr import UsdGeom

from .green_city_77_details import Details
from .green_city_77_frontage import lettered_panel, poster
from .geometry import PALETTE
from .sea import swell


STALLS = (
    (-51.45, -10.08, 'Токаревский улов', 'РЫБА СЕГОДНЯ', 'teal_cloth', 'fish'),
    (-47.72, -10.06, 'Мандарины с рейса', 'ФРУКТЫ И ЦИТРУСЫ', 'saffron_cloth', 'citrus'),
    (-43.92, -10.10, 'Грядки у моря', 'ОВОЩИ И ЗЕЛЕНЬ', 'rust_cloth', 'produce'),
    (-23.28, -10.08, 'Букеты на Фокина', 'СЕЗОННЫЕ ЦВЕТЫ', 'olive_cloth', 'flowers'),
)
STREET_LAMPS = (-54.25, -41.38, -26.78, -13.48, .78)


def crate(detail, x, y, z, width, depth, material='crate_wood'):
    detail.box((x, y, z+.025), (width, depth, .05), 'shop_wood')
    for offset in (.057, .124):
        for side in (-1, 1):
            detail.box((x+side*(width/2-.02), y, z+offset), (.038, depth, .05), material)
            detail.box((x, y+side*(depth/2-.02), z+offset), (width-.075, .038, .05), material)
    for side_x in (-1, 1):
        for side_y in (-1, 1):
            detail.box((x+side_x*(width/2-.055), y+side_y*(depth/2-.055), z+.087),
                       (.068, .068, .175), 'shop_wood')


def fish(detail, x, y, z, angle):
    detail.oval((x, y, z), (.165, .059, .034), 'fish_scale', yaw=angle)
    detail.oval((x+.067*cos(angle), y+.067*sin(angle), z+.021),
                (.097, .043, .020), 'fish_back', yaw=angle)
    start = (x-.146*cos(angle), y-.146*sin(angle), z)
    tail = [(x-.222*cos(angle)+side*.040*sin(angle),
             y-.222*sin(angle)-side*.040*cos(angle), z+.005) for side in (-1, 1)]
    detail.mesh([start, *tail], [(0, 1, 2)], 'fish_back')
    detail.oval((x+.124*cos(angle), y+.124*sin(angle), z+.029), (.012, .012, .008), 'marine_frame')


def stall_goods(detail, stock, species, rng):
    for i in range(4):
        x = (i-1.5)*.70
        y, z = .24-.06*(i%2), 1.045
        crate(detail, x, y, z, .64, .54)
        if stock == 'fish':
            detail.box((x, y, z+.075), (.54, .45, .046), 'market_ice')
            for j in range(5):
                fish(detail, x-.12+.24*(j%2), y+(j//2-1)*.15, z+.125, rng.uniform(-.30, .30)+pi*(j%2))
        elif stock == 'flowers':
            for j in range(7):
                angle = j*tau/7+.2*i
                xx, yy = x+.18*cos(angle), y+.16*sin(angle)
                top = z+.33+.052*(j%3)
                detail.tube((x,y,z+.09), (xx,yy,top), .012, 'leaf', sides=5)
                detail.oval((xx,yy,top), (.063,.063,.035), species[(i+j)%len(species)])
        else:
            for j in range(19):
                radius = rng.uniform(.042, .089)
                detail.oval((x+rng.uniform(-.24, .24), y+rng.uniform(-.18, .18), z+.10+.049*(j%3)),
                            (radius, radius*.93, radius*.83), species[(i//2+j%3)%len(species)],
                            yaw=rng.uniform(0., tau))


def market_stalls(asset):
    goods = {
        'fish': (), 'citrus': ('market_apricot', 'market_lemon'),
        'produce': ('market_olive', 'market_tomato', 'young_leaf'),
        'flowers': ('market_blossom', 'market_lemon', 'sailcloth'),
    }
    for i, (x, y, name, subtitle, cloth, stock) in enumerate(STALLS):
        path = f'/Asset/MarketStalls/Stall_{i}'
        asset.xform(path, (x, y, 0.))
        detail = Details()
        for xx in (-1.50, 1.50):
            for yy in (-.54, .68):
                detail.tube((xx,yy,.02), (xx,yy,2.42), .033, 'bronze_frame')
                detail.tube((xx,yy,.03), (xx,yy,.17), .065, 'shell_stone')
        detail.box((0,.06,.98), (2.97, 1.18, .13), 'shop_wood')
        detail.box((0,.55,.68), (2.87,.18,.38), 'pottery_blue' if i%2==0 else 'marine_frame')
        for k in range(16):
            detail.box(((k-7.5)*.176,.661,.66), (.134,.049,.337), 'crate_wood')
        for j in range(10):
            a, b = (j-5)*.32, (j-4)*.32
            material = 'sailcloth' if j%4 == 1 else cloth
            detail.mesh([(xx, yy, zz) for yy, zz in ((-.69,2.44),(-.13,2.84),(.34,2.70),(.83,2.40))
                         for xx in (a,b)], [(0,1,3,2),(2,3,5,4),(4,5,7,6)], material)
            detail.mesh([(a,.83,2.4),(b,.83,2.4),(b,.83,2.25),((a+b)/2,.83,2.21),(a,.83,2.25)],
                        [(0,1,2,3,4)], material)
        detail.tube((-1.57,.74,2.34), (1.57,.74,2.34), .032, 'bronze_frame')
        detail.box((0,.33,2.40), (2.38,.055,.045), 'shop_light')
        stall_goods(detail, stock, goods[stock], Random(420+i))
        crate(detail, -1.08, .26, .055, .55, .52)
        crate(detail, 1.10, .25, .055, .49, .53)
        detail.write(asset, path+'/Dressing', double_sided=(cloth, 'sailcloth', 'fish_back'))
        lettered_panel(asset, path+'/StallSign_'+str(i), name, (0,.757,.68), (1.55,.31),
                       style='ceramic' if i%2==0 else 'enamel', subtitle=subtitle)
    detail = Details()
    for left, right in ((-53.2,-49.7),(-49.7,-45.64),(-45.64,-41.49)):
        cord = [(left+(right-left)*i/10,-9.53,3.62-.45*sin(pi*i/10)) for i in range(11)]
        rope(detail, cord, .012, 'marine_frame')
        for x, y, z in cord[1:-1]:
            detail.tube((x,y,z),(x,y,z-.11),.010,'marine_frame',sides=5)
            detail.oval((x,y,z-.127),(.033,.033,.047),'shop_light')
    for x in (-53.2,-49.7,-45.64,-41.49):
        detail.tube((x,-10.52,3.59),(x,-9.53,3.62),.021,'bronze_frame')
    detail.write(asset, '/Asset/MarketStalls/Festoon')


def planters_and_lamps(asset):
    for i, (x, y, size) in enumerate((
        (-54.62,-10.12,1.), (-41.64,-10.16,.77), (-27.12,-10.15,.94), (-13.83,-10.14,1.04),
        (.48,-10.09,.89), (-42.34,11.38,.91), (-29.62,11.37,1.07), (-14.35,11.33,.77),
    )):
        path = f'/Asset/Planters/Palm_{i}'
        prim = asset.xform(path, (x,y,0.))
        UsdGeom.Xformable(prim).AddScaleOp().Set((size,)*3)
        detail = Details()
        detail.tube((0,0,.04),(0,0,.46),.29,'planter_clay', sides=12, end_radius=.41)
        detail.tube((0,0,.46),(0,0,.53),.436,'shell_stone', sides=12)
        detail.tube((0,0,.529),(0,0,.537),.375,'soil', sides=12)
        detail.tube((0,0,.53),(.13,0,1.78),.079,'palm_bark', end_radius=.052)
        for j in range(12):
            z = .58+j*.098
            detail.tube(((z-.53)*.104,0,z),((z-.49)*.104,0,z+.036),.080-j*.0018,'crate_wood')
        for j in range(15):
            angle = j*2.39996+i*.35
            u, v = cos(angle), sin(angle)
            length = .62+.28*sin(j*2.1)**2
            points = []
            for k in range(7):
                t = k/6
                r = length*t
                z = 1.74+(.45+.13*(j%3))*sin(t*2.19)-.34*t*t
                w = .108*sin(pi*t)**.7+.006
                points.extend((.13+u*r-v*w*s, v*r+u*w*s, z+(.024 if s==0 else 0)) for s in (-1,0,1))
            faces = [(3*k+s,3*k+3+s,3*k+4+s,3*k+1+s) for k in range(6) for s in (0,1)]
            detail.mesh(points, faces, 'leaf' if j%3 else 'young_leaf')
        detail.write(asset, path+'/Dressing', double_sided=('leaf','young_leaf'))
    for i, x in enumerate(STREET_LAMPS):
        detail = Details()
        y = -9.48
        detail.tube((x,y,.03),(x,y,.28),.12,'marine_frame')
        detail.tube((x,y,.28),(x,y,2.97),.040,'marine_frame', end_radius=.028)
        detail.tube((x,y,2.96),(x,y+.32,3.23),.029,'bronze_frame')
        detail.tube((x,y+.31,3.23),(x,y+.53,3.23),.026,'bronze_frame')
        detail.tube((x,y+.53,3.02),(x,y+.53,3.18),.126,'shop_light',end_radius=.158)
        detail.tube((x,y+.53,3.18),(x,y+.53,3.25),.187,'marine_frame',end_radius=.108)
        detail.write(asset, f'/Asset/MarketStalls/Lantern_{i}')


def rope(detail, points, radius=.018, material='rope_hessian'):
    for start, end in zip(points, points[1:]):
        detail.tube(start, end, radius, material, sides=6)


def quay_gear(asset):
    for i, x in enumerate((-59.1, -53.8, -47.4, -42.9, -36.1, -28.0, -22.4, -16.2, -10.6, -4.5, 1.88)):
        detail = Details()
        y = 12.55
        detail.box((x,y,.068),(.34,.30,.13),'shell_stone')
        detail.tube((x,y,.13),(x,y,.35),.095,'port_iron',end_radius=.068)
        detail.oval((x,y,.365),(.139,.125,.067),'port_iron')
        rope(detail, [(x+(.11+j*.004)*cos(j*.59),y+(.11+j*.004)*sin(j*.59),.16+j*.006)
                      for j in range(24)])
        if i%2==0:
            cy = 11.62
            crate(detail,x+.42,cy,.025,.58,.48)
            crate(detail,x+.42,cy,.21,.53,.43)
            for j in range(5):
                detail.oval((x+.24+j*.084,cy,.39),(.058,.083,.042),'buoy_red' if j%2 else 'market_ice')
            for j in range(4):
                rope(detail, [(x-.34+.16*cos(k*.60),cy+.16*sin(k*.60),.025+.033*j+.005*k)
                              for k in range(12)], material='net_green')
        detail.write(asset, f'/Asset/Quay/Gear_{i}')
    for i, x in enumerate((-41.25, -28.9, -11.15)):
        detail = Details()
        path = f'/Asset/Frontage/Broadsides/Stand_{i}'
        for xx in (x-.25, x+.25):
            detail.box((xx,-10.70,.73),(.039,.071,1.46),'bronze_frame')
            detail.box((xx,-10.71,.044),(.15,.27,.084),'shell_stone')
        detail.box((x,-10.69,1.48),(.67,.075,.98),'marine_frame')
        detail.write(asset,path+'/Frame')
        poster(asset, path+f'/QuayPoster_{i}', (x,-10.644,1.48),
               ('Вдоль бухты', 'Тихоокеанский ряд', 'Огни причала')[i],
               ('ПРОГУЛКИ НА КАТЕРЕ', 'РЫБНЫЙ РЫНОК', 'ПЯТНИЦА · 19:00')[i])


def boat(asset, index, x, y, heading, length, accent):
    """Clinker-style open skiff with a flared bow, seats, and fenders."""
    path = f'/Asset/Marina/Skiff_{index}'
    prim = asset.xform(path, (x,y,swell(x,y)))
    UsdGeom.Xformable(prim).AddRotateZOp().Set(heading)
    detail = Details()
    sections = ((-.5,.30),(-.39,.46),(-.19,.50),(.06,.49),(.27,.39),(.42,.23),(.5,.018))
    for side in (-1, 1):
        for j, (a,b) in enumerate(zip(sections, sections[1:])):
            rings = []
            for u, v in (a,b):
                width = side*v*length*.39
                z = .42+.18*(max(0,u)*2)**3
                rings.append([(u*length,.16*width,-.35),(u*length,.77*width,-.03),
                              (u*length,width,z),(u*length,.85*width,z-.025),
                              (u*length,.55*width,.045)])
            first, second = rings
            for k, material in enumerate(('boat_bottom', accent, 'boat_ivory', 'boat_ivory')):
                face = (k,k+5,k+6,k+1)
                detail.mesh([*first, *second], [face if side<0 else tuple(reversed(face))], material)
            detail.tube(first[2],second[2],.043,'port_iron')
            detail.tube(first[1],second[1],.014,'boat_ivory')
    stern_x = -length*.50
    detail.box((stern_x,0,.25),(.065,length*.30,.27),'boat_ivory')
    detail.box((0,0,.07),(length*.87,length*.22,.094),'shop_wood')
    for u, width in ((-.32,.69),(-.10,.76),(.12,.74),(.31,.50)):
        detail.box((u*length,0,.32),(.31,length*width*.43,.079),'crate_wood')
    detail.box((-.53*length,0,.22),(.27,.31,.42),'port_iron')
    detail.box((-.53*length,0,.45),(.29,.33,.18),accent)
    if index%2==0:
        detail.box((-.02*length,0,.48),(.56,.56,.35),'boat_ivory')
        detail.box((.10*length,0,.62),(.08,.48,.17),'upper_glass')
        detail.tube((0,0,.66),(0,0,1.69),.022,'port_iron')
        detail.mesh([(0,0,1.65),(-.37,0,1.53),(0,0,1.40)],[(0,1,2)],'buoy_red')
    for u in (-.25,.10):
        for side in (-1,1):
            detail.oval((u*length,side*.21*length,.18),(.12,.096,.22),'buoy_red' if index%2 else 'boat_ivory')
    detail.write(asset, path+'/Dressing', double_sided=(accent,'boat_bottom','boat_ivory','buoy_red'))


def waterfront_dressing(asset):
    PALETTE.update({
        'crate_wood': ((.42,.249,.117),.74,0.), 'market_ice': ((.50,.70,.72),.31,.06),
        'fish_scale': ((.39,.56,.57),.26,.68), 'fish_back': ((.09,.25,.28),.32,.58),
        'market_apricot': ((.85,.25,.026),.45,0.), 'market_lemon': ((.80,.57,.042),.44,0.),
        'market_tomato': ((.73,.049,.020),.39,0.), 'market_blossom': ((.61,.072,.22),.65,0.),
        'planter_clay': ((.44,.16,.096),.66,0.), 'palm_bark': ((.21,.142,.079),.87,0.),
        'rope_hessian': ((.39,.29,.17),.94,0.), 'net_green': ((.07,.22,.15),.90,0.),
        'port_iron': ((.057,.080,.087),.43,.61), 'buoy_red': ((.64,.098,.046),.49,0.),
        'boat_ivory': ((.71,.67,.47),.48,.05), 'boat_bottom': ((.16,.064,.041),.68,.09),
        'hull_jade': ((.026,.29,.25),.31,.21), 'hull_scarlet': ((.54,.075,.036),.33,.24),
        'hull_navy': ((.033,.118,.22),.29,.29),
    })
    market_stalls(asset)
    planters_and_lamps(asset)
    quay_gear(asset)
    for i, (x, y, heading, length, color, bollard) in enumerate((
        (-52.56,16.18,7.,5.8,'hull_jade',-53.8), (-39.42,17.08,-12.,4.6,'hull_scarlet',-42.9),
        (-26.60,15.83,10.,5.6,'hull_navy',-28.0), (-15.18,16.43,-16.,4.4,'hull_jade',-16.2),
        (-3.38,15.90,9.,5.8,'hull_scarlet',-4.5),
    )):
        boat(asset,i,x,y,heading,length,color)
        angle = radians(heading)
        u, v = -.39*length, -.46*.39*length
        anchor_x = x+u*cos(angle)-v*sin(angle)
        anchor_y = y+u*sin(angle)+v*cos(angle)
        anchor_z = swell(x,y)+.42
        points = [(bollard+(anchor_x-bollard)*t, 12.59+(anchor_y-12.59)*t,
                   .35+(anchor_z-.35)*t-.22*sin(pi*t)) for t in (j/12 for j in range(13))]
        line = Details()
        rope(line, points)
        line.write(asset, f'/Asset/Marina/Line_{i}')
