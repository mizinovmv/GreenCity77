"""Original green_city_77_ street geometry in the Sirocco coastal coordinate system."""
from math import cos, sin
from random import Random

from pxr import Sdf, UsdGeom, UsdShade

from .green_city_77_cars import street_traffic
from .green_city_77_court import football_court
from .green_city_77_details import Details
from .green_city_77_dressing import waterfront_dressing
from .green_city_77_frontage import lettered_panel, markets, slab
from .finishes import connect_texture, make_maps
from .geometry import Asset, PALETTE
from ..green_city_77_routes import CROSSINGS, X_MAX, X_MIN, Y_MAX, Y_MIN, ROAD_HALF_WIDTH, district_routes
from ..lighting import write_green_city_77_skies


def paving(asset, name, low, high, material, repeat_m, photo=None):
    left = -54.75 if name == 'Boulevard' else X_MIN
    points = [(left,low,0), (X_MAX,low,0), (X_MAX,high,0), (left,high,0)]
    key = 'pave_' + material
    PALETTE[key] = PALETTE[material]
    prim = asset.mesh('/Asset/Paving/'+name, points, [(0,1,2,3)], key)
    uv = UsdGeom.PrimvarsAPI(prim).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'vertex')
    uv.Set([(x/repeat_m, y/repeat_m) for x,y,_ in points])
    path = f'/Asset/Materials/{key}'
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
        color.GetInput('file').Set(Sdf.AssetPath(str(photo.resolve())))
        color.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((.46,.49,.54,1))


def marks(asset):
    rng = Random(94)
    detail = Details()
    box = detail.box
    reserved = [x for x,_ in CROSSINGS]
    for i in range(26):
        x = -54.4 + 1.4 + i*2.17
        if all(abs(x - crossing) > 3.4 for crossing in reserved):
            for y in (-.084,.084):
                box((x,y,.003),(1.11,.037,.004),'road_ochre')
            for y in (-2.48,2.48):
                box((x,y,.003),(1.36,.043,.004),'road_ivory')
        for low, high in ((Y_MIN,-ROAD_HALF_WIDTH),(ROAD_HALF_WIDTH,Y_MAX)):
            box((x,(low+high)/2,.001),(.019,high-low,.001),'joint')
    for y in (-11.43,-9.57,-7.71,-5.85,-3.99,4.01,5.87,7.73,9.59,11.45):
        box(((X_MIN+X_MAX)/2,y,.001),(X_MAX-X_MIN,.018,.001),'joint')
    for x, _ in CROSSINGS:
        for j in range(11):
            px = x+(j-5)*.45
            points = [(px+u,y,.003) for u,y in ((-.127,-2.36),(.127,-2.36),(.119,2.36),(-.136,2.36))]
            detail.mesh(points, [(0,1,2,3)], 'road_ivory')
            for _ in range(6):
                y = rng.uniform(-2.1,2.1)
                box((px+rng.uniform(-.102,.08),y,.005),
                    (rng.uniform(.015,.043),rng.uniform(.023,.10),.002),'road_worn')
        for side in (-1,1):
            box((x,2.80*side,.003),(4.79,.38,.004),'road_ochre')
            for k in range(27):
                box((x+(k-13)*.17,2.80*side,.006),(.016,.37,.001),'joint')
    for route in district_routes():
        if route.duty not in ('quay_patrol', 'market_checkin'):
            continue
        for d in route.checkpoints:
            x, y = route.point(d)
            hue = 'jetty_inlay' if route.duty == 'quay_patrol' else 'road_ochre'
            for side in (-1,1):
                box((x,y+.47*side,.004),(.64,.047,.005),hue)
    for x, y in ((-52.3,2.57),(-43.2,-2.58),(-31.7,2.57),(-19.6,-2.58),(-5.25,2.57)):
        box((x,y,.003),(.68,.27,.005),'graphite')
        for j in range(9):
            box((x+(j-4)*.066,y,.006),(.025,.22,.004),'aged_copper')
    for x, y in ((-51.,.92),(-28.1,-.51),(-6.7,.69)):
        detail.tube((x,y,.001),(x,y,.006),.29,'graphite',sides=18)
        detail.tube((x,y,.006),(x,y,.009),.244,'aged_copper',sides=18)
        for j in range(5):
            box((x+(j-2)*.075,y,.010),(.021,.25,.003),'graphite')
    detail.write(asset, '/Asset/Markings')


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
                lens = asset.cylinder(path+f'/Green/Lens_{k}',(xx,y+face*.117,2.19),.085,.023,'walk_light',axis='Y')
                UsdGeom.Imageable(lens).MakeInvisible()


