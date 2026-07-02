import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ---------------------------------------------------------
# CONFIGURACIÓN
# ---------------------------------------------------------
SHEET_ID = "1KSX9YvSQ4tKV7lqNuUKtgFJH3jSYHNG-A74IOOg4EoQ"
GID = "0"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"

st.set_page_config(page_title="Dashboard de Bajas", layout="wide")

# ---------------------------------------------------------
# FUNCIÓN PARA LEER Y SEPARAR TODAS LAS TABLAS DEL CSV
# ---------------------------------------------------------
@st.cache_data(ttl=60)
def cargar_todas_las_tablas():
    # Leer el CSV sin procesar, conservando filas vacías
    df_raw = pd.read_csv(
        CSV_URL,
        header=None,
        dtype=str,
        keep_default_na=False,
        na_values=[],
        skip_blank_lines=False,
    )

    # Separar en bloques usando filas completamente vacías como separadores
    bloques = []
    bloque_actual = []
    for i, fila in df_raw.iterrows():
        if (fila == "").all() or (fila.str.strip() == "").all():
            if bloque_actual:
                bloques.append(bloque_actual)
                bloque_actual = []
        else:
            bloque_actual.append(fila.tolist())
    if bloque_actual:
        bloques.append(bloque_actual)

    tablas = []
    contador_tablas = 1

    for bloque in bloques:
        if not bloque:
            continue

        primera_fila = bloque[0]
        celdas_no_vacias = [celda for celda in primera_fila if celda.strip() != ""]

        titulo = None
        inicio_datos = 0

        if len(celdas_no_vacias) == 1:
            titulo = celdas_no_vacias[0].strip()
            inicio_datos = 1
        else:
            titulo = f"Tabla {contador_tablas}"
            inicio_datos = 0

        if inicio_datos >= len(bloque):
            continue

        encabezados = [c.strip() for c in bloque[inicio_datos]]
        datos = bloque[inicio_datos + 1 :]

        df = pd.DataFrame(datos, columns=encabezados)

        primera_col = df.columns[0]
        df = df[~df[primera_col].str.strip().str.upper().isin(["TOTAL", "TOTALES"])]

        col_valores = df.columns[1] if len(df.columns) > 1 else None
        col_porcentaje = df.columns[2] if len(df.columns) > 2 else None

        if col_valores:
            df[col_valores] = pd.to_numeric(df[col_valores], errors="coerce").fillna(0).astype(int)

        if col_porcentaje:
            df[col_porcentaje] = (
                df[col_porcentaje]
                .replace("", np.nan)
                .str.replace("%", "", regex=False)
            )
            df[col_porcentaje] = pd.to_numeric(df[col_porcentaje], errors="coerce").fillna(0)

        total = df[col_valores].sum() if col_valores else 0
        df["% Calculado"] = (df[col_valores] / total * 100).round(1) if total > 0 else 0

        if col_valores:
            df = df.sort_values(col_valores, ascending=False).reset_index(drop=True)

        # Acortar título si es muy largo para las pestañas
        titulo_corto = titulo if len(titulo) <= 25 else titulo[:22] + "..."

        tablas.append({
            "titulo": titulo,
            "titulo_corto": titulo_corto,
            "df": df,
            "col_categoria": primera_col,
            "col_valores": col_valores,
        })
        contador_tablas += 1

    return tablas

# ---------------------------------------------------------
# INTERFAZ DE STREAMLIT
# ---------------------------------------------------------
st.title("📊 Dashboard de Bajas — Gestiones Administrativas")
st.caption("Datos en vivo desde Google Sheets · Se actualiza automáticamente cada 60 segundos")

tablas = cargar_todas_las_tablas()

if not tablas:
    st.error("No se encontraron tablas.")
else:
    # Usar títulos cortos para las pestañas
    pestanas = st.tabs([t["titulo_corto"] for t in tablas])

    for pestana, tabla in zip(pestanas, tablas):
        with pestana:
            # Mostrar el título completo como encabezado de la pestaña
            st.subheader(tabla["titulo"])

            df = tabla["df"]
            col_cat = tabla["col_categoria"]
            col_val = tabla["col_valores"]

            # --- Métricas resumen (con columnas asimétricas para evitar truncamiento) ---
            col1, col2, col3 = st.columns([1, 2, 1])

            total_bajas = int(df[col_val].sum()) if col_val else 0
            col1.metric(label=f"Total de {col_val}", value=total_bajas)

            if not df.empty and col_val:
                max_categoria = df.iloc[0][col_cat]
                max_valor = df.iloc[0][col_val]
                # Mostrar categoría como valor principal y la cantidad como delta
                col2.metric(
                    label=f"{col_cat} con más {col_val}",
                    value=max_categoria,
                    delta=f"{max_valor}",
                )
            else:
                col2.metric(label=f"{col_cat} con más {col_val}", value="-")

            if col_val:
                sin_valor = int((df[col_val] == 0).sum())
                col3.metric(label=f"{col_cat}s sin {col_val}", value=sin_valor)
            else:
                col3.metric(label="Sin datos", value=0)

            # --- Gráfico de barras horizontal ---
            if col_cat and col_val:
                df_grafico = df.sort_values(col_val, ascending=True)
                fig = px.bar(
                    df_grafico,
                    x=col_val,
                    y=col_cat,
                    orientation="h",
                    text=col_val,
                    color=col_val,
                    color_continuous_scale="Reds",
                )

                # Ajustar automáticamente los márgenes para etiquetas largas
                fig.update_yaxes(automargin=True)

                # Calcular margen izquierdo extra basado en la etiqueta más larga
                max_chars = df[col_cat].str.len().max() if not df.empty else 10
                margin_left = max(150, max_chars * 7)  # aprox 7px por carácter
                fig.update_layout(
                    margin=dict(l=margin_left),
                    height=400 + len(df) * 15,
                )

                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("No se pudieron detectar columnas para graficar.")

            # --- Tabla detallada ---
            with st.expander("📋 Ver tabla completa"):
                columnas_mostrar = [col_cat, col_val, "% Calculado"]
                st.dataframe(
                    df[[c for c in columnas_mostrar if c in df.columns]],
                    use_container_width=True,
                    hide_index=True,
                )

# Botón de actualización manual
if st.button("🔄 Actualizar datos ahora"):
    st.cache_data.clear()
    st.rerun()

st.caption(f"Fuente: Google Sheets — · Última carga automática cada 60s")
st.caption(f"© 2026 Designed by Inge. Hugo Barrios.")