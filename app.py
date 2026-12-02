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
@st.cache_resource
def init_db():
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS usuarios (id SERIAL PRIMARY KEY, nome TEXT NOT NULL, login TEXT UNIQUE NOT NULL, senha_hash TEXT NOT NULL, perfil TEXT NOT NULL, ativo INTEGER DEFAULT 1)"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS especialidades (id SERIAL PRIMARY KEY, nome TEXT UNIQUE NOT NULL)"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS regras_repasse (id SERIAL PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), especialidade_id INTEGER NOT NULL REFERENCES especialidades(id), percentual REAL NOT NULL, UNIQUE(usuario_id, especialidade_id))"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS tabela_valores (id SERIAL PRIMARY KEY, convenio TEXT NOT NULL, codigo TEXT NOT NULL, descricao TEXT, valor REAL NOT NULL, UNIQUE(convenio, codigo))"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS tabela_pilates (id SERIAL PRIMARY KEY, faixa_etaria TEXT NOT NULL, forma_pagamento TEXT NOT NULL, periodo TEXT NOT NULL, frequencia TEXT NOT NULL, aulas_mes INTEGER NOT NULL, valor REAL NOT NULL)"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS atendimentos (id SERIAL PRIMARY KEY, data_atendimento DATE NOT NULL, paciente TEXT NOT NULL, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), especialidade_id INTEGER NOT NULL REFERENCES especialidades(id), convenio TEXT NOT NULL, codigo TEXT NOT NULL, valor_bruto REAL NOT NULL, percentual_aplicado REAL NOT NULL, valor_repasse REAL NOT NULL)"))
        if conn.execute(text("SELECT COUNT(*) FROM tabela_pilates")).scalar() == 0:
            planos = [
                ("Menor 60 anos", "Cartão de Crédito", "Mensal", "1x por semana", 4, 187.00),
                ("Menor 60 anos", "Cartão de Crédito", "Mensal", "2x por semana", 8, 271.00),
                ("Menor 60 anos", "Cartão de Crédito", "Mensal", "3x por semana", 12, 364.00),
                ("Menor 60 anos", "Cartão de Crédito", "Trimestral", "1x por semana", 4, 168.00),
                ("Menor 60 anos", "Cartão de Crédito", "Trimestral", "2x por semana", 8, 244.00),
                ("Menor 60 anos", "Cartão de Crédito", "Trimestral", "3x por semana", 12, 335.00),
                ("Menor 60 anos", "Cartão de Crédito", "Semestral", "1x por semana", 4, 150.00),
                ("Menor 60 anos", "Cartão de Crédito", "Semestral", "2x por semana", 8, 225.00),
                ("Menor 60 anos", "Cartão de Crédito", "Semestral", "3x por semana", 12, 301.00),
                ("Maior 60 anos", "Cartão de Crédito", "Mensal", "1x por semana", 4, 173.00),
                ("Maior 60 anos", "Cartão de Crédito", "Mensal", "2x por semana", 8, 255.00),
                ("Maior 60 anos", "Cartão de Crédito", "Trimestral", "1x por semana", 4, 156.00),
                ("Maior 60 anos", "Cartão de Crédito", "Trimestral", "2x por semana", 8, 229.00),
                ("Maior 60 anos", "Cartão de Crédito", "Semestral", "1x por semana", 4, 140.00),
                ("Maior 60 anos", "Cartão de Crédito", "Semestral", "2x por semana", 8, 208.00),
                ("Menor 60 anos", "Boleto / PIX", "Mensal", "1x por semana", 4, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Mensal", "2x por semana", 8, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Mensal", "3x por semana", 12, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Trimestral", "1x por semana", 4, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Trimestral", "2x por semana", 8, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Trimestral", "3x por semana", 12, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Semestral", "1x por semana", 4, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Semestral", "2x por semana", 8, 0.00),
                ("Menor 60 anos", "Boleto / PIX", "Semestral", "3x por semana", 12, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Mensal", "1x por semana", 4, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Mensal", "2x por semana", 8, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Trimestral", "1x por semana", 4, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Trimestral", "2x por semana", 8, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Semestral", "1x por semana", 4, 0.00),
                ("Maior 60 anos", "Boleto / PIX", "Semestral", "2x por semana", 8, 0.00),
            ]
            for fe, fp, p, fr, am, v in planos:
                conn.execute(text("INSERT INTO tabela_pilates (faixa_etaria, forma_pagamento, periodo, frequencia, aulas_mes, valor) VALUES (:fe, :fp, :p, :fr, :am, :v)"), {"fe": fe, "fp": fp, "p": p, "fr": fr, "am": am, "v": v})

init_db()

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
                "id": st.column_config.NumberColumn("ID", disabled=True),
                "convenio": st.column_config.TextColumn("Convênio", required=True),
                "codigo": st.column_config.TextColumn("Código", required=True),
                "descricao": st.column_config.TextColumn("Descrição"),
                "valor": st.column_config.NumberColumn("Valor Sessão (R$)", min_value=0.0, format="%.2f", required=True)
            },
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key="ed_val"
        )
        if st.button("💾 Salvar Alterações na Tabela de Valores", type="primary"):
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM tabela_valores"))
                for _, r in ed_val.iterrows():
                    if pd.notna(r["convenio"]) and pd.notna(r["codigo"]) and pd.notna(r["valor"]):
                        conn.execute(
                            text("INSERT INTO tabela_valores (convenio, codigo, descricao, valor) VALUES (:c, :cod, :d, :v)"),
                            {"c": str(r["convenio"]).strip().upper(), "cod": str(r["codigo"]).strip(), "d": str(r["descricao"] or "").strip(), "v": float(r["valor"])}
                        )
            st.success("Tabela atualizada!")
            st.rerun()

    with abas[3]:
        st.subheader("Tabela de Valores - Pilates")
        st.caption("Preencha os valores de Boleto / PIX ou edite qualquer plano diretamente abaixo.")
        with engine.connect() as conn:
            df_pil = pd.read_sql("SELECT id, faixa_etaria, forma_pagamento, periodo, frequencia, aulas_mes, valor FROM tabela_pilates ORDER BY forma_pagamento DESC, faixa_etaria DESC, periodo, frequencia", conn)
        ed_pil = st.data_editor(
            df_pil,
            column_config={
                "id": st.column_config.NumberColumn("ID", disabled=True),
                "faixa_etaria": st.column_config.SelectboxColumn("Faixa Etária", options=["Menor 60 anos", "Maior 60 anos"], required=True),
                "forma_pagamento": st.column_config.SelectboxColumn("Pagamento", options=["Cartão de Crédito", "Boleto / PIX"], required=True),
                "periodo": st.column_config.SelectboxColumn("Período", options=["Mensal", "Trimestral", "Semestral"], required=True),
                "frequencia": st.column_config.SelectboxColumn("Frequência", options=["1x por semana", "2x por semana", "3x por semana"], required=True),
                "aulas_mes": st.column_config.NumberColumn("Aulas/Mês", min_value=1, max_value=31, step=1, required=True),
                "valor": st.column_config.NumberColumn("Valor Mensal (R$)", min_value=0.0, format="%.2f", required=True)
            },
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key="ed_pilates"
        )
        if st.button("💾 Salvar Tabela de Pilates", type="primary"):
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM tabela_pilates"))
                for _, r in ed_pil.iterrows():
                    if pd.notna(r["faixa_etaria"]) and pd.notna(r["valor"]):
                        conn.execute(
                            text("INSERT INTO tabela_pilates (faixa_etaria, forma_pagamento, periodo, frequencia, aulas_mes, valor) VALUES (:fe, :fp, :p, :fr, :am, :v)"),
                            {"fe": r["faixa_etaria"], "fp": r["forma_pagamento"], "p": r["periodo"], "fr": r["frequencia"], "am": int(r["aulas_mes"]), "v": float(r["valor"])}
                        )
            st.success("Tabela de Pilates atualizada!")
            st.rerun()

    with abas[4]:
        st.subheader("Cadastro de Usuários / Profissionais")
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
                            conn.execute(
                                text("INSERT INTO usuarios (nome, login, senha_hash, perfil) VALUES (:n, :l, :s, :p)"),
                                {"n": u_nome.strip(), "l": u_login.strip().lower(), "s": hash_senha(u_senha), "p": u_perfil}
                            )
                        st.success(f"Usuário {u_nome} cadastrado!")
                        st.rerun()
                    except Exception:
                        st.error("Este login já está em uso.")
        with engine.connect() as conn:
            st.dataframe(pd.read_sql("SELECT id, nome AS Nome, login AS Login, perfil AS Perfil, ativo AS Ativo FROM usuarios ORDER BY nome", conn), use_container_width=True, hide_index=True)
            users_ativos = pd.read_sql("SELECT id, nome FROM usuarios WHERE ativo = 1 ORDER BY nome", conn)
            esps_todas = pd.read_sql("SELECT id, nome FROM especialidades ORDER BY nome", conn)

        st.divider()
        st.subheader("⚙️ Configurar Percentual de Repasse por Profissional e Especialidade")
        with st.form("form_regra_repasse"):
            rc1, rc2, rc3 = st.columns(3)
            r_prof = rc1.selectbox("Profissional", users_ativos["nome"], key="regra_prof")
            r_esp = rc2.selectbox("Especialidade", esps_todas["nome"], key="regra_esp")
            r_perc = rc3.number_input("Percentual do Profissional (%)", min_value=0.0, max_value=100.0, value=50.0, step=5.0)
            if st.form_submit_button("Salvar Regra de Repasse", type="primary"):
                uid = int(users_ativos[users_ativos["nome"] == r_prof]["id"].iloc[0])
                eid = int(esps_todas[esps_todas["nome"] == r_esp]["id"].iloc[0])
                with engine.begin() as conn:
                    conn.execute(
                        text("INSERT INTO regras_repasse (usuario_id, especialidade_id, percentual) VALUES (:u, :e, :p) ON CONFLICT (usuario_id, especialidade_id) DO UPDATE SET percentual = EXCLUDED.percentual"),
                        {"u": uid, "e": eid, "p": r_perc}
                    )
                st.success(f"Regra salva: {r_prof} recebe {r_perc:.0f}% em {r_esp}.")
                st.rerun()
        with engine.connect() as conn:
            df_regras = pd.read_sql('SELECT u.nome AS Profissional, e.nome AS Especialidade, r.percentual AS "Repasse (%)" FROM regras_repasse r JOIN usuarios u ON r.usuario_id = u.id JOIN especialidades e ON r.especialidade_id = e.id ORDER BY u.nome, e.nome', conn)
        if not df_regras.empty:
            st.dataframe(df_regras, use_container_width=True, hide_index=True)

    with abas[5]:
        st.subheader("Especialidades da Clínica")
        with st.form("nova_esp", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            nova_esp = c1.text_input("Nome da Especialidade")
            if c2.form_submit_button("Adicionar", type="primary"):
                if nova_esp.strip():
                    with engine.begin() as conn:
                        conn.execute(text("INSERT INTO especialidades (nome) VALUES (:n) ON CONFLICT (nome) DO NOTHING"), {"n": nova_esp.strip()})
                    st.rerun()
        with engine.connect() as conn:
            st.dataframe(pd.read_sql("SELECT id AS ID, nome AS Especialidade FROM especialidades ORDER BY nome", conn), use_container_width=True, hide_index=True)
