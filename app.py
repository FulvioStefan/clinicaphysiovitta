import os
import hashlib
import streamlit as st
from sqlalchemy import create_engine, text

LOGO_URL = "https://qfrpjdspsnvislztpact.supabase.co/storage/v1/object/public/guias/logo.png"

st.set_page_config(
    page_title="Physio Vitta",
    page_icon=LOGO_URL,
    layout="wide"
)

st.markdown(f"""
    <link rel="apple-touch-icon" href="{LOGO_URL}">
    <link rel="icon" type="image/png" href="{LOGO_URL}">
    <style>
        h1, h2, h3 {{ color: #4A7724 !important; }}
        [data-testid="stMetricValue"] {{ color: #659D32 !important; }}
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
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS pacientes (
                id SERIAL PRIMARY KEY,
                nome TEXT UNIQUE NOT NULL,
                cpf TEXT,
                telefone TEXT,
                data_nascimento DATE,
                convenio_padrao TEXT,
                ativo INTEGER DEFAULT 1
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS guias (
                id SERIAL PRIMARY KEY,
                paciente_id INTEGER NOT NULL REFERENCES pacientes(id),
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
                especialidade_id INTEGER NOT NULL REFERENCES especialidades(id),
                convenio TEXT NOT NULL,
                codigo TEXT NOT NULL,
                numero_guia TEXT,
                qtd_autorizada INTEGER NOT NULL,
                qtd_realizada INTEGER DEFAULT 0,
                arquivo_url TEXT,
                status TEXT DEFAULT 'Ativa',
                data_criacao DATE DEFAULT CURRENT_DATE
            )
        """))
        conn.execute(text("CREATE TABLE IF NOT EXISTS atendimentos (id SERIAL PRIMARY KEY, data_atendimento DATE NOT NULL, paciente TEXT NOT NULL, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), especialidade_id INTEGER NOT NULL REFERENCES especialidades(id), convenio TEXT NOT NULL, codigo TEXT NOT NULL, valor_bruto REAL NOT NULL, percentual_aplicado REAL NOT NULL, valor_repasse REAL NOT NULL, guia_id INTEGER)"))
        conn.execute(text("ALTER TABLE atendimentos ADD COLUMN IF NOT EXISTS guia_id INTEGER"))
        conn.execute(text("ALTER TABLE guias ADD COLUMN IF NOT EXISTS valor_pacote REAL"))
        conn.execute(text("ALTER TABLE regras_repasse ADD COLUMN IF NOT EXISTS imposto_nf REAL DEFAULT 0.0"))
        conn.execute(text("ALTER TABLE guias ADD COLUMN IF NOT EXISTS data_inicio DATE"))
        conn.execute(text("ALTER TABLE guias ADD COLUMN IF NOT EXISTS data_vencimento DATE"))
        conn.execute(text("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS telefone TEXT"))
        conn.execute(text("ALTER TABLE atendimentos ADD COLUMN IF NOT EXISTS status_conferencia TEXT DEFAULT 'Aprovado'"))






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
    st.divider()

    opcoes_menu = ["🧑‍🤝‍🧑 Pacientes & Guias", "📝 Lançar Atendimento"]
    if is_admin:
        opcoes_menu += ["📈 Faturamento Clínica", "💰 Fechamento & Repasses", "⚙️ Configurações & Tabelas"]

    pagina = st.radio("Navegação", opcoes_menu, label_visibility="collapsed")
    st.divider()
    if st.button("🚪 Sair do Sistema", use_container_width=True):
        st.session_state["usuario_logado"] = None
        st.rerun()

if pagina == "🧑‍🤝‍🧑 Pacientes & Guias":
    from views.pacientes import render_pacientes
    render_pacientes(engine, is_admin)
elif pagina == "📝 Lançar Atendimento":
    from views.lancamentos import render_lancamentos
    render_lancamentos(engine, user, is_admin)
elif pagina == "📈 Faturamento Clínica" and is_admin:
    from views.faturamento import render_faturamento
    render_faturamento(engine)
elif pagina == "💰 Fechamento & Repasses" and is_admin:
    from views.fechamento import render_fechamento
    render_fechamento(engine)
elif pagina == "⚙️ Configurações & Tabelas" and is_admin:
    from views.configuracoes import render_configuracoes
    render_configuracoes(engine)
