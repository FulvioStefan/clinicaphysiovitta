from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import text

def render_fechamento(engine):
    st.subheader("💰 Fechamento Financeiro e Repasse Profissional")

    with engine.connect() as conn:
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios ORDER BY nome", conn)

    col1, col2, col3 = st.columns(3)
    filtro_prof = col1.selectbox("Profissional", ["TODOS OS PROFISSIONAIS"] + usuarios_df["nome"].tolist(), key="rel_prof")
    hoje = date.today()
    data_ini = col2.date_input("Data Inicial", value=hoje.replace(day=1), format="DD/MM/YYYY", key="fech_ini")
    data_fim = col3.date_input("Data Final", value=hoje, format="DD/MM/YYYY", key="fech_fim")

    q_rel = """
        SELECT 
            a.id AS "ID",
            a.data_atendimento AS "Data",
            u.nome AS "Profissional",
            a.paciente AS "Paciente",
            e.nome AS "Especialidade",
            a.convenio AS "Convênio",
            a.codigo AS "Código",
            a.valor_bruto AS "Valor Clínica (R$)",
            a.percentual_aplicado AS "Repasse (%)",
            a.valor_repasse AS "Valor Profissional (R$)"
        FROM atendimentos a
        JOIN usuarios u ON a.usuario_id = u.id
        JOIN especialidades e ON a.especialidade_id = e.id
        WHERE a.data_atendimento BETWEEN :di AND :df
    """
    params = {"di": data_ini, "df": data_fim}
    if filtro_prof != "TODOS OS PROFISSIONAIS":
        q_rel += " AND a.usuario_id = :uid"
        params["uid"] = int(usuarios_df[usuarios_df["nome"] == filtro_prof]["id"].iloc[0])

    with engine.connect() as conn:
        rel_df = pd.read_sql(text(q_rel + " ORDER BY a.data_atendimento ASC"), conn, params=params)

    if rel_df.empty:
        st.info("Nenhum atendimento encontrado neste período.")
        return

    rel_df["Data"] = pd.to_datetime(rel_df["Data"]).dt.strftime("%d/%m/%Y")
    rel_df["Valor Clínica (R$)"] = pd.to_numeric(rel_df["Valor Clínica (R$)"], errors="coerce").fillna(0.0)
    rel_df["Valor Profissional (R$)"] = pd.to_numeric(rel_df["Valor Profissional (R$)"], errors="coerce").fillna(0.0)

    m1, m2, m3 = st.columns(3)
    m1.metric("Qtd. Atendimentos", len(rel_df))
    m2.metric("Faturamento Bruto", f"R$ {float(rel_df['Valor Clínica (R$)'].sum()):,.2f}")
    m3.metric("Total a Pagar ao Profissional", f"R$ {float(rel_df['Valor Profissional (R$)'].sum()):,.2f}")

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
