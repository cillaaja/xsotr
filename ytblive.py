import sys
import subprocess
import threading
import os
import streamlit.components.v1 as components

# Install streamlit jika belum ada
try:
    import streamlit as st
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "streamlit"])
    import streamlit as st

def run_ffmpeg(video_path, stream_key, is_shorts, log_callback):
    """
    Menjalankan proses ffmpeg dengan optimasi looping tanpa jeda.
    """
    output_url = f"rtmp://a.rtmp.youtube.com/live2/{stream_key}"
    
    # Resolusi & Filter
    # Menambahkan format=yuv420p untuk memastikan kompatibilitas encoder
    if is_shorts:
        scale_filter = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,format=yuv420p"
    else:
        scale_filter = "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,format=yuv420p"

    cmd = [
        "ffmpeg",
        "-re",                          # Membaca input sesuai kecepatan asli (Real-time)
        "-stream_loop", "-1",           # LOOP diletakkan SEBELUM input agar seamless
        "-i", video_path,               # Input file
        "-vf", scale_filter,            # Scaling & Format
        "-r", "30",                     # Memaksa framerate konstan (mengurangi jitter saat loop)
        "-c:v", "libx264",              # Video Codec
        "-preset", "veryfast",          # Kecepatan encoding
        "-tune", "zerolatency",         # Penting untuk live streaming
        "-b:v", "2500k",                # Bitrate target
        "-maxrate", "2500k",            # Bitrate max
        "-bufsize", "5000k",            # Buffer size
        "-g", "60",                     # Keyframe interval (2 detik untuk 30fps)
        "-keyint_min", "60",            # Konsistensi GOP
        "-c:a", "aac",                  # Audio Codec
        "-b:a", "128k",
        "-ar", "44100",
        "-f", "flv",                    # Format output untuk YouTube
        "-flvflags", "no_duration_filesize",
        output_url
    ]

    log_callback(f"Memulai Streaming: {video_path}")

    try:
        # Menggunakan bufsize=1 untuk meminimalisir delay log di Streamlit
        process = subprocess.Popen(
            cmd, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, 
            text=True, 
            bufsize=1,
            universal_newlines=True
        )
        
        # Simpan PID ke session state agar bisa di-kill dengan benar
        st.session_state['ffmpeg_pid'] = process.pid
        
        for line in process.stdout:
            if "speed=" in line or "frame=" in line: # Filter agar log tidak terlalu penuh
                log_callback(line.strip())
        
        process.wait()
    except Exception as e:
        log_callback(f"Error: {e}")
    finally:
        log_callback("Streaming dihentikan.")

def main():
    st.set_page_config(page_title="Smooth YouTube Streamer", page_icon="🎬", layout="wide")

    # Inisialisasi session state
    if 'streaming' not in st.session_state:
        st.session_state['streaming'] = False
    if 'logs' not in st.session_state:
        st.session_state['logs'] = []

    st.title("🎬 Smooth Live Looping Streamer")
    st.info("Tips: Pastikan video input memiliki framerate yang stabil untuk hasil terbaik.")

    # Sidebar untuk kontrol & Iklan
    with st.sidebar:
        st.header("Konfigurasi")
        stream_key = st.text_input("YouTube Stream Key", type="password", help="Dapatkan di YouTube Studio")
        is_shorts = st.checkbox("Mode Vertical (Shorts)", value=False)
        
        st.divider()
        show_ads = st.checkbox("Tampilkan Sponsor", value=True)
        if show_ads:
            components.html(
                """
                <div style="background:#1e1e1e; color: white; padding:10px; border-radius:5px; text-align:center; font-family:sans-serif;">
                    <small>Sponsor Content</small>
                    <div style="margin-top:10px">
                        <script type='text/javascript' src='//pl26562103.profitableratecpm.com/28/f9/95/28f9954a1d5bbf4924abe123c76a68d2.js'></script>
                    </div>
                </div>
                """, height=250
            )

    # Area Utama
    col1, col2 = st.columns([2, 1])

    with col1:
        # File management
        video_files = [f for f in os.listdir('.') if f.endswith(('.mp4', '.flv', '.mkv'))]
        selected_video = st.selectbox("Pilih video dari server:", video_files) if video_files else None
        
        uploaded_file = st.file_uploader("Atau upload video baru:", type=['mp4', 'flv', 'mkv'])

        if uploaded_file:
            with open(uploaded_file.name, "wb") as f:
                f.write(uploaded_file.getbuffer())
            st.success(f"Berhasil upload: {uploaded_file.name}")
            video_path = uploaded_file.name
        else:
            video_path = selected_video

    with col2:
        st.subheader("Status & Kontrol")
        
        if not st.session_state['streaming']:
            if st.button("🚀 MULAI STREAMING", use_container_width=True, type="primary"):
                if video_path and stream_key:
                    st.session_state['streaming'] = True
                    st.session_state['logs'] = ["Menyiapkan encoder..."]
                    
                    thread = threading.Thread(
                        target=run_ffmpeg,
                        args=(video_path, stream_key, is_shorts, lambda m: st.session_state['logs'].append(m)),
                        daemon=True
                    )
                    thread.start()
                    st.rerun()
                else:
                    st.error("Isi Stream Key dan Pilih Video!")
        else:
            if st.button("🛑 STOP STREAMING", use_container_width=True):
                st.session_state['streaming'] = False
                if 'ffmpeg_pid' in st.session_state:
                    try:
                        import signal
                        os.kill(st.session_state['ffmpeg_pid'], signal.SIGTERM)
                    except:
                        os.system("pkill ffmpeg")
                st.rerun()

        # Log monitor
        st.text_area("Live Logs", value="\n".join(st.session_state['logs'][-15:]), height=300)

if __name__ == '__main__':
    main()