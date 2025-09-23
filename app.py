import streamlit as st
import mysql.connector
import pandas as pd

# ----------------------
# Conexión segura con st.secrets
# ----------------------
def get_connection():
    return mysql.connector.connect(
        host=st.secrets["mysql"]["host"],
        user=st.secrets["mysql"]["user"],
        password=st.secrets["mysql"]["password"],
        database=st.secrets["mysql"]["database"]
    )

st.title("📚 Base de Datos Cosmere - CRUD Simplificado")

# Columnas que no queremos mostrar en la app
cols_ocultas = ['created_at', 'created_by', 'updated_at', 'updated_by', 'is_active']

try:
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # Obtener todas las tablas
    cursor.execute("SHOW TABLES")
    tablas = [list(t.values())[0] for t in cursor.fetchall()]

    if tablas:
        tabla_seleccionada = st.selectbox("Selecciona una tabla", tablas)

        if tabla_seleccionada:
            # Mostrar contenido de la tabla
            cursor.execute(f"SELECT * FROM {tabla_seleccionada}")
            filas = cursor.fetchall()
            if filas:
                df = pd.DataFrame(filas)
                # Ocultar columnas de control
                df = df[[c for c in df.columns if c not in cols_ocultas]]

                st.subheader(f"Contenido de {tabla_seleccionada}")
                st.dataframe(df)
            else:
                st.info("La tabla está vacía.")

            # ----------------------
            # Insertar registro
            # ----------------------
            st.subheader("Insertar registro")
            cursor.execute(f"DESCRIBE {tabla_seleccionada}")
            columnas = [row['Field'] for row in cursor.fetchall()]
            
            # Excluir columnas de control en el formulario
            columnas_form = [c for c in columnas if c not in cols_ocultas]

            with st.form("insert_form"):
                inputs = {}
                for col in columnas_form:
                    inputs[col] = st.text_input(f"{col}", key=f"input_{col}")
                submitted = st.form_submit_button("Insertar")
                if submitted:
                    cols = [c for c, v in inputs.items() if v != ""]
                    vals = [v for c, v in inputs.items() if v != ""]
                    if cols:
                        placeholders = ", ".join(["%s"] * len(vals))
                        sql = f"INSERT INTO {tabla_seleccionada} ({', '.join(cols)}) VALUES ({placeholders})"
                        cursor.execute(sql, vals)
                        conn.commit()
                        st.success("Registro insertado correctamente!")

            # ----------------------
            # Eliminar registro
            # ----------------------
            st.subheader("Eliminar registro")
            with st.form("delete_form"):
                # Solo permitir seleccionar columnas que no sean de control
                columna_id = st.selectbox(
                    "Columna para condición de borrado",
                    [c for c in columnas if c not in cols_ocultas],
                    key="del_col"
                )
                valor_id = st.text_input("Valor a eliminar", key="del_val")
                del_submitted = st.form_submit_button("Eliminar")
                if del_submitted and valor_id != "":
                    sql_del = f"DELETE FROM {tabla_seleccionada} WHERE {columna_id}=%s"
                    cursor.execute(sql_del, (valor_id,))
                    conn.commit()
                    st.success("Registro eliminado correctamente!")

except Exception as e:
    st.error(f"Error: {e}")

finally:
    if 'cursor' in locals():
        cursor.close()
    if 'conn' in locals() and conn.is_connected():
        conn.close()
