"""Tileable original coastal surfaces. All maps share the same relief field."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

from .coastal_motion import drift_ripples
from .geometry import PALETTE
from .sign_lettering import draw_centered, fit
from .dockyard import COATINGS, coating_maps

FINISHES = ('asphalt', 'concrete', 'tile', 'terrazzo', 'coral', 'water', 'wood', 'steel')
WATER_REPEATS = (80., 55.)
COAST_SHOP_NAMES = {
    'ORIVA': 'Сопка', 'VELUNI': 'Рейд', 'LUMERA': 'Маячная',
    'NEVARO': 'Миллионный двор', 'ILORA': 'Светланская булочная',
    'OSMERA': 'Морская лавка', 'LIRAVI': 'Чай у бухты',
}
WORDS = tuple(COAST_SHOP_NAMES)


def write_coast_signs(folder):
    for key, title in COAST_SHOP_NAMES.items():
        sign = Image.new('RGB', (1024, 224), (12, 22, 24))
        draw = ImageDraw.Draw(sign)
        draw.rounded_rectangle((13, 13, 1010, 210), radius=19, outline=(56, 123, 117), width=4)
        draw_centered(draw, (512, 112), title, font=fit(title, 900, 148, 144),
                      fill=(251, 208, 153), stroke_width=1)
        sign.save(folder / (key + '.png'))


def fields(seed, size=512):
    rng = np.random.default_rng(seed)
    grain = rng.random((size,size))
    # Periodic low frequencies keep puddle boundaries continuous at tile edges.
    y,x = np.mgrid[:size,:size] * (2*np.pi/size)
    cloud = sum(np.sin(a*x+b*y+rng.uniform(0,6.28))/np.sqrt(a+b)
                for a,b in ((1,2),(3,1),(4,3),(7,2),(11,7),(16,11)))
    return grain, cloud, x, y


def save_map(path, array):
    Image.fromarray((np.clip(array,0,1)*255).astype('uint8')).save(path)


def water_relief(x, y, cloud):
    """Superpose short wind waves on the sea mesh's metre-scale swell."""
    waves = ((2, 5, .021, .4), (3, 8, .012, -.7), (-2, 7, .016, 1.6),
             (-4, 13, .008, 2.1), (7, 17, .005, .5), (9, 21, .003, -1.9),
             (-11, 26, .003, 2.4), (16, 29, .0018, 3.1))
    gust = .67 + .29 * np.sin(2*x - y + .51*np.sin(3*y) + .7*cloud)
    relief = gust * sum(height * np.sin(u*x + v*y + phase + .85*cloud)
                        for u, v, height, phase in waves)
    roughness = .076 + .15*gust**2 + .028*np.clip(.5 + cloud, 0., 1.)
    return relief, roughness


