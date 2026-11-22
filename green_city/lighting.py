"""Sky, practical lighting and lenses for the original harbour."""
import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade
from .assets.finishes import save_map

PRESETS = {
    'sunset': ((.085,.19,.39),(.95,.68,.50),(1,.55,.28),2550,790),
    'twilight': ((.026,.063,.21),(.54,.29,.39),(.63,.49,.74),630,680),
    'rain_night': ((.009,.022,.074),(.12,.17,.30),(.32,.51,.92),650,490),
}
CAMERAS = {
    'arcade': ((1.38,-4.70,1.48),(12.6,.42,1.18),24),
    'quayside': ((9.8,-5.2,1.52),(4.0,-.80,1.47),29),
    'portrait': ((7.1,-4.3,1.44),(5.5,-2.65,1.36),42),
    'harbour': ((10.2,17.9,6.6),(-32,63,6.9),22),
    'promenade': ((-5,8,1.72),(14.7,-6,2.2),26),
}


def sky_maps(root):
    y,x = np.mgrid[:512,:1024]
    lat = (.5-y/511)*np.pi
    lon = x/1024*2*np.pi
    cloud = sum(np.sin(lon*a+np.sin(lat*b)*2+np.sin(lon*c+lat*d))
                for a,b,c,d in ((2,11,3,9),(5,23,4,17),(11,41,7,31),(27,89,13,65)))
    for name,(zenith,horizon,_,_,_) in PRESETS.items():
        blend = np.exp(-np.maximum(lat,0)*2.7)[:,:,None]
        rgb = np.array(zenith)*(1-blend)+np.array(horizon)*blend
        vapor = np.maximum(cloud/4,0)*np.exp(-abs(lat-.20)*2)
        rgb += vapor[:,:,None]*np.array(horizon)*.26
        panorama = root.parent/'originals/horizon.png'
        if panorama.is_file():
            from PIL import Image, ImageFilter
            photo = np.asarray(Image.open(panorama).convert('RGB').filter(ImageFilter.GaussianBlur(1.15)),dtype=float)/255
            grade = {'sunset':(1,.89,.79),'twilight':(.54,.64,.84),'rain_night':(.19,.28,.47)}
            rgb = photo*np.array(grade[name])
        save_map(root/(name+'.jpg'),rgb)


