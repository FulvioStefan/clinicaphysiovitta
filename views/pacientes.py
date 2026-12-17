import re
from datetime import date, datetime
import pandas as pd
import requests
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

def upload_guia_storage(arquivo, paciente_nome):
    if arquivo is None:
        return None
    if "SUPABASE_KEY" not in st.secrets:
        st.warning("Chave SUPABASE_KEY não configurada nos Secrets.")
        return None
    try:
        supa_key = st.secrets["SUPABASE_KEY"].strip()
        ext = arquivo.name.split(".")[-1].lower()
        safe_name = re.sub(r"[^a-zA-Z0-9]", "_", paciente_nome)[:25]
        file_path = f"{safe_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
        endpoint = f"{SUPABASE_URL}/storage/v1/object/guias/{file_path}"
        headers = {"Authorization": f"Bearer {supa_key}", "apikey": supa_key, "Content-Type": arquivo.type or "application/octet-stream", "x-upsert": "true"}
        resp = requests.post(endpoint, headers=headers, data=arquivo.getvalue(), timeout=15)
        if resp.status_code in (200, 201):
            return f"{SUPABASE_URL}/storage/v1/object/public/guias/{file_path}"
        st.warning(f"Erro Storage ({resp.status_code}): {resp.text}")
    except Exception as e:
        st.warning(f"Falha ao enviar arquivo da guia: {e}")
    return None
