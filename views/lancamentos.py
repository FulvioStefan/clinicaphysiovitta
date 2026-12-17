from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import text

def render_lancamentos(engine, user, is_admin):
    st.subheader("📝 Registro de Atendimento")

    with engine.connect() as conn:
        usuarios_df = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
        valores_df = pd.read_sql("SELECT convenio, codigo, descricao, valor FROM tabela_valores", conn)
        guias_ativas = pd.read_sql("""
            SELECT g.id, g.paciente_id, p.nome AS paciente, g.usuario_id, u.nome AS prof_titular,
                   g.especialidade_id, e.nome AS especialidade, g.convenio, g.codigo,
                   g.numero_guia, g.qtd_realizada, g.qtd_autorizada, g.arquivo_url, g.valor_pacote, g.data_vencimento

            FROM guias g
            JOIN pacientes p ON g.paciente_id = p.id
            JOIN usuarios u ON g.usuario_id = u.id
            JOIN especialidades e ON g.especialidade_id = e.id
            WHERE g.status = 'Ativa'
            ORDER BY p.nome ASC, g.id ASC
        """, conn)

    col1, col2 = st.columns(2)
    prof_id = None
    if is_admin:
        opcoes_prof = ["TODOS OS PROFISSIONAIS"] + usuarios_df["nome"].tolist()
        prof_nome = col1.selectbox("Profissional que atendeu hoje", opcoes_prof, key="lanc_prof")
        if prof_nome != "TODOS OS PROFISSIONAIS":
            prof_id = int(usuarios_df[usuarios_df["nome"] == prof_nome]["id"].iloc[0])
    else:
        col1.text_input("Profissional", value=user["nome"], disabled=True)
        prof_id = user["id"]

    data_atend = col2.date_input("Data do Atendimento", value=date.today(), format="DD/MM/YYYY")

    if guias_ativas.empty:
        st.info("Nenhuma guia ativa cadastrada no momento. Cadastre uma guia na tela **🧑‍🤝‍🧑 Pacientes & Guias** para iniciar os lançamentos.")
    else:
        mostrar_todos = st.checkbox("Mostrar também pacientes de outros profissionais (cobertura / substituição)", value=False)
        guias_filtradas = guias_ativas if (mostrar_todos or prof_id is None) else guias_ativas[guias_ativas["usuario_id"] == prof_id]

        if guias_filtradas.empty:
            st.warning("Não há pacientes com guias ativas vinculadas a este profissional no momento. Marque a caixa acima para ver pacientes de outros colegas.")
        else:
            opcoes_guia = [f"#{r['id']} | {r['paciente']} — {r['especialidade']} ({r['convenio']} | {r['qtd_realizada']}/{r['qtd_autorizada']} sessões)" for _, r in guias_filtradas.iterrows()]
            sel_str = st.selectbox("Selecione o Paciente / Guia Ativa *", opcoes_guia, key="lanc_guia_sel")
            gid = int(sel_str.split(" | ")[0].replace("#", ""))
            g = guias_filtradas[guias_filtradas["id"] == gid].iloc[0]

            proxima_sessao = int(g["qtd_realizada"]) + 1
            faltam = max(0, int(g["qtd_autorizada"]) - proxima_sessao)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Sessão Atual", f"{proxima_sessao}ª de {g['qtd_autorizada']}")
            m2.metric("Faltarão Após Hoje", f"{faltam} sessões")
            m3.metric("Convênio / Código", f"{g['convenio']} ({g['codigo']})")
            m4.metric("Profissional Titular", g["prof_titular"])
            lista_cods_view = [c.strip() for c in str(g["codigo"]).split("+") if c.strip()]
            opcoes_proc_dia = []
            for cod_item in lista_cods_view:
                desc_m = valores_df[(valores_df["convenio"] == g["convenio"]) & (valores_df["codigo"] == cod_item)]
                desc_txt = desc_m.iloc[0]["descricao"] if not desc_m.empty else ""
                opcoes_proc_dia.append(f"{cod_item} — {desc_txt}" if desc_txt else cod_item)

            if len(opcoes_proc_dia) > 1:
                procs_escolhidos = st.multiselect(
                    "🩺 Selecione o(s) Código(s) Executado(s) Neste Atendimento *",
                    opcoes_proc_dia,
                    default=opcoes_proc_dia,
                    key=f"procs_dia_{gid}"
                )
                cods_executados = [p.split(" — ")[0].strip() for p in procs_escolhidos]
            else:
                st.info(f"🩺 **Procedimento Autorizado:** **{opcoes_proc_dia[0]}**")
                cods_executados = lista_cods_view

            if pd.notna(g["arquivo_url"]) and str(g["arquivo_url"]).strip():
                st.link_button("📄 Ver Guia Anexada", g["arquivo_url"])

            if prof_id is None:
                st.info("👆 Selecione um profissional específico na lista acima para habilitar o registro da sessão.")
            elif st.button("✅ Registrar Sessão Realizada", type="primary"):
                if not cods_executados:
                    st.warning("Selecione pelo menos um código executado neste atendimento.")
                else:
                    if g["convenio"] == "PILATES" and pd.notna(g.get("valor_pacote")) and int(g["qtd_autorizada"]) > 0:
                        val_bruto = float(g["valor_pacote"]) / int(g["qtd_autorizada"])
                    else:
                        val_match = valores_df[(valores_df["convenio"] == g["convenio"]) & (valores_df["codigo"].isin(cods_executados))]
                        val_bruto = float(val_match["valor"].sum()) if not val_match.empty else 0.0

                    cod_registrado = " + ".join(cods_executados)

                    with engine.begin() as conn:
                        regra = conn.execute(text("SELECT percentual, COALESCE(imposto_nf, 0.0) FROM regras_repasse WHERE usuario_id = :u AND especialidade_id = :e"), {"u": prof_id, "e": int(g["especialidade_id"])}).fetchone()
                        perc = float(regra[0]) if regra else 0.0
                        imp = float(regra[1]) if regra else 0.0

                        base_liquida = val_bruto * (1.0 - imp / 100.0)
                        val_repasse = round(base_liquida * (perc / 100.0), 2)
                        perc_efetivo = round((1.0 - imp / 100.0) * perc, 2)

                        status_conf = "Aprovado" if is_admin else "Pendente"
                        conn.execute(text("INSERT INTO atendimentos (data_atendimento, paciente, usuario_id, especialidade_id, convenio, codigo, valor_bruto, percentual_aplicado, valor_repasse, guia_id, status_conferencia) VALUES (:d, :p, :u, :e, :c, :cod, :vb, :perc, :vr, :gid, :sc)"), {"d": data_atend, "p": g["paciente"], "u": prof_id, "e": int(g["especialidade_id"]), "c": g["convenio"], "cod": cod_registrado, "vb": val_bruto, "perc": perc_efetivo, "vr": val_repasse, "gid": gid, "sc": status_conf})

                        nova_qtd = int(g["qtd_realizada"]) + 1
                        novo_status = "Concluída" if nova_qtd >= int(g["qtd_autorizada"]) else "Ativa"
                        if int(g["qtd_realizada"]) == 0 and g["convenio"] == "PILATES" and pd.isna(g.get("data_vencimento")):
                            meses_p = 6 if "Semestral" in g["codigo"] else (3 if "Trimestral" in g["codigo"] else 1)
                            dt_venc = (pd.Timestamp(data_atend) + pd.DateOffset(months=meses_p)).date()
                            conn.execute(text("UPDATE guias SET qtd_realizada = :nq, status = :st, data_inicio = :di, data_vencimento = :dv WHERE id = :gid"), {"nq": nova_qtd, "st": novo_status, "di": data_atend, "dv": dt_venc, "gid": gid})
                        else:
                            conn.execute(text("UPDATE guias SET qtd_realizada = :nq, status = :st WHERE id = :gid"), {"nq": nova_qtd, "st": novo_status, "gid": gid})

                    st.success(f"Sessão **{nova_qtd}/{g['qtd_autorizada']}** de **{g['paciente']}** ({cod_registrado}) registrada!")
                    st.rerun()


    st.divider()
    st.markdown("#### 📋 Últimos Atendimentos Registrados")
    with engine.connect() as conn:
        if prof_id is None:
            hist_df = pd.read_sql('SELECT a.id AS "ID", a.data_atendimento AS "Data", u.nome AS "Profissional", a.paciente AS "Paciente", e.nome AS "Especialidade", a.convenio AS "Convênio", COALESCE(a.status_conferencia, \'Aprovado\') AS "Conferência", a.guia_id FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30', conn)
        else:
            hist_df = pd.read_sql(text('SELECT a.id AS "ID", a.data_atendimento AS "Data", u.nome AS "Profissional", a.paciente AS "Paciente", e.nome AS "Especialidade", a.convenio AS "Convênio", COALESCE(a.status_conferencia, \'Aprovado\') AS "Conferência", a.guia_id FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id WHERE a.usuario_id = :u ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30'), conn, params={"u": prof_id})

    if not hist_df.empty:
        hist_df["Data"] = pd.to_datetime(hist_df["Data"]).dt.strftime("%d/%m/%Y")
        st.dataframe(hist_df.drop(columns=["guia_id"]), use_container_width=True, hide_index=True)

        with st.expander("🗑️ Excluir / Estornar um Atendimento Lançado por Engano"):
            opcoes_exc = [f"#{r['ID']} | {r['Data']} — {r['Paciente']} ({r['Profissional']} | {r['Especialidade']})" for _, r in hist_df.iterrows()]
            sel_exc = st.selectbox("Selecione o atendimento para excluir:", opcoes_exc, key="sel_exc_lanc")
            aid_exc = int(sel_exc.split(" | ")[0].replace("#", ""))
            row_exc = hist_df[hist_df["ID"] == aid_exc].iloc[0]

            if st.button("Confirmar Exclusão do Atendimento", type="primary", key="btn_exc_lanc"):
                with engine.begin() as conn:
                    conn.execute(text("DELETE FROM atendimentos WHERE id = :id"), {"id": aid_exc})
                    if pd.notna(row_exc["guia_id"]):
                        conn.execute(text("UPDATE guias SET qtd_realizada = GREATEST(0, qtd_realizada - 1), status = 'Ativa' WHERE id = :gid"), {"gid": int(row_exc["guia_id"])})
                st.success(f"Atendimento **#{aid_exc}** excluído e saldo da guia estornado!")
                st.rerun()
    else:
        st.info("Nenhum atendimento lançado ainda para este filtro.")

    