def marine_haze(stage, preset):
    """A distant sea-level haze layer with a soft vertical extinction profile."""
    path='/World/MarineHaze'
    mesh=UsdGeom.Mesh.Get(stage,path)
    profile=((170,.07,0.),(260,.08,.11),(460,.16,.46),(840,1.,.88),
             (1150,4.,1.),(1150,12.,.55),(1150,23.,.16),(1150,39.,0.))
    weights=np.repeat([alpha for _,_,alpha in profile],96)
    if not mesh:
        mesh=UsdGeom.Mesh.Define(stage,path)
        angles=np.arange(96)*2*np.pi/96
        points=[(r*np.cos(a),r*np.sin(a),z) for r,z,_ in profile for a in angles]
        faces=[(i*96+j,i*96+(j+1)%96,(i+1)*96+(j+1)%96,(i+1)*96+j)
               for i in range(len(profile)-1) for j in range(96)]
        mesh.CreatePointsAttr(points)
        mesh.CreateFaceVertexCountsAttr([4]*len(faces))
        mesh.CreateFaceVertexIndicesAttr([k for face in faces for k in reversed(face)])
        mesh.CreateDoubleSidedAttr(True)
        mesh.CreateSubdivisionSchemeAttr('none')
        mesh.CreateDisplayOpacityPrimvar('vertex').Set(np.repeat([1,1,1,1,1,.55,.16,0],96).tolist())
        mat=UsdShade.Material.Define(stage,path+'/Mist')
        shader=UsdShade.Shader.Define(stage,path+'/Mist/Surface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set((0,0,0))
        shader.CreateInput('specularColor',Sdf.ValueTypeNames.Color3f).Set((0,0,0))
        shader.CreateInput('useSpecularWorkflow',Sdf.ValueTypeNames.Int).Set(1)
        reader=UsdShade.Shader.Define(stage,path+'/Mist/Extinction')
        reader.CreateIdAttr('UsdPrimvarReader_float')
        reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('displayOpacity')
        shader.CreateInput('opacity',Sdf.ValueTypeNames.Float).ConnectToSource(reader.CreateOutput('result',Sdf.ValueTypeNames.Float))
        mat.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(mat)
        color=UsdShade.Shader.Define(stage,path+'/Mist/Tint')
        color.CreateIdAttr('UsdPrimvarReader_float3')
        color.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('displayColor')
        shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(color.CreateOutput('result',Sdf.ValueTypeNames.Float3))
    tint={'sunset':(.155,.128,.107),'twilight':(.016,.026,.055),'rain_night':(.003,.006,.015)}
    sea_tint={'sunset':(.088,.081,.067),'twilight':(.016,.021,.046),'rain_night':(.003,.006,.011)}
    colors=weights[:,None]*np.asarray(tint[preset])
    colors[:4*96]+=(1-weights[:4*96,None])*np.asarray(sea_tint[preset])
    mesh.CreateDisplayColorPrimvar('vertex').Set(colors.tolist())


def lights(stage, root, preset):
    marine_haze(stage,preset)
    _,_,sun_color,power,fill = PRESETS[preset]
    dome = UsdLux.DomeLight.Define(stage,'/World/Sky')
    dome.CreateTextureFileAttr(Sdf.AssetPath(str(root/(preset+'.jpg'))))
    dome.CreateTextureFormatAttr('latlong')
    dome.CreateIntensityAttr(fill)
    dome.CreateVisibilityAttr('inherited')
    sun = UsdLux.DistantLight.Define(stage,'/World/Sun')
    sun.CreateColorAttr(sun_color)
    sun.CreateIntensityAttr(power)
    sun.CreateAngleAttr(1.1)
    if not sun.GetOrderedXformOps():
        sun.AddRotateXYZOp().Set((78,-6,85))
    for i,y in enumerate((-14.,-8.,-2.7,3.,8.6)):
        wallwash = UsdLux.SphereLight.Define(stage,f'/World/ArcadeLight_{i}')
        wallwash.CreateRadiusAttr(.24)
        wallwash.CreateIntensityAttr(10500 if preset=='rain_night' else 5900)
        wallwash.CreateColorAttr((.12,.69,.73) if i%3==0 else (1.,.42,.16))
        if not wallwash.GetOrderedXformOps():
            wallwash.AddTranslateOp().Set((19.9,y,2.6))
    bounce = UsdLux.SphereLight.Define(stage,'/World/ArcadeBounce')
    bounce.CreateRadiusAttr(1.3)
    bounce.CreateIntensityAttr(7400 if preset=='rain_night' else 5600)
    bounce.CreateColorAttr((1,.81,.65))
    bounce.CreateDiffuseAttr(1.)
    bounce.CreateSpecularAttr(.32)
    if not bounce.GetOrderedXformOps():
        bounce.AddTranslateOp().Set((2,-6,5))
    for i,pos in enumerate(((7.5,-4.3,2.7),(3.8,-3.8,3.8))):
        softbox = UsdLux.SphereLight.Define(stage,f'/World/PromenadeLight_{i}')
        softbox.CreateRadiusAttr(.82)
        softbox.CreateIntensityAttr((51000 if preset=='rain_night' else 34000) if i==0 else 20000)
        softbox.CreateColorAttr((1,.89,.78) if i==0 else (.72,.83,1))
        softbox.CreateDiffuseAttr(.48)
        softbox.CreateSpecularAttr(.48)
        if not softbox.GetOrderedXformOps():
            softbox.AddTranslateOp().Set(pos)
    rim=UsdLux.RectLight.Define(stage,'/World/QuayRim')
    rim.CreateWidthAttr(.58)
    rim.CreateHeightAttr(2.4)
    rim.CreateIntensityAttr(5500 if preset=='rain_night' else 3900)
    rim.CreateColorAttr((.59,.76,1) if preset!='sunset' else (1,.69,.42))
    rim.CreateSpecularAttr(.65)
    rim.CreateDiffuseAttr(.45)
    if not rim.GetOrderedXformOps():
        eye=Gf.Vec3d(6.95,-1.45,2.2)
        rim.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(eye,Gf.Vec3d(5.5,-2.65,1.25),Gf.Vec3d.ZAxis()).GetInverse())
    for i,pos in enumerate(((-1,4,2.8),(16,-3.8,2.8),(16,11.3,2.8),(20,-1.5,2.8))):
        light = UsdLux.SphereLight.Define(stage,f'/World/Lamp_{i}')
        light.CreateRadiusAttr(.15)
        light.CreateIntensityAttr(6800 if preset=='rain_night' else 3300)
        light.CreateColorAttr((1,.52,.22))
        if not light.GetOrderedXformOps():
            light.AddTranslateOp().Set(pos)


def cameras(stage):
    for name,(eye,look,focal) in CAMERAS.items():
        cam=UsdGeom.Camera.Define(stage,'/World/Cameras/'+name)
        cam.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye),Gf.Vec3d(*look),Gf.Vec3d.ZAxis()).GetInverse())
        cam.CreateFocalLengthAttr(focal)
        cam.CreateHorizontalApertureAttr(36)
        cam.CreateClippingRangeAttr((.05,14000))
