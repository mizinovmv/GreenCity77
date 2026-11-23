"""Sky, practical lighting and lenses for the original harbour."""
import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdLux
from .assets.finishes import save_map

PRESETS = {
    'sunset': ((.085,.19,.39),(.95,.68,.50),(1,.54,.23),2200,920),
    'twilight': ((.026,.063,.21),(.54,.29,.39),(.63,.49,.74),630,680),
    'rain_night': ((.009,.022,.074),(.12,.17,.30),(.32,.51,.92),650,490),
}
CAMERAS = {
    'arcade': ((1.38,-4.70,1.48),(12.6,.42,1.18),24),
    'quayside': ((10.0,-4.8,1.52),(4.1,-1.22,1.47),29),
    'portrait': ((7.1,-4.3,1.44),(5.5,-2.65,1.36),42),
    'harbour': ((10.2,17.9,6.6),(-32,63,6.9),22),
    'promenade': ((-5,8,1.72),(14.7,-6,2.2),26),
}


def cloud_bank(rgb):
    """Project a seeded cloud layer onto the upper hemisphere."""
    h,w = rgb.shape[:2]
    lat = (.5-np.arange(h)[:,None]/(h-1))*np.pi
    lon = np.arange(w)[None,:]*(2*np.pi/w)
    distance = 1/np.maximum(.085,np.tan(np.clip(lat,.001,1.56)))
    u,v = np.cos(lon)*distance*.62, np.sin(lon)*distance
    field = np.zeros((h,w))
    lattice = np.random.default_rng(407).random((256,256))
    for octave in range(5):
        x,y = u*(2**octave)+27.3, v*(2**octave)+81.8
        ix,iy = np.floor(x).astype(int),np.floor(y).astype(int)
        fx,fy = x-ix,y-iy
        fx,fy = fx*fx*(3-2*fx),fy*fy*(3-2*fy)
        a = lattice[iy%256,ix%256]*(1-fx)+lattice[iy%256,(ix+1)%256]*fx
        b = lattice[(iy+1)%256,ix%256]*(1-fx)+lattice[(iy+1)%256,(ix+1)%256]*fx
        field += ((1-fy)*a+fy*b-.5)*(.53**octave)
    opacity = np.clip((field+.14)*2.6,0,.76)*np.clip((lat-.02)*8,0,1)
    warm = np.exp(-abs(lat-.17)*2.6)
    color = np.array((.38,.36,.48))+warm[:,:,None]*np.array((.35,.13,.03))
    edge = np.clip(np.roll(field,2,axis=0)-field,0,.14)*warm
    return rgb*(1-opacity[:,:,None])+color*opacity[:,:,None]+edge[:,:,None]*(1,.62,.32)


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
            if name == 'sunset':
                # Warm the illuminated cloud tops, preserve cool shaded bellies.
                luminance = photo @ np.array((.2126,.7152,.0722))
                glow = np.clip((luminance-.33)*2.6,0,1)[:,:,None]
                rgb *= (.85,.79,.89)
                rgb += glow*np.array((.19,.106,.035))
        if name == 'sunset':
            rgb = cloud_bank(rgb)
        save_map(root/(name+'.jpg'),rgb)


def write_green_city_77_skies(asset, coast):
    """Grade the pack's original horizon into district-local light maps."""
    from PIL import Image

    grades = {
        'sunset': ((.91, .95, 1.08), (.21, .136, .112), .29),
        'twilight': ((.80, .93, 1.16), (.128, .112, .191), .24),
    }
    for preset, (grade, horizon, strength) in grades.items():
        source = coast/(preset+'.jpg')
        if not source.is_file():
            continue
        with Image.open(source) as image:
            pixels = np.asarray(image.convert('RGB'), dtype=np.float32)/255
        rows = np.linspace(0., 1., pixels.shape[0])
        veil = (strength*np.exp(-((rows-.54)/.106)**2))[:, None, None]
        rgb = pixels*np.array(grade)*(1-veil) + np.asarray(horizon)*veil
        target = f'green_city_77_maps/sky_{preset}.jpg'
        Image.fromarray((np.clip(rgb,0,1)*255).astype(np.uint8)).save(asset.path.parent/target,
                                                                    quality=94, subsampling=0)
        asset.stage.GetDefaultPrim().CreateAttribute(
            f'green_city_77_:sky:{preset}', Sdf.ValueTypeNames.Asset, custom=True).Set(Sdf.AssetPath('./'+target))


