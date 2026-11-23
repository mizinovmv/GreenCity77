"""Original Darsena street geometry in the Sirocco coastal coordinate system."""
from math import cos, sin
from random import Random

from pxr import Sdf, UsdGeom, UsdShade

from .darsena_cars import street_traffic
from .darsena_court import football_court
from .darsena_frontage import lettered_panel, markets, slab
from .finishes import connect_texture, make_maps
from .geometry import Asset, PALETTE
from ..darsena_routes import CROSSINGS, X_MAX, X_MIN, Y_MAX, Y_MIN, ROAD_HALF_WIDTH, district_routes


def paving(asset, name, low, high, material, repeat_m, photo=None):
    left = -54.75 if name == 'Boulevard' else X_MIN
    points = [(left,low,0), (X_MAX,low,0), (X_MAX,high,0), (left,high,0)]
    prim = asset.mesh('/Asset/Paving/'+name, points, [(0,1,2,3)], material)
    uv = UsdGeom.PrimvarsAPI(prim).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'vertex')
    uv.Set([(x/repeat_m, y/repeat_m) for x,y,_ in points])
    path = f'/Asset/Materials/{material}'
    shader = UsdShade.Shader.Get(asset.stage,path+'/Surface')
    reader = UsdShade.Shader.Define(asset.stage,path+'/UV')
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
    out = reader.CreateOutput('result',Sdf.ValueTypeNames.Float2)
    shader.CreateInput('normal', Sdf.ValueTypeNames.Normal3f)
    for channel, target in (('color','diffuseColor'), ('roughness','roughness'), ('normal','normal')):
        connect_texture(asset.stage,shader,out,material,channel,target,(1.,1.))
    if photo and photo.is_file():
        color = UsdShade.Shader.Get(asset.stage,path+'/Map_color')
        color.GetInput('file').Set(Sdf.AssetPath(str(photo)))
        color.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((.51,.54,.57,1) if name=='Boulevard' else (.69,.66,.61,1))


def marks(asset):
    rng = Random(94)
    box = asset.box
    reserved = [x for x,_ in CROSSINGS]
    for i in range(26):
        x = -54.4 + 1.4 + i*2.17
        if all(abs(x - crossing) > 3.4 for crossing in reserved):
            for j, y in enumerate((-.084,.084)):
                box(f'/Asset/Markings/Dash_{i}_{j}',(x,y,.003),(1.11,.037,.004),'road_ochre')
        for j, (low,high) in enumerate(((Y_MIN,-ROAD_HALF_WIDTH),(ROAD_HALF_WIDTH,Y_MAX))):
            box(f'/Asset/Markings/PavingJoint_{i}_{j}',(x,(low+high)/2,.001),(.015,high-low,.001),'joint')
    for i, y in enumerate((-11.43,-9.57,-7.71,-5.85,-3.99,4.01,5.87,7.73,9.59,11.45)):
        box(f'/Asset/Markings/PavingCourse_{i}',((X_MIN+X_MAX)/2,y,.001),(X_MAX-X_MIN,.014,.001),'joint')
    for i, (x,_) in enumerate(CROSSINGS):
        for j in range(11):
            px = x+(j-5)*.45
            points = [(px+u,y,.003) for u,y in ((-.127,-2.36),(.127,-2.36),(.119,2.36),(-.136,2.36))]
            asset.mesh(f'/Asset/Markings/Zebra_{i}_{j}',points,[(0,1,2,3)],'road_ivory')
            for k in range(3):
                y = rng.uniform(-2.1,2.1)
                box(f'/Asset/Markings/Scuff_{i}_{j}_{k}',(px+rng.uniform(-.102,.08),y,.005),
                    (rng.uniform(.019,.061),rng.uniform(.04,.24),.002),'shadow')
        for j, side in enumerate((-1,1)):
            box(f'/Asset/Markings/Tactile_{i}_{j}',(x,2.80*side,.003),(4.79,.38,.004),'road_ochre')
            for k in range(27):
                box(f'/Asset/Markings/TactileJoint_{i}_{j}_{k}',(x+(k-13)*.17,2.80*side,.006),
                    (.016,.37,.001),'joint')
    for route in district_routes():
        if route.duty not in ('quay_patrol', 'market_checkin'):
            continue
        for i, d in enumerate(route.checkpoints):
            x, y = route.point(d)
            hue = 'jetty_inlay' if route.duty == 'quay_patrol' else 'road_ochre'
            for j, side in enumerate((-1,1)):
                box(f'/Asset/Markings/{route.name}_{i}_{j}',(x,y+.47*side,.004),(.64,.047,.005),hue)


def signals(asset):
    for i, (x, _) in enumerate(CROSSINGS):
        for j, side in enumerate((-1,1)):
            path, xx, y = f'/Asset/Signals/Cross_{i}_{j}', x+3.27*side, 3.34*side
            asset.cylinder(path+'/PoleCollision',(xx,y,1.25),.095,2.5)
            asset.cylinder(path+'/Pole',(xx,y,1.26),.048,2.52,'graphite')
            asset.cylinder(path+'/Collar',(xx,y,.12),.102,.24,'brass')
            asset.box(path+'/Housing',(xx,y,2.26),(.36,.21,.46),'graphite')
            asset.box(path+'/Visor',(xx,y,2.503),(.39,.35,.054),'graphite')
            for k, face in enumerate((-1,1)):
                asset.cylinder(path+f'/Red/Lens_{k}',(xx,y+face*.117,2.34),.085,.023,'stop_light',axis='Y')
                asset.cylinder(path+f'/Green/Lens_{k}',(xx,y+face*.117,2.19),.085,.023,'walk_light',axis='Y')
            UsdGeom.Imageable(asset.stage.GetPrimAtPath(path+'/Green')).MakeInvisible()


