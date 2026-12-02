import os, hashlib, sqlite3


from datetime import date


import pandas as pd


import streamlit as st





os.makedirs(".streamlit", exist_ok=True)


if not os.path.exists(".streamlit/config.toml"):


    open(".streamlit/config.toml", "w", encoding="utf-8").write('[theme]\nprimaryColor = "#659D32"\nbackgroundColor = "#FFFFFF"\nsecondaryBackgroundColor = "#F4F7F2"\ntextColor = "#2C3E22"\nfont = "sans serif"\n')





LOGO_URL = "logo.png"


st.set_page_config(page_title="Espaço Physio Vitta - Gestão Clínica", page_icon="logo.png" if os.path.exists("logo.png") else "??", layout="wide")


st.markdown('<style>h1, h2, h3 { color: #4A7724 !important; } [data-testid="stMetricValue"] { color: #659D32 !important; }</style>', unsafe_allow_html=True)





def get_conn(): return sqlite3.connect("physiovita.db", check_same_thread=False)


def hash_senha(s): return hashlib.sha256(s.encode()).hexdigest()





def init_db():


    conn = get_conn(); c = conn.cursor()


    c.execute("CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, login TEXT UNIQUE NOT NULL, senha_hash TEXT NOT NULL, perfil TEXT NOT NULL, ativo INTEGER DEFAULT 1)")


    c.execute("CREATE TABLE IF NOT EXISTS especialidades (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT UNIQUE NOT NULL)")


    c.execute("CREATE TABLE IF NOT EXISTS regras_repasse (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, especialidade_id INTEGER NOT NULL, percentual REAL NOT NULL, UNIQUE(usuario_id, especialidade_id))")


    c.execute("CREATE TABLE IF NOT EXISTS tabela_valores (id INTEGER PRIMARY KEY AUTOINCREMENT, convenio TEXT NOT NULL, codigo TEXT NOT NULL, descricao TEXT, valor REAL NOT NULL, UNIQUE(convenio, codigo))")


    c.execute("CREATE TABLE IF NOT EXISTS atendimentos (id INTEGER PRIMARY KEY AUTOINCREMENT, data_atendimento TEXT NOT NULL, paciente TEXT NOT NULL, usuario_id INTEGER NOT NULL, especialidade_id INTEGER NOT NULL, convenio TEXT NOT NULL, codigo TEXT NOT NULL, valor_bruto REAL NOT NULL, percentual_aplicado REAL NOT NULL, valor_repasse REAL NOT NULL)")


    c.execute("SELECT COUNT(*) FROM usuarios")


    if c.fetchone()[0] == 0: c.execute("INSERT INTO usuarios (nome, login, senha_hash, perfil) VALUES (?, ?, ?, ?)", ("Administrador Physio Vitta", "admin", hash_senha("1234"), "admin"))


    for esp in ["Fisioterapia", "Pilates", "Quiropraxia", "Psicologia", "Psiquiatria", "Domicílio", "RPG", "Gyrotonic"]: c.execute("INSERT OR IGNORE INTO especialidades (nome) VALUES (?)", (esp,))


    for conv, cod, desc, val in [("SAMARITANO","20103492","Sessão Fisio",19.11),("SAMARITANO","20103514","Sessão Fisio",19.11),("SAMARITANO","20103484","Sessão Fisio",19.11),("SAMARITANO","20103476","Sessão Fisio",23.00),("SAMARITANO","20103662","Sessão Fisio",23.00),("BENEFICÊNCIA","20103492","Sessão Fisio",16.00),("BENEFICÊNCIA","20103514","Sessão Fisio",16.00),("BENEFICÊNCIA","20103506","Sessão Fisio",8.96),("BENEFICÊNCIA","20103484","Sessão Fisio",8.96),("BENEFICÊNCIA","20103476","Sessão Fisio",22.40),("BENEFICÊNCIA","20103662","Sessão Fisio",22.40),("AVALIAÇÃO BP","50000144","Avaliação Fisioterapêutica",36.99),("PARTICULAR","00000380","Fisioterapia Particular",70.00),("PARTICULAR","00000381","LB + Fisio",80.00),("PARTICULAR","00000382","Quiropraxia",120.00),("PARTICULAR","00000383","Atendimento Domiciliar",75.00)]:


        c.execute("INSERT OR IGNORE INTO tabela_valores (convenio, codigo, descricao, valor) VALUES (?, ?, ?, ?)", (conv, cod, desc, val))


    conn.commit(); conn.close()





