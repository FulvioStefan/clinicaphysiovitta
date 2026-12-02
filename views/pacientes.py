from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy import text

def render_pacientes(engine, is_admin):
    st.subheader("🧑‍🤝‍🧑 Cadastro e Consulta de Pacientes")

    with engine.connect() as conn:
        convs_df = pd.read_sql("SELECT DISTINCT convenio FROM tabela_valores ORDER BY convenio", conn)
    lista_convs = ["PARTICULAR"] + [c for c in convs_df["convenio"].tolist() if c != "PARTICULAR"]

    with st.expander("➕ Cadastrar Novo Paciente", expanded=True):
        with st.form("form_novo_paciente", clear_on_submit=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            nome = c1.text_input("Nome Completo do Paciente *")
            cpf = c2.text_input("CPF (opcional)")
            telefone = c3.text_input("Telefone / WhatsApp")

            c4, c5 = st.columns(2)
            usar_nasc = c4.checkbox("Informar Data de Nascimento")
            dt_nasc = c4.date_input("Data de Nascimento", value=date(1990, 1, 1), min_value=date(1920, 1, 1), max_value=date.today(), format="DD/MM/YYYY", disabled=not usar_nasc)
            conv_padrao = c5.selectbox("Convênio Padrão", lista_convs)

            if st.form_submit_button("✅ Salvar Paciente", type="primary"):
                if not nome.strip():
                    st.error("Por favor, informe o nome completo do paciente.")
                else:
                    try:
                        with engine.begin() as conn:
                            conn.execute(
                                text("INSERT INTO pacientes (nome, cpf, telefone, data_nascimento, convenio_padrao) VALUES (:n, :cpf, :tel, :dn, :conv)"),
                                {
                                    "n": nome.strip().upper(),
                                    "cpf": cpf.strip() if cpf.strip() else None,
                                    "tel": telefone.strip() if telefone.strip() else None,
                                    "dn": dt_nasc if usar_nasc else None,
                                    "conv": conv_padrao
                                }
                            )
                        st.success(f"Paciente **{nome.strip().upper()}** cadastrado com sucesso!")
                        st.rerun()
                    except Exception:
                        st.error("Já existe um paciente cadastrado com este exato nome.")

    st.divider()
    st.markdown("#### 📋 Pacientes Cadastrados")

    busca = st.text_input("🔍 Buscar paciente por nome", placeholder="Digite parte do nome para filtrar...")

    with engine.connect() as conn:
        df_pac = pd.read_sql("SELECT id, nome, cpf, telefone, data_nascimento, convenio_padrao, ativo FROM pacientes ORDER BY nome", conn)

    if df_pac.empty:
        st.info("Nenhum paciente cadastrado ainda. Use o formulário acima para cadastrar o primeiro!")
        return

    if busca.strip():
        df_pac = df_pac[df_pac["nome"].str.contains(busca.strip().upper(), na=False)]

    if is_admin:
        st.caption("Como administrador, você pode editar dados ou marcar/desmarcar Ativo direto na tabela abaixo.")
        ed_pac = st.data_editor(
            df_pac,
            column_config={
                "id": st.column_config.NumberColumn("ID", disabled=True),
                "nome": st.column_config.TextColumn("Nome Completo", required=True),
                "cpf": st.column_config.TextColumn("CPF"),
                "telefone": st.column_config.TextColumn("Telefone / WhatsApp"),
                "data_nascimento": st.column_config.DateColumn("Nascimento", format="DD/MM/YYYY"),
                "convenio_padrao": st.column_config.SelectboxColumn("Convênio Padrão", options=lista_convs),
                "ativo": st.column_config.CheckboxColumn("Ativo", default=True)
            },
            use_container_width=True,
            hide_index=True,
            key="ed_pacientes"
        )
        if st.button("💾 Salvar Alterações nos Pacientes", type="primary"):
            with engine.begin() as conn:
                for _, r in ed_pac.iterrows():
                    conn.execute(
                        text("UPDATE pacientes SET nome = :n, cpf = :cpf, telefone = :tel, data_nascimento = :dn, convenio_padrao = :conv, ativo = :at WHERE id = :id"),
                        {
                            "n": str(r["nome"]).strip().upper(),
                            "cpf": str(r["cpf"]).strip() if pd.notna(r["cpf"]) and str(r["cpf"]).strip() else None,
                            "tel": str(r["telefone"]).strip() if pd.notna(r["telefone"]) and str(r["telefone"]).strip() else None,
                            "dn": r["data_nascimento"] if pd.notna(r["data_nascimento"]) else None,
                            "conv": r["convenio_padrao"],
                            "at": 1 if r["ativo"] else 0,
                            "id": int(r["id"])
                        }
                    )
            st.success("Cadastro de pacientes atualizado!")
            st.rerun()
    else:
        df_view = df_pac[df_pac["ativo"] == 1][["nome", "telefone", "convenio_padrao"]].copy()
        df_view.columns = ["Nome Completo", "Telefone / WhatsApp", "Convênio Padrão"]
        st.dataframe(df_view, use_container_width=True, hide_index=True)
