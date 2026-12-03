import plotly.graph_objects as go
import streamlit as st
from token_floor.market import curves

MINT="#5ce1c3"
BLUE="#78a8ff"
AMBER="#f4b770"

def plot(fig,xlabel="",ylabel="",height=330):
    fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=12,r=22,t=22,b=14),height=height,
                      colorway=[MINT,BLUE,AMBER,"#c597ee"],font=dict(color="#cad4df"),
                      legend=dict(orientation="h",y=1.02,x=0,yanchor="bottom"),
                      xaxis_title=xlabel,yaxis_title=ylabel)
    fig.update_xaxes(gridcolor="#24303d",zeroline=False)
    fig.update_yaxes(gridcolor="#24303d",zeroline=False)
    st.plotly_chart(fig,width="stretch",config={"displaylogo":False})

def equilibrium(result,cfg):
    pts=curves(result,cfg)
    if not pts:
        st.info("A positive workload and serviceable capacity are required to draw the equilibrium.")
        return
    k=result["capacity"]
    c=result["sustainable"]
    top=max(result["equilibrium"]*2,c*2)
    fig=go.Figure()
    fig.add_scatter(x=[p["quantity"] for p in pts],y=[p["inverse_demand"] for p in pts],
                    name="Inverse demand",mode="lines",line=dict(color=BLUE,width=3))
    fig.add_scatter(x=[0,k,k],y=[c,c,top],name="Competitive supply",mode="lines",line=dict(color=MINT,width=3))
    fig.add_scatter(x=[result["served"]],y=[result["equilibrium"]],mode="markers",name="Equilibrium",
                    marker=dict(size=13,color=AMBER,line=dict(color="#121923",width=2)))
    fig.update_yaxes(range=[0,top])
    plot(fig,"Workload baskets per period","USD per basket")