init_db()


if "usuario_logado" not in st.session_state: st.session_state["usuario_logado"] = None





if st.session_state["usuario_logado"] is None:


    _, c2, _ = st.columns([1, 1.2, 1])


    with c2:


        if os.path.exists("logo.png"): _, img_c, _ = st.columns([1, 2, 1]); img_c.image("logo.png", use_container_width=True)


        st.markdown("<h4 style='text-align: center;'>Atendimentos Physio Vitta</h4>", unsafe_allow_html=True)


        with st.form("form_login"):


            login = st.text_input("Usuário"); senha = st.text_input("Senha", type="password")


            if st.form_submit_button("Entrar", type="primary", use_container_width=True):


                conn = get_conn(); c = conn.cursor()


                c.execute("SELECT id, nome, login, perfil FROM usuarios WHERE login = ? AND senha_hash = ? AND ativo = 1", (login.strip().lower(), hash_senha(senha)))


                u = c.fetchone(); conn.close()


                if u: st.session_state["usuario_logado"] = {"id": u[0], "nome": u[1], "login": u[2], "perfil": u[3]}; st.rerun()


                else: st.error("Usuário ou senha inválidos.")


    st.stop()





user = st.session_state["usuario_logado"]


is_admin = user["perfil"] == "admin"





with st.sidebar:


    if os.path.exists("logo.png"): st.image("logo.png", width=160); st.divider()


    st.markdown(f"**Olá, {user['nome']}**"); st.caption(f"Perfil: {'Administrador' if is_admin else 'Profissional'}")


    if st.button("🚪 Sair do Sistema", use_container_width=True): st.session_state["usuario_logado"] = None; st.rerun()





abas = st.tabs(["📝 Lançar Atendimento", "📊 Fechamento & Repasses (Admin)", "💲 Tabela de Valores", "👥 Usuários & Repasses", "?🏷️ Especialidades"] if is_admin else ["📝 Lançar Atendimento"])





