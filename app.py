
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import folium
from folium.features import DivIcon
from streamlit_folium import st_folium
from model_core import (
    ensure_state, run_model, sch40, baseline_check,
    FOUR_TO_MIDWAY, EOR_AFTER_MIDWAY, SIX_TO_CLASSVI, PM_FILE
)

st.set_page_config(page_title='CO₂ Pipeline Hydraulic Model', layout='wide')
ensure_state(st)

# Load permanent model values into temporary widget keys only when the widgets are created.
def load_input_widgets():
    pairs = {
        'input_start_pressure':'model_start_pressure',
        'input_start_temp':'model_start_temp',
        'input_water_ppm':'model_water_ppm',
        'input_total_flow':'model_total_flow',
        'input_plant_pipe_nps':'model_plant_pipe_nps',
        'input_scenario':'model_scenario',
    }
    for widget_key, model_key in pairs.items():
        if widget_key not in st.session_state:
            st.session_state[widget_key] = st.session_state[model_key]

def apply_inputs():
    st.session_state.model_start_pressure = float(st.session_state.input_start_pressure)
    st.session_state.model_start_temp = float(st.session_state.input_start_temp)
    st.session_state.model_water_ppm = float(st.session_state.input_water_ppm)
    st.session_state.model_total_flow = float(st.session_state.input_total_flow)
    st.session_state.model_plant_pipe_nps = int(st.session_state.input_plant_pipe_nps)
    st.session_state.model_scenario = str(st.session_state.input_scenario)

    # Persist the applied operating case in the URL as well.
    st.query_params['p'] = str(st.session_state.model_start_pressure)
    st.query_params['t'] = str(st.session_state.model_start_temp)
    st.query_params['ppm'] = str(st.session_state.model_water_ppm)
    st.query_params['q'] = str(st.session_state.model_total_flow)
    st.query_params['pipe'] = str(st.session_state.model_plant_pipe_nps)
    st.query_params['mode'] = 'future' if st.session_state.model_scenario.startswith('Future') else 'current'

def restore_from_query():
    qp = st.query_params
    try:
        if 'p' in qp: st.session_state.model_start_pressure = float(qp['p'])
        if 't' in qp: st.session_state.model_start_temp = float(qp['t'])
        if 'ppm' in qp: st.session_state.model_water_ppm = float(qp['ppm'])
        if 'q' in qp: st.session_state.model_total_flow = float(qp['q'])
        if 'pipe' in qp: st.session_state.model_plant_pipe_nps = int(qp['pipe'])
        if 'mode' in qp:
            st.session_state.model_scenario = (
                'Future - Class VI Relief Open' if str(qp['mode']).lower() == 'future'
                else 'Current - Class VI Closed'
            )
    except Exception:
        pass

if 'query_restored' not in st.session_state:
    restore_from_query()
    st.session_state.query_restored = True

st.markdown("""
<style>
html,body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{
    background:#eceff1!important;color:#20252a!important
}
.block-container{padding-top:.45rem;max-width:1720px}
h1,h2,h3,p,label,span,div{color:#20252a!important;opacity:1!important}
div[role="radiogroup"]{
    background:#cfd4d8!important;border:1px solid #8e969c!important;
    border-radius:8px!important;padding:5px!important
}
div[role="radiogroup"] label{
    background:#fff!important;border:1px solid #8e969c!important;
    border-radius:6px!important;padding:8px 24px!important;margin-right:8px!important;
    font-weight:800!important
}
.box{
    background:#fff;border:1px solid #a8afb5;border-radius:7px;
    padding:10px 12px;margin-bottom:8px
}
[data-testid="stNumberInput"] input,[data-baseweb="select"]>div{
    background:#fff!important;color:#111!important
}
</style>
""", unsafe_allow_html=True)

st.markdown('# CO₂ Pipeline Hydraulic Model')
page = st.radio(
    'View',
    ['HYDRAULICS','MAP','INPUTS'],
    horizontal=True,
    label_visibility='collapsed',
    key='nav_page'
)

