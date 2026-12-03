from datetime import date
import pandas as pd
import streamlit as st
from fpdf import FPDF
from sqlalchemy import text

def gerar_pdf_fechamento(prof_nome, data_ini, data_fim, rel_df, bruto_tot, repasse_tot):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(74, 119, 36)
    pdf.cell(0, 10, "CLINICA PHYSIO VITTA", ln=True)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(50, 50, 50)
    pdf.cell(0, 8, f"Demonstrativo de Repasse - {prof_nome}", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Periodo: {data_ini.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}  |  Qtd. Atendimentos: {len(rel_df)}", ln=True)
    pdf.ln(4)

    pdf.set_fill_color(240, 245, 235)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(95, 9, f"Producao Bruta: R$ {bruto_tot:,.2f}", border=1, fill=True)
    pdf.cell(95, 9, f"Valor Liquido a Receber: R$ {repasse_tot:,.2f}", border=1, fill=True, ln=True)
    pdf.ln(5)

    headers = ["Data", "Paciente", "Especialidade", "Convenio", "Bruto", "Repasse"]
    widths = [22, 62, 34, 28, 22, 22]
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(74, 119, 36)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(headers, widths):
        pdf.cell(w, 7, h, border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(30, 30, 30)
    for _, r in rel_df.iterrows():
        pac_txt = str(r["Paciente"]).encode("latin-1", "replace").decode("latin-1")[:34]
        esp_txt = str(r["Especialidade"]).encode("latin-1", "replace").decode("latin-1")[:18]
        conv_txt = str(r["Convênio"]).encode("latin-1", "replace").decode("latin-1")[:14]
        pdf.cell(widths[0], 6, str(r["Data"]), border=1, align="C")
        pdf.cell(widths[1], 6, pac_txt, border=1)
        pdf.cell(widths[2], 6, esp_txt, border=1)
        pdf.cell(widths[3], 6, conv_txt, border=1, align="C")
        pdf.cell(widths[4], 6, f"{r['Valor Clínica (R$)']:.2f}", border=1, align="R")
        pdf.cell(widths[5], 6, f"{r['Valor Profissional (R$)']:.2f}", border=1, align="R")
        pdf.ln()

    pdf.ln(12)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Emitido em {date.today().strftime('%d/%m/%Y')} - Clinica Physio Vitta", align="R")
    return bytes(pdf.output())

def render_fechamento(engine):
    st.subheader("💰 Fechamento Financeiro & Conferência")

    with engine.connect() as conn:
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios ORDER BY nome", conn)
        pend_df = pd.read_sql("""
            SELECT a.id, a.data_atendimento, u.nome AS profissional, a.paciente,
                   e.nome AS especialidade, a.convenio, a.codigo, a.valor_bruto,
                   a.percentual_aplicado, a.valor_repasse, a.guia_id
            FROM atendimentos a
            JOIN usuarios u ON a.usuario_id = u.id
            JOIN especialidades e ON a.especialidade_id = e.id
            WHERE COALESCE(a.status_conferencia, 'Aprovado') = 'Pendente'
            ORDER BY a.data_atendimento ASC, a.id ASC
        """, conn)

    qtd_pend = len(pend_df)
    label_tab_conf = f"🔍 Conferência ({qtd_pend} pendente{'s' if qtd_pend != 1 else ''})" if qtd_pend > 0 else "🔍 Conferência (Em dia ✅)"
    tab_conf, tab_rel = st.tabs([label_tab_conf, "📊 Relatório & Repasses (PDF)"])

    with tab_conf:
        st.markdown("#### Fila de Conferência de Lançamentos dos Profissionais")
        if pend_df.empty:
            st.success("Nenhum atendimento pendente de conferência no momento!")
        else:
            st.info(f"Existem **{qtd_pend}** atendimento(s) lançado(s) pelos profissionais aguardando sua aprovação para entrar no fechamento.")
            df_edit = pend_df.copy()
            df_edit["Data"] = pd.to_datetime(df_edit["data_atendimento"]).dt.strftime("%d/%m/%Y")
            df_edit.insert(0, "Selecionar", True)
            df_view = df_edit[["Selecionar", "id", "Data", "profissional", "paciente", "especialidade", "convenio", "codigo", "valor_bruto", "valor_repasse"]].copy()
            df_view.columns = ["Selecionar", "ID", "Data", "Profissional", "Paciente", "Especialidade", "Convênio", "Código", "Bruto (R$)", "Repasse (R$)"]

            ed_conf = st.data_editor(
                df_view,
                column_config={
                    "Selecionar": st.column_config.CheckboxColumn("Selecionar", default=True),
                    "ID": st.column_config.NumberColumn("ID", disabled=True),
                    "Data": st.column_config.TextColumn("Data", disabled=True),
                    "Profissional": st.column_config.TextColumn("Profissional", disabled=True),
                    "Paciente": st.column_config.TextColumn("Paciente", disabled=True),
                    "Especialidade": st.column_config.TextColumn("Especialidade", disabled=True),
                    "Convênio": st.column_config.TextColumn("Convênio", disabled=True),
                    "Código": st.column_config.TextColumn("Código", disabled=True),
                    "Bruto (R$)": st.column_config.NumberColumn("Bruto (R$)", format="%.2f", disabled=True),
                    "Repasse (R$)": st.column_config.NumberColumn("Repasse (R$)", format="%.2f", disabled=True),
                },
                use_container_width=True,
                hide_index=True,
                key="ed_conferencia"
            )

            ids_marcados = ed_conf[ed_conf["Selecionar"] == True]["ID"].astype(int).tolist()
            c_apr, c_rej = st.columns(2)
            if c_apr.button(f"✅ Aprovar Selecionados ({len(ids_marcados)})", type="primary", use_container_width=True):
                if not ids_marcados:
                    st.warning("Marque pelo menos um atendimento na tabela.")
                else:
                    with engine.begin() as conn:
                        for aid in ids_marcados:
                            conn.execute(text("UPDATE atendimentos SET status_conferencia = 'Aprovado' WHERE id = :id"), {"id": aid})
                    st.success(f"{len(ids_marcados)} atendimento(s) aprovado(s) e liberado(s) para o fechamento!")
                    st.rerun()

            if c_rej.button(f"🗑️ Rejeitar / Excluir Selecionados ({len(ids_marcados)})", use_container_width=True):
                if not ids_marcados:
                    st.warning("Marque pelo menos um atendimento na tabela para excluir.")
                else:
                    with engine.begin() as conn:
                        for aid in ids_marcados:
                            g_row = pend_df[pend_df["id"] == aid]["guia_id"].iloc[0]
                            conn.execute(text("DELETE FROM atendimentos WHERE id = :id"), {"id": aid})
                            if pd.notna(g_row):
                                conn.execute(text("UPDATE guias SET qtd_realizada = GREATEST(0, qtd_realizada - 1), status = 'Ativa' WHERE id = :gid"), {"gid": int(g_row)})
                    st.warning(f"{len(ids_marcados)} lançamento(s) rejeitado(s) e estornado(s) da guia!")
                    st.rerun()

    with tab_rel:
        col1, col2, col3 = st.columns(3)
        filtro_prof = col1.selectbox("Profissional", ["TODOS OS PROFISSIONAIS"] + usuarios_df["nome"].tolist(), key="rel_prof")
        hoje = date.today()
        data_ini = col2.date_input("Data Inicial", value=hoje.replace(day=1), format="DD/MM/YYYY", key="fech_ini")
        data_fim = col3.date_input("Data Final", value=hoje, format="DD/MM/YYYY", key="fech_fim")
        incluir_pend = st.checkbox("Incluir também lançamentos ainda pendentes de conferência (apenas para prévia)", value=False)

        q_rel = """
            SELECT a.id AS "ID", a.data_atendimento AS "Data", u.nome AS "Profissional",
                   a.paciente AS "Paciente", e.nome AS "Especialidade", a.convenio AS "Convênio",
                   a.codigo AS "Código", COALESCE(a.status_conferencia, 'Aprovado') AS "Status",
                   a.valor_bruto AS "Valor Clínica (R$)",
                   a.percentual_aplicado AS "Repasse (%)", a.valor_repasse AS "Valor Profissional (R$)"
            FROM atendimentos a
            JOIN usuarios u ON a.usuario_id = u.id
            JOIN especialidades e ON a.especialidade_id = e.id
            WHERE a.data_atendimento BETWEEN :di AND :df
        """
        if not incluir_pend:
            q_rel += " AND COALESCE(a.status_conferencia, 'Aprovado') = 'Aprovado'"

        params = {"di": data_ini, "df": data_fim}
        if filtro_prof != "TODOS OS PROFISSIONAIS":
            q_rel += " AND a.usuario_id = :uid"
            params["uid"] = int(usuarios_df[usuarios_df["nome"] == filtro_prof]["id"].iloc[0])

        with engine.connect() as conn:
            rel_df = pd.read_sql(text(q_rel + " ORDER BY a.data_atendimento ASC"), conn, params=params)

        if rel_df.empty:
            st.info("Nenhum atendimento aprovado encontrado neste período.")
        else:
            rel_df["Data"] = pd.to_datetime(rel_df["Data"]).dt.strftime("%d/%m/%Y")
            rel_df["Valor Clínica (R$)"] = pd.to_numeric(rel_df["Valor Clínica (R$)"], errors="coerce").fillna(0.0)
            rel_df["Valor Profissional (R$)"] = pd.to_numeric(rel_df["Valor Profissional (R$)"], errors="coerce").fillna(0.0)

            bruto_tot = float(rel_df["Valor Clínica (R$)"].sum())
            repasse_tot = float(rel_df["Valor Profissional (R$)"].sum())

            m1, m2, m3 = st.columns(3)
            m1.metric("Qtd. Atendimentos", len(rel_df))
            m2.metric("Faturamento Bruto", f"R$ {bruto_tot:,.2f}")
            m3.metric("Total a Pagar ao Profissional", f"R$ {repasse_tot:,.2f}")

            st.dataframe(rel_df.drop(columns=["ID"]), use_container_width=True, hide_index=True)

            b1, b2 = st.columns(2)
            pdf_bytes = gerar_pdf_fechamento(filtro_prof, data_ini, data_fim, rel_df, bruto_tot, repasse_tot)
            b1.download_button(label="📄 Baixar Demonstrativo em PDF", data=pdf_bytes, file_name=f"repasse_{filtro_prof.replace(' ', '_')}_{data_ini}_{data_fim}.pdf", mime="application/pdf", type="primary")

            csv = rel_df.drop(columns=["ID"]).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
            b2.download_button(label="📥 Baixar Planilha Excel (CSV)", data=csv, file_name=f"fechamento_{filtro_prof.replace(' ', '_')}_{data_ini}_{data_fim}.csv", mime="text/csv")

            with st.expander("🗑️ Excluir um lançamento já aprovado"):
                id_exc = st.number_input("Informe o ID do atendimento", min_value=1, step=1)
                st.dataframe(rel_df[["ID", "Data", "Profissional", "Paciente", "Convênio", "Valor Profissional (R$)"]], hide_index=True)
                if st.button("Confirmar Exclusão"):
                    with engine.begin() as conn:
                        conn.execute(text("DELETE FROM atendimentos WHERE id = :id"), {"id": id_exc})
                    st.success("Registro excluído!")
                    st.rerun()

    
