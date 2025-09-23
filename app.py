import streamlit as st
import mysql.connector
import pandas as pd
import os
import hashlib
import datetime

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


# ----------------------
# Usuario de la app
# ----------------------
st.sidebar.title("Usuario")
usuario_actual = st.sidebar.text_input("Ingresa tu nombre de usuario", "anonimo")

# ----------------------
# Columnas de control que no mostramos
# ----------------------
cols_ocultas = ['created_at', 'created_by', 'updated_at', 'updated_by', 'is_active']

st.title("📚 Base de Datos Cosmere - CRUD Historizado Automático")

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
            cursor.execute(f"SELECT * FROM {tabla_seleccionada} WHERE is_active=1")
            filas = cursor.fetchall()
            if filas:
                df = pd.DataFrame(filas)
                df = df[[c for c in df.columns if c not in cols_ocultas]]  # ocultar columnas de control
                st.subheader(f"Contenido de {tabla_seleccionada}")
                st.dataframe(df)
            else:
                st.info("La tabla está vacía.")

            # Obtener columnas de la tabla
            cursor.execute(f"DESCRIBE {tabla_seleccionada}")
            columnas = [row['Field'] for row in cursor.fetchall()]
            columnas_form = [c for c in columnas if c not in cols_ocultas and c != 'id_libro' and c != 'id_md5']

            # ----------------------
            # Insertar registro
            # ----------------------
            st.subheader("Insertar nuevo registro")
            with st.form("insert_form"):
                inputs = {}
                for col in columnas_form:
                    inputs[col] = st.text_input(f"{col}", key=f"input_{col}")
                submitted = st.form_submit_button("Insertar")
                if submitted:
                    if tabla_seleccionada.lower() == 'libro':
                        timestamp = datetime.datetime.now().isoformat()
                        id_md5 = hashlib.md5((inputs.get("titulo","") + inputs.get("sinopsis","") + timestamp).encode('utf-8')).hexdigest()
                        cols = ['id_md5'] + [c for c in columnas_form if inputs[c] != ""]
                        vals = [id_md5] + [inputs[c] for c in columnas_form if inputs[c] != ""]
                    else:
                        cols = [c for c in columnas_form if inputs[c] != ""]
                        vals = [inputs[c] for c in columnas_form if inputs[c] != ""]

                    if 'created_by' in columnas:
                        cols.append('created_by')
                        vals.append(usuario_actual)

                    placeholders = ", ".join(["%s"] * len(vals))
                    sql = f"INSERT INTO {tabla_seleccionada} ({', '.join(cols)}) VALUES ({placeholders})"
                    cursor.execute(sql, vals)
                    conn.commit()
                    st.success("Registro insertado correctamente!")

            # ----------------------
            # Actualizar registro con historización automática
            # ----------------------
            if 'is_active' in columnas:
                st.subheader("Actualizar registro")
                
                # Paso 1: seleccionar registro
                columna_id = st.selectbox(
                    "Columna para identificar registro",
                    [c for c in columnas if c not in cols_ocultas],
                    key="update_col"
                )
                valor_id = st.text_input("Valor del registro a modificar", key="update_val")
                buscar = st.button("Cargar registro")

                if buscar and valor_id:
                    cursor.execute(f"SELECT * FROM {tabla_seleccionada} WHERE {columna_id}=%s AND is_active=1", (valor_id,))
                    registro_actual = cursor.fetchone()
                    if registro_actual:
                        st.session_state['registro_a_modificar'] = registro_actual

                # Paso 2: mostrar formulario con valores actuales
                if 'registro_a_modificar' in st.session_state:
                    registro_actual = st.session_state['registro_a_modificar']
                    with st.form("update_form2"):
                        nuevo_registro = {}
                        for c in columnas_form:
                            nuevo_registro[c] = st.text_input(f"{c}", value=registro_actual.get(c,""), key=f"edit_{c}")
                        submitted_update = st.form_submit_button("Guardar cambios")

                        if submitted_update:
                            # Marcar registro actual como histórico
                            cursor.execute(f"""
                                UPDATE {tabla_seleccionada}
                                SET is_active = 0, updated_at = NOW(), updated_by = %s
                                WHERE {columna_id}=%s AND is_active=1
                            """, (usuario_actual, valor_id))
                            conn.commit()

                            # Insertar nuevo registro con cambios
                            if tabla_seleccionada.lower() == 'libro':
                                timestamp = datetime.datetime.now().isoformat()
                                id_md5 = hashlib.md5((nuevo_registro.get("titulo","") + nuevo_registro.get("sinopsis","") + timestamp).encode('utf-8')).hexdigest()
                                cols = ['id_md5'] + list(nuevo_registro.keys())
                                vals = [id_md5] + list(nuevo_registro.values())
                            else:
                                cols = list(nuevo_registro.keys())
                                vals = list(nuevo_registro.values())

                            if 'created_by' in columnas:
                                cols.append('created_by')
                                vals.append(usuario_actual)

                            placeholders = ", ".join(["%s"]*len(vals))
                            sql = f"INSERT INTO {tabla_seleccionada} ({', '.join(cols)}) VALUES ({placeholders})"
                            cursor.execute(sql, vals)
                            conn.commit()
                            st.success("Registro actualizado con historización automáticamente.")
                            del st.session_state['registro_a_modificar']

            # ----------------------
            # Eliminar registro
            # ----------------------
            st.subheader("Eliminar registro")
            with st.form("delete_form"):
                columna_id_del = st.selectbox(
                    "Columna para condición de borrado",
                    [c for c in columnas if c not in cols_ocultas],
                    key="del_col"
                )
                valor_id_del = st.text_input("Valor del registro a eliminar", key="del_val")
                del_submitted = st.form_submit_button("Eliminar")
                if del_submitted and valor_id_del != "":
                    try:
                        sql_del = f"DELETE FROM {tabla_seleccionada} WHERE {columna_id_del}=%s"
                        cursor.execute(sql_del, (valor_id_del,))
                        conn.commit()
                        st.success("Registro eliminado correctamente!")
                    except Exception as e:
                        st.error(f"Error al eliminar registro: {e}")

except Exception as e:
    st.error(f"Error: {e}")

finally:
    if 'cursor' in locals():
        cursor.close()
    if 'conn' in locals() and conn.is_connected():
        conn.close()