if page == 'INPUTS':
    load_input_widgets()

    st.markdown(
        '<div class="box"><b>Change the values below, then click APPLY INPUTS.</b> '
        'The applied values stay active when you move between Hydraulics, Map, and Inputs.</div>',
        unsafe_allow_html=True
    )

    a,b,c,d = st.columns(4)
    with a:
        st.number_input(
            'Starting pressure (psig)', 100.0, 2500.0,
            key='input_start_pressure', step=5.0
        )
    with b:
        st.number_input(
            'Starting CO₂ temperature (°F)', -20.0, 250.0,
            key='input_start_temp', step=1.0
        )
    with c:
        st.number_input(
            'Water content (ppm)', 0.0, 10000.0,
            key='input_water_ppm', step=10.0
        )
    with d:
        st.number_input(
            'Total CO₂ flow (MMSCFD)', 0.0, 20.0,
            key='input_total_flow', step=.1
        )

    st.selectbox(
        'Common line to Midway',
        [4,6],
        format_func=lambda x:f'{x}" Schedule 40 steel',
        key='input_plant_pipe_nps'
    )
    p = sch40(st.session_state.input_plant_pipe_nps)
    st.write(f'OD {p["od_in"]:.3f}" | Wall {p["wall_in"]:.3f}" | ID **{p["id_in"]:.3f}"**')

    st.radio(
        'Operating scenario',
        ['Current - Class VI Closed','Future - Class VI Relief Open'],
        key='input_scenario'
    )

    if st.button('APPLY INPUTS', type='primary', use_container_width=True):
        apply_inputs()
        st.success('Inputs applied. Hydraulics and Map now use these values.')

    # Preview what the model will do before leaving Inputs.
    preview_total = float(st.session_state.input_total_flow)
    preview_mode = str(st.session_state.input_scenario)
    st.markdown(
        f'<div class="box"><b>Pending case:</b> {preview_total:.2f} MMSCFD | '
        f'{preview_mode} | {st.session_state.input_start_pressure:,.0f} psig | '
        f'{st.session_state.input_start_temp:.0f}°F</div>',
        unsafe_allow_html=True
    )

    # Show currently APPLIED case separately so there is no ambiguity.
    st.markdown(
        f'<div class="box"><b>Currently applied:</b> '
        f'{st.session_state.model_total_flow:.2f} MMSCFD | '
        f'{st.session_state.model_scenario} | '
        f'{st.session_state.model_start_pressure:,.0f} psig | '
        f'{st.session_state.model_start_temp:.0f}°F</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="box">Elevation is baked into the KML route files. No elevation web call is used.</div>',
        unsafe_allow_html=True
    )

