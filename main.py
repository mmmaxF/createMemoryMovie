# -*- coding: utf-8 -*-
import os
import subprocess
import shutil
from pathlib import Path

print("[DEBUG] main.py が読み込まれました。")

class MemoryMovieGenerator:
    """写真と動画から思い出動画を生成するクラス"""

    def __init__(self, input_dir="input", work_dir="work", output_dir="output"):
        """
        クラスを初期化するメソッド（設定値の準備）
        :param input_dir: 素材（写真・動画）が入っているフォルダ
        :param work_dir: 作業中の一時ファイルを保存するフォルダ
        :param output_dir: 完成した動画を保存するフォルダ
        """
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
        """実行前の準備（フォルダ作成やFFmpegの確認）"""
        print("[INFO] ディレクトリを準備中...")

        # 動画処理ソフト「FFmpeg」がパソコンに入っているか確認
        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg is not installed or not found in PATH. Please install it to continue.")

        # 必要なフォルダ（input, work, output）がなければ作成する
        for d in [self.input_dir, self.work_dir, self.output_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        # 前回の作業で残った一時ファイルを削除してきれいににする
        for file in self.work_dir.glob("*.mp4"):
            file.unlink()
        if self.concat_list_path.exists():
            self.concat_list_path.unlink()

    def get_source_files(self):
        """inputフォルダから画像と動画のファイル一覧を取得する"""
        files = []
        # 対応している拡張子のファイルをすべて探す
        for ext in self.image_exts | self.video_exts:
            files.extend(self.input_dir.glob(f"*{ext}"))
            files.extend(self.input_dir.glob(f"*{ext.upper()}"))
        
        # macOSなどで自動生成される隠しファイル（._で始まるもの）を除外する
        files = [f for f in files if not f.name.startswith(".")]

        # 同じファイルが混じらないように整理して、ファイル名順に並べる
        return sorted(list(set(files)), key=lambda x: x.name)

    def run_ffmpeg(self, cmd):
        """FFmpegコマンドを実行"""
        try:
            # stdout/stderrをキャプチャせず、そのままコンソールに出力させる
            # これにより、FFmpegの進捗状況をリアルタイムで確認できます
            # subprocess.run は外部プログラム（ここではffmpeg）を呼び出す関数です
            subprocess.run(cmd, check=True, text=True)
        except subprocess.CalledProcessError as e:
            # capture_output=False の場合 e.stderr は None になるため、
            # 基本的なエラーメッセージを出力
            print(f"[ERROR] FFmpeg実行失敗: コマンドが異常終了しました。")
            raise e

    def process_clips(self, files):
        """
        それぞれの写真・動画を、連結できる形式（1280x720, 30fps）の
        短い動画「クリップ」に変換して、workフォルダに保存する
        """
        clip_paths = []
        
        for i, file_path in enumerate(files):
            out_clip = self.work_dir / f"clip_{i:04d}.mp4" # 0001.mp4 のような名前
            print(f"[PROCESS] ({i+1}/{len(files)}) {file_path.name} を処理中...")

            if file_path.suffix.lower() in self.image_exts:
                # 写真用：ぼかし背景 + ゆっくりズーム（黒帯なし・暗転なし）
                # 1. ぼかし背景を作る (bg)
                # 2. 前景の写真をズームさせる (fg)
                # 3. 重ねる (overlay)
                vf = (
                    f"split[bg_src][fg_src];"
                    f"[bg_src]scale={self.width}:{self.height}:force_original_aspect_ratio=increase,crop={self.width}:{self.height},boxblur=20:10[bg];"
                    f"[fg_src]scale={self.width*2}:{self.height*2}:force_original_aspect_ratio=decrease,pad={self.width*2}:{self.height*2}:(ow-iw)/2:(oh-ih)/2[fg_pad];"
                    f"[fg_pad]zoompan=z='min(zoom+0.0008,1.2)':d={self.fps * self.img_duration}:s={self.width}x{self.height}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':fps={self.fps}[fg_zoom];"
                    f"[bg][fg_zoom]overlay=(W-w)/2:(H-h)/2:shortest=1,"
                    f"setsar=1,"
                    f"format=yuv420p"
                )
                # 画像を動画に変換
                cmd = [
                    "ffmpeg", "-y",
                    "-loop", "1", "-t", str(self.img_duration),
                    "-i", str(file_path),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    str(out_clip)
                ]
            else:
                # 動画用：ぼかし背景（黒帯なし・暗転なし）
                vf = (
                    f"split[bg_src][fg_src];"
                    f"[bg_src]scale={self.width}:{self.height}:force_original_aspect_ratio=increase,crop={self.width}:{self.height},boxblur=20:10[bg];"
                    f"[fg_src]scale={self.width}:{self.height}:force_original_aspect_ratio=decrease,pad={self.width}:{self.height}:(ow-iw)/2:(oh-ih)/2[fg];"
                    f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,"
                    f"setsar=1,"
                    f"format=yuv420p"
                )
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", "0", "-t", str(self.video_max_duration),
                    "-i", str(file_path),
                    "-filter_complex", vf,
                    "-r", str(self.fps),
                    "-c:v", "libx264",
                    "-an", # MVPでは音声トラブル防止のためカット
                    str(out_clip)
                ]
            
            self.run_ffmpeg(cmd)
            clip_paths.append(out_clip)
        
        return clip_paths

    def create_concat_list(self, clip_paths):
        """
        FFmpegで複数の動画を繋ぐための「設計図」となるテキストファイルを作成する
        """
        with open(self.concat_list_path, "w", encoding="utf-8") as f:
            for path in clip_paths:
                # ffmpegは絶対パスまたは相対パスに ' を含む場合があるためエスケープ
                safe_path = str(path.absolute()).replace("'", "'\\''")
                # file '/path/to/clip.mp4' という形式で書き込む
                f.write(f"file '{safe_path}'\n")

    def concatenate_clips(self):
        """作成した短いクリップたちを1本に繋ぎ合わせる（再エンコードしないので早い）"""
        print("[INFO] 動画を結合中...")
        if not self.concat_list_path.exists():
            print("[ERROR] 連結リストが存在しません。")
            return

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(self.concat_list_path),
            "-c", "copy",  # すでにエンコード済みなのでコピーのみで高速
            str(self.output_file)
        ]
        self.run_ffmpeg(cmd)
    
    def add_bgm(self):
        """生成された動画にBGMを追加する"""
        bgm = "music/115万キロのフィルム.mp3"
        if not os.path.exists(bgm):
            print(f"[WARN] BGMファイルが見つかりません: {bgm}")
            return # 音楽がなければ何もしない

        final_output = self.output_dir / "memory_movie_with_bgm.mp4"

        # 動画の長さに合わせてBGMを合成する
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1",        # 動画が音楽より短い場合、最初から繰り返す
            "-i", str(self.output_file), # 映像の入力
            "-i", bgm,                   # 音声の入力
            "-shortest",                 # 音楽が終わったタイミングで動画を終了させる
            "-c:v", "libx264",           # copyだと終了判定が正しく動かず無限ループする場合があるため再変換する
            "-c:a", "aac",
            "-map", "0:v:0", "-map", "1:a:0",
            str(final_output)
        ]
        self.run_ffmpeg(cmd)

        print(f"[INFO] BGM付き動画: {final_output}")

    def generate(self):
        """メイン実行処理"""
        try:
            # 1. フォルダの準備
            self.setup()
            
            # 2. 素材ファイルの読み込み
            files = self.get_source_files()
            if not files:
                print("[WARN] 対象ファイルが見つかりませんでした。input/ フォルダに画像や動画を入れてください。")
                return

            print(f"[INFO] {len(files)} 個のファイルを検出しました。")

            # 3. 各素材を中間動画（クリップ）に変換
            clip_paths = self.process_clips(files)
            # 4. 結合リストの作成と結合
            self.create_concat_list(clip_paths)
            self.concatenate_clips()
            # 5. 最後にBGMを追加
            self.add_bgm()

            print("-" * 30)
            print(f"[SUCCESS] 動画生成完了: {self.output_file}")
            print("-" * 30)
        except Exception as e:
            print(f"[FATAL] 予期せぬエラーが発生しました: {e}")

# プログラムの実行を開始するスイッチ（必ず行の先頭から書き始める）
if __name__ == "__main__":
    print("[DEBUG] メイン処理を開始します...")
    generator = MemoryMovieGenerator()
    generator.generate()
