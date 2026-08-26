import io
import os
import tempfile
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from PyPDF2 import PdfReader, PdfWriter
from docx import Document
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip

# Page Configuration
st.set_page_config(page_title="AI Watermark Studio", layout="wide")
st.title("AI Watermark Studio")
st.write("Add Text & Logo Watermarks to Images, Videos, PDF & Word Documents.")

# Sidebar Controls
st.sidebar.header("Watermark Configuration")
watermark_type = st.sidebar.radio("Watermark Type", ["Text", "Logo/Image"])

text_watermark = ""
logo_file = None

if watermark_type == "Text":
    text_watermark = st.sidebar.text_input("Watermark Text", value="CONFIDENTIAL")
    font_size = st.sidebar.slider("Font Size", 10, 100, 36)
    opacity = st.sidebar.slider("Opacity (0.0 to 1.0)", 0.1, 1.0, 0.5)
else:
    logo_file = st.sidebar.file_uploader("Upload Logo", type=["png", "jpg", "jpeg"])
    logo_scale = st.sidebar.slider("Logo Scale (%)", 10, 100, 20)

position = st.sidebar.selectbox("Position", ["Center", "Bottom Right", "Top Left"])

# File Type Selection Tabs
tab1, tab2, tab3, tab4 = st.tabs(["Image", "PDF", "Word Document", "Video"])