def green_city_77_practicals(stage, preset):
    from .assets.green_city_77_dressing import STALLS, STREET_LAMPS

    twilight = preset != 'sunset'
    path = '/World/green_city_77_Practical'
    lamps = [
        ((x,y+.34,2.28), (1.,.63,.36), 430. if twilight else 260., (1.95,.45))
        for x,y,*_ in STALLS
    ]
    lamps.extend(((x,-8.95,2.995), (1.,.65,.40), 1250. if twilight else 470., (.26,.26))
                 for x in STREET_LAMPS[1::2])
    lamps.extend(((x,9.46,3.81), (.93,.65,.43), 1400. if twilight else 510., (.32,.32))
                 for x in (-44.2,-31.7,-19.1,-6.7))
    lamps.extend(((x,y,4.40), (.79,.87,1.), 1050. if twilight else 320., (.65,.24))
                 for x,y in ((-63.22,3.77),(-55.44,-3.71)))
    for i, (position, color, power, (width, height)) in enumerate(lamps):
        light = UsdLux.RectLight.Define(stage, f'{path}/Lantern_{i}')
        light.CreateWidthAttr(width).Set(width)
        light.CreateHeightAttr(height).Set(height)
        light.CreateColorAttr(color).Set(color)
        light.CreateIntensityAttr(power).Set(power)
        light.CreateSpecularAttr(.34)
        if not light.GetOrderedXformOps():
            light.AddTranslateOp().Set(position)


def green_city_77_haze(preset):
    import carb.settings

    settings = carb.settings.get_settings()
    settings.set('/rtx/fog/enabled', True)
    settings.set('/rtx/fog/fogZup/enabled', True)
    settings.set('/rtx/fog/fogHeightDensity', 0.)
    settings.set('/rtx/fog/fogStartDist', 24.)
    settings.set('/rtx/fog/fogEndDist', 420.)
    settings.set('/rtx/fog/fogDistanceDensity', .34)
    settings.set('/rtx/fog/fogColorIntensity', 1.)
    settings.set_float_array('/rtx/fog/fogColor', (.29,.20,.17) if preset=='sunset' else (.098,.126,.184))


