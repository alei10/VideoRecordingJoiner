use std::path::Path; use std::process::Command; use serde::{Deserialize, Serialize}; use tokio::fs::File; use tokio::io::AsyncWriteExt; use chrono::DateTime; use chrono::Utc;

#[derive(Debug, Serialize, Deserialize)]
pub struct MergeResult {
    pub output_path: String,
    pub success: bool,
    pub message: String,
    pub duration: f64,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct VideoInfo {
    pub path: String,
    pub duration: f64,
    pub video_codec: String,
    pub audio_codec: String,
    pub width: i32,
    pub height: i32,
}

pub async fn merge_videos(
    videos: &[String],
    output_path: &str,
    use_hardware_accel: bool,
) -> Result<MergeResult, Box<dyn std::error::Error>> {
    let start_time = std::time::Instant::now();

    if videos.is_empty() {
        return Err("No videos to merge".into());
    }

    // 确保输出目录存在
    let output_dir = Path::new(output_path).parent().unwrap_or_else(|| Path::new("."));
    tokio::fs::create_dir_all(output_dir).await?;

    // 创建文件列表
    let list_path = output_dir.join("merge_list.txt");
    let mut file = File::create(&list_path).await?;
    for video in videos {
        file.write_all(format!("file '{}'\n", video).as_bytes()).await?;
    }
    file.flush().await?;

    // 构建ffmpeg命令
    let mut cmd = Command::new("ffmpeg");
    cmd.arg("-y")
        .arg("-f")
        .arg("concat")
        .arg("-safe")
        .arg("0")
        .arg("-i")
        .arg(list_path.to_str().unwrap());

    // 添加硬件加速选项
    if use_hardware_accel {
        cmd.arg("-c:v")
            .arg("h264_nvenc")
            .arg("-preset")
            .arg("medium")
            .arg("-c:a")
            .arg("aac");
    } else {
        cmd.arg("-c:v")
            .arg("copy")
            .arg("-c:a")
            .arg("copy");
    }

    cmd.arg(output_path);

    // 执行命令
    let output = cmd.output()?;
    let duration = start_time.elapsed().as_secs_f64();

    // 清理文件列表
    tokio::fs::remove_file(list_path).await.ok();

    if output.status.success() {
        Ok(MergeResult {
            output_path: output_path.to_string(),
            success: true,
            message: "Merge successful".to_string(),
            duration,
        })
    } else {
        Err(format!(
            "Merge failed: {}",
            String::from_utf8_lossy(&output.stderr)
        )
        .into())
    }
}

pub async fn get_video_info(video_path: &str) -> Result<VideoInfo, Box<dyn std::error::Error>> {
    let output = Command::new("ffprobe")
        .arg("-v")
        .arg("quiet")
        .arg("-print_format")
        .arg("json")
        .arg("-show_format")
        .arg("-show_streams")
        .arg(video_path)
        .output()?;

    if !output.status.success() {
        return Err(format!(
            "Failed to get video info: {}",
            String::from_utf8_lossy(&output.stderr)
        )
        .into());
    }

    let json_output = String::from_utf8_lossy(&output.stdout);
    let info: serde_json::Value = serde_json::from_str(&json_output)?;

    let format = info.get("format").unwrap();
    let duration = format.get("duration").unwrap().as_str().unwrap().parse()?;

    let streams = info.get("streams").unwrap().as_array().unwrap();
    let video_stream = streams.iter().find(|s| s.get("codec_type").unwrap().as_str().unwrap() == "video").unwrap();
    let audio_stream = streams.iter().find(|s| s.get("codec_type").unwrap().as_str().unwrap() == "audio");

    let video_codec = video_stream.get("codec_name").unwrap().as_str().unwrap().to_string();
    let audio_codec = audio_stream
        .map(|s| s.get("codec_name").unwrap().as_str().unwrap().to_string())
        .unwrap_or_else(|| "none".to_string());

    let width = video_stream.get("width").unwrap().as_i64().unwrap() as i32;
    let height = video_stream.get("height").unwrap().as_i64().unwrap() as i32;

    Ok(VideoInfo {
        path: video_path.to_string(),
        duration,
        video_codec,
        audio_codec,
        width,
        height,
    })
}

pub async fn fix_audio_compatibility(
    input_path: &str,
    output_path: &str,
) -> Result<MergeResult, Box<dyn std::error::Error>> {
    let start_time = std::time::Instant::now();

    let mut cmd = Command::new("ffmpeg");
    cmd.arg("-y")
        .arg("-i")
        .arg(input_path)
        .arg("-c:v")
        .arg("copy")
        .arg("-c:a")
        .arg("aac")
        .arg("-b:a")
        .arg("128k")
        .arg(output_path);

    let output = cmd.output()?;
    let duration = start_time.elapsed().as_secs_f64();

    if output.status.success() {
        Ok(MergeResult {
            output_path: output_path.to_string(),
            success: true,
            message: "Audio fixed successfully".to_string(),
            duration,
        })
    } else {
        Err(format!(
            "Failed to fix audio: {}",
            String::from_utf8_lossy(&output.stderr)
        )
        .into())
    }
}

pub fn generate_output_filename(
    group_key: &str,
    output_dir: &str,
    extension: &str,
) -> String {
    let output_path = Path::new(output_dir)
        .join(format!("{}.{}", group_key, extension));
    output_path.to_str().unwrap().to_string()
}
