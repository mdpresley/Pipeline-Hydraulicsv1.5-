import math
from pathlib import Path
import numpy as np
import pandas as pd

BASE=Path(__file__).resolve().parent
ROUTE_FILE=BASE/'actual_route.csv'
EOR_FILE=BASE/'existing_beyond_midway.csv'
PM_FILE=BASE/'kml_placemarks.csv'
FOUR_TO_MIDWAY=6.933781261788293
EOR_AFTER_MIDWAY=7.234298994647327
SIX_TO_CLASSVI=13.813301594755531
FULL_EXISTING=FOUR_TO_MIDWAY+EOR_AFTER_MIDWAY

SCH40={4:{'od_in':4.500,'wall_in':0.237,'id_in':4.026},6:{'od_in':6.625,'wall_in':0.280,'id_in':6.065}}
STD_DENSITY_LB_SCF=0.116
PSI_TO_PA=6894.76
IN_TO_M=0.0254
MILE_TO_M=1609.34
SHORT_TON_LB=2000.0
KG_PER_SHORT_TON=907.185
SECONDS_PER_HOUR=3600.0
HOURS_PER_DAY=24.0
ATM_PSI=14.7
MW_CO2=44.01
R=8.314
EXISTING_4_EFFECTIVE_F=0.01288922698657222
NEW_6_F=0.008
STUART_MIN_PSIG=1350.0

DEFAULTS={
    'model_start_pressure':1750.0,
    'model_start_temp':75.0,
    'model_water_ppm':150.0,
    'model_total_flow':8.7,
    'model_plant_pipe_nps':4,
    'model_scenario':'Current - Class VI Closed'
}

def ensure_state(st):
    for k,v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k]=v
    if 'route_data' not in st.session_state:
        st.session_state.route_data=pd.read_csv(ROUTE_FILE)
    if 'eor_data' not in st.session_state:
        st.session_state.eor_data=pd.read_csv(EOR_FILE)

def sch40(nps):
    return SCH40[int(nps)]

def density_kg_m3(psig,temp_f):
    tk=(float(temp_f)-32)*5/9+273.15
    return (((float(psig)+ATM_PSI)*PSI_TO_PA*MW_CO2)/(R*1000.0*tk))

def mass_kg_s(q):
    return float(q)*1e6*STD_DENSITY_LB_SCF/SHORT_TON_LB/HOURS_PER_DAY*KG_PER_SHORT_TON/SECONDS_PER_HOUR

def segment(q,miles,id_in,rho,f):
    D=float(id_in)*IN_TO_M
    A=math.pi*D**2/4
    md=mass_kg_s(q)
    v=md/(rho*A) if q>0 else 0.0
    dp=float(f)*((float(miles)*MILE_TO_M)/D)*(rho*v*v/2)/PSI_TO_PA if q>0 else 0.0
    return {'velocity_m_s':v,'delta_p_psi':dp}

def pressure_trace(pin,dp,miles,n=120):
    x=np.linspace(0,float(miles),n)
    p=float(pin)-float(dp)*(x/float(miles)) if miles else np.full(n,float(pin))
    return pd.DataFrame({'distance_local_mi':x,'pressure_psig':p})

def attach(df,route,offset=0):
    x=df.distance_local_mi.to_numpy(float)
    rx=route.distance_mi.to_numpy(float)
    out=df.copy()
    out['distance_plot_mi']=offset+x
    out['lat']=np.interp(x,rx,route.lat.to_numpy(float))
    out['lon']=np.interp(x,rx,route.lon.to_numpy(float))
    if 'elevation_ft' in route.columns and not route.elevation_ft.isna().all():
        ev=route.elevation_ft.astype(float).interpolate(limit_direction='both').to_numpy()
        out['elevation_ft']=np.interp(x,rx,ev)
    else:
        out['elevation_ft']=np.nan
    return out

def q_for_dp(dp_available,miles,id_in,rho,f):
    if dp_available<=0:
        return 0.0
    one=segment(1.0,miles,id_in,rho,f)['delta_p_psi']
    return math.sqrt(dp_available/one) if one>0 else 0.0

def run_model(st):
    ensure_state(st)
    total=max(float(st.session_state.model_total_flow),0.0)
    p0=float(st.session_state.model_start_pressure)
    t=float(st.session_state.model_start_temp)
    rho=density_kg_m3(p0,t)
    up=sch40(st.session_state.model_plant_pipe_nps)
    stuart=sch40(4)
    c6=sch40(6)
    f_up=EXISTING_4_EFFECTIVE_F if int(st.session_state.model_plant_pipe_nps)==4 else NEW_6_F
    trunk_calc=segment(total,FOUR_TO_MIDWAY,up['id_in'],rho,f_up)
    p_mid=p0-trunk_calc['delta_p_psi']

    if st.session_state.model_scenario.startswith('Current'):
        qstuart=total
        q6=0.0
    else:
        qstuart=min(total,q_for_dp(max(p_mid-STUART_MIN_PSIG,0),EOR_AFTER_MIDWAY,stuart['id_in'],rho,EXISTING_4_EFFECTIVE_F))
        q6=max(total-qstuart,0.0)

    stu_calc=segment(qstuart,EOR_AFTER_MIDWAY,stuart['id_in'],rho,EXISTING_4_EFFECTIVE_F)
    p_stuart=p_mid-stu_calc['delta_p_psi']
    c6_calc=segment(q6,SIX_TO_CLASSVI,c6['id_in'],rho,NEW_6_F)
    p_c6=p_mid-c6_calc['delta_p_psi']

    route=st.session_state.route_data.copy()
    eor=st.session_state.eor_data.copy()
    tr=route[route.distance_mi<=FOUR_TO_MIDWAY+1e-6].copy()
    tr['distance_mi']-=tr.distance_mi.min()
    c6r=route[route.distance_mi>=FOUR_TO_MIDWAY-1e-6].copy()
    c6r['distance_mi']-=FOUR_TO_MIDWAY
    trunk=attach(pressure_trace(p0,trunk_calc['delta_p_psi'],FOUR_TO_MIDWAY),tr,0)
    stu=attach(pressure_trace(p_mid,stu_calc['delta_p_psi'],EOR_AFTER_MIDWAY),eor,FOUR_TO_MIDWAY) if qstuart>0 else pd.DataFrame()
    cls=attach(pressure_trace(p_mid,c6_calc['delta_p_psi'],SIX_TO_CLASSVI),c6r,FOUR_TO_MIDWAY) if q6>0 else pd.DataFrame()
    return {'rho':rho,'total':total,'qstuart':qstuart,'q6':q6,'p_mid':p_mid,'p_stuart':p_stuart,'p_class6':p_c6,'trunk_calc':trunk_calc,'stuart_calc':stu_calc,'class6_calc':c6_calc,'trunk':trunk,'stuart':stu,'class6':cls,'upstream':up,'stuart_pipe':stuart,'class6_pipe':c6}

def baseline_check():
    rho=density_kg_m3(1750,75)
    dp1=segment(8.7,FOUR_TO_MIDWAY,4.026,rho,EXISTING_4_EFFECTIVE_F)['delta_p_psi']
    dp2=segment(8.7,EOR_AFTER_MIDWAY,4.026,rho,EXISTING_4_EFFECTIVE_F)['delta_p_psi']
    return 1750-dp1-dp2,dp1+dp2
