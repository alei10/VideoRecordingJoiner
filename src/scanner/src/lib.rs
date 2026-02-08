use std::fs; use std::path::Path; use rayon::prelude::*; use regex::Regex; use serde::{Deserialize, Serialize}; use tokio::fs::read_dir; use tokio::task;

#[derive(Debug, Serialize, Deserialize)]
pub struct VideoFile {
    pub path: String,
    pub filename: String,
    pub timestamp: Option<String>,
    pub datetime: Option<chrono::DateTime<chrono::Utc>>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct VideoGroup {
    pub key: String,
    pub files: Vec<VideoFile>,
}

pub async fn scan_directory(directory: &str) -> Result<Vec<VideoFile>, Box<dyn std::error::Error>> {
    let paths = find_video_files(directory)?;
    let videos: Vec<VideoFile> = paths
        .par_iter()
        .map(|path| parse_video_file(path))
        .filter(|video| video.timestamp.is_some())
        .collect();
    Ok(videos)
}

fn find_video_files(directory: &str) -> Result<Vec<String>, Box<dyn std::error::Error>> {
    let path = Path::new(directory);
    if !path.exists() || !path.is_dir() {
        return Err(format!("Directory does not exist: {}", directory).into());
    }

    let mut paths = Vec::new();
    let extensions = ["mp4", "avi", "mov", "mkv", "ts"];

    fn walk_dir(dir: &Path, extensions: &[&str], paths: &mut Vec<String>) {
        if let Ok(entries) = fs::read_dir(dir) {
            for entry in entries {
                if let Ok(entry) = entry {
                    let path = entry.path();
                    if path.is_dir() {
                        walk_dir(&path, extensions, paths);
                    } else if let Some(ext) = path.extension() {
                        if let Some(ext_str) = ext.to_str() {
                            if extensions.contains(&ext_str.to_lowercase().as_str()) {
                                if let Some(path_str) = path.to_str() {
                                    paths.push(path_str.to_string());
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    walk_dir(path, &extensions, &mut paths);
    Ok(paths)
}

fn parse_video_file(path: &str) -> VideoFile {
    let path_obj = Path::new(path);
    let filename = path_obj.file_name().unwrap_or_default().to_str().unwrap_or_default().to_string();
    
    let timestamp = extract_timestamp(&filename);
    let datetime = timestamp.as_ref().and_then(|ts| parse_datetime(ts));

    VideoFile {
        path: path.to_string(),
        filename,
        timestamp,
        datetime,
    }
}

fn extract_timestamp(filename: &str) -> Option<String> {
    // 匹配小米摄像头格式：20240320192213_20240320193309.mp4
    let re1 = Regex::new(r"^(\d{14})_\d{14}").unwrap();
    if let Some(captures) = re1.captures(filename) {
        return Some(captures[1].to_string());
    }

    // 匹配其他时间格式
    let re2 = Regex::new(r"^(\d{8}_\d{6})").unwrap();
    if let Some(captures) = re2.captures(filename) {
        return Some(captures[1].to_string());
    }

    None
}

fn parse_datetime(timestamp: &str) -> Option<chrono::DateTime<chrono::Utc>> {
    // 尝试不同的时间格式
    let formats = [
        "%Y%m%d%H%M%S",
        "%Y%m%d_%H%M%S",
    ];

    for format in &formats {
        if let Ok(datetime) = chrono::DateTime::parse_from_str(timestamp, format) {
            return Some(datetime.with_timezone(&chrono::Utc));
        }
    }

    None
}

pub fn group_videos_by_day(videos: &[VideoFile]) -> Vec<VideoGroup> {
    group_videos(videos, "%Y-%m-%d")
}

pub fn group_videos_by_month(videos: &[VideoFile]) -> Vec<VideoGroup> {
    group_videos(videos, "%Y-%m")
}

fn group_videos(videos: &[VideoFile], format: &str) -> Vec<VideoGroup> {
    let mut groups: std::collections::HashMap<String, Vec<VideoFile>> = std::collections::HashMap::new();

    for video in videos {
        if let Some(datetime) = &video.datetime {
            let key = datetime.format(format).to_string();
            groups.entry(key).or_default().push(video.clone());
        }
    }

    groups
        .into_iter()
        .map(|(key, files)| VideoGroup { key, files })
        .collect()
}