else:
    m = run_model(st)

    if page == 'HYDRAULICS':
        scenario_label = st.session_state.model_scenario
        st.markdown(
            f'<div class="box"><b>ACTIVE CASE:</b> {scenario_label}<br>'
            f'<b>Start</b> {st.session_state.model_start_pressure:,.0f} psig | '
            f'<b>Total</b> {m["total"]:.2f} MMSCFD | '
            f'<b>Midway</b> {m["p_mid"]:,.0f} psig | '
            f'<b>Stuart</b> {m["p_stuart"]:,.0f} psig / {m["qstuart"]:.2f} MMSCFD | '
            f'<b>Class VI</b> {m["p_class6"]:,.0f} psig / {m["q6"]:.2f} MMSCFD</div>',
            unsafe_allow_html=True
        )

        if scenario_label.startswith('Future'):
            if m['q6'] > 0:
                st.success(
                    f'Class VI relief is ACTIVE: {m["q6"]:.2f} MMSCFD is being relieved '
                    f'to the 6" Class VI line.'
                )
            else:
                st.info(
                    'Class VI relief mode is enabled, but at this total flow the Stuart '
                    '4" branch can still carry the full flow without exceeding the 1,350 psig basis. '
                    'Increase total flow to see Class VI relief begin.'
                )

        st.subheader('Pressure Profile')
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=m['trunk'].distance_plot_mi,
            y=m['trunk'].pressure_psig,
            mode='lines',
            name='Common line → Midway'
        ))
        if len(m['stuart']):
            fig.add_trace(go.Scatter(
                x=m['stuart'].distance_plot_mi,
                y=m['stuart'].pressure_psig,
                mode='lines',
                name='4" Midway → Stuart'
            ))
        if len(m['class6']):
            fig.add_trace(go.Scatter(
                x=m['class6'].distance_plot_mi,
                y=m['class6'].pressure_psig,
                mode='lines',
                name='6" Midway → Class VI'
            ))
        fig.add_vline(x=FOUR_TO_MIDWAY,line_dash='dash',annotation_text='Midway')
        fig.add_hline(y=1350,line_dash='dot',annotation_text='Stuart 1350 psig')
        fig.update_layout(
            height=520,
            xaxis_title='Distance from start (miles)',
            yaxis_title='Pressure (psig)',
            hovermode='x unified',
            legend=dict(orientation='h')
        )
        st.plotly_chart(fig,use_container_width=True)

        st.subheader('Hydraulic Summary')
        rows = [
            {
                'Section':'Start → Midway',
                'Miles':FOUR_TO_MIDWAY,
                'Flow MMSCFD':m['total'],
                'ΔP psi':m['trunk_calc']['delta_p_psi'],
                'Outlet psig':m['p_mid']
            },
            {
                'Section':'Midway → Stuart',
                'Miles':EOR_AFTER_MIDWAY,
                'Flow MMSCFD':m['qstuart'],
                'ΔP psi':m['stuart_calc']['delta_p_psi'],
                'Outlet psig':m['p_stuart']
            },
            {
                'Section':'Midway → Class VI',
                'Miles':SIX_TO_CLASSVI,
                'Flow MMSCFD':m['q6'],
                'ΔP psi':m['class6_calc']['delta_p_psi'],
                'Outlet psig':m['p_class6']
            }
        ]
        st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)

        st.subheader('Elevation Profile')
        fe = go.Figure()
        fe.add_trace(go.Scatter(
            x=m['trunk'].distance_plot_mi,
            y=m['trunk'].elevation_ft,
            mode='lines',
            name='Start → Midway'
        ))
        if len(m['stuart']):
            fe.add_trace(go.Scatter(
                x=m['stuart'].distance_plot_mi,
                y=m['stuart'].elevation_ft,
                mode='lines',
                name='Midway → Stuart'
            ))
        if len(m['class6']):
            fe.add_trace(go.Scatter(
                x=m['class6'].distance_plot_mi,
                y=m['class6'].elevation_ft,
                mode='lines',
                name='Midway → Class VI'
            ))
        fe.update_layout(
            height=280,
            xaxis_title='Distance from start (miles)',
            yaxis_title='Elevation (ft)',
            legend=dict(orientation='h')
        )
        st.plotly_chart(fe,use_container_width=True)

        bp,bdp = baseline_check()
        st.caption(
            f'Baseline check: 1,750 psig, 75°F, 8.7 MMSCFD, current 4" line '
            f'→ Stuart {bp:.0f} psig ({bdp:.0f} psi loss).'
        )

    else:
        st.subheader('Actual KML Route Map')
        st.markdown(
            f'<div class="box"><b>ACTIVE CASE:</b> {st.session_state.model_scenario} | '
            f'{m["total"]:.2f} MMSCFD total | '
            f'{m["qstuart"]:.2f} Stuart | {m["q6"]:.2f} Class VI</div>',
            unsafe_allow_html=True
        )

        route = st.session_state.route_data
        fm = folium.Map(
            location=[float(route.lat.mean()),float(route.lon.mean())],
            zoom_start=10,
            tiles=None,
            control_scale=True
        )
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri World Imagery',
            name='Satellite'
        ).add_to(fm)
        folium.TileLayer('OpenStreetMap',name='Street').add_to(fm)

        def add(df,color,label,spacing):
            if df is None or len(df)==0:
                return
            folium.PolyLine(
                list(zip(df.lat,df.lon)),
                weight=6,color=color,tooltip=label
            ).add_to(fm)
            for d in np.arange(0,float(df.distance_local_mi.max())+.001,spacing):
                rr = df.iloc[(df.distance_local_mi-d).abs().argsort()[:1]].iloc[0]
                folium.CircleMarker(
                    [rr.lat,rr.lon],
                    radius=4,color='#fff',fill=True,fill_color=color,fill_opacity=1,
                    tooltip=f'{label} | {rr.pressure_psig:.0f} psig'
                ).add_to(fm)
                html = (
                    f'<div style="background:white;border:1px solid #555;color:#111;'
                    f'padding:2px 4px;white-space:nowrap;font-size:10px;font-weight:700;">'
                    f'{rr.pressure_psig:,.0f}</div>'
                )
                folium.Marker(
                    [rr.lat,rr.lon],
                    icon=DivIcon(icon_size=(58,18),icon_anchor=(29,-7),html=html)
                ).add_to(fm)

        add(m['trunk'],'#d4aa00','Common line → Midway',.5)
        add(m['stuart'],'#168e5b','4" → Stuart',.5)
        add(m['class6'],'#e36a00','6" → Class VI',1.0)

        pms = pd.read_csv(PM_FILE)
        for _,r in pms.iterrows():
            nm = str(r.get('name',''))
            if nm and nm != 'nan':
                folium.CircleMarker(
                    [r.lat,r.lon],radius=2,color='#222',fill=True,tooltip=nm
                ).add_to(fm)

        folium.LayerControl().add_to(fm)
        st_folium(fm,height=760,use_container_width=True,returned_objects=[])