def lights(stage, root, preset):
    _,_,sun_color,power,fill = PRESETS[preset]
    district = stage.GetPrimAtPath('/World/green_city_77_')
    authored_sky = district.GetAttribute(f'green_city_77_:sky:{preset}').Get() if district else None
    sky = authored_sky.resolvedPath if authored_sky and authored_sky.resolvedPath else str(root/(preset+'.jpg'))
    dome = UsdLux.DomeLight.Define(stage,'/World/Sky')
    dome.CreateTextureFileAttr(Sdf.AssetPath(sky)).Set(Sdf.AssetPath(sky))
    dome.CreateTextureFormatAttr('latlong')
    dome.CreateIntensityAttr(fill)
    dome.CreateColorAttr((.74,.84,1) if preset=='sunset' else (1,1,1))
    dome.CreateVisibilityAttr('inherited')
    sun = UsdLux.DistantLight.Define(stage,'/World/Sun')
    sun.CreateColorAttr(sun_color)
    sun.CreateIntensityAttr(power)
    sun.CreateAngleAttr(2.1 if preset=='sunset' else 1.3)
    if not sun.GetOrderedXformOps():
        sun.AddRotateXYZOp().Set((80,-7,-46))
    if district:
        green_city_77_practicals(stage, preset)
        green_city_77_haze(preset)
        return
    for i,y in enumerate((-14.,-8.,-2.7,3.,8.6)):
        wallwash = UsdLux.SphereLight.Define(stage,f'/World/ArcadeLight_{i}')
        wallwash.CreateRadiusAttr(.24)
        wallwash.CreateIntensityAttr(10500 if preset=='rain_night' else 5900)
        wallwash.CreateColorAttr((.12,.69,.73) if i%3==0 else (1.,.42,.16))
        if not wallwash.GetOrderedXformOps():
            wallwash.AddTranslateOp().Set((19.9,y,2.6))
    bounce = UsdLux.SphereLight.Define(stage,'/World/ArcadeBounce')
    bounce.CreateRadiusAttr(1.3)
    bounce.CreateIntensityAttr(7400 if preset=='rain_night' else 9800)
    bounce.CreateColorAttr((1,.81,.65))
    bounce.CreateDiffuseAttr(1.)
    bounce.CreateSpecularAttr(.32)
    if not bounce.GetOrderedXformOps():
        bounce.AddTranslateOp().Set((2,-6,5))
    softbox = UsdLux.SphereLight.Define(stage,'/World/PromenadeLight')
    softbox.CreateRadiusAttr(1.55)
    softbox.CreateIntensityAttr(11200 if preset=='rain_night' else 9800)
    softbox.CreateColorAttr((.83,.90,1))
    softbox.CreateDiffuseAttr(.34)
    softbox.CreateSpecularAttr(.47)
    if not softbox.GetOrderedXformOps():
        softbox.AddTranslateOp().Set((3.7,-5.7,3.4))
    rim=UsdLux.RectLight.Define(stage,'/World/QuayRim')
    rim.CreateWidthAttr(2.5)
    rim.CreateHeightAttr(3.1)
    rim.CreateIntensityAttr(16800 if preset=='rain_night' else 9500)
    rim.CreateColorAttr((.48,.72,1) if preset!='sunset' else (1,.69,.42))
    rim.CreateSpecularAttr(.65)
    rim.CreateDiffuseAttr(.73)
    if not rim.GetOrderedXformOps():
        eye=Gf.Vec3d(7.1,-.55,2.7)
        rim.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(eye,Gf.Vec3d(5.5,-2.65,1.25),Gf.Vec3d.ZAxis()).GetInverse())
    return_light = UsdLux.RectLight.Define(stage,'/World/ShopReturn')
    return_light.CreateWidthAttr(1.64)
    return_light.CreateHeightAttr(2.)
    return_light.CreateColorAttr((1,.67,.42))
    return_light.CreateIntensityAttr(8400 if preset=='rain_night' else 8300)
    return_light.CreateSpecularAttr(.74)
    return_light.CreateDiffuseAttr(.70)
    if not return_light.GetOrderedXformOps():
        source = Gf.Vec3d(3.4,-5.1,2.3)
        target = Gf.Vec3d(5.5,-2.65,1.1)
        return_light.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(source,target,Gf.Vec3d.ZAxis()).GetInverse())
    # Light reflected from the pale waterfront reaches the shaded shop arcade.
    arcade = UsdLux.RectLight.Define(stage,'/World/ArcadeSkyReturn')
    arcade.CreateWidthAttr(7.)
    arcade.CreateHeightAttr(3.4)
    arcade.CreateColorAttr((.73,.81,1.))
    arcade.CreateIntensityAttr(2400 if preset=='sunset' else 660)
    arcade.CreateSpecularAttr(.12)
    if not arcade.GetOrderedXformOps():
        source=Gf.Vec3d(10.,-5.,4.4)
        target=Gf.Vec3d(20.,1.,3.7)
        arcade.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(source,target,Gf.Vec3d.ZAxis()).GetInverse())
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
