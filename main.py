import os
import subprocess
import shutil
from pathlib import Path

class MemoryMovieGenerator:
    """写真と動画から思い出動画を生成するクラス"""

    def __init__(self, input_dir="input", work_dir="work", output_dir="output"):
        self.input_dir = Path(input_dir)
        self.work_dir = Path(work_dir)
        self.output_dir = Path(output_dir)
        self.output_file = self.output_dir / "memory_movie.mp4"
        self.concat_list_path = self.work_dir / "concat_list.txt"

        # 設定
        self.width = 1280
        self.height = 720
        self.fps = 30
        self.img_duration = 3  # 秒
        self.video_max_duration = 5  # 秒

        # 対応拡張子
        self.image_exts = {".jpg", ".jpeg", ".png"}
        self.video_exts = {".mp4", ".mov"}

    def setup(self):
        """ディレクトリの準備"""
        print("[INFO] ディレクトリを準備中...")

        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg is not installed or not found in PATH. Please install it to continue.")

        for d in [self.input_dir, self.work_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        # 前回の作業ファイルを削除
        for file in self.work_dir.glob("*.mp4"):
            file.unlink()
        if self.concat_list_path.exists():
            self.concat_list_path.unlink()

    def get_source_files(self):
        """入力フォルダから対象ファイルを取得し、ファイル名順でソート"""
        files = []
        for ext in self.image_exts | self.video_exts:
            files.extend(self.input_dir.glob(f"*{ext}"))
            files.extend(self.input_dir.glob(f"*{ext.upper()}"))
        
        # 隠しファイル（._ で始まるAppleDoubleファイルなど）を除外
        files = [f for f in files if not f.name.startswith(".")]

        # 重複を除去してソート（将来的にEXIFソートに差し替えやすいようメソッド化）
        return sorted(list(set(files)), key=lambda x: x.name)

    def run_ffmpeg(self, cmd):
        """FFmpegコマンドを実行"""
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as e:
            print(f"[ERROR] FFmpeg実行失敗: {e.stderr}")
            raise e

    def process_clips(self, files):
        """各素材を中間ファイル（MP4）に変換"""
        clip_paths = []
        
        for i, file_path in enumerate(files):
            out_clip = self.work_dir / f"clip_{i:04d}.mp4"
            print(f"[PROCESS] ({i+1}/{len(files)}) {file_path.name} を処理中...")

            # 共通のビデオフィルタ: アスペクト比を維持してリサイズ + 黒帯(pad) + フォーマット固定
            vf = (
                f"scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,"
                f"pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2,"
                f"format=yuv420p"
            )

            if file_path.suffix.lower() in self.image_exts:
                # 画像を動画に変換
                cmd = [
                    "ffmpeg", "-y",
                    "-loop", "1", "-t", str(self.img_duration),
                    "-i", str(file_path),
                    "-vf", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    str(out_clip)
                ]
            else:
                # 動画をトリミングして変換（音声は一旦カットして結合を安定させる）
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", "0", "-t", str(self.video_max_duration),
                    "-i", str(file_path),
                    "-vf", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-an", # MVPでは音声トラブル防止のためカット
                    str(out_clip)
                ]
            
            self.run_ffmpeg(cmd)
            clip_paths.append(out_clip)
        
        return clip_paths

    def create_concat_list(self, clip_paths):
        """FFmpeg concat demuxer 用のリストファイルを作成"""
        with open(self.concat_list_path, "w", encoding="utf-8") as f:
            for path in clip_paths:
                # ffmpegは絶対パスまたは相対パスに ' を含む場合があるためエスケープ
                safe_path = str(path.absolute()).replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")

    def concatenate_clips(self):
        """中間ファイルを1本に結合"""
        print("[INFO] 動画を結合中...")
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(self.concat_list_path),
            "-c", "copy",  # すでにエンコード済みなのでコピーのみで高速
            str(self.output_file)
        ]
        self.run_ffmpeg(cmd)

    def generate(self):
        """メイン実行処理"""
        try:
            self.setup()
            
            files = self.get_source_files()
            if not files:
                print("[WARN] 対象ファイルが見つかりませんでした。input/ フォルダに画像や動画を入れてください。")
                return

            print(f"[INFO] {len(files)} 個のファイルを検出しました。")
            
            clip_paths = self.process_clips(files)
            self.create_concat_list(clip_paths)
            self.concatenate_clips()

            print("-" * 30)
            print(f"[SUCCESS] 動画生成完了: {self.output_file}")
            print("-" * 30)

        except Exception as e:
            print(f"[FATAL] 予期せぬエラーが発生しました: {e}")

if __name__ == "__main__":
    generator = MemoryMovieGenerator()
    generator.generate()
