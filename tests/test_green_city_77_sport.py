from green_city.green_city_77_routes import BALL_RADIUS, BALL_X, COURT_Y, GOAL_X
from green_city.green_city_77_sport import BallScore


def test_goal_needs_prior_foot_contact_and_whole_ball_inside_opening():
    y = COURT_Y[0]
    start = BALL_X, y, BALL_RADIUS
    across = GOAL_X+BALL_RADIUS+.04, y, BALL_RADIUS
    untouched = BallScore(y, start)
    untouched.observe(2., across, 0.)
    assert untouched.report()['reason'] == 'no_assigned_foot_contact'

    touched = BallScore(y, start)
    touched.observe(2., start, 20.)
    touched.observe(3., (GOAL_X, y, BALL_RADIUS), 0.)
    assert not touched.report()['success']
    touched.observe(4., across, 0.)
    assert touched.report()['goal_s'] == 4.

    off_target = BallScore(y, start)
    off_target.observe(2., (BALL_X, y+1.15, BALL_RADIUS), 20.)
    off_target.observe(3., (across[0], y+1.15, BALL_RADIUS), 0.)
    assert off_target.report()['reason'] == 'ball_did_not_cross_goal'


def test_assigned_foot_contact_after_crossing_cannot_award_a_goal():
    y = COURT_Y[1]
    ball = BallScore(y, (BALL_X, y, BALL_RADIUS))
    line = GOAL_X + BALL_RADIUS
    ball.observe(2., (line+.04, y, BALL_RADIUS), 0.)
    ball.observe(3., (line+.05, y, BALL_RADIUS), 20.)
    assert ball.report()['first_contact_s'] == 3.
    assert ball.report()['reason'] == 'ball_did_not_cross_goal'