def render_pacientes(engine, is_admin):
    st.subheader("🧑‍🤝‍🧑 Pacientes & Controle de Guias")
    if "msg_sucesso_guia" in st.session_state:
        st.success(st.session_state.pop("msg_sucesso_guia"))

    with engine.connect() as conn:
        pacs_df = pd.read_sql("SELECT id, nome, cpf, telefone, data_nascimento, convenio_padrao, ativo FROM pacientes ORDER BY nome", conn)
        users_df = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
        esps_df = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)
        vals_df = pd.read_sql("SELECT convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        pil_df = pd.read_sql("SELECT * FROM tabela_pilates ORDER BY forma_pagamento DESC, faixa_etaria DESC, periodo, frequencia", conn)
        alertas_pil = pd.read_sql("""
            SELECT g.id, g.paciente_id, g.usuario_id, g.especialidade_id, p.nome AS paciente, p.telefone,
                   u.nome AS profissional, g.codigo, g.qtd_realizada, g.qtd_autorizada, g.valor_pacote, g.data_vencimento
            FROM guias g
            JOIN pacientes p ON g.paciente_id = p.id
            JOIN usuarios u ON g.usuario_id = u.id
            WHERE g.status = 'Ativa' AND g.convenio = 'PILATES'
              AND g.data_vencimento IS NOT NULL
              AND g.data_vencimento <= (CURRENT_DATE + INTERVAL '20 days')
            ORDER BY g.data_vencimento ASC
        """, conn)

    if is_admin and not alertas_pil.empty:
        with st.container(border=True):
            top_w1, top_w2 = st.columns([4.5, 1.5])
            top_w1.warning(f"🔔 **Renovações Próximas — Pilates ({len(alertas_pil)} contrato(s) vencendo em até 20 dias)**")
            pdf_venc = gerar_pdf_renovacoes_pilates(alertas_pil)
            top_w2.download_button("📄 Baixar Lista (PDF)", data=pdf_venc, file_name=f"renovacoes_pilates_{date.today()}.pdf", mime="application/pdf", use_container_width=True)

            hoje_dt = date.today()
            for _, al in alertas_pil.iterrows():
                venc_dt = pd.to_datetime(al["data_vencimento"]).date()
                dias_rest = (venc_dt - hoje_dt).days
                status_dias = f"Vence hoje ({venc_dt.strftime('%d/%m/%Y')})" if dias_rest == 0 else (f"Vencido há {abs(dias_rest)} dia(s) ({venc_dt.strftime('%d/%m/%Y')})" if dias_rest < 0 else f"Vence em **{venc_dt.strftime('%d/%m/%Y')}** (faltam **{dias_rest} dias**)")
                val_txt = f" | Valor: **R$ {float(al['valor_pacote']):,.2f}**" if pd.notna(al["valor_pacote"]) else ""
                tel_pac = str(al["telefone"]).strip() if pd.notna(al["telefone"]) and str(al["telefone"]).strip() else "Não cadastrado"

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

    lista_convs = ["PARTICULAR"] + [c for c in sorted(vals_df["convenio"].unique().tolist()) if c != "PARTICULAR"]
    tab_guias, tab_cad_pac, tab_lista_pac = st.tabs(["📋 Guias & Histórico", "➕ Cadastrar Paciente", "🔍 Consultar Pacientes"])
    with tab_guias:
        with st.expander("➕ Abrir Nova Guia / Pacote de Sessões", expanded=True):
            if pacs_df[pacs_df["ativo"] == 1].empty:
                st.info("Cadastre primeiro um paciente na aba **➕ Cadastrar Paciente** ao lado para abrir uma guia.")
            else:
                pacs_ativos = pacs_df[pacs_df["ativo"] == 1]
                c1, c2, c3 = st.columns([2, 1.5, 1.5])
                pac_sel = c1.selectbox("Paciente *", pacs_ativos["nome"], key="g_pac")
                pac_row = pacs_ativos[pacs_ativos["nome"] == pac_sel].iloc[0]
                prof_sel = c2.selectbox("Profissional Responsável *", users_df["nome"], key="g_prof")
                esp_sel = c3.selectbox("Especialidade *", esps_df["nome"], key="g_esp")
                eh_pilates = esp_sel.strip().upper() == "PILATES"

                dt_inicio_g = None
                dt_venc_g = None

                if eh_pilates and not pil_df.empty:
                    p1, p2, p3, p4 = st.columns([1.2, 1.3, 1.1, 1.2])
                    faixa_sel = p1.selectbox("Faixa Etária *", pil_df["faixa_etaria"].unique(), key="g_pil_faixa")
                    pag_sel = p2.selectbox("Pagamento *", pil_df["forma_pagamento"].unique(), key="g_pil_pag")
                    per_sel = p3.selectbox("Plano / Período *", ["Mensal", "Trimestral", "Semestral"], key="g_pil_per")
                    freq_sel = p4.selectbox("Frequência *", ["1x por semana", "2x por semana", "3x por semana"], key="g_pil_freq")

                    match_pil = pil_df[(pil_df["faixa_etaria"] == faixa_sel) & (pil_df["forma_pagamento"] == pag_sel) & (pil_df["periodo"] == per_sel) & (pil_df["frequencia"] == freq_sel)]
                    val_mensal_tab = float(match_pil.iloc[0]["valor"]) if not match_pil.empty else 0.0
                    aulas_mes_tab = int(match_pil.iloc[0]["aulas_mes"]) if not match_pil.empty else 8

                    mult_meses = 6 if per_sel == "Semestral" else (3 if per_sel == "Trimestral" else 1)
                    val_sugerido = round(val_mensal_tab * mult_meses, 2)
                    aulas_sugeridas = aulas_mes_tab * mult_meses

                    d1_p, d2_p = st.columns(2)
                    dt_inicio_g = d1_p.date_input("Data de Início do Plano *", value=date.today(), format="DD/MM/YYYY", key="g_pil_di")
                    venc_calc = (pd.Timestamp(dt_inicio_g) + pd.DateOffset(months=mult_meses)).date()
                    dt_venc_g = d2_p.date_input("Data de Vencimento (Automática) *", value=venc_calc, format="DD/MM/YYYY", key=f"g_pil_dv_{per_sel}_{dt_inicio_g}")

                    if is_admin:
                        v1, v2, v3 = st.columns(3)
                        valor_pacote_final = v1.number_input("Valor do Plano (R$) *", min_value=0.0, value=val_sugerido, step=10.0, format="%.2f", key=f"g_pil_val_{faixa_sel}_{pag_sel}_{per_sel}_{freq_sel}")
                        qtd_sessoes = v2.number_input("Total de Aulas no Período *", min_value=1, max_value=200, value=aulas_sugeridas, step=1, key=f"g_qtd_pil_{per_sel}_{freq_sel}")
                        num_guia = v3.text_input("Observação / Contrato (opcional)", key="g_num_pil")
                    else:
                        v1, v2 = st.columns(2)
                        valor_pacote_final = val_sugerido
                        qtd_sessoes = v1.number_input("Total de Aulas no Período *", min_value=1, max_value=200, value=aulas_sugeridas, step=1, key=f"g_qtd_pil_{per_sel}_{freq_sel}")
                        num_guia = v2.text_input("Observação / Contrato (opcional)", key="g_num_pil")

                    conv_sel = "PILATES"
                    cod_sel = f"{per_sel} | {freq_sel} ({pag_sel})"
                else:
                    c4, c5, c6, c7 = st.columns([1.2, 1.8, 1, 0.8])
                    convs_disp = sorted(vals_df["convenio"].unique().tolist())
                    idx_c = convs_disp.index(pac_row["convenio_padrao"]) if pac_row["convenio_padrao"] in convs_disp else 0
                    conv_sel = c4.selectbox("Convênio *", convs_disp, index=idx_c, key="g_conv")
                    cods_filt = vals_df[vals_df["convenio"] == conv_sel]
                    ops_cod = [f"{r['codigo']} - {r['descricao']}" if r['descricao'] else r['codigo'] for _, r in cods_filt.iterrows()]
                    cods_multi = c5.multiselect("Código(s) * (selecione 1 ou mais)", ops_cod, default=[ops_cod[0]] if ops_cod else [], key="g_cod_multi")
                    cods_limpos = [c.split(" - ")[0].strip() for c in cods_multi]
                    cod_sel = " + ".join(cods_limpos)
                    num_guia = c6.text_input("Nº Guia / Senha", key="g_num")
                    qtd_sessoes = c7.number_input("Qtd. Sessões *", min_value=1, max_value=100, value=10, step=1, key="g_qtd")
                    valor_pacote_final = None

                foto_guia = st.file_uploader("📎 Anexar ou Tirar Foto da Guia / Contrato (JPG, PNG ou PDF)", type=["png", "jpg", "jpeg", "pdf"], key="g_foto")

                if st.button("✅ Salvar e Vincular Guia ao Profissional", type="primary"):
                    if not cod_sel:
                        st.warning("Selecione pelo menos um código para a guia.")
                        st.stop()

                    url_arq = upload_guia_storage(foto_guia, pac_sel)
                    pid = int(pac_row["id"])
                    uid = int(users_df[users_df["nome"] == prof_sel]["id"].iloc[0])
                    eid = int(esps_df[esps_df["nome"] == esp_sel]["id"].iloc[0])
                    with engine.begin() as conn:
                        conn.execute(text("INSERT INTO guias (paciente_id, usuario_id, especialidade_id, convenio, codigo, numero_guia, qtd_autorizada, arquivo_url, valor_pacote, data_inicio, data_vencimento) VALUES (:p, :u, :e, :c, :cod, :ng, :qa, :url, :vp, :di, :dv)"), {"p": pid, "u": uid, "e": eid, "c": conv_sel, "cod": cod_sel, "ng": num_guia.strip() or None, "qa": int(qtd_sessoes), "url": url_arq, "vp": valor_pacote_final, "di": dt_inicio_g, "dv": dt_venc_g})
                    st.session_state["msg_sucesso_guia"] = f"✅ Guia/Plano de **{qtd_sessoes} sessões** criado com sucesso para **{pac_sel}** com **{prof_sel}**!"
                    st.toast("Guia salva com sucesso!", icon="✅")
                    st.rerun()
        st.divider()
        st.markdown("#### 📂 Guias Cadastradas & Detalhes do Atendimento")
        with engine.connect() as conn:
            guias_df = pd.read_sql("SELECT g.id, p.nome AS paciente, u.nome AS profissional, e.nome AS especialidade, g.convenio, g.codigo, g.numero_guia, g.qtd_realizada, g.qtd_autorizada, g.arquivo_url, g.status, g.data_inicio, g.data_vencimento, g.data_trancamento, COALESCE(g.dias_trancados, 0) AS dias_trancados FROM guias g JOIN pacientes p ON g.paciente_id = p.id JOIN usuarios u ON g.usuario_id = u.id JOIN especialidades e ON g.especialidade_id = e.id ORDER BY g.status ASC, g.id DESC", conn)

        if guias_df.empty:
            st.info("Nenhuma guia cadastrada ainda.")
        else:
            df_show = guias_df[["id", "status", "paciente", "profissional", "especialidade", "convenio", "numero_guia", "qtd_realizada", "qtd_autorizada", "data_inicio", "data_vencimento"]].copy()
            df_show["Sessões"] = df_show["qtd_realizada"].astype(str) + " / " + df_show["qtd_autorizada"].astype(str)
            df_show["Início"] = pd.to_datetime(df_show["data_inicio"], errors="coerce").dt.date
            df_show["Vencimento"] = pd.to_datetime(df_show["data_vencimento"], errors="coerce").dt.date
            df_show = df_show[["id", "status", "paciente", "profissional", "especialidade", "convenio", "numero_guia", "Sessões", "Início", "Vencimento"]]
            df_show.columns = ["ID", "Status", "Paciente", "Profissional", "Especialidade", "Convênio", "Nº Guia", "Sessões", "Início", "Vencimento"]

            if is_admin:
                ed_guias = st.data_editor(
                    df_show,
                    column_config={
                        "ID": st.column_config.NumberColumn("ID", disabled=True),
                        "Status": st.column_config.TextColumn("Status", disabled=True),
                        "Paciente": st.column_config.TextColumn("Paciente", disabled=True),
                        "Profissional": st.column_config.TextColumn("Profissional", disabled=True),
                        "Especialidade": st.column_config.TextColumn("Especialidade", disabled=True),
                        "Convênio": st.column_config.TextColumn("Convênio", disabled=True),
                        "Nº Guia": st.column_config.TextColumn("Nº Guia"),
                        "Sessões": st.column_config.TextColumn("Sessões", disabled=True),
                        "Início": st.column_config.DateColumn("Início", format="DD/MM/YYYY"),
                        "Vencimento": st.column_config.DateColumn("Vencimento", format="DD/MM/YYYY"),
                    },
                    use_container_width=True,
                    hide_index=True,
                    key="ed_tabela_guias"
                )
                if st.button("💾 Salvar Alterações nas Datas / Guias", type="primary"):
                    with engine.begin() as conn:
                        for _, r in ed_guias.iterrows():
                            di_val = r["Início"] if pd.notna(r["Início"]) else None
                            dv_val = r["Vencimento"] if pd.notna(r["Vencimento"]) else None
                            ng_val = str(r["Nº Guia"]).strip() if pd.notna(r["Nº Guia"]) and str(r["Nº Guia"]).strip() not in ("", "None") else None
                            conn.execute(
                                text("UPDATE guias SET data_inicio = :di, data_vencimento = :dv, numero_guia = :ng WHERE id = :id"),
                                {"di": di_val, "dv": dv_val, "ng": ng_val, "id": int(r["ID"])}
                            )
                    st.session_state["msg_sucesso_guia"] = "✅ Datas e dados das guias atualizados com sucesso!"
                    st.rerun()
            else:
                df_show["Início"] = df_show["Início"].apply(lambda d: d.strftime("%d/%m/%Y") if pd.notna(d) else "-")
                df_show["Vencimento"] = df_show["Vencimento"].apply(lambda d: d.strftime("%d/%m/%Y") if pd.notna(d) else "-")
                st.dataframe(df_show, use_container_width=True, hide_index=True)


            st.markdown("##### 🔎 Abrir Histórico e Foto de uma Guia")
            opcoes_g = [f"#{r['id']} - {r['paciente']} ({r['profissional']} | {r['status']} | {r['qtd_realizada']}/{r['qtd_autorizada']} sessões)" for _, r in guias_df.iterrows()]
            g_escolhida = st.selectbox("Selecione a guia para inspecionar:", opcoes_g, key="sel_det_guia")
            gid = int(g_escolhida.split(" - ")[0].replace("#", ""))
            g_info = guias_df[guias_df["id"] == gid].iloc[0]

            d1, d2, d3 = st.columns(3)
            d1.metric("Sessões Realizadas", f"{g_info['qtd_realizada']} de {g_info['qtd_autorizada']}")
            d2.metric("Sessões Restantes", max(0, int(g_info['qtd_autorizada']) - int(g_info['qtd_realizada'])))
            d3.metric("Status da Guia", g_info["status"])

            if is_admin and (g_info["convenio"] == "PILATES" or str(g_info["especialidade"]).strip().upper() == "PILATES") and g_info["status"] in ("Ativa", "Trancada"):
                st.markdown("###### ⏸️ Trancamento de Matrícula (Viagem / Enfermidade — exclusivo Pilates)")
                if g_info["status"] == "Ativa":
                    with st.form(key=f"form_tr_{gid}"):
                        tc1, tc2 = st.columns([1.5, 2.5])
                        dias_tr = tc1.number_input("Tempo de trancamento (dias)", min_value=1, max_value=180, value=30, step=1)
                        if tc2.form_submit_button("⏸️ Confirmar Trancamento de Matrícula"):
                            venc_atual = pd.to_datetime(g_info["data_vencimento"]).date() if pd.notna(g_info["data_vencimento"]) else date.today()
                            novo_venc = (pd.Timestamp(venc_atual) + pd.Timedelta(days=int(dias_tr))).date()
                            with engine.begin() as conn:
                                conn.execute(text("UPDATE guias SET status = 'Trancada', data_trancamento = :dt, dias_trancados = :dias, data_vencimento = :nv WHERE id = :id"), {"dt": date.today(), "dias": int(dias_tr), "nv": novo_venc, "id": gid})
                            st.session_state["msg_sucesso_guia"] = f"⏸️ Matrícula de **{g_info['paciente']}** trancada por **{dias_tr} dia(s)**! Novo vencimento: **{novo_venc.strftime('%d/%m/%Y')}**."
                            st.rerun()

                else:
                    dt_tr_fmt = pd.to_datetime(g_info["data_trancamento"]).strftime("%d/%m/%Y") if pd.notna(g_info["data_trancamento"]) else "-"
                    venc_fmt = pd.to_datetime(g_info["data_vencimento"]).strftime("%d/%m/%Y") if pd.notna(g_info["data_vencimento"]) else "-"
                    st.warning(f"⏸️ Matrícula **TRANCADA** desde **{dt_tr_fmt}** ({int(g_info['dias_trancados'])} dia(s) programado(s) — vencimento atual em **{venc_fmt}**).")
                    if st.button("▶️ Destrancar / Retomar Matrícula Agora", type="primary", key=f"btn_destr_{gid}"):
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE guias SET status = 'Ativa', data_trancamento = NULL WHERE id = :id"), {"id": gid})
                        st.session_state["msg_sucesso_guia"] = f"▶️ Matrícula de **{g_info['paciente']}** destrancada e ativa novamente!"
                        st.rerun()

            if pd.notna(g_info["arquivo_url"]) and str(g_info["arquivo_url"]).strip():
                st.link_button("📄 Abrir / Visualizar Guia Anexada", g_info["arquivo_url"], type="primary")
                if not str(g_info["arquivo_url"]).lower().endswith(".pdf"):
                    with st.expander("🖼️ Pré-visualizar Foto da Guia na Tela"):
                        st.image(g_info["arquivo_url"], width=450)
            else:
                st.caption("Nenhuma foto/PDF anexada nesta guia.")
                novo_arq = st.file_uploader("Anexar foto/PDF agora (opcional)", type=["png", "jpg", "jpeg", "pdf"], key=f"up_extra_{gid}")
                if novo_arq and st.button("💾 Salvar Anexo na Guia"):
                    u_nova = upload_guia_storage(novo_arq, g_info["paciente"])
                    if u_nova:
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE guias SET arquivo_url = :u WHERE id = :id"), {"u": u_nova, "id": gid})
                        st.session_state["msg_sucesso_guia"] = "Guia anexada com sucesso!"
                        st.rerun()

            with engine.connect() as conn:
                hist_g = pd.read_sql(text('SELECT a.data_atendimento AS "Data", u.nome AS "Profissional", a.convenio AS "Convênio", a.codigo AS "Código" FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id WHERE a.guia_id = :gid ORDER BY a.data_atendimento ASC, a.id ASC'), conn, params={"gid": gid})
            if not hist_g.empty:
                hist_g.insert(0, "Sessão", [f"{i+1}ª de {g_info['qtd_autorizada']}" for i in range(len(hist_g))])
                hist_g["Data"] = pd.to_datetime(hist_g["Data"]).dt.strftime("%d/%m/%Y")
                st.dataframe(hist_g, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhuma sessão realizada nesta guia ainda.")

            if is_admin:
                with st.expander("🗑️ Excluir esta Guia"):
                    st.warning(f"Atenção: isso removerá permanentemente a guia **#{gid} - {g_info['paciente']}**.")
                    if st.button(f"Confirmar Exclusão da Guia #{gid}", type="primary", key=f"del_guia_{gid}"):
                        with engine.begin() as conn:
                            conn.execute(text("DELETE FROM atendimentos WHERE guia_id = :gid"), {"gid": gid})
                            conn.execute(text("DELETE FROM guias WHERE id = :gid"), {"gid": gid})
                        st.session_state["msg_sucesso_guia"] = f"🗑️ Guia **#{gid}** excluída com sucesso!"
                        st.rerun()

    with tab_cad_pac:
        st.markdown("#### Cadastrar Novo Paciente")
        with st.form("form_novo_paciente", clear_on_submit=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            nome = c1.text_input("Nome Completo do Paciente *")
            cpf = c2.text_input("CPF (opcional)")
            telefone = c3.text_input("Telefone / WhatsApp")
            c4, c5 = st.columns(2)
            dt_nasc = c4.date_input("Data de Nascimento (opcional)", value=None, min_value=date(1920, 1, 1), max_value=date.today(), format="DD/MM/YYYY")
            conv_padrao = c5.selectbox("Convênio Padrão", lista_convs)
            if st.form_submit_button("✅ Salvar Paciente", type="primary"):
                if not nome.strip():
                    st.error("Por favor, informe o nome completo do paciente.")
                else:
                    try:
                        with engine.begin() as conn:
                            conn.execute(text("INSERT INTO pacientes (nome, cpf, telefone, data_nascimento, convenio_padrao) VALUES (:n, :cpf, :tel, :dn, :conv)"), {"n": nome.strip().upper(), "cpf": cpf.strip() or None, "tel": telefone.strip() or None, "dn": dt_nasc, "conv": conv_padrao})
                        st.session_state["msg_sucesso_guia"] = f"✅ Paciente **{nome.strip().upper()}** cadastrado com sucesso!"
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao salvar paciente: {e}")

    with tab_lista_pac:
        st.markdown("#### Pacientes Cadastrados")
        busca = st.text_input("🔍 Buscar paciente por nome", placeholder="Digite parte do nome...")
        df_f = pacs_df[pacs_df["nome"].str.contains(busca.strip().upper(), na=False)] if busca.strip() else pacs_df
        if df_f.empty:
            st.info("Nenhum paciente encontrado.")
        elif is_admin:
            ed_pac = st.data_editor(df_f, column_config={"id": st.column_config.NumberColumn("ID", disabled=True), "nome": st.column_config.TextColumn("Nome Completo", required=True), "cpf": st.column_config.TextColumn("CPF"), "telefone": st.column_config.TextColumn("Telefone / WhatsApp"), "data_nascimento": st.column_config.DateColumn("Nascimento", format="DD/MM/YYYY"), "convenio_padrao": st.column_config.SelectboxColumn("Convênio Padrão", options=lista_convs), "ativo": st.column_config.CheckboxColumn("Ativo", default=True)}, use_container_width=True, hide_index=True, key="ed_pacientes")
            if st.button("💾 Salvar Alterações nos Pacientes", type="primary"):
                with engine.begin() as conn:
                    for _, r in ed_pac.iterrows():
                        conn.execute(text("UPDATE pacientes SET nome = :n, cpf = :cpf, telefone = :tel, data_nascimento = :dn, convenio_padrao = :conv, ativo = :at WHERE id = :id"), {"n": str(r["nome"]).strip().upper(), "cpf": str(r["cpf"]).strip() if pd.notna(r["cpf"]) and str(r["cpf"]).strip() else None, "tel": str(r["telefone"]).strip() if pd.notna(r["telefone"]) and str(r["telefone"]).strip() else None, "dn": r["data_nascimento"] if pd.notna(r["data_nascimento"]) else None, "conv": r["convenio_padrao"], "at": 1 if r["ativo"] else 0, "id": int(r["id"])})
                st.session_state["msg_sucesso_guia"] = "Cadastro de pacientes atualizado!"
                st.rerun()
        else:
            df_v = df_f[df_f["ativo"] == 1][["nome", "telefone", "convenio_padrao"]].copy()
            df_v.columns = ["Nome Completo", "Telefone / WhatsApp", "Convênio Padrão"]
            st.dataframe(df_v, use_container_width=True, hide_index=True)
   
