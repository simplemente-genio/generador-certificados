import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import io
import zipfile

# 1. Configuración de la página
st.set_page_config(page_title="Generador Certificados COIL-UCT", layout="centered")

# Banner Institucional
try:
    st.image("banner.png", use_container_width=True)
except FileNotFoundError:
    st.warning("⚠️ No se encontró 'banner.png' en GitHub. Sube la imagen para ver el diseño completo.")

st.title("🎓 Generador Automático de Certificados COIL-UCT")
st.write("Sube tu lista de nombres en Excel y la imagen base del diploma con el texto incorporado.")

st.markdown("---")

# 2. Subida de Archivos
col1, col2 = st.columns(2)

with col1:
    archivo_excel = st.file_uploader("1. Sube tu Excel (.csv o .xlsx) con la columna 'Nombre'", type=["csv", "xlsx"])

with col2:
    imagen_base = st.file_uploader("2. Sube la plantilla base del diploma (.png, .jpg)", type=["png", "jpg"])

# Función auxiliar para leer la planilla de forma segura
def cargar_alumnos(archivo):
    if archivo.name.endswith('.xlsx'):
        df = pd.read_excel(archivo)
    else:
        raw_bytes = archivo.getvalue()
        try:
            texto_csv = raw_bytes.decode('utf-8-sig')
            codificacion = 'utf-8-sig'
        except UnicodeDecodeError:
            texto_csv = raw_bytes.decode('latin1')
            codificacion = 'latin1'
        
        primera_linea = texto_csv.splitlines()[0]
        separador = ';' if ';' in primera_linea else ','
        df = pd.read_csv(io.BytesIO(raw_bytes), sep=separador, encoding=codificacion)
    
    df.columns = df.columns.str.strip()
    return df

# 3. Lógica de Vista Previa y Generación
if archivo_excel is not None and imagen_base is not None:
    
    try:
        alumnos = cargar_alumnos(archivo_excel)
    except Exception as e:
        st.error(f"⚠️ No se pudo leer el archivo. Detalle: {e}")
        st.stop()

    if 'Nombre' not in alumnos.columns:
        st.error("⚠️ El archivo debe tener una columna llamada exactamente 'Nombre'.")
        st.stop()

    alumnos = alumnos.dropna(subset=['Nombre']).reset_index(drop=True)

    if len(alumnos) == 0:
        st.warning("⚠️ La columna 'Nombre' no tiene datos.")
        st.stop()

    st.markdown("---")
    st.markdown("### 🎯 Ajuste de Posición y Tamaño del Nombre")
    
    # Abrimos la imagen una vez para conocer su alto real y poner un límite exacto al control
    img_referencia = Image.open(imagen_base).convert('RGB')
    ancho_img, alto_img = img_referencia.size

    col_pos, col_size = st.columns(2)
    with col_pos:
        pos_y = st.number_input(
            f"Posición Vertical (Eje Y: 0 a {alto_img} px)", 
            min_value=0, 
            max_value=alto_img, 
            value=min(950, alto_img // 2), 
            step=10
        )
    with col_size:
        tamano_fuente = st.number_input(
            "Tamaño de Fuente del Nombre", 
            min_value=20, 
            max_value=250, 
            value=70, 
            step=5
        )

    # Cargar Fuente Calibri Bold
    try:
        fuente_nombre = ImageFont.truetype("CALIBRIB.TTF", tamano_fuente)
    except OSError:
        st.error("⚠️ No se encontró 'CALIBRIB.TTF' en GitHub. Asegúrate de subir el archivo de fuente.")
        st.stop()

    # --- VISTA PREVIA EN TIEMPO REAL ---
    st.markdown("### 👀 Vista Previa (Primer estudiante de la lista)")
    primer_nombre = str(alumnos.loc[0, 'Nombre']).strip()
    
    vista_previa = img_referencia.copy()
    dibujo_previa = ImageDraw.Draw(vista_previa)
    dibujo_previa.text((ancho_img / 2, pos_y), primer_nombre, fill="#0070C0", anchor="mm", font=fuente_nombre)
    
    st.image(vista_previa, caption=f"Vista previa con: {primer_nombre}", use_container_width=True)

    st.markdown("---")

    # --- GENERACIÓN MASIVA EN ZIP ---
    if st.button(f"✨ Estampar los {len(alumnos)} Nombres y Generar PDFs"):
        with st.spinner("Estampando nombres y preparando el archivo ZIP..."):
            buffer_zip = io.BytesIO()
            
            with zipfile.ZipFile(buffer_zip, "w") as archivo_zip:
                total = len(alumnos)
                barra = st.progress(0)
                
                for i, fila in alumnos.iterrows():
                    barra.progress(int((i + 1) / total * 100))
                    nombre_alumno = str(fila['Nombre']).strip()
                    
                    certificado = img_referencia.copy()
                    dibujo = ImageDraw.Draw(certificado)
                    dibujo.text((ancho_img / 2, pos_y), nombre_alumno, fill="#0070C0", anchor="mm", font=fuente_nombre)
                    
                    buffer_pdf = io.BytesIO()
                    certificado.save(buffer_pdf, format="PDF")
                    archivo_zip.writestr(f"Certificado_{nombre_alumno}.pdf", buffer_pdf.getvalue())
                    
            st.balloons()
            st.success(f"¡Los {len(alumnos)} certificados fueron estampados exitosamente!")
            
            st.download_button(
                label="⬇️ Descargar Certificados (.zip)",
                data=buffer_zip.getvalue(),
                file_name="Certificados_COIL_UCT.zip",
                mime="application/zip"
            )

# Firma final
st.markdown("---")
st.markdown("<p style='text-align: center; color: gray;'>Sistema Automatizado de Certificados UCT<br>Temuco, 2026<br><b>Desarrollado con ❤️ por Moisés Morales</b></p>", unsafe_allow_html=True)
