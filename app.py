import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from zoneinfo import ZoneInfo
import pypdfium2 as pdfium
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
st.write("Sube tu lista de nombres en Excel y la plantilla base del diploma (PDF o imagen).")

st.markdown("---")

# 2. Subida de Archivos
col1, col2 = st.columns(2)

with col1:
    archivo_excel = st.file_uploader("1. Sube tu Excel (.csv o .xlsx) con la columna 'Nombre'", type=["csv", "xlsx"])

with col2:
    plantilla_base = st.file_uploader("2. Sube la plantilla base (.pdf, .png, .jpg)", type=["pdf", "png", "jpg", "jpeg"])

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

# Función para cargar la plantilla (sea PDF o Imagen) en alta calidad
def cargar_plantilla(archivo):
    if archivo.name.lower().endswith('.pdf'):
        pdf = pdfium.PdfDocument(archivo.getvalue())
        pagina = pdf[0]  # Toma la primera página del PDF
        # scale = 300/72 convierte los puntos estándar de PDF (72 dpi) a 300 DPI de impresión
        bitmap = pagina.render(scale=300/72)
        img = bitmap.to_pil().convert('RGB')
        pdf.close()
        return img
    else:
        return Image.open(archivo).convert('RGB')

# Función para obtener la fecha actual de Chile en español
def obtener_fecha_chile():
    meses = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
    ]
    ahora = datetime.now(ZoneInfo("America/Santiago"))
    return f"Temuco, {ahora.day} de {meses[ahora.month - 1]} de {ahora.year}"

# 3. Lógica de Vista Previa y Generación
if archivo_excel is not None and plantilla_base is not None:
    
    try:
        alumnos = cargar_alumnos(archivo_excel)
    except Exception as e:
        st.error(f"⚠️ No se pudo leer el archivo Excel/CSV. Detalle: {e}")
        st.stop()

    if 'Nombre' not in alumnos.columns:
        st.error("⚠️ El archivo debe tener una columna llamada exactamente 'Nombre'.")
        st.stop()

    alumnos = alumnos.dropna(subset=['Nombre']).reset_index(drop=True)

    if len(alumnos) == 0:
        st.warning("⚠️ La columna 'Nombre' no tiene datos.")
        st.stop()

    try:
        img_referencia = cargar_plantilla(plantilla_base)
    except Exception as e:
        st.error(f"⚠️ No se pudo leer la plantilla base. Detalle: {e}")
        st.stop()

    st.markdown("---")
    st.markdown("### 🎯 Ajuste de Posición y Tamaño")
    
    ancho_img, alto_img = img_referencia.size

    # Controles para el Nombre
    st.markdown("**1. Configuración del Nombre**")
    col_pos, col_size = st.columns(2)
    with col_pos:
        pos_y = st.number_input(
            f"Posición Vertical Nombre (0 a {alto_img} px)", 
            min_value=0, 
            max_value=alto_img, 
            value=min(950, alto_img // 2), 
            step=10
        )
    with col_size:
        tamano_fuente = st.number_input(
            "Tamaño de Fuente Nombre", 
            min_value=20, 
            max_value=250, 
            value=70, 
            step=5
        )

    # Controles para la Fecha en la esquina inferior derecha
    st.markdown("**2. Configuración de la Fecha (Esquina Inferior Derecha)**")
    incluir_fecha = st.checkbox("Estampar fecha automática", value=True)
    
    if incluir_fecha:
        texto_fecha = st.text_input("Texto de la fecha (puedes editarlo si deseas):", value=obtener_fecha_chile())
        col_f_x, col_f_y, col_f_size = st.columns(3)
        with col_f_x:
            pos_x_fecha = st.number_input(
                f"Posición Horizontal (Eje X: 0 a {ancho_img} px)", 
                min_value=0, 
                max_value=ancho_img, 
                value=max(0, ancho_img - 150), 
                step=15
            )
        with col_f_y:
            pos_y_fecha = st.number_input(
                f"Posición Vertical (Eje Y: 0 a {alto_img} px)", 
                min_value=0, 
                max_value=alto_img, 
                value=max(0, alto_img - 120), 
                step=10
            )
        with col_f_size:
            tamano_fuente_fecha = st.number_input(
                "Tamaño Fuente Fecha", 
                min_value=12, 
                max_value=120, 
                value=30, 
                step=2
            )

    # Cargar Fuentes
    try:
        fuente_nombre = ImageFont.truetype("CALIBRIB.TTF", tamano_fuente)
        if incluir_fecha:
            fuente_fecha = ImageFont.truetype("CALIBRIB.TTF", tamano_fuente_fecha)
    except OSError:
        st.error("⚠️ No se encontró 'CALIBRIB.TTF' en GitHub. Asegúrate de subir el archivo de fuente.")
        st.stop()

    # Función interna para estampar un certificado
    def generar_certificado(nombre_estudiante):
        cert = img_referencia.copy()
        dibujo = ImageDraw.Draw(cert)
        # Estampar Nombre centrado
        dibujo.text((ancho_img / 2, pos_y), nombre_estudiante, fill="#0070C0", anchor="mm", font=fuente_nombre)
        # Estampar Fecha alineada a la derecha
        if incluir_fecha and texto_fecha.strip():
            dibujo.text((pos_x_fecha, pos_y_fecha), texto_fecha.strip(), fill="#333333", anchor="rm", font=fuente_fecha)
        return cert

    # --- VISTA PREVIA EN TIEMPO REAL ---
    st.markdown("---")
    st.markdown("### 👀 Vista Previa (Primer estudiante de la lista)")
    primer_nombre = str(alumnos.loc[0, 'Nombre']).strip()
    vista_previa = generar_certificado(primer_nombre)
    
    st.image(vista_previa, caption=f"Vista previa con: {primer_nombre}", use_container_width=True)

    st.markdown("---")

    # --- GENERACIÓN MASIVA EN ZIP ---
    if st.button(f"✨ Estampar los {len(alumnos)} Nombres y Generar PDFs"):
        with st.spinner("Estampando certificados y preparando el archivo ZIP..."):
            buffer_zip = io.BytesIO()
            
            with zipfile.ZipFile(buffer_zip, "w") as archivo_zip:
                total = len(alumnos)
                barra = st.progress(0)
                
                for i, fila in alumnos.iterrows():
                    barra.progress(int((i + 1) / total * 100))
                    nombre_alumno = str(fila['Nombre']).strip()
                    
                    certificado = generar_certificado(nombre_alumno)
                    
                    buffer_pdf = io.BytesIO()
                    certificado.save(buffer_pdf, format="PDF", resolution=300.0)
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
