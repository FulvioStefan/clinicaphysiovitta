from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import text

def render_lancamentos(engine, user, is_admin):
    st.subheader("📝 Registro de Atendimento")

    with engine.connect() as conn:
        esps_df = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)
        valores_df = pd.read_sql("SELECT convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
        pacientes_df = pd.read_sql("SELECT nome, convenio_padrao FROM pacientes WHERE ativo = 1 ORDER BY nome", conn)

    col1, col2 = st.columns(2)
    if is_admin:
        prof_nome = col1.selectbox("Profissional que atendeu", usuarios_df["nome"], key="lanc_prof")
        prof_id = int(usuarios_df[usuarios_df["nome"] == prof_nome]["id"].iloc[0])
    else:
        col1.text_input("Profissional", value=user["nome"], disabled=True)
        prof_id = user["id"]

    data_atend = col2.date_input("Data do Atendimento", value=date.today(), format="DD/MM/YYYY")

    col3, col4 = st.columns(2)
    lista_pacs = ["➕ DIGITAR NOME AVULSO..."] + pacientes_df["nome"].tolist()
    pac_sel = col3.selectbox("Paciente Cadastrado", lista_pacs, key="lanc_pac_sel")

    conv_padrao_pac = None
    if pac_sel == "➕ DIGITAR NOME AVULSO...":
        paciente_final = col3.text_input("Nome do Paciente Avulso")
    else:
        paciente_final = pac_sel
        conv_padrao_pac = pacientes_df[pacientes_df["nome"] == pac_sel]["convenio_padrao"].iloc[0]

    esp_nome = col4.selectbox("Especialidade", esps_df["nome"], key="lanc_esp")
    esp_id = int(esps_df[esps_df["nome"] == esp_nome]["id"].iloc[0])

    col5, col6 = st.columns(2)
    lista_convs = sorted(valores_df["convenio"].unique().tolist())
    idx_conv = lista_convs.index(conv_padrao_pac) if conv_padrao_pac in lista_convs else 0
    convenio_sel = col5.selectbox("Convênio", lista_convs, index=idx_conv, key="lanc_conv")

    codigos_filtrados = valores_df[valores_df["convenio"] == convenio_sel]
    opcoes_codigo = [f"{r['codigo']} - {r['descricao']}" if r['descricao'] else r['codigo'] for _, r in codigos_filtrados.iterrows()]
    codigo_sel = col6.selectbox("Código do Convênio", opcoes_codigo, key="lanc_cod").split(" - ")[0].strip()

    if st.button("✅ Salvar Atendimento", type="primary"):
        if not paciente_final or not paciente_final.strip():
            st.error("Por favor, selecione ou digite o nome do paciente.")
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
                    {"d": data_atend, "p": paciente_final.strip().upper(), "u": prof_id, "e": esp_id, "c": convenio_sel, "cod": codigo_sel, "vb": val_bruto, "perc": perc, "vr": val_bruto * (perc / 100.0)}
                )
            st.success(f"Atendimento de **{paciente_final.strip().upper()}** registrado com sucesso!")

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
