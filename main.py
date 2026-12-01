import os
import shutil
import tempfile
import uuid
import yt_dlp
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="d-music API")

# Izinkan semua frontend (Vercel / GitHub Pages) mengakses API ini
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

TEMP_DIR = tempfile.gettempdir()
MAX_DURATION_SECONDS = 30 * 60  # Batas 30 menit agar aman di Render Free (512MB RAM)
STANDARD_RESOLUTIONS = [144, 240, 360, 480, 720, 1080]


def siapkan_cookies():
    """Cari cookies.txt (Render Secret File atau lokal), salin ke temp karena yt-dlp menulis ke file cookies."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    for sumber in ("/etc/secrets/cookies.txt", os.path.join(base_dir, "cookies.txt")):
        if os.path.exists(sumber):
            tujuan = os.path.join(TEMP_DIR, "yt_cookies.txt")
            shutil.copyfile(sumber, tujuan)
            return tujuan
    return None


def opsi_dasar():
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
    cookies = siapkan_cookies()
    if cookies:
        opts["cookiefile"] = cookies
    return opts


def hapus_file(path: str):
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def bersihkan_nama_file(judul: str, fallback: str = "media") -> str:
    aman = "".join(c for c in judul if c.isalnum() or c in (" ", "-", "_")).strip()
    return aman[:100] if aman else fallback


@app.get("/")
def cek_server():
    return {"status": "Server d-music aktif!"}


@app.get("/info")
def info_video(url: str = Query(..., description="URL video YouTube")):
    if not url.strip():
        raise HTTPException(status_code=400, detail="URL YouTube wajib diisi!")

    ydl_opts = opsi_dasar()

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        duration = info.get("duration") or 0
        if duration > MAX_DURATION_SECONDS:
            raise HTTPException(
                status_code=400,
                detail="Durasi video terlalu panjang (maksimal 30 menit).",
            )

        # Ambil daftar resolusi video yang tersedia
        heights = set()
        for fmt in info.get("formats", []):
            height = fmt.get("height")
            vcodec = fmt.get("vcodec")
            if height and vcodec and vcodec != "none":
                if height in STANDARD_RESOLUTIONS:
                    heights.add(height)

        resolutions = sorted(heights) if heights else [360, 720]

        return {
            "title": info.get("title", "Tanpa Judul"),
            "thumbnail": info.get("thumbnail", ""),
            "duration": duration,
            "uploader": info.get("uploader", ""),
            "resolutions": resolutions,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Gagal mengambil info video: {str(e)}")


@app.get("/download")
def download_media(
    background_tasks: BackgroundTasks,
    url: str = Query(..., description="URL video YouTube"),
    format: str = Query("mp3", pattern="^(mp3|mp4)$"),
    quality: int = Query(720, ge=144, le=1080),
):
    if not url.strip():
        raise HTTPException(status_code=400, detail="URL YouTube wajib diisi!")

    file_id = str(uuid.uuid4())
    output_template = os.path.join(TEMP_DIR, f"{file_id}.%(ext)s")

    if format == "mp3":
        final_path = os.path.join(TEMP_DIR, f"{file_id}.mp3")
        media_type = "audio/mpeg"
        ext = "mp3"
        ydl_opts = opsi_dasar()
        ydl_opts.update({
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        })
    else:
        final_path = os.path.join(TEMP_DIR, f"{file_id}.mp4")
        media_type = "video/mp4"
        ext = "mp4"
        ydl_opts = opsi_dasar()
        ydl_opts.update({
            "format": (
                f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}][ext=mp4]/"
                f"best[height<={quality}]"
            ),
            "outtmpl": output_template,
            "merge_output_format": "mp4",
        })

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            duration = info.get("duration") or 0
            if duration > MAX_DURATION_SECONDS:
                raise HTTPException(
                    status_code=400,
                    detail="Durasi video terlalu panjang (maksimal 30 menit).",
                )
            info = ydl.extract_info(url, download=True)
            judul_aman = bersihkan_nama_file(info.get("title", "media"), fallback=ext)

        if not os.path.exists(final_path):
            raise HTTPException(status_code=500, detail=f"Gagal mengonversi ke {ext.upper()}.")

        background_tasks.add_task(hapus_file, final_path)

        suffix = f"_{quality}p" if format == "mp4" else ""
        return FileResponse(
            path=final_path,
            media_type=media_type,
            filename=f"{judul_aman}{suffix}.{ext}",
        )

    except HTTPException:
        hapus_file(final_path)
        raise
    except Exception as e:
        hapus_file(final_path)
        raise HTTPException(status_code=500, detail=f"Terjadi kesalahan: {str(e)}")
