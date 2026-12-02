import hashlib
import pandas as pd
import streamlit as st
from sqlalchemy import text

def hash_senha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def render_configuracoes(engine):
    st.subheader("⚙️ Configurações e Tabelas da Clínica")
    tab_conv, tab_pil, tab_usr, tab_esp = st.tabs(["💲 Tabela Convênios", "🧘‍♀️ Tabela Pilates", "👥 Usuários & Repasses", "🏷️ Especialidades"])

    with tab_conv:
        st.markdown("#### Tabela de Convênios, Códigos e Valores")
        with engine.connect() as conn:
            df_val = pd.read_sql("SELECT id, convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)
        ed_val = st.data_editor(df_val, column_config={"id": st.column_config.NumberColumn("ID", disabled=True), "convenio": st.column_config.TextColumn("Convênio", required=True), "codigo": st.column_config.TextColumn("Código", required=True), "descricao": st.column_config.TextColumn("Descrição"), "valor": st.column_config.NumberColumn("Valor Sessão (R$)", min_value=0.0, format="%.2f", required=True)}, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_val")
        if st.button("💾 Salvar Alterações na Tabela de Valores", type="primary"):
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM tabela_valores"))
                for _, r in ed_val.iterrows():
                    if pd.notna(r["convenio"]) and pd.notna(r["codigo"]) and pd.notna(r["valor"]):
                        conn.execute(text("INSERT INTO tabela_valores (convenio, codigo, descricao, valor) VALUES (:c, :cod, :d, :v)"), {"c": str(r["convenio"]).strip().upper(), "cod": str(r["codigo"]).strip(), "d": str(r["descricao"] or "").strip(), "v": float(r["valor"])})
            st.success("Tabela de convênios atualizada!")
            st.rerun()

    with tab_pil:
        st.markdown("#### Tabela de Valores - Pilates")
        st.caption("Preencha os valores de Boleto / PIX ou edite qualquer plano diretamente na tabela abaixo.")
        with engine.connect() as conn:
            df_pil = pd.read_sql("SELECT id, faixa_etaria, forma_pagamento, periodo, frequencia, aulas_mes, valor FROM tabela_pilates ORDER BY forma_pagamento DESC, faixa_etaria DESC, periodo, frequencia", conn)
        ed_pil = st.data_editor(df_pil, column_config={"id": st.column_config.NumberColumn("ID", disabled=True), "faixa_etaria": st.column_config.SelectboxColumn("Faixa Etária", options=["Menor 60 anos", "Maior 60 anos"], required=True), "forma_pagamento": st.column_config.SelectboxColumn("Pagamento", options=["Cartão de Crédito", "Boleto / PIX"], required=True), "periodo": st.column_config.SelectboxColumn("Período", options=["Mensal", "Trimestral", "Semestral"], required=True), "frequencia": st.column_config.SelectboxColumn("Frequência", options=["1x por semana", "2x por semana", "3x por semana"], required=True), "aulas_mes": st.column_config.NumberColumn("Aulas/Mês", min_value=1, max_value=31, step=1, required=True), "valor": st.column_config.NumberColumn("Valor Mensal (R$)", min_value=0.0, format="%.2f", required=True)}, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_pilates")
        if st.button("💾 Salvar Tabela de Pilates", type="primary"):
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM tabela_pilates"))
                for _, r in ed_pil.iterrows():
                    if pd.notna(r["faixa_etaria"]) and pd.notna(r["valor"]):
                        conn.execute(text("INSERT INTO tabela_pilates (faixa_etaria, forma_pagamento, periodo, frequencia, aulas_mes, valor) VALUES (:fe, :fp, :p, :fr, :am, :v)"), {"fe": r["faixa_etaria"], "fp": r["forma_pagamento"], "p": r["periodo"], "fr": r["frequencia"], "am": int(r["aulas_mes"]), "v": float(r["valor"])})
            st.success("Tabela de Pilates atualizada!")
            st.rerun()
    with tab_usr:
        st.markdown("#### Cadastro de Usuários / Profissionais")
        with st.form("novo_usuario", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            u_nome = c1.text_input("Nome Completo (ex: Stefani)")
            u_login = c2.text_input("Login de Acesso (ex: stefani)")
            u_senha = c3.text_input("Senha Inicial", type="password")
            u_perfil = c4.selectbox("Perfil", ["profissional", "admin"])
            if st.form_submit_button("Cadastrar Usuário", type="primary"):
                if not u_nome.strip() or not u_login.strip() or not u_senha.strip():
                    st.error("Preencha nome, login e senha.")
                else:
                    try:
                        with engine.begin() as conn:
                            conn.execute(text("INSERT INTO usuarios (nome, login, senha_hash, perfil) VALUES (:n, :l, :s, :p)"), {"n": u_nome.strip(), "l": u_login.strip().lower(), "s": hash_senha(u_senha), "p": u_perfil})
                        st.success(f"Usuário {u_nome} cadastrado!")
                        st.rerun()
                    except Exception:
                        st.error("Este login já está em uso.")

        with engine.connect() as conn:
            df_usr = pd.read_sql("SELECT id, nome, login, perfil, ativo FROM usuarios ORDER BY nome", conn)

        ed_usr = st.data_editor(df_usr, column_config={"id": st.column_config.NumberColumn("ID", disabled=True), "nome": st.column_config.TextColumn("Nome Completo", required=True), "login": st.column_config.TextColumn("Login", required=True), "perfil": st.column_config.SelectboxColumn("Perfil", options=["profissional", "admin"], required=True), "ativo": st.column_config.CheckboxColumn("Ativo", default=True)}, use_container_width=True, hide_index=True, key="ed_usuarios")
        if st.button("💾 Salvar Alterações nos Usuários", type="primary"):
            with engine.begin() as conn:
                for _, r in ed_usr.iterrows():
                    conn.execute(text("UPDATE usuarios SET nome = :n, login = :l, perfil = :p, ativo = :a WHERE id = :id"), {"n": str(r["nome"]).strip(), "l": str(r["login"]).strip().lower(), "p": r["perfil"], "a": 1 if r["ativo"] else 0, "id": int(r["id"])})
            st.success("Usuários atualizados!")
            st.rerun()

        with st.expander("🔑 Redefinir Senha de um Usuário"):
            with st.form("form_reset_senha", clear_on_submit=True):
                s1, s2 = st.columns(2)
                usr_senha = s1.selectbox("Usuário", df_usr["nome"], key="sel_reset_usr")
                nova_senha = s2.text_input("Nova Senha", type="password")
                if st.form_submit_button("Alterar Senha"):
                    if nova_senha.strip():
                        uid_s = int(df_usr[df_usr["nome"] == usr_senha]["id"].iloc[0])
                        with engine.begin() as conn:
                            conn.execute(text("UPDATE usuarios SET senha_hash = :s WHERE id = :id"), {"s": hash_senha(nova_senha), "id": uid_s})
                        st.success(f"Senha de **{usr_senha}** atualizada!")

        with engine.connect() as conn:
            users_ativos = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
            esps_todas = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)

        st.divider()
        st.markdown("#### ⚙️ Configurar Percentual de Repasse por Profissional e Especialidade")
        with st.form("form_regra_repasse"):
            rc1, rc2, rc3 = st.columns(3)
            r_prof = rc1.selectbox("Profissional", users_ativos["nome"], key="regra_prof")
            r_esp = rc2.selectbox("Especialidade", esps_todas["nome"], key="regra_esp")
            r_perc = rc3.number_input("Percentual do Profissional (%)", min_value=0.0, max_value=100.0, value=50.0, step=5.0)
            if st.form_submit_button("Salvar Regra de Repasse", type="primary"):
                uid = int(users_ativos[users_ativos["nome"] == r_prof]["id"].iloc[0])
                eid = int(esps_todas[esps_todas["nome"] == r_esp]["id"].iloc[0])
                with engine.begin() as conn:
                    conn.execute(text("INSERT INTO regras_repasse (usuario_id, especialidade_id, percentual) VALUES (:u, :e, :p) ON CONFLICT (usuario_id, especialidade_id) DO UPDATE SET percentual = EXCLUDED.percentual"), {"u": uid, "e": eid, "p": r_perc})
                st.success(f"Regra salva: {r_prof} recebe {r_perc:.0f}% em {r_esp}.")
                st.rerun()

        with engine.connect() as conn:
            df_regras = pd.read_sql(text('SELECT r.id, u.nome AS "Profissional", e.nome AS "Especialidade", r.percentual AS "Repasse (%)" FROM regras_repasse r JOIN usuarios u ON r.usuario_id = u.id JOIN especialidades e ON r.especialidade_id = e.id ORDER BY u.nome, e.nome'), conn)
        if not df_regras.empty:
            with engine.connect() as conn:
            df_regras = pd.read_sql(text('SELECT r.id, u.nome AS "Profissional", e.nome AS "Especialidade", COALESCE(r.imposto_nf, 0.0) AS "Imposto NF (%)", r.percentual AS "Repasse Líquido (%)" FROM regras_repasse r JOIN usuarios u ON r.usuario_id = u.id JOIN especialidades e ON r.especialidade_id = e.id ORDER BY u.nome, e.nome'), conn)
        if not df_regras.empty:
            ed_regras = st.data_editor(
                df_regras,
                column_config={
                    "id": st.column_config.NumberColumn("ID", disabled=True),
                    "Profissional": st.column_config.TextColumn("Profissional", disabled=True),
                    "Especialidade": st.column_config.TextColumn("Especialidade", disabled=True),
                    "Imposto NF (%)": st.column_config.NumberColumn("Imposto NF (%)", min_value=0.0, max_value=100.0, step=0.5, format="%.2f", required=True),
                    "Repasse Líquido (%)": st.column_config.NumberColumn("Repasse Líquido (%)", min_value=0.0, max_value=100.0, step=1.0, format="%.2f", required=True)
                },
                use_container_width=True,
                hide_index=True,
                key="ed_regras"
            )
            if st.button("💾 Salvar Alterações nos Repasses", type="primary"):
                with engine.begin() as conn:
                    for _, r in ed_regras.iterrows():
                        conn.execute(text('UPDATE regras_repasse SET imposto_nf = :imp, percentual = :p WHERE id = :id'), {"imp": float(r["Imposto NF (%)"]), "p": float(r["Repasse Líquido (%)"]), "id": int(r["id"])})
                st.success("Percentuais e impostos de repasse atualizados!")
                st.rerun()



    with tab_esp:
        st.markdown("#### Especialidades da Clínica")
        with st.form("nova_esp", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            nova_esp = c1.text_input("Nome da Especialidade")
            if c2.form_submit_button("Adicionar", type="primary"):
                if nova_esp.strip():
                    with engine.begin() as conn:
                        conn.execute(text("INSERT INTO especialidades (nome) VALUES (:n) ON CONFLICT (nome) DO NOTHING"), {"n": nova_esp.strip()})
                    st.rerun()

        with engine.connect() as conn:
            df_esp = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)

        ed_esp = st.data_editor(df_esp, column_config={"id": st.column_config.NumberColumn("ID", disabled=True), "nome": st.column_config.TextColumn("Especialidade", required=True)}, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_especialidades")
        if st.button("💾 Salvar Alterações nas Especialidades", type="primary"):
            try:
                with engine.begin() as conn:
                    ids_mantidos = []
                    for _, r in ed_esp.iterrows():
                        if pd.notna(r["nome"]) and str(r["nome"]).strip():
                            if pd.notna(r["id"]):
                                eid = int(r["id"])
                                ids_mantidos.append(eid)
                                conn.execute(text("UPDATE especialidades SET nome = :n WHERE id = :id"), {"n": str(r["nome"]).strip(), "id": eid})
                            else:
                                res = conn.execute(text("INSERT INTO especialidades (nome) VALUES (:n) ON CONFLICT (nome) DO UPDATE SET nome = EXCLUDED.nome RETURNING id"), {"n": str(r["nome"]).strip()}).fetchone()
                                if res:
                                    ids_mantidos.append(int(res[0]))
                    for orig_id in df_esp["id"].tolist():
                        if int(orig_id) not in ids_mantidos:
                            conn.execute(text("DELETE FROM especialidades WHERE id = :id"), {"id": int(orig_id)})
                st.success("Especialidades atualizadas!")
                st.rerun()
            except Exception:
                st.error("Não é possível excluir uma especialidade que já possui guias, atendimentos ou regras de repasse vinculadas.")


