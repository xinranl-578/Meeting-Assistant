use anyhow::{Context, Result};
use std::path::{Path, PathBuf};
use serde_json::Value;
use genpdf::{elements, fonts, style, Element}; 
use crate::audio::recording_saver::TranscriptSegment;

// 1. 清理 Markdown 辅助函数
fn clean_markdown(text: &str) -> String {
    text.replace("**", "")
        .replace("### ", "")
        .replace("## ", "")
        .replace("# ", "")
        .replace("__", "")
        .trim()
        .to_string()
}

pub fn generate_transcript_pdf(
    meeting_title: &str,
    transcript_path: &Path,
    output_dir: &Path,
) -> Result<std::path::PathBuf> {
    println!("--- [PDF DEBUG] STARTING (Complete Arial Fakeout) ---");

    // 1. 数据解析 (保持不变)
    let transcript_content = std::fs::read_to_string(transcript_path)?;
    let json_value: Value = serde_json::from_str(&transcript_content)?;
    let segments_value = json_value.get("segments").unwrap_or(&json_value);
    let mut segments = Vec::new();
    if let Some(arr) = segments_value.as_array() {
        for val in arr {
            let mut v = val.clone();
            if v.get("display_time").is_none() {
                let ts = v.get("audio_start_time").and_then(|t| t.as_f64()).unwrap_or(0.0) as u32;
                v["display_time"] = serde_json::json!(format!("[{:02}:{:02}]", ts / 60, ts % 60));
            }
            if v.get("id").is_none() { v["id"] = serde_json::json!(0); }
            if v.get("sequence_id").is_none() { v["sequence_id"] = serde_json::json!(0); }
            if v.get("confidence").is_none() { v["confidence"] = serde_json::json!(1.0); }
            if let Ok(seg) = serde_json::from_value::<TranscriptSegment>(v) {
                segments.push(seg);
            }
        }
    }

    let safe_title = meeting_title.chars().filter(|c| c.is_alphanumeric() || *c == '_' || *c == '-').collect::<String>();
    let pdf_path = output_dir.join(format!("{}_transcript.pdf", safe_title));

    // 2. 伪造全套字体环境
    let temp_font_dir = std::env::temp_dir().join("meetily_fonts_final");
    std::fs::create_dir_all(&temp_font_dir).ok();

    let sys_arial = r"C:\Windows\Fonts\arial.ttf";
    
    // 定义它想要的所有变体名字
    let variants = vec![
        "Arial-Regular.ttf",
        "Arial-Bold.ttf",
        "Arial-Italic.ttf",
        "Arial-BoldItalic.ttf"
    ];

    for variant in variants {
        let target = temp_font_dir.join(variant);
        if !target.exists() {
            // 全部用系统 arial.ttf 填充，反正你只需要英文显示
            std::fs::copy(sys_arial, &target).ok();
        }
    }

    println!("--- [PDF DEBUG] All 4 font variants prepared in temp dir ---");

    // 3. 加载字体族
    let font_family = fonts::from_files(temp_font_dir.to_str().unwrap(), "Arial", None)
        .map_err(|e| anyhow::anyhow!("Font loading still failing: {:?}", e))?;

    // 4. 构建 PDF
    let mut doc = genpdf::Document::new(font_family);
    let mut decorator = genpdf::SimplePageDecorator::new();
    decorator.set_margins(15);
    doc.set_page_decorator(decorator);

    doc.push(elements::Text::new(meeting_title)
        .styled(style::Style::new().with_font_size(18)));
    doc.push(elements::Break::new(1.5));

    for seg in segments {
        let mut p = elements::Paragraph::new(format!("{} ", seg.display_time));
        p.push(seg.text);
        doc.push(p);
        doc.push(elements::Break::new(0.5));
    }

    // 5. 渲染
    doc.render_to_file(&pdf_path).context("Failed to render PDF")?;
    
    println!("--- [PDF DEBUG] SUCCESS! PDF saved to: {:?} ---", pdf_path);
    Ok(pdf_path)
}

