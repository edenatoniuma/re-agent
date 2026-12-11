use crossterm::event::{self, Event, KeyCode, KeyEventKind};
use ratatui::widgets::Paragraph;
use std::io::{self, BufRead, BufReader, Write};
use std::process::{Command, Stdio};

fn main() -> io::Result<()> {
    let mut worker = Command::new("uv")
        .args(["run", "python", "-m", "re_agent.worker"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .spawn()?;
    let mut to_python = worker.stdin.take().expect("已配置 stdin 管道");
    let from_python = worker.stdout.take().expect("已配置 stdout 管道");
    let mut replies = BufReader::new(from_python);

    let mut input = String::new();
    let mut last_reply = String::new();
    let result = ratatui::run(|terminal| -> io::Result<()> {
        loop {
            terminal.draw(|frame| {
                let text = format!("> {input}\n\n{last_reply}");
                frame.render_widget(Paragraph::new(text), frame.area());
            })?;

            let Event::Key(key) = event::read()? else {
                continue;
            };

            if key.kind != KeyEventKind::Press {
                continue;
            }

            match key.code {
                KeyCode::Esc => break,
                KeyCode::Char(ch) => input.push(ch),
                KeyCode::Backspace => {
                    input.pop();
                }
                KeyCode::Enter if !input.is_empty() => {
                    let message = serde_json::json!({
                        "type": "say",
                        "text": &&input,
                    });
                    writeln!(to_python, "{message}")?;
                    to_python.flush()?;
                    last_reply.clear();
                    if replies.read_line(&mut last_reply)? == 0 {
                        return Err(io::Error::other("Python 在回复前关闭了输出"));
                    }
                    input.clear();
                }
                _ => {}
            }
        }
        Ok(())
    });
    drop(to_python);
    let status = worker.wait()?;
    result?;
    if !status.success() {
        return Err(io::Error::other(format!("Python 退出异常：{status}")));
    }
    Ok(())
}