def make_maps(root):
    folder = root/'maps'
    folder.mkdir(exist_ok=True)
    manifest = {}
    for i,key in enumerate(FINISHES):
        grain,cloud,x,y = fields(271+i)
        base,rough,_ = PALETTE[key]
        relief = .18*grain + .2*cloud
        roughness = rough + .16*(grain-.5)
        tone = .84+.28*grain+.10*cloud
        if key in ('tile','asphalt','terrazzo','concrete'):
            pool = .62*np.sin(x+.48*np.sin(y))+.31*np.cos(2*y-x)+.07*cloud
            wet = np.clip((pool-.08)*1.8,0,1)
            wet = wet*wet*(3-2*wet)
            roughness = (.24+.62*roughness)*(1-wet) + .185*wet
            tone *= 1-.24*wet
            relief *= .095*(1-.9*wet)
        if key=='coral':
            runoff = np.maximum(0,np.cos(11*x+.45*np.sin(2*y)+cloud*.5))**8
            runoff *= np.clip(.45+.36*cloud,0,1)
            chips = (cloud+grain>.99) & (grain>.78)
            tone *= 1-.32*runoff+.24*chips
            relief -= .19*chips
            roughness += .12*chips
        if key=='steel':
            scuff = np.clip((np.sin(39*y+cloud)+.42*grain-.93)*2,0,1)
            tone += .23*scuff
            roughness += .29*scuff
        if key=='wood':
            tone += .12*np.sin(35*x+cloud+np.sin(y))
        if key=='water':
            relief, roughness = water_relief(x, y, cloud)
        relief_x = np.roll(relief,1,1)-np.roll(relief,-1,1)
        relief_y = np.roll(relief,1,0)-np.roll(relief,-1,0)
        if key=='water':
            # The sea has about 250 metres per unscaled UV unit.
            relief_x *= relief.shape[1] * WATER_REPEATS[0] / 500.
            # Image rows increase downwards while the texture coordinate increases upwards.
            relief_y *= -relief.shape[0] * WATER_REPEATS[1] / 500.
        normal = np.stack([relief_x,relief_y,np.ones_like(grain)],axis=2)
        normal /= np.linalg.norm(normal,axis=2,keepdims=True)
        maps = {'color':(tone[:,:,None]*np.asarray(base))**(1/2.2),
                'normal':.5+.5*normal, 'roughness':roughness}
        for channel,array in maps.items():
            filename=f'{key}_{channel}.png'
            save_map(folder/filename,array)
            manifest[filename] = dict(purpose=f'{key} {channel}', recipe='green_city/assets/finishes.py#make_maps',seed=271+i)
    from ..robot_finish import coating_maps as shell_maps
    shell_maps(folder)
    for channel in ('roughness','normal'):
        manifest[f'green_shell_{channel}.png'] = dict(purpose='Green shell '+channel,
            recipe='green_city/robot_finish.py#coating_maps',seed=408)
    arcade = root.parent/'originals/arcade.png'
    if arcade.is_file():
        photo = np.array(Image.open(arcade).convert('RGB'),dtype=float)/255.
        h,w = photo.shape[:2]
        y,x = np.mgrid[:h,:w]
        inside = (abs((x*4/w)%1-.5)<.29) & (abs((2*y/h)%1-.52)<.35)
        warm = np.clip((photo[:,:,0]-.54)*3,0,1)*np.clip((photo[:,:,1]-photo[:,:,2])*5,0,1)
        save_map(folder/'lamplight.png', photo*(inside*warm)[:,:,None])
        manifest['lamplight.png'] = dict(purpose='lit interior behind glazing',recipe='masked arcade.png')
    y,x = np.mgrid[:192,:512]
    bands = np.asarray(((.27,.51,.50),(.72,.58,.42),(.40,.49,.57)))[y//64]
    glaze = .89+.07*np.cos(x*np.pi/16)*np.sin(y*np.pi/16)
    glaze[y%64<4] *= .61
    salt = np.exp(-((x%128-68)/3.8)**2)*np.exp(-(y%64)/21)
    save_map(folder/'quay_trim.png',bands*glaze[:,:,None]+.16*salt[:,:,None])
    manifest['quay_trim.png'] = dict(purpose='ceramic frieze bands with salt trails',recipe='green_city/assets/finishes.py')
    write_coast_signs(folder)
    for key, title in COAST_SHOP_NAMES.items():
        manifest[key+'.png'] = dict(purpose='shopfront lettering', recipe='original name '+title)
    coating_maps(folder,manifest)
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


def connect_texture(stage, shader, reader, key, channel, target, repeats):
    typ = Sdf.ValueTypeNames
    path = shader.GetPath().GetParentPath()
    uv = UsdShade.Shader.Define(stage,path.AppendChild('Scale'))
    uv.CreateIdAttr('UsdTransform2d')
    uv.CreateInput('in',typ.Float2).ConnectToSource(reader)
    uv.CreateInput('scale',typ.Float2).Set(repeats)
    tex = UsdShade.Shader.Define(stage,path.AppendChild('Map_'+channel))
    tex.CreateIdAttr('UsdUVTexture')
    file = key if key in WORDS else key+'_'+channel
    tex.CreateInput('file',typ.Asset).Set(Sdf.AssetPath('./maps/'+file+'.png'))
    tex.CreateInput('st',typ.Float2).ConnectToSource(uv.CreateOutput('result',typ.Float2))
    for axis in ('wrapS','wrapT'):
        tex.CreateInput(axis,typ.Token).Set('clamp' if key in WORDS else 'repeat')
    tex.CreateInput('sourceColorSpace',typ.Token).Set('sRGB' if channel=='color' else 'raw')
    if channel=='normal':
        tex.CreateInput('scale',typ.Float4).Set((2,2,2,1))
        tex.CreateInput('bias',typ.Float4).Set((-1,-1,-1,0))
    single = channel=='roughness'
    output = tex.CreateOutput('r' if single else 'rgb',typ.Float if single else typ.Float3)
    shader.GetInput(target).ConnectToSource(output)


def finish_water(stage, material):
    typ = Sdf.ValueTypeNames
    shader = UsdShade.Shader(material.GetChild('Surface'))
    shader.GetInput('metallic').Set(0.)
    shader.CreateInput('ior', typ.Float).Set(1.333)
    shader.CreateInput('normal', typ.Normal3f)
    reader = UsdShade.Shader.Define(stage, material.GetPath().AppendChild('UV'))
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname', typ.Token).Set('st')
    uv = reader.CreateOutput('result', typ.Float2)
    connect_texture(stage, shader, uv, 'water', 'normal', 'normal', WATER_REPEATS)
    connect_texture(stage, shader, uv, 'water', 'roughness', 'roughness', WATER_REPEATS)
    drift_ripples(stage, UsdShade.Shader.Get(stage, material.GetPath().AppendChild('Scale')))


def finish(root):
    make_maps(root)
    for path in sorted(root.glob('*.usda')):
        stage = Usd.Stage.Open(str(path))
        materials = stage.GetPrimAtPath('/Asset/Materials')
        if not materials:
            continue
        for prim in list(stage.Traverse()):
            if prim.IsA(UsdGeom.Cube):
                bindings = prim.GetRelationship('material:binding')
                if bindings and any(p.name in (*FINISHES,*WORDS,*COATINGS) for p in bindings.GetTargets()):
                    box_uvs(stage,prim)
        for material in materials.GetChildren():
            key = material.GetName()
            if key not in (*FINISHES,*WORDS,*COATINGS):
                continue
            if key == 'water':
                finish_water(stage, material)
                continue
            shader = UsdShade.Shader(material.GetChild('Surface'))
            reader = UsdShade.Shader.Define(stage,material.GetPath().AppendChild('UV'))
            reader.CreateIdAttr('UsdPrimvarReader_float2')
            reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
            uv = reader.CreateOutput('result',Sdf.ValueTypeNames.Float2)
            repeats = {'road':(14,14),'surroundings':(80,55)}.get(path.stem,(1,1))
            if key in COATINGS:
                connect_texture(stage,shader,uv,key,'color','diffuseColor',(1,1))
            elif key in WORDS:
                connect_texture(stage,shader,uv,key,'color','emissiveColor',(1,1))
            else:
                shader.CreateInput('normal',Sdf.ValueTypeNames.Normal3f)
                for channel,target in [('color','diffuseColor'),('normal','normal'),('roughness','roughness')]:
                    connect_texture(stage,shader,uv,key,channel,target,repeats)
                if key=='asphalt' and (root.parent/'surfaces/asphalt.jpg').is_file():
                    color = UsdShade.Shader(material.GetChild('Map_color'))
                    color.GetInput('file').Set(Sdf.AssetPath('../surfaces/asphalt.jpg'))
                    color.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set((.52,.55,.58,1))
                if key in ('tile','concrete') and (root.parent/'cc0/concrete.jpg').is_file():
                    color = UsdShade.Shader(material.GetChild('Map_color'))
                    color.GetInput('file').Set(Sdf.AssetPath('../cc0/concrete.jpg'))
                    color.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set((.20,.21,.22,1))
                    color.CreateInput('bias',Sdf.ValueTypeNames.Float4).Set((.075,.078,.081,0))
        stage.GetRootLayer().Save()


def box_uvs(stage, prim):
    """Kit does not guarantee generated UVs on implicit cubes. Author all six faces."""
    mesh = UsdGeom.Mesh.Define(stage,prim.GetPath())
    points = [(x,y,z) for z in (-.5,.5) for y in (-.5,.5) for x in (-.5,.5)]
    mesh.CreatePointsAttr(points)
    mesh.CreateFaceVertexCountsAttr([4]*6)
    mesh.CreateFaceVertexIndicesAttr([0,1,5,4, 3,2,6,7, 2,0,4,6, 1,3,7,5, 4,5,7,6, 2,3,1,0])
    mesh.CreateSubdivisionSchemeAttr('none')
    uv = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'faceVarying')
    quad = [(0,0),(1,0),(1,1),(0,1)]
    coords = quad*6
    if prim.GetName().startswith('Tile_'):
        center = prim.GetAttribute('xformOp:translate').Get()
        size = prim.GetAttribute('xformOp:scale').Get()
        coords[16:20] = [((center[0]+(u-.5)*size[0])/6.4,
                          (center[1]+(v-.5)*size[1])/6.4) for u,v in quad]
    uv.Set(coords)
