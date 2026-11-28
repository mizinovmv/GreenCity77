"""Speed-conditioned stride timing and leg references for the native controller."""

import numpy as np

PARAMETERS = (
    'reference_period', 'period_scale', 'contact_phase_gain', 'duty_fraction',
    'hip_profile', 'knee_profile', 'knee_range', 'stance_knee_bias',
    'hip_reach', 'push_off',
)
SIZE = len(PARAMETERS)
BANK_FIELDS = {'speed':'stride_froude_knots','timing':'stride_plan_timing','curves':'stride_plan_curves'}
FIT_FIELD = 'stride_fit_coeffs'
VERSION_FIELD = 'stride_plan_version'
NORMALIZED_LEG = np.sqrt(9.81*.88)


def ease(value):
    value = np.clip(value,0.,1.)
    return value*value*(3.-2.*value)


class ContactStride:
    def __init__(self, bank, count, parameters=None):
        self.speed = np.asarray(bank['speed'],dtype=np.float64)
        self.timing = np.asarray(bank['timing'],dtype=np.float64)
        self.curves = np.asarray(bank['curves'],dtype=np.float64)
        if (self.speed.shape != (2,4) or self.timing.shape != (2,4,3) or
            self.curves.ndim != 4 or self.curves.shape[:2] != (2,4) or
            self.curves.shape[2] < 3 or self.curves.shape[3] != 3):
            raise ValueError('Unexpected stride reference dimensions')
        if (not all(np.isfinite(a).all() for a in (self.speed,self.timing,self.curves))
            or np.any(np.diff(self.speed,axis=1)<=0.)
            or np.any(self.timing[:,:,0]<=0.)
            or np.any((self.timing[:,:,1]<=0.) | (self.timing[:,:,1]>=1.))):
            raise ValueError('Invalid stride reference values')
        self.count = count
        self.rows = np.arange(count)
        self.parameters = np.zeros((count,2,SIZE))
        if parameters is not None:
            values=np.asarray(parameters)
            if values.shape != (2,SIZE) or not np.isfinite(values).all():
                raise ValueError('Invalid shared stride fit')
            self.parameters[:] = values

    @classmethod
    def from_weights(cls, weights, count):
        fields=(VERSION_FIELD,FIT_FIELD,*BANK_FIELDS.values())
        if not any(field in weights for field in fields):
            return None
        if not all(field in weights for field in fields) or int(weights[VERSION_FIELD])!=1:
            raise ValueError('Incomplete or unsupported stride fit in checkpoint')
        return cls({key:weights[field] for key,field in BANK_FIELDS.items()},
                   count,weights[FIT_FIELD])

    def set_fit(self, mode, values):
        values=np.asarray(values,dtype=np.float64)
        if values.shape != (self.count,SIZE) or not np.isfinite(values).all():
            raise ValueError('Incorrect stride coefficients for the simulation population')
        self.parameters[:,mode] = values

    def prepare(self, forward, running, turn):
        self.mode = np.asarray(running,dtype=np.intp)
        speeds=self.speed[self.mode]
        pace=forward/NORMALIZED_LEG
        position=(speeds.shape[1]-1)*np.clip((pace-speeds[:,0])/(speeds[:,-1]-speeds[:,0]),0.,1.)
        self.low=position.astype(np.intp)
        self.high=np.minimum(self.low+1,speeds.shape[1]-1)
        self.fraction=position-self.low
        first=self.timing[self.mode,self.low]
        last=self.timing[self.mode,self.high]
        self.target=first+(last-first)*self.fraction[:,None]
        active=ease((forward-np.where(running,1.,.29))/np.where(running,.45,.25))
        steering=1.-.73*ease((np.abs(turn)-.17)/.63)
        self.gain=self.parameters[self.rows,self.mode]*(active*steering)[:,None]

    def period(self, period):
        adjusted=period+self.gain[:,0]*(self.target[:,0]-period)+self.gain[:,1]*period
        return np.clip(adjusted,.79*period,1.24*period)

    def touchdown(self, correction, legacy, contact_edges, blend):
        valid=(contact_edges.sum(axis=1)==1)&(blend>.85)
        extra=np.where(valid,self.gain[:,2]*correction,0.)
        return np.clip(correction*legacy+extra,-.078,.078)

    def duty(self, duty):
        delta=self.gain[:,3]*(self.target[:,1]-duty[:,0])
        return duty+np.clip(delta,-.080,.070)[:,None]

    def sample(self, phase, channel):
        position=np.clip(phase,0.,1.)*(self.curves.shape[2]-1)
        a=position.astype(np.intp)
        b=np.minimum(a+1,self.curves.shape[2]-1)
        d=position-a
        m=self.mode[:,None]
        i,j=self.low[:,None],self.high[:,None]
        left=self.curves[m,i,a,channel]+d*(self.curves[m,i,b,channel]-self.curves[m,i,a,channel])
        right=self.curves[m,j,a,channel]+d*(self.curves[m,j,b,channel]-self.curves[m,j,a,channel])
        return left+(right-left)*self.fraction[:,None]

    def shape(self, drive, lift, phase, duty, swing, progress):
        hips=np.where(swing,self.sample(progress,2),self.sample(phase/duty,1))
        knee=self.sample(progress,0)
        return drive+self.gain[:,4:5]*(hips-drive),lift+self.gain[:,5:6]*(knee-lift)

    def leg_range(self, hip, knee, strength, swing, phase, duty, lift, run):
        nominal=(.40+.21*run)[:,None]
        range_difference=np.clip(self.target[:,2:3]-nominal,-.16,.40)
        swing_delta=strength*self.gain[:,6:7]*range_difference*lift
        stance=strength*self.gain[:,7:8]*np.sin(np.pi*np.minimum(phase/duty,1.))**2
        knee+=np.where(swing,swing_delta,stance)
        hip*=1.+self.gain[:,8:9]
        return hip,knee

    def push_off(self, amount):
        return amount*(1.+self.gain[:,9:10])