# ---------------------------------------------------------
# 1. IMAGE WATERMARKING
# ---------------------------------------------------------
with tab1:
    st.header("Image Watermarking")
    img_file = st.file_uploader("Upload Image", type=["png", "jpg", "jpeg"], key="img")
    
    if img_file:
        base_image = Image.open(img_file).convert("RGBA")
        txt_layer = Image.new("RGBA", base_image.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(txt_layer)
        
        w, h = base_image.size
        
        if watermark_type == "Text" and text_watermark:
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except OSError:
                font = ImageFont.load_default()
            
            bbox = draw.textbbox((0, 0), text_watermark, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            
            x = (w - tw) // 2 if position == "Center" else (w - tw - 20 if position == "Bottom Right" else 20)
            y = (h - th) // 2 if position == "Center" else (h - th - 20 if position == "Bottom Right" else 20)
            
            alpha_color = (255, 255, 255, int(255 * opacity))
            draw.text((x, y), text_watermark, fill=alpha_color, font=font)
            watermarked_img = Image.alpha_composite(base_image, txt_layer)
            
        elif watermark_type == "Logo/Image" and logo_file:
            logo = Image.open(logo_file).convert("RGBA")
            new_w = int(w * (logo_scale / 100))
            new_h = int(logo.height * (new_w / logo.width))
            logo = logo.resize((new_w, new_h))
            
            x = (w - new_w) // 2 if position == "Center" else (w - new_w - 20 if position == "Bottom Right" else 20)
            y = (h - new_h) // 2 if position == "Center" else (h - new_h - 20 if position == "Bottom Right" else 20)
            
            watermarked_img = base_image.copy()
            watermarked_img.paste(logo, (x, y), logo)
        else:
            watermarked_img = base_image

        st.image(watermarked_img, caption="Watermarked Image Preview", use_column_width=True)
        
        buf = io.BytesIO()
        watermarked_img.convert("RGB").save(buf, format="JPEG")
        st.download_button("Download Watermarked Image", buf.getvalue(), "watermarked_image.jpg", "image/jpeg")

# ---------------------------------------------------------
# 2. PDF WATERMARKING
# ---------------------------------------------------------
with tab2:
    st.header("PDF Watermarking")
    pdf_file = st.file_uploader("Upload PDF", type=["pdf"], key="pdf")
    
    if pdf_file:
        if st.button("Apply Watermark to PDF"):
            packet = io.BytesIO()
            can = canvas.Canvas(packet, pagesize=letter)
            can.setFillColorRGB(0.5, 0.5, 0.5, alpha=opacity if watermark_type == "Text" else 0.5)
            
            if watermark_type == "Text" and text_watermark:
                can.setFont("Helvetica", font_size)
                if position == "Center":
                    can.drawCentredString(300, 400, text_watermark)
                elif position == "Bottom Right":
                    can.drawString(450, 50, text_watermark)
                else:
                    can.drawString(50, 750, text_watermark)
            can.save()
            packet.seek(0)
            
            watermark_pdf = PdfReader(packet)
            input_pdf = PdfReader(pdf_file)
            output_pdf = PdfWriter()
            
            for page in input_pdf.pages:
                page.merge_page(watermark_pdf.pages[0])
                output_pdf.add_page(page)
                
            pdf_output_buf = io.BytesIO()
            output_pdf.write(pdf_output_buf)
            
            st.success("PDF Watermarked Successfully!")
            st.download_button("Download Watermarked PDF", pdf_output_buf.getvalue(), "watermarked.pdf", "application/pdf")

# ---------------------------------------------------------
# 3. WORD DOCUMENT WATERMARKING
# ---------------------------------------------------------
with tab3:
    st.header("Word Document Watermarking")
    docx_file = st.file_uploader("Upload Word Document", type=["docx"], key="docx")
    
    if docx_file:
        if st.button("Apply Watermark to Word Document"):
            doc = Document(docx_file)
            for section in doc.sections:
                header = section.header
                p = header.paragraphs[0]
                if watermark_type == "Text" and text_watermark:
                    p.text = f"[{text_watermark}] " + p.text
                elif watermark_type == "Logo/Image" and logo_file:
                    run = p.add_run()
                    run.add_picture(logo_file, width=1000000)
            
            docx_output_buf = io.BytesIO()
            doc.save(docx_output_buf)
            
            st.success("Word Document Processed!")
            st.download_button("Download Watermarked Docx", docx_output_buf.getvalue(), "watermarked.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

# ---------------------------------------------------------
# 4. VIDEO WATERMARKING (ImageMagick-Free)
# ---------------------------------------------------------
with tab4:
    st.header("Video Watermarking")
    video_file = st.file_uploader("Upload Video", type=["mp4", "mov", "avi"], key="vid")
    
    if video_file:
        if st.button("Apply Watermark to Video"):
            tmp_txt_path = None
            tmp_logo_path = None
            
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp_in:
                tmp_in.write(video_file.read())
                tmp_in_path = tmp_in.name

            video = VideoFileClip(tmp_in_path)
            
            pos_mapping = {
                "Center": ('center', 'center'),
                "Bottom Right": ('right', 'bottom'),
                "Top Left": ('left', 'top')
            }
            selected_pos = pos_mapping.get(position, ('center', 'center'))

            if watermark_type == "Text" and text_watermark:
                # Render text onto PIL canvas to bypass ImageMagick requirement
                txt_img = Image.new("RGBA", (video.w, video.h), (255, 255, 255, 0))
                draw = ImageDraw.Draw(txt_img)
                try:
                    font = ImageFont.truetype("arial.ttf", font_size)
                except OSError:
                    font = ImageFont.load_default()
                
                bbox = draw.textbbox((0, 0), text_watermark, font=font)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                
                x = (video.w - tw) // 2 if position == "Center" else (video.w - tw - 20 if position == "Bottom Right" else 20)
                y = (video.h - th) // 2 if position == "Center" else (video.h - th - 20 if position == "Bottom Right" else 20)
                
                draw.text((x, y), text_watermark, fill=(255, 255, 255, int(255 * opacity)), font=font)
                
                tmp_txt_path = tempfile.NamedTemporaryFile(delete=False, suffix='.png').name
                txt_img.save(tmp_txt_path)
                
                watermark_clip = ImageClip(tmp_txt_path).set_duration(video.duration)
                final_video = CompositeVideoClip([video, watermark_clip])
                
            elif watermark_type == "Logo/Image" and logo_file:
                with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_logo:
                    tmp_logo.write(logo_file.read())
                    tmp_logo_path = tmp_logo.name
                
                logo_clip = (ImageClip(tmp_logo_path)
                             .set_duration(video.duration)
                             .resize(width=int(video.w * (logo_scale / 100)))
                             .set_position(selected_pos))
                final_video = CompositeVideoClip([video, logo_clip])
            else:
                final_video = video

            out_path = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4').name
            final_video.write_videofile(out_path, codec="libx264", audio_codec="aac")
            
            with open(out_path, "rb") as f:
                video_bytes = f.read()
                
            st.video(video_bytes)
            st.download_button("Download Watermarked Video", video_bytes, "watermarked_video.mp4", "video/mp4")
            
            # Temporary file cleanups
            video.close()
            final_video.close()
            os.remove(tmp_in_path)
            os.remove(out_path)
            if tmp_txt_path and os.path.exists(tmp_txt_path):
                os.remove(tmp_txt_path)
            if tmp_logo_path and os.path.exists(tmp_logo_path):
                os.remove(tmp_logo_path)
