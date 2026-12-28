//! Reads a table as every spreadsheet writes it: a comma, a semicolon or a tab between two cells, and
//! quotes around a cell where one of them, or the end of a line, belongs to it.

pub struct Row {
    /// Where it begins in the file, counted from 1.
    pub line: usize,
    pub cells: Vec<String>,
}

/// All but the empty ones. The first line says what is between two cells.
pub fn rows(text: &str) -> Vec<Row> {
    // Some programs begin the file with an invisible sign, and end a line with two.
    let text = text.trim_start_matches('\u{feff}').replace("\r\n", "\n");
    let first = text.trim_start().lines().next().unwrap_or("");
    let often = |sign: &char| first.matches(*sign).count();
    let between = [',', ';', '\t'].into_iter().max_by_key(often);

    let mut rows = Vec::new();
    let (mut line, mut row) = (1, new_row(1));
    let mut is_quoted = false;
    let mut signs = text.chars().peekable();
    while let Some(sign) = signs.next() {
        line += usize::from(sign == '\n');
        let cell = row.cells.last_mut().expect("a row begins with a cell");
        match sign {
            '"' if is_quoted && signs.peek() == Some(&'"') => {
                cell.push('"'); // two of them mean one that belongs to the cell
                signs.next();
            }
            '"' if is_quoted => is_quoted = false,
            _ if is_quoted => cell.push(sign),
            '"' if cell.is_empty() => is_quoted = true,
            '\n' => rows.push(std::mem::replace(&mut row, new_row(line))),
            _ if Some(sign) == between => row.cells.push(String::new()),
            _ => cell.push(sign),
        }
    }
    rows.push(row);
    for cell in rows.iter_mut().flat_map(|row| &mut row.cells) {
        *cell = cell.split_whitespace().collect::<Vec<_>>().join(" ");
    }
    rows.retain(|row| row.cells.iter().any(|cell| !cell.is_empty()));
    rows
}

fn new_row(line: usize) -> Row {
    let cells = vec![String::new()];
    Row { line, cells }
}

/// The cells as one line of such a file.
pub fn line_of(cells: &[String]) -> String {
    cells.join(",") + "\n"
}