def quay(asset):
    length = X_MAX-X_MIN
    segments = round(length/3.1)
    segment = length/segments
    for i in range(segments):
        x = X_MIN+(i+.5)*segment
        asset.box(f'/Asset/Quay/Plinth_{i}',(x,12.27,.12),(segment,.44,.24),'terrazzo')
        asset.cylinder(f'/Asset/Quay/Post_{i}',(x,12.25,.66),.050,.96,'graphite')
        for j, z in enumerate((.46, .77, 1.12)):
            asset.beam(f'/Asset/Quay/Rail_{i}_{j}',(x-segment/2,12.25,z),(x+segment/2,12.25,z),
                       .036 if j == 2 else .021,'brass' if j == 2 else 'teal')
    asset.box('/Asset/Quay/RailCollision',((X_MIN+X_MAX)/2,12.26,.59),(length,.22,1.18))
    for i, x in enumerate((-49., -44.2, -36.2, -31.7, -23.9, -19.1, -12.3, -6.7, .2)):
        y = 10.5
        path = f'/Asset/Quay/Lamp_{i}'
        asset.cylinder(path+'/Foot',(x,y,.20),.13,.40,'teal')
        asset.cylinder(path+'/Pole',(x,y,1.77),.050,3.54,'graphite')
        asset.cylinder(path+'/Collision',(x,y,1.65),.095,3.30)
        arch = [(x,y+.71*(cos(t)-1),3.35+.67*sin(t)) for t in (0,.29,.58,.87,1.16,1.45,1.74,2.03)]
        for j, (a,b) in enumerate(zip(arch,arch[1:])):
            asset.beam(path+f'/Arm_{j}',a,b,.030,'graphite')
        xx,yy,z = arch[-1]
        asset.cylinder(path+'/Cowl',(xx,yy,z-.037),.217,.10,'graphite')
        asset.cylinder(path+'/Glass',(xx,yy,z-.10),.174,.068,'amber_light')
    for i, (x,name) in enumerate(((-51.,'FERRY'),(-21.75,'MARINA'))):
        path, y = f'/Asset/Quay/Kiosk_{i}', 11.03
        slab(asset,path+'/Stone',(x,y,.50),(3.15,1.24,1.0),.23,'stucco_shell')
        slab(asset,path+'/Glazing',(x,y,1.67),(2.88,1.15,1.34),.19,'blue_window')
        slab(asset,path+'/Canopy',(x,y,2.44),(3.85,1.74,.27),.35,'teal')
        asset.box(path+'/Collision',(x,y,1.24),(3.18,1.30,2.48))
        lettered_panel(asset,path+'/'+name,name,(x,y-.875,2.46),(2.38,.27),accent=(113,217,203),reverse=True)
    for i, x in enumerate((-46.7, -34.5, -26.4, -18.9, -8.7)):
        path, y = f'/Asset/Quay/Bench_{i}', 11.5
        slab(asset,path+'/Stone',(x,y,.25),(2.35,.63,.5),.18,'terrazzo')
        for k in range(5):
            asset.box(path+f'/Slat_{k}',(x,y+(k-2)*.114,.524),(2.37,.098,.049),'wood')
        asset.box(path+'/Collision',(x,y,.27),(2.35,.63,.54))


def write_district(path, coast=None):
    length, width = X_MAX-X_MIN, Y_MAX-Y_MIN
    asset = Asset(path, (length, width, .24), 'coastal street', 0.)
    PALETTE.update({
        'road_ochre': ((.54,.36,.12),.64,.0), 'road_ivory': ((.54,.53,.47),.74,.0),
        'joint': ((.18,.17,.15),.82,0.), 'jetty_inlay': ((.11,.40,.42),.56,.12),
        'stop_light': ((.94,.055,.016),.30,0.), 'walk_light': ((.12,.84,.44),.30,0.),
        'stucco_rose': ((.49,.24,.19),.76,.0), 'stucco_shell': ((.64,.52,.37),.73,0.),
        'stucco_jade': ((.19,.36,.31),.72,.0), 'sailcloth': ((.69,.60,.43),.72,0.),
        'brass': ((.35,.20,.065),.34,.67), 'blue_window': ((.061,.14,.21),.14,.29),
    })
    center_x = (X_MIN + X_MAX)/2
    asset.box('/Asset/Collision/Deck', (center_x, (Y_MIN+Y_MAX)/2, -.12),
              (length, width, .24), friction=.88)
    make_maps(asset.path.parent)
    for name, low, high, material, metres in (
        ('Market', Y_MIN, -ROAD_HALF_WIDTH, 'terrazzo', 4.6),
        ('Boulevard', -ROAD_HALF_WIDTH, ROAD_HALF_WIDTH, 'asphalt', 5.8),
        ('Quay', ROAD_HALF_WIDTH, Y_MAX, 'tile', 5.0),
    ):
        photo = None
        if coast:
            relative = 'surfaces/asphalt.jpg' if name == 'Boulevard' else 'cc0/concrete.jpg'
            photo = coast.parent/relative
        paving(asset, name, low, high, material, metres, photo)
    marks(asset)
    signals(asset)
    markets(asset)
    quay(asset)
    street_traffic(asset)
    football_court(asset)
    return asset.save()
