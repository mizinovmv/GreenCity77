"""Tileable original coastal surfaces. All maps share the same relief field."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

from .geometry import PALETTE

FINISHES = ('asphalt', 'concrete', 'tile', 'terrazzo', 'coral', 'water', 'wood')
WORDS = ('ORIVA', 'SAVENI', 'LUMERA')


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
            wet = np.clip((cloud+.22)*2.1,0,1)
            roughness = roughness*(1-wet) + .085*wet
            tone *= 1-.24*wet
            relief *= 1-.9*wet
        if key=='wood':
            tone += .12*np.sin(35*x+cloud+np.sin(y))
        if key=='water':
            relief = 1.6*np.sin(22*y+cloud)+.64*np.sin(36*y+3*x+cloud)
            roughness = .11+.025*grain
        relief_x = np.roll(relief,1,1)-np.roll(relief,-1,1)
        relief_y = np.roll(relief,1,0)-np.roll(relief,-1,0)
        normal = np.stack([relief_x,relief_y,np.ones_like(grain)],axis=2)
        normal /= np.linalg.norm(normal,axis=2,keepdims=True)
        maps = {'color':(tone[:,:,None]*np.asarray(base))**(1/2.2),
                'normal':.5+.5*normal, 'roughness':roughness}
        for channel,array in maps.items():
            filename=f'{key}_{channel}.png'
            save_map(folder/filename,array)
            manifest[filename] = dict(purpose=f'{key} {channel}', recipe='green_city/assets/finishes.py#make_maps',seed=271+i)
    arcade = root.parent/'originals/arcade.png'
    if arcade.is_file():
        photo = np.array(Image.open(arcade).convert('RGB'),dtype=float)/255.
        h,w = photo.shape[:2]
        y,x = np.mgrid[:h,:w]
        inside = (abs((x*4/w)%1-.5)<.29) & (abs((2*y/h)%1-.52)<.35)
        warm = np.clip((photo[:,:,0]-.54)*3,0,1)*np.clip((photo[:,:,1]-photo[:,:,2])*5,0,1)
        save_map(folder/'lamplight.png', photo*(inside*warm)[:,:,None])
        manifest['lamplight.png'] = dict(purpose='lit interior behind glazing',recipe='masked arcade.png')
    for word in WORDS:
        sign = Image.new('RGB',(256,64),(16,35,45))
        draw = ImageDraw.Draw(sign)
        draw.rounded_rectangle((2,2,253,61),radius=9,outline=(255,165,83),width=2)
        label = Image.new('L',(90,22))
        ImageDraw.Draw(label).text((1,0),word,fill=255)
        label = label.crop(label.getbbox())
        sign.paste((248,193,115),(21,12,235,52),label.resize((214,40),Image.Resampling.BICUBIC))
        sign.save(folder/(word+'.png'))
        manifest[word+'.png'] = dict(purpose='shopfront lettering', recipe='original word '+word)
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
        tex.CreateInput(axis,typ.Token).Set('repeat')
    tex.CreateInput('sourceColorSpace',typ.Token).Set('sRGB' if channel=='color' else 'raw')
    if channel=='normal':
        tex.CreateInput('scale',typ.Float4).Set((2,2,2,1))
        tex.CreateInput('bias',typ.Float4).Set((-1,-1,-1,0))
    single = channel=='roughness'
    output = tex.CreateOutput('r' if single else 'rgb',typ.Float if single else typ.Float3)
    shader.GetInput(target).ConnectToSource(output)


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
                if bindings and any(p.name in (*FINISHES,*WORDS) for p in bindings.GetTargets()):
                    box_uvs(stage,prim)
        for material in materials.GetChildren():
            key = material.GetName()
            if key not in (*FINISHES,*WORDS):
                continue
            shader = UsdShade.Shader(material.GetChild('Surface'))
            reader = UsdShade.Shader.Define(stage,material.GetPath().AppendChild('UV'))
            reader.CreateIdAttr('UsdPrimvarReader_float2')
            reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
            uv = reader.CreateOutput('result',Sdf.ValueTypeNames.Float2)
            repeats = {'road':(14,14),'surroundings':(80,55)}.get(path.stem,(1,1))
            if key in WORDS:
                connect_texture(stage,shader,uv,key,'color','emissiveColor',(1,1))
            else:
                shader.CreateInput('normal',Sdf.ValueTypeNames.Normal3f)
                for channel,target in [('color','diffuseColor'),('normal','normal'),('roughness','roughness')]:
                    connect_texture(stage,shader,uv,key,channel,target,repeats)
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
    uv.Set([(0,0),(1,0),(1,1),(0,1)]*6)
