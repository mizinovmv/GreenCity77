"""Sky, practical lighting and lenses for the original harbour."""
import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdLux
from .assets.finishes import save_map

PRESETS = {
    'sunset': ((.085,.19,.39),(.95,.68,.50),(1,.55,.28),1250,1100),
    'twilight': ((.026,.063,.21),(.54,.29,.39),(.63,.49,.74),630,680),
    'rain_night': ((.009,.022,.074),(.12,.17,.30),(.32,.51,.92),480,720),
}
CAMERAS = {
    'arcade': ((1.75,-2.65,1.58),(13.4,-.55,1.68),24),
    'quayside': ((9.5,-5.1,1.48),(3.2,-.4,1.56),27),
    'portrait': ((8.8,-5.3,1.48),(5.5,-2.65,1.24),34),
    'harbour': ((13,-7,4.0),(-14,27,2.7),27),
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
            from PIL import Image
            photo = np.asarray(Image.open(panorama).convert('RGB'),dtype=float)/255
            grade = {'sunset':(1,.89,.79),'twilight':(.54,.64,.84),'rain_night':(.19,.28,.47)}
            rgb = photo*np.array(grade[name])
        save_map(root/(name+'.jpg'),rgb)


def lights(stage, root, preset):
    _,_,sun_color,power,fill = PRESETS[preset]
    dome = UsdLux.DomeLight.Define(stage,'/World/Sky')
    dome.CreateTextureFileAttr(Sdf.AssetPath(str(root/(preset+'.jpg'))))
    dome.CreateTextureFormatAttr('latlong')
    dome.CreateIntensityAttr(fill)
    dome.CreateVisibilityAttr('inherited')
    sun = UsdLux.DistantLight.Define(stage,'/World/Sun')
    sun.CreateColorAttr(sun_color)
    sun.CreateIntensityAttr(power)
    sun.CreateAngleAttr(2.4)
    if not sun.GetOrderedXformOps():
        sun.AddRotateXYZOp().Set((59,-24,54))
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
    for i,pos in enumerate(((7.5,-5.4,3.1),(3.8,-3.8,3.8))):
        softbox = UsdLux.SphereLight.Define(stage,f'/World/PromenadeLight_{i}')
        softbox.CreateRadiusAttr(.82)
        softbox.CreateIntensityAttr(38000 if i==0 else 22000)
        softbox.CreateColorAttr((1,.89,.78) if i==0 else (.72,.83,1))
        softbox.CreateDiffuseAttr(.65)
        softbox.CreateSpecularAttr(.95)
        if not softbox.GetOrderedXformOps():
            softbox.AddTranslateOp().Set(pos)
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
        cam.CreateClippingRangeAttr((.05,600))
