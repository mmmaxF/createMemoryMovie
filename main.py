# -*- coding: utf-8 -*-
import random
import shutil
import subprocess
from pathlib import Path


class MemoryMovieGenerator:
    def __init__(self, input_dir="input", work_dir="work", output_dir="output"):
        self.input_dir = Path(input_dir)
        self.work_dir = Path(work_dir)
        self.output_dir = Path(output_dir)

        self.merged_file = self.output_dir / "memory_movie_raw_4k.mp4"
        self.output_file = self.output_dir / "memory_movie_final_4k.mp4"
        self.concat_list_path = self.work_dir / "concat_list.txt"

        self.width = 3840
        self.height = 2160
        self.fps = 30

        self.crf = "18"
        self.preset = "veryfast"
        self.threads = "2"

        self.image_exts = {".jpg", ".jpeg", ".png"}
        self.video_exts = {".mp4", ".mov", ".m4v"}

        self.bgm_path = Path("music/115万キロのフィルム.mp3")

        # 最後のフェード設定
        self.ending_fade_duration = 2.0

    def setup(self):
        print("[INFO] 準備中...")

        if not shutil.which("ffmpeg"):
            raise RuntimeError("ffmpeg が見つかりません。sudo apt install ffmpeg を実行してください。")

        for d in [self.input_dir, self.work_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)

        for p in self.work_dir.glob("*"):
            if p.is_file():
                p.unlink()

    def run(self, cmd):
        print("[CMD]", " ".join(map(str, cmd)))
        subprocess.run(cmd, check=True)

    def get_source_files(self):
        files = []
        for ext in self.image_exts | self.video_exts:
            files.extend(self.input_dir.glob(f"*{ext}"))
            files.extend(self.input_dir.glob(f"*{ext.upper()}"))

        files = [f for f in files if not f.name.startswith(".")]
        return sorted(list(set(files)), key=lambda x: x.name)

    def get_video_duration(self, video_path):
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(result.stdout.strip())

    def build_image_filter(self, duration, style):
        frames = int(duration * self.fps)

        if style == "zoom_in":
            zoom = "min(zoom+0.00025,1.06)"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"
        elif style == "zoom_out":
            zoom = f"max(1.06-on/{frames}*0.06,1.0)"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"
        elif style == "pan_left":
            zoom = "1.04"
            x = f"(iw-iw/zoom)*on/{frames}"
            y = "ih/2-(ih/zoom/2)"
        elif style == "pan_right":
            zoom = "1.04"
            x = f"(iw-iw/zoom)*(1-on/{frames})"
            y = "ih/2-(ih/zoom/2)"
        else:
            zoom = "1.03"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"

        return (
            f"split[bg_src][fg_src];"
            f"[bg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={self.width}:{self.height},"
            f"boxblur=8:4,"
            f"eq=brightness=-0.03:saturation=1.06"
            f"[bg];"
            f"[fg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2"
            f"[fg_base];"
            f"[fg_base]"
            f"zoompan=z='{zoom}':x='{x}':y='{y}':d={frames}:"
            f"s={self.width}x{self.height}:fps={self.fps}"
            f"[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,"
            f"fade=t=in:st=0:d=0.18,"
            f"fade=t=out:st={max(duration-0.28, 0.1)}:d=0.28,"
            f"setsar=1,"
            f"format=yuv420p"
        )

    def build_video_filter(self, duration):
        return (
            f"split[bg_src][fg_src];"
            f"[bg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={self.width}:{self.height},"
            f"boxblur=8:4,"
            f"eq=brightness=-0.03:saturation=1.06"
            f"[bg];"
            f"[fg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2"
            f"[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,"
            f"fade=t=in:st=0:d=0.18,"
            f"fade=t=out:st={max(duration-0.28, 0.1)}:d=0.28,"
            f"setsar=1,"
            f"format=yuv420p"
        )

    def make_clips(self, files):
        clips = []
        styles = ["zoom_in", "zoom_out", "pan_left", "pan_right"]

        for i, src in enumerate(files):
            out = self.work_dir / f"clip_{i:04d}.mp4"
            ext = src.suffix.lower()

            is_first = i == 0
            is_last = i == len(files) - 1

            if ext in self.image_exts:
                duration = random.choice([2.8, 3.2, 3.6, 4.0])
                if is_first:
                    duration = 5.0
                if is_last:
                    duration = 5.2

                style = random.choice(styles)
                vf = self.build_image_filter(duration, style)

                print(f"[IMAGE] {src.name} / {duration:.1f}s / {style}")

                cmd = [
                    "ffmpeg", "-y",
                    "-threads", self.threads,
                    "-loop", "1",
                    "-framerate", str(self.fps),
                    "-t", str(duration),
                    "-i", str(src),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-preset", self.preset,
                    "-crf", self.crf,
                    "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart",
                    "-an",
                    str(out),
                ]

            else:
                duration = random.choice([3.5, 4.5, 5.5])
                vf = self.build_video_filter(duration)

                print(f"[VIDEO] {src.name} / {duration:.1f}s")

                cmd = [
                    "ffmpeg", "-y",
                    "-threads", self.threads,
                    "-ss", "0",
                    "-t", str(duration),
                    "-i", str(src),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-preset", self.preset,
                    "-crf", self.crf,
                    "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart",
                    "-an",
                    str(out),
                ]

            self.run(cmd)
            clips.append(out)

        return clips

    def create_concat_list(self, clips):
        with open(self.concat_list_path, "w", encoding="utf-8") as f:
            for clip in clips:
                f.write(f"file '{clip.absolute()}'\n")

    def concat_clips(self):
        print("[INFO] クリップを結合中...")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(self.concat_list_path),
            "-c", "copy",
            "-movflags", "+faststart",
            str(self.merged_file),
        ]

        self.run(cmd)

    def add_bgm(self):
        if not self.bgm_path.exists():
            print(f"[WARN] BGMなしで完了します: {self.merged_file}")
            shutil.copy(self.merged_file, self.output_file)
            return

        print("[INFO] BGMを追加中...")

        duration = self.get_video_duration(self.merged_file)
        fade_duration = self.ending_fade_duration
        fade_start = max(duration - fade_duration, 0)

        vf = f"fade=t=out:st={fade_start}:d={fade_duration}:color=black"
        af = (
            f"afade=t=in:st=0:d=1.2,"
            f"afade=t=out:st={fade_start}:d={fade_duration},"
            f"volume=0.85"
        )

        cmd = [
            "ffmpeg", "-y",
            "-threads", self.threads,
            "-i", str(self.merged_file),
            "-stream_loop", "-1",
            "-i", str(self.bgm_path),
            "-shortest",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-vf", vf,
            "-af", af,
            "-c:v", "libx264",
            "-preset", self.preset,
            "-crf", self.crf,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "256k",
            "-movflags", "+faststart",
            str(self.output_file),
        ]

        self.run(cmd)

    def generate(self):
        self.setup()

        files = self.get_source_files()
        if not files:
            print("[WARN] input フォルダに写真・動画がありません。")
            return

        print(f"[INFO] {len(files)}個の素材を検出しました。")

        clips = self.make_clips(files)
        self.create_concat_list(clips)
        self.concat_clips()
        self.add_bgm()

        print("-" * 40)
        print(f"[SUCCESS] 完成: {self.output_file}")
        print("-" * 40)


if __name__ == "__main__":
    MemoryMovieGenerator().generate()