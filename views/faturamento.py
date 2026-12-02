from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import text

def render_faturamento(engine):
    st.subheader("📈 Relatório de Faturamento da Clínica")
    st.caption("Visão gerencial de receitas por convênio, especialidade e saldo líquido da Espaço Physio Vitta.")

    hoje = date.today()
    c1, c2, c3 = st.columns(3)
    data_ini = c1.date_input("Data Inicial", value=hoje.replace(day=1), format="DD/MM/YYYY", key="fat_ini")
    data_fim = c2.date_input("Data Final", value=hoje, format="DD/MM/YYYY", key="fat_fim")

    with engine.connect() as conn:
        convs_df = pd.read_sql("SELECT DISTINCT convenio FROM tabela_valores ORDER BY convenio", conn)
        lista_convs = ["TODOS OS CONVÊNIOS"] + convs_df["convenio"].tolist()
        filtro_conv = c3.selectbox("Filtrar Convênio", lista_convs, key="fat_conv")

        q = """
            SELECT 
                a.data_atendimento AS data,
                a.paciente,
                u.nome AS profissional,
                e.nome AS especialidade,
                a.convenio,
                a.codigo,
                a.valor_bruto,
                a.valor_repasse,
                (a.valor_bruto - a.valor_repasse) AS saldo_clinica
            FROM atendimentos a
            JOIN usuarios u ON a.usuario_id = u.id
            JOIN especialidades e ON a.especialidade_id = e.id
            WHERE a.data_atendimento BETWEEN :di AND :df
        """
        params = {"di": data_ini, "df": data_fim}
        if filtro_conv != "TODOS OS CONVÊNIOS":
            q += " AND a.convenio = :conv"
            params["conv"] = filtro_conv

        df = pd.read_sql(text(q + " ORDER BY a.data_atendimento ASC"), conn, params=params)

    if df.empty:
        st.info("Nenhum faturamento registrado no período selecionado.")
        return

    fat_bruto = float(df["valor_bruto"].sum())
    tot_repasse = float(df["valor_repasse"].sum())
    saldo_liq = float(df["saldo_clinica"].sum())

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Atendimentos", len(df))
    m2.metric("Faturamento Bruto", f"R$ {fat_bruto:,.2f}")
    m3.metric("Total Repasses", f"R$ {tot_repasse:,.2f}")
    m4.metric("Saldo Líquido Clínica", f"R$ {saldo_liq:,.2f}")

    st.divider()
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        st.markdown("#### 🏥 Resumo por Convênio (Para Faturamento)")
        res_conv = df.groupby("convenio", as_index=False).agg(
            Qtd=("paciente", "count"),
            Bruto=("valor_bruto", "sum"),
            Repasse=("valor_repasse", "sum"),
            Liquido=("saldo_clinica", "sum")
        ).sort_values("Bruto", ascending=False)
        res_conv.columns = ["Convênio", "Qtd.", "Faturamento (R$)", "Repasse (R$)", "Líquido Clínica (R$)"]
        st.dataframe(res_conv, use_container_width=True, hide_index=True)

    with col_g2:
        st.markdown("#### 🩺 Resumo por Especialidade")
        res_esp = df.groupby("especialidade", as_index=False).agg(
            Qtd=("paciente", "count"),
            Bruto=("valor_bruto", "sum"),
            Repasse=("valor_repasse", "sum"),
            Liquido=("saldo_clinica", "sum")
        ).sort_values("Bruto", ascending=False)
        res_esp.columns = ["Especialidade", "Qtd.", "Faturamento (R$)", "Repasse (R$)", "Líquido Clínica (R$)"]
        st.dataframe(res_esp, use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("#### 📄 Detalhamento Completo do Período")
    df_det = df.copy()
    df_det["data"] = pd.to_datetime(df_det["data"]).dt.strftime("%d/%m/%Y")
    df_det.columns = ["Data", "Paciente", "Profissional", "Especialidade", "Convênio", "Código", "Valor Bruto (R$)", "Repasse (R$)", "Saldo Clínica (R$)"]
    st.dataframe(df_det, use_container_width=True, hide_index=True)

    csv = df_det.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
    st.download_button(
        label="📥 Exportar Faturamento para Excel (CSV)",
        data=csv,
        file_name=f"faturamento_physiovitta_{data_ini}_{data_fim}.csv",
        mime="text/csv"
    )