def quay(asset):
    length = X_MAX-X_MIN
    segments = round(length/3.1)
    segment = length/segments
    rail = Details()
    for i in range(segments):
        x = X_MIN+(i+.5)*segment
        rail.box((x,12.27,.12),(segment-.021,.44,.24),'shell_stone')
        rail.tube((x,12.25,.18),(x,12.25,1.14),.052,'marine_frame')
        rail.tube((x,12.25,1.10),(x,12.25,1.16),.076,'brass')
    for z, radius, material in ((.46,.022,'marine_frame'),(.77,.022,'marine_frame'),(1.12,.039,'brass')):
        rail.tube((X_MIN,12.25,z),(X_MAX,12.25,z),radius,material)
    rail.write(asset, '/Asset/Quay/Railing')
    asset.box('/Asset/Quay/RailCollision',((X_MIN+X_MAX)/2,12.26,.59),(length,.22,1.18))
    for i, x in enumerate((-49., -44.2, -36.2, -31.7, -23.9, -19.1, -12.3, -6.7, .2)):
        y = 10.5
        path = f'/Asset/Quay/Lamp_{i}'
        asset.cylinder(path+'/Collision',(x,y,1.65),.095,3.30)
        lantern = Details()
        lantern.tube((x,y,0.),(x,y,.36),.133,'marine_frame',end_radius=.094)
        lantern.tube((x,y,.30),(x,y,3.44),.052,'marine_frame',end_radius=.039)
        lantern.tube((x,y,.29),(x,y,.37),.100,'brass')
        arch = [(x,y+.71*(cos(t)-1),3.35+.67*sin(t)) for t in (0,.29,.58,.87,1.16,1.45,1.74,2.03)]
        for a, b in zip(arch,arch[1:]):
            lantern.tube(a,b,.032,'marine_frame')
        xx,yy,z = arch[-1]
        lantern.tube((xx,yy,z-.087),(xx,yy,z+.016),.217,'marine_frame',sides=12,end_radius=.119)
        lantern.tube((xx,yy,z-.143),(xx,yy,z-.088),.156,'amber_light',sides=12,end_radius=.178)
        lantern.write(asset, path+'/Lantern')
    for i, (x, name, title) in enumerate(((-51., 'FERRY', 'МОРСКИЕ РЕЙСЫ'),
                                           (-21.75, 'MARINA', 'ЯХТЕННЫЙ ПРИЧАЛ'))):
        path, y = f'/Asset/Quay/Kiosk_{i}', 11.03
        slab(asset,path+'/Stone',(x,y,.50),(3.15,1.24,1.0),.23,'stucco_shell')
        slab(asset,path+'/Glazing',(x,y,1.67),(2.88,1.15,1.34),.19,'blue_window')
        slab(asset,path+'/Canopy',(x,y,2.44),(3.85,1.74,.27),.35,'teal')
        asset.box(path+'/Collision',(x,y,1.24),(3.18,1.30,2.48))
        lettered_panel(asset,path+'/'+name,title,(x,y-.875,2.46),(2.38,.27),reverse=True,
                       style='enamel' if i else 'ceramic')
        window = Details()
        for xx in (x-.92,x,x+.92):
            window.box((xx,y-.589,1.60),(.044,.066,1.12),'bronze_frame')
        window.box((x,y-.61,1.01),(2.68,.18,.10),'shell_stone')
        window.box((x,y-.57,2.17),(2.72,.092,.077),'shop_light')
        window.write(asset,path+'/Joinery')
    for i, x in enumerate((-46.7, -34.5, -26.4, -18.9, -8.7)):
        path, y = f'/Asset/Quay/Bench_{i}', 11.5
        slab(asset,path+'/Stone',(x,y,.25),(2.35,.63,.5),.18,'terrazzo')
        for k in range(5):
            asset.box(path+f'/Slat_{k}',(x,y+(k-2)*.114,.524),(2.37,.098,.049),'wood')
        asset.box(path+'/Collision',(x,y,.27),(2.35,.63,.54))