pub fn generate_summary_pdf(
    meeting_title: &str,
    summary_content: &str,
    output_dir: &std::path::Path,
) -> Result<std::path::PathBuf> {
    let safe_title = meeting_title.chars().filter(|c| c.is_alphanumeric() || *c == '_' || *c == '-').collect::<String>();
    let pdf_path = output_dir.join(format!("{}_summary.pdf", safe_title));

    let temp_font_dir = std::env::temp_dir().join("meetily_fonts_final");
    let font_family = fonts::from_files(temp_font_dir.to_str().unwrap(), "Arial", None)?;

    let mut doc = genpdf::Document::new(font_family);
    let mut decorator = genpdf::SimplePageDecorator::new();
    decorator.set_margins(15);
    doc.set_page_decorator(decorator);

    // 标题展示
    doc.push(elements::Text::new("Meeting Summary").styled(style::Style::new().with_font_size(10).with_color(style::Color::Rgb(100, 100, 100))));
    doc.push(elements::Text::new(meeting_title).styled(style::Style::new().with_font_size(20).bold()));
    doc.push(elements::Break::new(1.5));

    let mut in_table = false;
    let mut table_data: Vec<Vec<String>> = Vec::new();

    for line in summary_content.lines() {
        let trimmed = line.trim();
        
        if trimmed.starts_with('|') {
            if trimmed.contains("---") { continue; }
            in_table = true;
            let cols: Vec<String> = trimmed.split('|')
                .filter(|s| !s.trim().is_empty())
                .map(|s| s.trim().to_string())
                .collect();
            if !cols.is_empty() { table_data.push(cols); }
            continue;
        } 

        if in_table && !trimmed.starts_with('|') {
            render_summary_table(&mut doc, &mut table_data);
            in_table = false;
        }

        if trimmed.is_empty() {
            doc.push(elements::Break::new(0.5));
            continue;
        }

        if line.contains("**") {
            let clean_title = clean_markdown(line);
            doc.push(elements::Text::new(clean_title).styled(style::Style::new().with_font_size(14).bold()));
            doc.push(elements::Break::new(0.5));
        } else {
            doc.push(elements::Paragraph::new(clean_markdown(line)));
        }
    }

    if in_table { render_summary_table(&mut doc, &mut table_data); }

    doc.render_to_file(&pdf_path)?;
    Ok(pdf_path)
}

fn render_summary_table(doc: &mut genpdf::Document, data: &mut Vec<Vec<String>>) {
    if data.is_empty() { return; }
    
    let column_count = data[0].len();
    
    // 1. 优化权重：进一步压缩时间戳和序号列，给主要文字内容留空间
    let weights = if column_count == 5 {
        // Owner, Task, Due, Ref, Time
        vec![10, 30, 10, 35, 15] // 使用大基数权重更精准
    } else if column_count == 3 {
        // Owner, Task, Due
        vec![1, 3, 1]
    } else {
        std::iter::repeat(1).take(column_count).collect::<Vec<_>>()
    };

    let mut table = elements::TableLayout::new(weights);
    // 保持边框线
    table.set_cell_decorator(elements::FrameCellDecorator::new(true, true, false));

    // 2. 样式微调
    let table_style = style::Style::new().with_font_size(9); 

    for (i, row_data) in data.drain(..).enumerate() {
        let mut row = table.row();
        // 如果是第一行，设为加粗（作为表头）
        let is_header = i == 0;
        
        for col_text in row_data {
            let cleaned = clean_markdown(&col_text);
            let mut text_style = table_style;
            if is_header {
                text_style = text_style.bold();
            }

            // 💡 核心改动：使用 PaddedElement 解决“字线重合”问题
            // 为每个单元格内容包裹 1.0 的内边距
            let content = elements::Paragraph::new(cleaned).styled(text_style);
            let padded_content = elements::PaddedElement::new(
                content, 
                genpdf::Margins::trbl(1, 2, 1, 2) // 上右下左分别留出 1-2 个单位的空隙
            );

            row.push_element(padded_content);
        }
        let _ = row.push();
    }
    
    doc.push(table);
    doc.push(elements::Break::new(1.0));
}