"""Small quay-side football court with physical enclosure and painted goal lines."""
from .geometry import PALETTE
from ..darsena_routes import COURT_Y, GOAL_HALF_WIDTH, GOAL_HEIGHT, GOAL_X


def football_court(asset):
    PALETTE.update({
        'court_green': ((.091,.31,.24),.86,0.), 'court_rust': ((.37,.139,.078),.83,0.),
        'goal_net': ((.37,.48,.41),.77,0.),
    })
    box = asset.box
    path = '/Asset/Court'
    x0, x1 = -63.8, -54.75
    mid = (x0+x1)/2
    box(path+'/CourtApron',(mid,0,.002),(x1-x0,6.64,.003),'court_rust')
    box(path+'/CourtSurface',(mid,0,.004),(x1-x0-.36,5.65,.002),'court_green')
    for i, y in enumerate((-2.79,0.,2.79)):
        box(f'{path}/LaneLine_{i}',(mid,y,.006),(x1-x0-.39,.046,.002),'road_ivory')
    for i, y in enumerate(COURT_Y):
        goal = f'{path}/Goal_{i}'
        width, z = GOAL_HALF_WIDTH, GOAL_HEIGHT
        box(goal+'/Line',(GOAL_X,y,.007),(.062,2*width,.002),'road_ivory')
        for side in (-1,1):
            yy = y+side*(width+.048)
            stem = f'{goal}/Post_{side+1}'
            asset.cylinder(stem+'/Steel',(GOAL_X,yy,z/2),.046,z,'terrazzo')
            asset.cylinder(stem+'/Collision',(GOAL_X,yy,z/2),.046,z)
            asset.beam(stem+'/Brace',(GOAL_X,yy,z),(GOAL_X+2.4,yy,.095),.029,'steel')
        asset.beam(goal+'/Crossbar',(GOAL_X,y-width-.05,z),(GOAL_X,y+width+.05,z),.045,'terrazzo')
        net_x = GOAL_X + 2.38
        box(goal+'/NetCollision',(net_x,y,.63),(.067,2*width,1.26))
        for j in range(17):
            yy = y-width+j*(2*width/16)
            asset.beam(goal+f'/NetV_{j}',(net_x,yy,.04),(net_x,yy,1.27),.006,'goal_net')
        for j in range(9):
            zz = .063+j*.149
            asset.beam(goal+f'/NetH_{j}',(net_x,y-width,zz),(net_x,y+width,zz),.006,'goal_net')
    for i, y in enumerate((-3.21,0.,3.21)):
        fence = f'{path}/Fence_{i}'
        box(fence+'/Collision',(mid,y,.61),(x1-x0,.09,1.22))
        for j in range(7):
            x = x0+j*(x1-x0)/6
            asset.cylinder(fence+f'/Post_{j}',(x,y,.64),.041,1.28,'teal')
        for j in range(5):
            z = .13+.26*j
            asset.beam(fence+f'/Rail_{j}',(x0,y,z),(x1,y,z),.018,'teal')
