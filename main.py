# -*- coding: utf-8 -*-
import os
import random
import shutil
import subprocess
from pathlib import Path


class MemoryMovieGenerator:
    def __init__(self, input_dir="input", work_dir="work", output_dir="output"):
        self.input_dir = Path(input_dir)
        self.work_dir = Path(work_dir)
        self.output_dir = Path(output_dir)

        self.merged_file = self.output_dir / "memory_movie_raw.mp4"
        self.output_file = self.output_dir / "memory_movie_final.mp4"
        self.concat_list_path = self.work_dir / "concat_list.txt"

        self.width = 1280
        self.height = 720
        self.fps = 30

        self.image_exts = {".jpg", ".jpeg", ".png"}
        self.video_exts = {".mp4", ".mov", ".m4v"}

        self.bgm_path = Path("music/115万キロのフィルム.mp3")

    def setup(self):
        print("[INFO] 準備中...")

        if not shutil.which("ffmpeg"):
            raise RuntimeError("ffmpeg が見つかりません。sudo apt install ffmpeg を実行してください。")

        for d in [self.input_dir, self.work_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)

        for p in self.work_dir.glob("*"):
            if p.is_file():
                p.unlink()

    def get_source_files(self):
        files = []
        for ext in self.image_exts | self.video_exts:
            files.extend(self.input_dir.glob(f"*{ext}"))
            files.extend(self.input_dir.glob(f"*{ext.upper()}"))

        files = [f for f in files if not f.name.startswith(".")]
        return sorted(list(set(files)), key=lambda x: x.name)

    def run(self, cmd):
        subprocess.run(cmd, check=True)

    def build_image_filter(self, duration, style):
        frames = int(duration * self.fps)

        if style == "zoom_in":
            zoom = "min(zoom+0.0012,1.18)"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"
        elif style == "zoom_out":
            zoom = "max(1.18-on/{}*0.18,1.0)".format(frames)
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"
        elif style == "pan_left":
            zoom = "1.12"
            x = "(iw-iw/zoom)*on/{}".format(frames)
            y = "ih/2-(ih/zoom/2)"
        elif style == "pan_right":
            zoom = "1.12"
            x = "(iw-iw/zoom)*(1-on/{})".format(frames)
            y = "ih/2-(ih/zoom/2)"
        else:
            zoom = "min(zoom+0.001,1.12)"
            x = "iw/2-(iw/zoom/2)"
            y = "ih/2-(ih/zoom/2)"

        return (
            f"split[bg_src][fg_src];"
            f"[bg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=increase,"
            f"crop={self.width}:{self.height},"
            f"boxblur=24:12,"
            f"eq=brightness=-0.06:saturation=1.15"
            f"[bg];"
            f"[fg_src]"
            f"scale={self.width*2}:{self.height*2}:force_original_aspect_ratio=decrease,"
            f"pad={self.width*2}:{self.height*2}:(ow-iw)/2:(oh-ih)/2,"
            f"zoompan=z='{zoom}':x='{x}':y='{y}':d={frames}:"
            f"s={self.width}x{self.height}:fps={self.fps}"
            f"[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,"
            f"fade=t=in:st=0:d=0.25,"
            f"fade=t=out:st={max(duration-0.35, 0.1)}:d=0.35,"
            f"setsar=1,"
            f"format=yuv420p"
        )

    def build_video_filter(self, duration):
        return (
            f"split[bg_src][fg_src];"
            f"[bg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=increase,"
            f"crop={self.width}:{self.height},"
            f"boxblur=24:12,"
            f"eq=brightness=-0.06:saturation=1.12"
            f"[bg];"
            f"[fg_src]"
            f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,"
            f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2"
            f"[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,"
            f"fade=t=in:st=0:d=0.2,"
            f"fade=t=out:st={max(duration-0.3, 0.1)}:d=0.3,"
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
                duration = random.choice([2.4, 2.8, 3.2, 3.8])
                if is_first:
                    duration = 4.5
                if is_last:
                    duration = 4.8

                style = random.choice(styles)
                vf = self.build_image_filter(duration, style)

                print(f"[IMAGE] {src.name} / {duration:.1f}s / {style}")

                cmd = [
                    "ffmpeg", "-y",
                    "-loop", "1",
                    "-framerate", str(self.fps),
                    "-t", str(duration),
                    "-i", str(src),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "20",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    str(out),
                ]

            else:
                duration = random.choice([3.0, 4.0, 5.0, 6.0])
                vf = self.build_video_filter(duration)

                print(f"[VIDEO] {src.name} / {duration:.1f}s")

                cmd = [
                    "ffmpeg", "-y",
                    "-ss", "0",
                    "-t", str(duration),
                    "-i", str(src),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "20",
                    "-pix_fmt", "yuv420p",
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
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-an",
            str(self.merged_file),
        ]

        self.run(cmd)

    def add_bgm(self):
        if not self.bgm_path.exists():
            print(f"[WARN] BGMなしで完了します: {self.merged_file}")
            shutil.copy(self.merged_file, self.output_file)
            return

        print("[INFO] BGMを追加中...")

        cmd = [
            "ffmpeg", "-y",
            "-i", str(self.merged_file),
            "-stream_loop", "-1",
            "-i", str(self.bgm_path),
            "-shortest",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-af", "afade=t=in:st=0:d=1.2,volume=0.85",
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