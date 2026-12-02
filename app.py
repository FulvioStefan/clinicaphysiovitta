import os
import hashlib
from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

st.set_page_config(
    page_title="Espaço Physio Vitta - Gestão Clínica",
    page_icon="logo.png" if os.path.exists("logo.png") else "🌿",
    layout="wide"
)

st.markdown("""
    <style>
        h1, h2, h3 { color: #4A7724 !important; }
        [data-testid="stMetricValue"] { color: #659D32 !important; }
    </style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_engine():
    url = st.secrets["DATABASE_URL"]
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return create_engine(url, pool_pre_ping=True)

engine = get_engine()

def hash_senha(s):
    return hashlib.sha256(s.encode()).hexdigest()

if "usuario_logado" not in st.session_state:
    st.session_state["usuario_logado"] = None

if st.session_state["usuario_logado"] is None:
    _, c2, _ = st.columns([1, 1.2, 1])
    with c2:
        if os.path.exists("logo.png"):
            _, img_c, _ = st.columns([1, 2, 1])
            img_c.image("logo.png", use_container_width=True)
        st.markdown("<h4 style='text-align: center;'>Atendimentos Physio Vitta</h4>", unsafe_allow_html=True)
        with st.form("form_login"):
            login = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                with engine.connect() as conn:
                    res = conn.execute(
                        text("SELECT id, nome, login, perfil FROM usuarios WHERE login = :l AND senha_hash = :s AND ativo = 1"),
                        {"l": login.strip().lower(), "s": hash_senha(senha)}
                    ).fetchone()
                if res:
                    st.session_state["usuario_logado"] = {"id": res[0], "nome": res[1], "login": res[2], "perfil": res[3]}
                    st.rerun()
                else:
                    st.error("Usuário ou senha inválidos.")
    st.stop()

user = st.session_state["usuario_logado"]
is_admin = user["perfil"] == "admin"

with st.sidebar:
    if os.path.exists("logo.png"):
        st.image("logo.png", width=160)
    st.divider()
    st.markdown(f"**Olá, {user['nome']}**")
    st.caption(f"Perfil: {'Administrador' if is_admin else 'Profissional'}")
    if st.button("🚪 Sair do Sistema", use_container_width=True):
        st.session_state["usuario_logado"] = None
        st.rerun()

if is_admin:
    abas = st.tabs([
        "📝 Lançar Atendimento",
        "📊 Fechamento & Repasses",
        "💲 Tabela Convênios",
        "🧘‍♀️ Tabela Pilates",
        "👥 Usuários & Repasses",
        "🏷️ Especialidades"
    ])
else:
    abas = st.tabs(["📝 Lançar Atendimento"])

with abas[0]:
    st.subheader("Registro de Atendimento")
    with engine.connect() as conn:
        esps_df = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)
        valores_df = pd.read_sql("SELECT convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)

    col1, col2 = st.columns(2)
    if is_admin:
        prof_nome = col1.selectbox("Profissional que atendeu", usuarios_df["nome"], key="lanc_prof")
        prof_id = int(usuarios_df[usuarios_df["nome"] == prof_nome]["id"].iloc[0])
    else:
        col1.text_input("Profissional", value=user["nome"], disabled=True)
        prof_id = user["id"]

    data_atend = col2.date_input("Data do Atendimento", value=date.today(), format="DD/MM/YYYY")

    col3, col4 = st.columns(2)
    paciente = col3.text_input("Nome do Paciente")
    esp_nome = col4.selectbox("Especialidade", esps_df["nome"], key="lanc_esp")
    esp_id = int(esps_df[esps_df["nome"] == esp_nome]["id"].iloc[0])

    col5, col6 = st.columns(2)
    convenio_sel = col5.selectbox("Convênio", sorted(valores_df["convenio"].unique().tolist()), key="lanc_conv")
    codigos_filtrados = valores_df[valores_df["convenio"] == convenio_sel]
    opcoes_codigo = [f"{r['codigo']} - {r['descricao']}" if r['descricao'] else r['codigo'] for _, r in codigos_filtrados.iterrows()]
    codigo_sel = col6.selectbox("Código do Convênio", opcoes_codigo, key="lanc_cod").split(" - ")[0].strip()

    if st.button("✅ Salvar Atendimento", type="primary"):
        if not paciente.strip():
            st.error("Por favor, digite o nome do paciente.")
        else:
            val_bruto = float(codigos_filtrados[codigos_filtrados["codigo"] == codigo_sel].iloc[0]["valor"])
            with engine.begin() as conn:
                regra = conn.execute(
                    text("SELECT percentual FROM regras_repasse WHERE usuario_id = :u AND especialidade_id = :e"),
                    {"u": prof_id, "e": esp_id}
                ).fetchone()
                perc = float(regra[0]) if regra else 0.0
                conn.execute(
                    text("INSERT INTO atendimentos (data_atendimento, paciente, usuario_id, especialidade_id, convenio, codigo, valor_bruto, percentual_aplicado, valor_repasse) VALUES (:d, :p, :u, :e, :c, :cod, :vb, :perc, :vr)"),
                    {"d": data_atend, "p": paciente.strip().upper(), "u": prof_id, "e": esp_id, "c": convenio_sel, "cod": codigo_sel, "vb": val_bruto, "perc": perc, "vr": val_bruto * (perc / 100.0)}
                )
            st.success(f"Atendimento de **{paciente.strip().upper()}** registrado com sucesso!")

    st.divider()
    st.markdown("#### 📋 Últimos Atendimentos Registrados")
    with engine.connect() as conn:
        if is_admin:
            hist_df = pd.read_sql("SELECT a.data_atendimento AS Data, u.nome AS Profissional, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30", conn)
        else:
            hist_df = pd.read_sql(text("SELECT a.data_atendimento AS Data, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código FROM atendimentos a JOIN especialidades e ON a.especialidade_id = e.id WHERE a.usuario_id = :u ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30"), conn, params={"u": user["id"]})

    if not hist_df.empty:
        hist_df["Data"] = pd.to_datetime(hist_df["Data"]).dt.strftime("%d/%m/%Y")
        st.dataframe(hist_df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum atendimento lançado ainda.")

if is_admin:
    with abas[1]:
        st.subheader("Relatório Financeiro e Repasse Profissional")
        with engine.connect() as conn:
            usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios ORDER BY nome", conn)

        col1, col2, col3 = st.columns(3)
        filtro_prof = col1.selectbox("Profissional", ["TODOS OS PROFISSIONAIS"] + usuarios_df["nome"].tolist(), key="rel_prof")
        hoje = date.today()
        data_ini = col2.date_input("Data Inicial", value=hoje.replace(day=1), format="DD/MM/YYYY")
        data_fim = col3.date_input("Data Final", value=hoje, format="DD/MM/YYYY")

        q_rel = 'SELECT a.id AS ID, a.data_atendimento AS Data, u.nome AS Profissional, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código, a.valor_bruto AS "Valor Clínica (R$)", a.percentual_aplicado AS "Repasse (%)", a.valor_repasse AS "Valor Profissional (R$)" FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id WHERE a.data_atendimento BETWEEN :di AND :df'
        params = {"di": data_ini, "df": data_fim}
        if filtro_prof != "TODOS OS PROFISSIONAIS":
            q_rel += " AND a.usuario_id = :uid"
            params["uid"] = int(usuarios_df[usuarios_df["nome"] == filtro_prof]["id"].iloc[0])

        with engine.connect() as conn:
            rel_df = pd.read_sql(text(q_rel + " ORDER BY a.data_atendimento ASC"), conn, params=params)

        if rel_df.empty:
            st.info("Nenhum atendimento encontrado neste período.")
        else:
            rel_df["Data"] = pd.to_datetime(rel_df["Data"]).dt.strftime("%d/%m/%Y")
            m1, m2, m3 = st.columns(3)
            m1.metric("Qtd. Atendimentos", len(rel_df))
            m2.metric("Faturamento Bruto", f"R$ {rel_df['Valor Clínica (R$)'].sum():,.2f}")
            m3.metric("Total a Pagar ao Profissional", f"R$ {rel_df['Valor Profissional (R$)'].sum():,.2f}")
            st.dataframe(rel_df.drop(columns=["ID"]), use_container_width=True, hide_index=True)

            csv = rel_df.drop(columns=["ID"]).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
            st.download_button(label="📥 Baixar Relatório para Excel (CSV)", data=csv, file_name=f"fechamento_{filtro_prof.replace(' ', '_')}_{data_ini}_{data_fim}.csv", mime="text/csv")

            with st.expander("🗑️ Excluir um lançamento incorreto"):
                id_exc = st.number_input("Informe o ID do atendimento", min_value=1, step=1)
                st.dataframe(rel_df[["ID", "Data", "Profissional", "Paciente", "Convênio", "Valor Profissional (R$)"]], hide_index=True)
                if st.button("Confirmar Exclusão"):
                    with engine.begin() as conn:
                        conn.execute(text("DELETE FROM atendimentos WHERE id = :id"), {"id": id_exc})
                    st.success("Registro excluído!")
                    st.rerun()

    with abas[2]:
        st.subheader("Tabela de Convênios, Códigos e Valores")
        with engine.connect() as conn:
            df_val = pd.read_sql("SELECT id, convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        ed_val = st.data_editor(
            df_val,
            column_config={
