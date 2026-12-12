import streamlit as st

from core import alerts, db
from views.common import note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🚨 Alertas executivos")
note("O GeoPulse vigia os países, setores, temas e códigos HS da watchlist. Quando surge um evento grave "
     f"(severidade ≥ {wl.alert_threshold or 4}, fonte N1–N3, relevante para a empresa), cria um <b>alerta executivo com "
     "sugestão de mitigação</b>. O cron job diário gera e envia alertas por email e/ou webhook (Slack, Teams).")

ch = alerts.channels()
st.caption(f"Canais: email {'✅' if ch['email'] else '— (SMTP_HOST, ALERT_EMAIL_TO)'} · webhook {'✅' if ch['webhook'] else '— (ALERT_WEBHOOK_URL)'}")
c1, c2 = st.columns(2)
if c1.button("🔎 Gerar alertas agora (últimos 3 dias)", type="primary"):
    with st.spinner("A avaliar eventos…"):
        ids = alerts.generate(wl)
    st.success(f"{len(ids)} alertas novos.")
if c2.button("📤 Enviar notificações pendentes"):
    st.success(f"{alerts.notify_pending()} notificações enviadas.")

df = alerts.alerts_df(wl.id)
if df.empty:
    st.info("Sem alertas. Recolha informação no Radar (ou aguarde o cron diário).")
    st.stop()
estado = st.radio("Estado", ["todos", "novo", "visto", "tratado"], horizontal=True, help=HELP["alert_estado"])
if estado != "todos":
    df = df[df["estado"] == estado]
for r in df.itertuples():
    icon = "🔴" if r.nivel == "CRÍTICO" else "🟠"
    with st.expander(f"{icon} {r.criado:%Y-%m-%d %H:%M} · {r.titulo} · [{r.estado}]"):
        st.markdown(r.corpo)
        b1, b2, b3 = st.columns(3)
        if b1.button("Marcar visto", key=f"v{r.id}"):
            db.update_alert(r.id, status="visto")
            st.rerun()
        if b2.button("Marcar tratado", key=f"t{r.id}"):
            db.update_alert(r.id, status="tratado")
            st.rerun()
        if b3.button("🎯 Avaliar decisão", key=f"d{r.id}"):
            st.session_state["dec_preset"] = {"contrapartes": [r.pais] if r.pais else [], "operacao": "outra",
                                              "desc": f"Que decisões devemos tomar face a este alerta? {r.titulo}"}
            st.switch_page("views/decisao.py")
