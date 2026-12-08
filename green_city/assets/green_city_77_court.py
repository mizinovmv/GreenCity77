"""Painted harbour football court with physical goal netting."""
from math import cos, pi, sin, tau

from .green_city_77_details import Details
from .green_city_77_frontage import lettered_panel, poster
from .geometry import PALETTE
from ..green_city_77_routes import COURT_Y, GOAL_HALF_WIDTH, GOAL_HEIGHT, GOAL_X


NET_DEPTH = 2.38
NET_BACK_HEIGHT = 1.26


def arc(detail, x, y, radius, start, span):
    steps = round(24*span/tau)
    points = [(x+r*cos(a), y+r*sin(a), .008)
              for i in range(steps+1) for a in (start + i*span/steps,)
              for r in (radius-.019, radius+.019)]
    detail.mesh(points, [(2*i,2*i+1,2*i+3,2*i+2) for i in range(steps)], 'court_line')


def court_dressing(asset, mid):
    detail = Details()
    for x in (-62.45, -59.10, -55.87):
        for z, depth in ((.19,.66),(.37,.48)):
            detail.box((x,3.88,z), (2.30,depth,.34), 'shell_stone')
        detail.box((x,3.88,.56), (2.35,.46,.063), 'marine_frame')
        for dx in (-.74, 0., .74):
            detail.box((x+dx,3.86,.601), (.61,.38,.045), 'teal')
    for x, y in ((-63.22,3.89),(-55.44,-3.83)):
        detail.tube((x,y,0.),(x,y,4.58),.060,'marine_frame',end_radius=.045)
        detail.tube((x-.435,y,4.51),(x+.435,y,4.51),.045,'marine_frame')
        for dx in (-.25,.25):
            detail.box((x+dx,y,4.47),(.36,.18,.23),'marine_frame')
            detail.box((x+dx,y+(.098 if y<0 else -.098),4.44),(.29,.027,.139),'court_light')
    detail.box((mid,-3.255,1.02),(3.04,.068,.53),'marine_frame')
    detail.box((-55.5,3.27,.76),(.68,.069,1.02),'bronze_frame')
    detail.write(asset, '/Asset/Court/Sideline')
    lettered_panel(asset, '/Asset/Court/ClubBoard', 'ФК «Прибой»', (mid,-3.213,1.02), (2.94,.44),
                   style='enamel', subtitle='СПОРТИВНАЯ ГАВАНЬ')
    poster(asset, '/Asset/Court/CourtPoster', (-55.5,3.309,.76), 'Кубок причала', 'МИНИ-ФУТБОЛ · 5×5', sport=True)


def goal_side_nets(asset, goal, detail, center_y):
    back = GOAL_X + NET_DEPTH
    front = GOAL_X + .16
    thickness = .06
    for index, side in enumerate((-1, 1)):
        y = center_y + side * GOAL_HALF_WIDTH
        # Keep the collider behind the scoring plane and flush with the backstop.
        # The shaded strands show the net surface. A single collider catches a
        # rolling ball without relying on gaps between individual strands.
        asset.box(f'{goal}/SideNet_{index}/Collision',
                  ((front + back) / 2., y + side * thickness / 2., NET_BACK_HEIGHT / 2.),
                  (back - front, thickness, NET_BACK_HEIGHT), friction=.68)
        for station in range(17):
            fraction = station / 16.
            x = GOAL_X + NET_DEPTH * fraction
            roof = (1. - fraction) * GOAL_HEIGHT + fraction * NET_BACK_HEIGHT
            detail.tube((x, y, .04), (x, y, roof), .007, 'goal_net', sides=5)
        for strand in range(1, 11):
            height = strand / 10.
            detail.tube((GOAL_X, y, height * GOAL_HEIGHT),
                        (back, y, height * NET_BACK_HEIGHT), .007, 'goal_net', sides=5)


def football_court(asset):
    PALETTE.update({
        'court_green': ((.083,.27,.206),.88,0.), 'court_rust': ((.40,.147,.082),.86,0.),
        'court_line': ((.64,.58,.42),.83,0.), 'court_light': ((.76,.77,.56),.34,0.),
        'goal_net': ((.40,.46,.40),.77,0.), 'fence_wire': ((.063,.15,.158),.47,.47),
    })
    box = asset.box
    path = '/Asset/Court'
    x0, x1 = -63.8, -54.75
    mid = (x0+x1)/2
    box(path+'/CourtApron',(mid,0,.002),(x1-x0,6.64,.003),'court_rust')
    box(path+'/CourtSurface',(mid,0,.004),(x1-x0-.36,5.65,.002),'court_green')
    paint = Details()
    for y in (-2.79,0.,2.79):
        paint.box((mid,y,.006),(x1-x0-.39,.046,.002),'court_line')
    for y in (-1.2,1.2):
        arc(paint, mid+.71, y, .57, 0., tau)
        arc(paint, GOAL_X, y, 1.17, pi/2, pi)
        for x in (x0+.27, x1-.27):
            paint.box((x,y,.007),(.043,2.23,.002),'court_line')
        paint.tube((mid+.71,y,.006),(mid+.71,y,.009),.07,'court_line',sides=12)
    paint.write(asset, path+'/Paint')
    for i, y in enumerate(COURT_Y):
        goal = f'{path}/Goal_{i}'
        width, z = GOAL_HALF_WIDTH, GOAL_HEIGHT
        box(goal+'/Line',(GOAL_X,y,.007),(.062,2*width,.002),'road_ivory')
        detail = Details()
        for side in (-1,1):
            yy = y+side*(width+.048)
            stem = f'{goal}/Post_{side+1}'
            asset.cylinder(stem+'/Steel',(GOAL_X,yy,z/2),.046,z,'shell_stone')
            asset.cylinder(stem+'/Collision',(GOAL_X,yy,z/2),.046,z)
            detail.tube((GOAL_X,yy,z),(GOAL_X+2.4,yy,.095),.029,'steel')
        detail.tube((GOAL_X,y-width-.05,z),(GOAL_X,y+width+.05,z),.045,'shell_stone')
        net_x = GOAL_X + NET_DEPTH
        box(goal+'/NetCollision',(net_x,y,NET_BACK_HEIGHT/2.),(.067,2*width,NET_BACK_HEIGHT))
        for j in range(17):
            yy = y-width+j*(2*width/16)
            detail.tube((net_x,yy,.04),(net_x,yy,1.27),.008,'goal_net',sides=5)
            detail.tube((net_x,yy,1.24),(GOAL_X,yy,z),.007,'goal_net',sides=5)
        for j in range(9):
            zz = .063+j*.149
            detail.tube((net_x,y-width,zz),(net_x,y+width,zz),.008,'goal_net',sides=5)
        goal_side_nets(asset, goal, detail, y)
        detail.write(asset, goal+'/Fittings')
    for i, y in enumerate((-3.21,0.,3.21)):
        fence = f'{path}/Fence_{i}'
        box(fence+'/Collision',(mid,y,.61),(x1-x0,.09,1.22))
        detail = Details()
        for j in range(7):
            x = x0+j*(x1-x0)/6
            detail.tube((x,y,.0),(x,y,1.28),.041,'teal')
        for z in (.11,.69,1.17):
            detail.tube((x0,y,z),(x1,y,z),.019,'teal')
        for j in range(51):
            x = x0+.12+j*.174
            detail.tube((x,y,.09),(x+.11,y,1.17),.006,'fence_wire',sides=5)
        detail.write(asset, fence+'/Fittings')
    court_dressing(asset, mid)