with abas[0]:


    st.subheader("Registro de Atendimento"); conn = get_conn()


    esps_df = pd.read_sql_query("SELECT id, nome FROM especialidades ORDER BY nome", conn)


    valores_df = pd.read_sql_query("SELECT convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)


    usuarios_df = pd.read_sql_query("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)


    col1, col2 = st.columns(2)


    if is_admin:


        prof_nome = col1.selectbox("Profissional que atendeu", usuarios_df["nome"])


        prof_id = int(usuarios_df[usuarios_df["nome"] == prof_nome]["id"].iloc[0])


    else:


        col1.text_input("Profissional", value=user["nome"], disabled=True); prof_id = user["id"]


    data_atend = col2.date_input("Data do Atendimento", value=date.today(), format="DD/MM/YYYY")


    col3, col4 = st.columns(2)


    paciente = col3.text_input("Nome do Paciente")


    esp_nome = col4.selectbox("Especialidade", esps_df["nome"])


    esp_id = int(esps_df[esps_df["nome"] == esp_nome]["id"].iloc[0])


    col5, col6 = st.columns(2)


    convenio_sel = col5.selectbox("Convênio", sorted(valores_df["convenio"].unique().tolist()))


    codigos_filtrados = valores_df[valores_df["convenio"] == convenio_sel]


    opcoes_codigo = [f"{r['codigo']} - {r['descricao']}" if r['descricao'] else r['codigo'] for _, r in codigos_filtrados.iterrows()]


    codigo_sel = col6.selectbox("Código do Convênio", opcoes_codigo).split(" - ")[0].strip()


    if st.button("✅ Salvar Atendimento", type="primary"):


        if not paciente.strip(): st.error("Digite o nome do paciente.")


        else:


            val_bruto = float(codigos_filtrados[codigos_filtrados["codigo"] == codigo_sel].iloc[0]["valor"])


            c = conn.cursor(); c.execute("SELECT percentual FROM regras_repasse WHERE usuario_id = ? AND especialidade_id = ?", (prof_id, esp_id))


            regra = c.fetchone(); perc = float(regra[0]) if regra else 0.0


            c.execute("INSERT INTO atendimentos (data_atendimento, paciente, usuario_id, especialidade_id, convenio, codigo, valor_bruto, percentual_aplicado, valor_repasse) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (data_atend.strftime("%Y-%m-%d"), paciente.strip().upper(), prof_id, esp_id, convenio_sel, codigo_sel, val_bruto, perc, val_bruto * (perc / 100.0)))


            conn.commit(); st.success(f"Atendimento de **{paciente.strip().upper()}** registrado!")


    st.divider(); st.markdown("#### 📋 Últimos Atendimentos Registrados")


    q_hist = "SELECT a.data_atendimento AS Data, u.nome AS Profissional, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30" if is_admin else "SELECT a.data_atendimento AS Data, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código FROM atendimentos a JOIN especialidades e ON a.especialidade_id = e.id WHERE a.usuario_id = ? ORDER BY a.data_atendimento DESC, a.id DESC LIMIT 30"


    hist_df = pd.read_sql_query(q_hist, conn) if is_admin else pd.read_sql_query(q_hist, conn, params=(user["id"],))


    if not hist_df.empty:


        hist_df["Data"] = pd.to_datetime(hist_df["Data"]).dt.strftime("%d/%m/%Y")


        st.dataframe(hist_df, use_container_width=True, hide_index=True)


    conn.close()


if is_admin:


    with abas[1]:


        st.subheader("Relatório Financeiro e Repasse Profissional")


        conn = get_conn()


        usuarios_df = pd.read_sql_query("SELECT id, nome FROM usuarios ORDER BY nome", conn)





        col1, col2, col3 = st.columns(3)


        lista_profs = ["TODOS OS PROFISSIONAIS"] + usuarios_df["nome"].tolist()


        filtro_prof = col1.selectbox("Profissional", lista_profs, key="rel_prof")


        hoje = date.today()


        data_ini = col2.date_input("Data Inicial", value=hoje.replace(day=1), format="DD/MM/YYYY")


        data_fim = col3.date_input("Data Final", value=hoje, format="DD/MM/YYYY")





        query_rel = 'SELECT a.id AS ID, a.data_atendimento AS Data, u.nome AS Profissional, a.paciente AS Paciente, e.nome AS Especialidade, a.convenio AS Convênio, a.codigo AS Código, a.valor_bruto AS "Valor Clínica (R$)", a.percentual_aplicado AS "Repasse (%)", a.valor_repasse AS "Valor Profissional (R$)" FROM atendimentos a JOIN usuarios u ON a.usuario_id = u.id JOIN especialidades e ON a.especialidade_id = e.id WHERE a.data_atendimento BETWEEN ? AND ?'


        params = [data_ini.strftime("%Y-%m-%d"), data_fim.strftime("%Y-%m-%d")]





        if filtro_prof != "TODOS OS PROFISSIONAIS":


            prof_id_filtro = int(usuarios_df[usuarios_df["nome"] == filtro_prof]["id"].iloc[0])


            query_rel += " AND a.usuario_id = ?"


            params.append(prof_id_filtro)





        query_rel += " ORDER BY a.data_atendimento ASC"


        rel_df = pd.read_sql_query(query_rel, conn, params=params)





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


                id_excluir = st.number_input("Informe o ID do atendimento", min_value=1, step=1)


                st.dataframe(rel_df[["ID", "Data", "Profissional", "Paciente", "Convênio", "Valor Profissional (R$)"]], hide_index=True)


                if st.button("Confirmar Exclusão"):


                    c = conn.cursor()


                    c.execute("DELETE FROM atendimentos WHERE id = ?", (id_excluir,))


                    conn.commit()


                    st.success("Registro excluído!")


                    st.rerun()


        conn.close()





    with abas[2]:


        st.subheader("Tabela de Convênios, Códigos e Valores")


        st.caption("Edite os valores diretamente na tabela abaixo ou adicione novas linhas no final.")


        conn = get_conn()


        df_valores = pd.read_sql_query("SELECT id, convenio, codigo, descricao, valor FROM tabela_valores ORDER BY convenio, codigo", conn)





        edited_valores = st.data_editor(


            df_valores,


            column_config={


                "id": st.column_config.NumberColumn("ID", disabled=True),


                "convenio": st.column_config.TextColumn("Convênio", required=True),


                "codigo": st.column_config.TextColumn("Código", required=True),


                "descricao": st.column_config.TextColumn("Descrição"),


                "valor": st.column_config.NumberColumn("Valor Sessão (R$)", min_value=0.0, format="%.2f", required=True)


            },


            num_rows="dynamic",


            use_container_width=True,


            hide_index=True,


            key="editor_valores"


        )





        if st.button("💾 Salvar Alterações na Tabela de Valores", type="primary"):


            c = conn.cursor()


            c.execute("DELETE FROM tabela_valores")


            for _, row in edited_valores.iterrows():


                if pd.notna(row["convenio"]) and pd.notna(row["codigo"]) and pd.notna(row["valor"]):


                    c.execute("INSERT INTO tabela_valores (convenio, codigo, descricao, valor) VALUES (?, ?, ?, ?)", (str(row["convenio"]).strip().upper(), str(row["codigo"]).strip(), str(row["descricao"] or "").strip(), float(row["valor"])))


            conn.commit()


            st.success("Tabela de valores atualizada com sucesso!")


            st.rerun()


        conn.close()





    with abas[3]:


        st.subheader("Cadastro de Usuários / Profissionais")


        conn = get_conn()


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


                        c = conn.cursor()


                        c.execute("INSERT INTO usuarios (nome, login, senha_hash, perfil) VALUES (?, ?, ?, ?)", (u_nome.strip(), u_login.strip().lower(), hash_senha(u_senha), u_perfil))


                        conn.commit()


                        st.success(f"Usuário {u_nome} cadastrado!")


                        st.rerun()


                    except sqlite3.IntegrityError:


                        st.error("Este login já está em uso.")





        st.markdown("#### Usuários Cadastrados")


        df_users = pd.read_sql_query("SELECT id, nome AS Nome, login AS Login, perfil AS Perfil, ativo AS Ativo FROM usuarios", conn)


        st.dataframe(df_users, use_container_width=True, hide_index=True)





        st.divider()


        st.subheader("⚙️ Configurar Percentual de Repasse por Profissional e Especialidade")


        st.caption("Ex: Stefani ganha 45% em Fisioterapia, 50% em Pilates e 100% em Domicílio.")


        users_ativos = pd.read_sql_query("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)


        esps_todas = pd.read_sql_query("SELECT id, nome FROM especialidades ORDER BY nome", conn)





        with st.form("form_regra_repasse"):


            rc1, rc2, rc3 = st.columns(3)


            r_prof = rc1.selectbox("Profissional", users_ativos["nome"], key="regra_prof")


            r_esp = rc2.selectbox("Especialidade", esps_todas["nome"], key="regra_esp")


            r_perc = rc3.number_input("Percentual do Profissional (%)", min_value=0.0, max_value=100.0, value=50.0, step=5.0)





            if st.form_submit_button("Salvar Regra de Repasse", type="primary"):


                uid = int(users_ativos[users_ativos["nome"] == r_prof]["id"].iloc[0])


                eid = int(esps_todas[esps_todas["nome"] == r_esp]["id"].iloc[0])


                c = conn.cursor()


                c.execute("INSERT INTO regras_repasse (usuario_id, especialidade_id, percentual) VALUES (?, ?, ?) ON CONFLICT(usuario_id, especialidade_id) DO UPDATE SET percentual = excluded.percentual", (uid, eid, r_perc))


                conn.commit()


                st.success(f"Regra salva: {r_prof} recebe {r_perc:.0f}% em {r_esp}.")


                st.rerun()





        df_regras = pd.read_sql_query('SELECT u.nome AS Profissional, e.nome AS Especialidade, r.percentual AS "Repasse (%)" FROM regras_repasse r JOIN usuarios u ON r.usuario_id = u.id JOIN especialidades e ON r.especialidade_id = e.id ORDER BY u.nome, e.nome', conn)


        if not df_regras.empty:


            st.dataframe(df_regras, use_container_width=True, hide_index=True)


        conn.close()





    with abas[4]:


        st.subheader("Especialidades da Clínica")


        conn = get_conn()


        with st.form("nova_esp", clear_on_submit=True):


            c1, c2 = st.columns([3, 1])


            nova_esp = c1.text_input("Nome da Especialidade")


            if c2.form_submit_button("Adicionar", type="primary"):


                if nova_esp.strip():


                    c = conn.cursor()


                    c.execute("INSERT OR IGNORE INTO especialidades (nome) VALUES (?)", (nova_esp.strip(),))


                    conn.commit()


                    st.rerun()





        df_esps = pd.read_sql_query("SELECT id AS ID, nome AS Especialidade FROM especialidades ORDER BY nome", conn)


        st.dataframe(df_esps, use_container_width=True, hide_index=True)


        conn.close()





