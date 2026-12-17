import os
import uuid
from datetime import date
import pandas as pd
import streamlit as st
from fpdf import FPDF
from sqlalchemy import text

SUPABASE_URL = "https://" + "qfrpjdspsnvislztpact.supabase.co"

def gerar_pdf_renovacoes_pilates(alertas_df):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(74, 119, 36)
    pdf.cell(0, 10, "CLINICA PHYSIO VITTA", ln=True)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(50, 50, 50)
    pdf.cell(0, 7, f"Relatorio de Renovacoes Proximas - Pilates ({len(alertas_df)} contrato(s))", ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Emitido em: {date.today().strftime('%d/%m/%Y')} (Contratos vencendo em ate 20 dias)", ln=True)
    pdf.ln(4)

    headers = ["Aluno", "Plano", "Vencimento", "Aulas", "Valor (R$)", "WhatsApp"]
    widths = [50, 48, 26, 16, 22, 28]
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(74, 119, 36)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(headers, widths):
        pdf.cell(w, 7, h, border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(30, 30, 30)
    for _, r in alertas_df.iterrows():
        nome_t = str(r["paciente"]).encode("latin-1", "replace").decode("latin-1")[:28]
        cod_t = str(r["codigo"]).encode("latin-1", "replace").decode("latin-1")[:27]
        venc_t = pd.to_datetime(r["data_vencimento"]).strftime("%d/%m/%Y") if pd.notna(r["data_vencimento"]) else "-"
        aulas_t = f"{r['qtd_realizada']}/{r['qtd_autorizada']}"
        val_t = f"{float(r['valor_pacote']):,.2f}" if pd.notna(r["valor_pacote"]) else "-"
        tel_t = str(r["telefone"]).strip()[:15] if pd.notna(r["telefone"]) and str(r["telefone"]).strip() else "-"
        pdf.cell(widths[0], 6, nome_t, border=1)
        pdf.cell(widths[1], 6, cod_t, border=1)
        pdf.cell(widths[2], 6, venc_t, border=1, align="C")
        pdf.cell(widths[3], 6, aulas_t, border=1, align="C")
        pdf.cell(widths[4], 6, val_t, border=1, align="R")
        pdf.cell(widths[5], 6, tel_t, border=1, align="C")
        pdf.ln()

    return bytes(pdf.output())

def upload_guia_storage(arquivo, nome_pac):
    if arquivo is None:
        return None
    try:
        import requests
        sb_key = st.secrets.get("SUPABASE_KEY", "")
        if not sb_key:
            return None
        ext = os.path.splitext(arquivo.name)[1].lower() or ".pdf"
        nome_limpo = "".join(c for c in nome_pac if c.isalnum())[:20]
        caminho = f"{nome_limpo}_{uuid.uuid4().hex[:8]}{ext}"
        url_up = f"{SUPABASE_URL}/storage/v1/object/guias/{caminho}"
        headers = {"Authorization": f"Bearer {sb_key}", "apikey": sb_key, "Content-Type": arquivo.type or "application/octet-stream"}
        resp = requests.post(url_up, headers=headers, data=arquivo.getvalue(), timeout=20)
        if resp.status_code in (200, 201):
            return f"{SUPABASE_URL}/storage/v1/object/public/guias/{caminho}"
    except Exception:
        pass
    return None

def render_pacientes(engine, is_admin):
    st.subheader("🧑‍🤝‍🧑 Pacientes & Controle de Guias")

    if "msg_sucesso_guia" in st.session_state:
        st.success(st.session_state.pop("msg_sucesso_guia"))

    with engine.connect() as conn:
        pac_df = pd.read_sql("SELECT id, nome, cpf, telefone, convenio_padrao FROM pacientes ORDER BY nome", conn)
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
        esp_df = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)
        valores_df = pd.read_sql("SELECT convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        guias_df = pd.read_sql("""
            SELECT g.id, g.status, g.paciente_id, p.nome AS paciente, p.telefone,
                   g.usuario_id, u.nome AS profissional, g.especialidade_id, e.nome AS especialidade,
                   g.convenio, g.codigo, g.numero_guia, g.qtd_realizada, g.qtd_autorizada,
                   g.data_inicio, g.data_vencimento, g.valor_pacote, g.arquivo_url,
                   g.data_trancamento, COALESCE(g.dias_trancados, 0) AS dias_trancados
            FROM guias g
            JOIN pacientes p ON g.paciente_id = p.id
            JOIN usuarios u ON g.usuario_id = u.id
            JOIN especialidades e ON g.especialidade_id = e.id
            ORDER BY g.id DESC
        """, conn)

    if is_admin and not guias_df.empty:
        hoje_dt = date.today()
        pil_ativas = guias_df[((guias_df["convenio"] == "PILATES") | (guias_df["especialidade"].str.lower().str.contains("pilates", na=False))) & (guias_df["status"] == "Ativa") & (guias_df["data_vencimento"].notna())].copy()
        if not pil_ativas.empty:
            pil_ativas["dias_para_vencer"] = pil_ativas["data_vencimento"].apply(lambda d: (pd.to_datetime(d).date() - hoje_dt).days)
            alertas_pil = pil_ativas[pil_ativas["dias_para_vencer"] <= 20].sort_values("dias_para_vencer")
            if not alertas_pil.empty:
                top_w1, top_w2 = st.columns([4.5, 1.5])
                top_w1.warning(f"🔔 **Renovações Próximas — Pilates ({len(alertas_pil)} contrato(s) vencendo em até 20 dias)**")
                pdf_venc = gerar_pdf_renovacoes_pilates(alertas_pil)
                top_w2.download_button("📄 Baixar Lista (PDF)", data=pdf_venc, file_name=f"renovacoes_pilates_{date.today()}.pdf", mime="application/pdf", use_container_width=True)

                for _, al in alertas_pil.iterrows():
                    dias_r = int(al["dias_para_vencer"])
                    venc_fmt = pd.to_datetime(al["data_vencimento"]).strftime("%d/%m/%Y")
                    status_dias = f"🔴 **VENCIDO há {abs(dias_r)} dia(s)** ({venc_fmt})" if dias_r < 0 else (f"🟠 **VENCE HOJE** ({venc_fmt})" if dias_r == 0 else f"🟡 Vence em **{dias_r} dia(s)** ({venc_fmt})")
                    val_txt = f" | Valor: R$ {float(al['valor_pacote']):,.2f}" if pd.notna(al["valor_pacote"]) else ""
                    tel_pac = str(al["telefone"]).strip() if pd.notna(al["telefone"]) and str(al["telefone"]).strip() else "Não informado"

                    c_info, c_ren, c_enc = st.columns([4.5, 1.2, 1.2])
                    c_info.markdown(f"**{al['paciente']}** — *{al['codigo']}*<br>{status_dias} — Aulas: `{al['qtd_realizada']}/{al['qtd_autorizada']}`{val_txt} | Tel. Aluno: `{tel_pac}`", unsafe_allow_html=True)

                    if c_ren.button("🔄 Renovar", key=f"ren_pil_{al['id']}", use_container_width=True):
                        nova_ini = date.today()
                        meses_r = 6 if "Semestral" in str(al["codigo"]) else (3 if "Trimestral" in str(al["codigo"]) else 1)
                        nova_venc = (pd.Timestamp(nova_ini) + pd.DateOffset(months=meses_r)).date()
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE guias SET status = 'Concluída' WHERE id = :id"), {"id": int(al["id"])})
                            conn.execute(
                                text("INSERT INTO guias (paciente_id, usuario_id, especialidade_id, convenio, codigo, qtd_autorizada, valor_pacote, data_inicio, data_vencimento) VALUES (:p, :u, :e, 'PILATES', :cod, :qa, :vp, :di, :dv)"),
                                {"p": int(al["paciente_id"]), "u": int(al["usuario_id"]), "e": int(al["especialidade_id"]), "cod": al["codigo"], "qa": int(al["qtd_autorizada"]), "vp": float(al["valor_pacote"]) if pd.notna(al["valor_pacote"]) else None, "di": nova_ini, "dv": nova_venc}
                            )
                        st.session_state["msg_sucesso_guia"] = f"🔄 Plano de **{al['paciente']}** renovado até **{nova_venc.strftime('%d/%m/%Y')}**!"
                        st.rerun()

                    if c_enc.button("⏹️ Encerrar", key=f"enc_pil_{al['id']}", use_container_width=True):
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE guias SET status = 'Concluída' WHERE id = :id"), {"id": int(al["id"])})
                        st.session_state["msg_sucesso_guia"] = f"⏹️ Contrato de **{al['paciente']}** encerrado."
                        st.rerun()

    tab_guias, tab_cad, tab_cons = st.tabs(["📋 Guias & Histórico", "➕ Cadastrar Paciente", "🔍 Consultar Pacientes"])

    with tab_guias:
        with st.expander("➕ Abrir Nova Guia / Pacote de Sessões", expanded=True):
            if pac_df.empty:
                st.info("Cadastre um paciente na aba **➕ Cadastrar Paciente** antes de abrir uma guia.")
            else:
                c1, c2, c3 = st.columns(3)
                pac_sel = c1.selectbox("Paciente *", pac_df["nome"].tolist(), key="g_pac")
                prof_sel = c2.selectbox("Profissional Responsável *", usuarios_df["nome"].tolist(), key="g_prof")
                esp_sel = c3.selectbox("Especialidade *", esp_df["nome"].tolist(), key="g_esp")

                eh_pilates = "pilates" in esp_sel.lower()

                if eh_pilates:
                    c4, c5, c6 = st.columns([2.5, 1.3, 1.0])
                    with engine.connect() as conn:
                        tab_pil = pd.read_sql("SELECT plano, frequencia, forma_pagamento, valor_mensal FROM tabela_pilates ORDER BY plano, frequencia", conn)
                    if not tab_pil.empty:
                        ops_pil = [f"{r['plano']} | {r['frequencia']} ({r['forma_pagamento']}) - R$ {float(r['valor_mensal']):,.2f}" for _, r in tab_pil.iterrows()]
                    else:
                        cods_pil_df = valores_df[valores_df["convenio"] == "PILATES"]
                        ops_pil = [f"{r['codigo']} - R$ {float(r['valor']):,.2f}" for _, r in cods_pil_df.iterrows()]

                    conv_sel = "PILATES"
                    cod_pil_str = c4.selectbox("Plano / Modalidade Pilates *", ops_pil, key="g_cod_pil")
                    cod_sel = cod_pil_str.split(" - R$ ")[0].strip() if cod_pil_str else ""
                    num_guia = c5.text_input("Nº Contrato / Obs", key="g_num_pil")
                    qtd_sessoes = c6.number_input("Qtd. Aulas *", min_value=1, max_value=200, value=8, step=1, key="g_qtd_pil")

                    p1, p2, p3 = st.columns(3)
                    dt_inicio_g = p1.date_input("Data de Início *", value=date.today(), format="DD/MM/YYYY", key="g_di_pil")
                    meses_regra = 6 if "Semestral" in cod_sel else (3 if "Trimestral" in cod_sel else 1)
                    venc_sugerida = (pd.Timestamp(dt_inicio_g) + pd.DateOffset(months=meses_regra)).date()
                    dt_venc_g = p2.date_input("Data de Vencimento (Automática) *", value=venc_sugerida, format="DD/MM/YYYY", key=f"g_dv_pil_{cod_sel}_{dt_inicio_g}")

                    val_sug = 0.0
                    if cod_pil_str and " - R$ " in cod_pil_str:
                        try:
                            val_sug = float(cod_pil_str.split(" - R$ ")[1].replace(".", "").replace(",", "."))
                        except Exception:
                            val_sug = 0.0
                    valor_pacote_final = p3.number_input("Valor Total do Pacote (R$)", min_value=0.0, value=val_sug, step=10.0, format="%.2f", key=f"g_vp_{cod_sel}")
                else:
                    c4, c5, c6, c7 = st.columns([1.3, 2.2, 1.3, 1.0])
                    conv_opts = [c for c in sorted(valores_df["convenio"].unique().tolist()) if c != "PILATES"]
                    conv_sel = c4.selectbox("Convênio *", conv_opts, key="g_conv")
                    cods_filt = valores_df[valores_df["convenio"] == conv_sel]
                    ops_cod = [f"{r['codigo']} - {r['descricao']}" if r['descricao'] else r['codigo'] for _, r in cods_filt.iterrows()]
                    cods_multi = c5.multiselect("Código(s) * (selecione 1 ou mais)", ops_cod, default=[ops_cod[0]] if ops_cod else [], key="g_cod_multi")
                    cods_limpos = [c.split(" - ")[0].strip() for c in cods_multi]
                    cod_sel = " + ".join(cods_limpos)
                    num_guia = c6.text_input("Nº Guia / Senha", key="g_num")
                    qtd_sessoes = c7.number_input("Qtd. Sessões *", min_value=1, max_value=100, value=10, step=1, key="g_qtd")
                    valor_pacote_final = None
                    dt_inicio_g = None
                    dt_venc_g = None

                foto_guia = st.file_uploader("📎 Anexar ou Tirar Foto da Guia / Contrato (JPG, PNG ou PDF)", type=["jpg", "jpeg", "png", "pdf"], key="g_foto")

                if st.button("✅ Salvar e Vincular Guia ao Profissional", type="primary"):
                    if not cod_sel:
                        st.warning("Selecione pelo menos um código para a guia.")
                        st.stop()

                    url_arq = upload_guia_storage(foto_guia, pac_sel)
                    pid = int(pac_df[pac_df["nome"] == pac_sel]["id"].iloc[0])
                    uid = int(usuarios_df[usuarios_df["nome"] == prof_sel]["id"].iloc[0])
                    eid = int(esp_df[esp_df["nome"] == esp_sel]["id"].iloc[0])

                    with engine.begin() as conn:
                        conn.execute(
                            text("INSERT INTO guias (paciente_id, usuario_id, especialidade_id, convenio, codigo, numero_guia, qtd_autorizada, valor_pacote, data_inicio, data_vencimento, arquivo_url) VALUES (:p, :u, :e, :c, :cod, :ng, :qa, :vp, :di, :dv, :url)"),
                            {"p": pid, "u": uid, "e": eid, "c": conv_sel, "cod": cod_sel, "ng": num_guia.strip(), "qa": int(qtd_sessoes), "vp": valor_pacote_final, "di": dt_inicio_g, "dv": dt_venc_g, "url": url_arq}
                        )
                    st.session_state["msg_sucesso_guia"] = f"Guia de **{pac_sel}** ({cod_sel}) vinculada a **{prof_sel}** com sucesso!"
                    st.rerun()
        st.markdown("#### 📂 Guias Cadastradas & Detalhes do Atendimento")
        if guias_df.empty:
            st.info("Nenhuma guia cadastrada ainda.")
        else:
            df_show = guias_df.copy()
            df_show["Sessões"] = df_show["qtd_realizada"].astype(str) + " / " + df_show["qtd_autorizada"].astype(str)
            df_show["Início"] = df_show["data_inicio"].apply(lambda d: pd.to_datetime(d).strftime("%d/%m/%Y") if pd.notna(d) else "-")
            df_show["Vencimento"] = df_show["data_vencimento"].apply(lambda d: pd.to_datetime(d).strftime("%d/%m/%Y") if pd.notna(d) else "-")
            cols_tabela = df_show[["id", "status", "paciente", "profissional", "especialidade", "convenio", "codigo", "numero_guia", "Sessões", "Início", "Vencimento"]]
            cols_tabela.columns = ["ID", "Status", "Paciente", "Profissional", "Especialidade", "Convênio", "Código", "Nº Guia", "Sessões", "Início", "Vencimento"]
            st.dataframe(cols_tabela, use_container_width=True, hide_index=True)

            st.markdown("#### 🔎 Abrir Histórico e Gerenciar Guia")
            ops_hist = [f"#{r['id']} - {r['paciente']} ({r['profissional']} | {r['status']} | {r['qtd_realizada']}/{r['qtd_autorizada']} sessões)" for _, r in guias_df.iterrows()]
            sel_hist = st.selectbox("Selecione a guia para inspecionar:", ops_hist, key="sel_insp_guia")
            gid_insp = int(sel_hist.split(" - ")[0].replace("#", ""))
            g_row = guias_df[guias_df["id"] == gid_insp].iloc[0]

            if pd.notna(g_row["arquivo_url"]) and str(g_row["arquivo_url"]).strip():
                st.link_button("📄 Abrir Arquivo / Foto da Guia Anexada", g_row["arquivo_url"])

            if is_admin and (g_row["convenio"] == "PILATES" or "pilates" in str(g_row["especialidade"]).lower()) and g_row["status"] in ("Ativa", "Trancada"):
                st.markdown("##### ⏸️ Trancamento de Matrícula (Viagem / Enfermidade)")
                if g_row["status"] == "Ativa":
                    tc1, tc2 = st.columns([1.5, 2.5])
                    dias_trancar = tc1.number_input("Tempo de trancamento (dias)", min_value=1, max_value=180, value=30, step=1, key=f"dias_tr_{gid_insp}")
                    if tc2.button(f"⏸️ Trancar Matrícula por {dias_trancar} dia(s)", key=f"btn_tr_{gid_insp}"):
                        venc_atual = pd.to_datetime(g_row["data_vencimento"]).date() if pd.notna(g_row["data_vencimento"]) else date.today()
                        novo_venc = (pd.Timestamp(venc_atual) + pd.Timedelta(days=int(dias_trancar))).date()
                        with engine.begin() as conn:
                            conn.execute(
                                text("UPDATE guias SET status = 'Trancada', data_trancamento = :dt, dias_trancados = :dias, data_vencimento = :nv WHERE id = :id"),
                                {"dt": date.today(), "dias": int(dias_trancar), "nv": novo_venc, "id": gid_insp}
                            )
                        st.session_state["msg_sucesso_guia"] = f"⏸️ Matrícula de **{g_row['paciente']}** trancada por **{dias_trancar} dia(s)**! Novo vencimento ajustado para **{novo_venc.strftime('%d/%m/%Y')}**."
                        st.rerun()
                else:
                    dt_tr_fmt = pd.to_datetime(g_row["data_trancamento"]).strftime("%d/%m/%Y") if pd.notna(g_row["data_trancamento"]) else "-"
                    venc_fmt = pd.to_datetime(g_row["data_vencimento"]).strftime("%d/%m/%Y") if pd.notna(g_row["data_vencimento"]) else "-"
                    st.warning(f"⏸️ Matrícula **TRANCADA** desde **{dt_tr_fmt}** ({int(g_row['dias_trancados'])} dia(s) programado(s) — vencimento atual em **{venc_fmt}**).")
                    if st.button("▶️ Destrancar / Retomar Matrícula Agora", type="primary", key=f"btn_destr_{gid_insp}"):
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE guias SET status = 'Ativa', data_trancamento = NULL WHERE id = :id"), {"id": gid_insp})
                        st.session_state["msg_sucesso_guia"] = f"▶️ Matrícula de **{g_row['paciente']}** destrancada e ativa novamente!"
                        st.rerun()

            with engine.connect() as conn:
                at_guia = pd.read_sql(text('SELECT a.data_atendimento AS "Data", u.nome AS "Profissional", a.codigo AS "Código", COALESCE(a.status_conferencia, \'Aprovado\') AS "Status" FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id WHERE a.guia_id = :gid ORDER BY a.data_atendimento DESC'), conn, params={"gid": gid_insp})
            if at_guia.empty:
                st.caption("Nenhuma sessão realizada nesta guia até o momento.")
            else:
                at_guia["Data"] = pd.to_datetime(at_guia["Data"]).dt.strftime("%d/%m/%Y")
                st.dataframe(at_guia, use_container_width=True, hide_index=True)

    with tab_cad:
        with st.form("form_cad_paciente"):
            nome_p = st.text_input("Nome Completo do Paciente *")
            cp1, cp2, cp3 = st.columns(3)
            cpf_p = cp1.text_input("CPF")
            tel_p = cp2.text_input("WhatsApp / Telefone")
            conv_p = cp3.selectbox("Convênio Principal", [""] + sorted(valores_df["convenio"].unique().tolist()))
            if st.form_submit_button("💾 Salvar Paciente", type="primary"):
                if not nome_p.strip():
                    st.warning("Informe o nome do paciente.")
                else:
                    with engine.begin() as conn:
                        conn.execute(text("INSERT INTO pacientes (nome, cpf, telefone, convenio_padrao) VALUES (:n, :c, :t, :cv)"), {"n": nome_p.strip().upper(), "c": cpf_p.strip(), "t": tel_p.strip(), "cv": conv_p})
                    st.success(f"Paciente **{nome_p.strip().upper()}** cadastrado!")
                    st.rerun()

    with tab_cons:
        if pac_df.empty:
            st.info("Nenhum paciente cadastrado.")
        else:
            busca = st.text_input("Buscar paciente por nome:")
            df_p_view = pac_df[pac_df["nome"].str.contains(busca.upper(), na=False)] if busca else pac_df
            st.dataframe(df_p_view, use_container_width=True, hide_index=True)