def stage_waterfront_coast(path, source):
    """Stage the portable cycle garden on the market side for race day."""
    from pxr import Usd

    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    root = stage.DefinePrim('/Asset', 'Xform')
    stage.SetDefaultPrim(root)
    root.GetReferences().AddReference(str(source))
    garden = stage.GetPrimAtPath('/Asset/CycleGarden_1')
    if garden:
        position = garden.GetAttribute('xformOp:translate')
        x, _, z = position.Get()
        position.Set((x, -6.6, z))
    stage.GetRootLayer().Save()
    return path


def course_marks(asset, course):
    paint = Details()
    for assignment in course:
        route = assignment.route
        for station in route.checkpoints:
            x, y = route.point(station)
            for side in (-1, 1):
                paint.box((x, y + side * .48, .007), (.07, .42, .004), 'road_ivory')
                paint.box((x - .19, y + side * .66, .007), (.44, .065, .004), 'jetty_inlay')
    paint.write(asset, '/Asset/WaterfrontCourse/Stations')
    board = '/Asset/WaterfrontCourse/RaceBoard'
    for x in (-17.8, -15.2):
        asset.cylinder(board + ('/West' if x < -17. else '/East'), (x, 10.86, .8), .042, 1.6, 'marine_frame')
    asset.box(board + '/Back', (-16.5, 10.86, 1.58), (2.9, .09, .78), 'marine_frame')
    lettered_panel(asset, board + '/Race77', 'Вечерний забег 77', (-16.5, 10.80, 1.58),
                   (2.82, .70), reverse=True, style='enamel')


def write_district(path, coast=None, *, course=()):
    length, width = X_MAX-X_MIN, Y_MAX-Y_MIN
    asset = Asset(path, (length, width, .24), 'coastal street', 0.)
    PALETTE.update({
        'road_ochre': ((.66,.40,.097),.78,.0), 'road_ivory': ((.68,.65,.53),.76,.0),
        'road_worn': ((.24,.23,.20),.88,.0), 'aged_copper': ((.23,.165,.10),.58,.41),
        'joint': ((.18,.17,.15),.82,0.), 'jetty_inlay': ((.11,.40,.42),.56,.12),
        'stop_light': ((.94,.055,.016),.30,0.), 'walk_light': ((.12,.84,.44),.30,0.),
        'brass': ((.35,.20,.065),.34,.67), 'blue_window': ((.061,.14,.21),.14,.29),
    })
    center_x = (X_MIN + X_MAX)/2
    asset.box('/Asset/Collision/Deck', (center_x, (Y_MIN+Y_MAX)/2, -.12),
              (length, width, .24), friction=.88)
    make_maps(asset.path.parent)
    for name, low, high, material, metres in (
        ('Market', Y_MIN, -ROAD_HALF_WIDTH, 'terrazzo', 3.3),
        ('Boulevard', -ROAD_HALF_WIDTH, ROAD_HALF_WIDTH, 'asphalt', 5.8),
        ('Quay', ROAD_HALF_WIDTH, Y_MAX, 'tile', 3.7),
    ):
        photo = coast.parent/'surfaces/asphalt.jpg' if coast and name == 'Boulevard' else None
        paving(asset, name, low, high, material, metres, photo)
    marks(asset)
    signals(asset)
    markets(asset)
    quay(asset)
    waterfront_dressing(asset)
    street_traffic(asset)
    football_court(asset)
    if course:
        course_marks(asset, course)
    if coast:
        write_green_city_77_skies(asset, coast)
    return asset.save()
