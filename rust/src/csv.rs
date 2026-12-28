//! Reads a table as every spreadsheet writes it: a comma, a semicolon or a tab between two cells, and
//! quotes around a cell where one of them, or the end of a line, belongs to it.

use crate::dates::{self, First};

/// More would only scroll the first ones away.
const MOST_MISTAKES: usize = 20;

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

/// Reads every line of a table that has these columns, in any order. Others can be there too, and nobody
/// looks at them. Or says all that makes no sense: a sentence for each line. `days`: the columns with a
/// date, because one date of the table can show whether the month comes first in all of them.
pub fn read<const N: usize, Line>(
    text: &str,
    columns: [&str; N],
    days: &[usize],
    read_line: impl Fn([&str; N], Option<First>) -> Result<Line, String>,
) -> Result<Vec<Line>, Vec<String>> {
    let rows = rows(text);
    let Some((head, rows)) = rows.split_first() else {
        return Err(vec!["The file is empty".into()]);
    };
    let place_of = |name: &&str| head.cells.iter().position(|cell| is_same(cell, name));
    let missing: Vec<&str> = columns
        .into_iter()
        .filter(|name| place_of(name).is_none())
        .collect();
    if !missing.is_empty() {
        return Err(vec![format!(
            "Line {}: “{}” is missing. The columns are {}",
            head.line,
            missing.join("”, “"),
            columns.join(", ")
        )]);
    }
    let places = columns.map(|name| place_of(&name).unwrap_or(0));
    let table = rows.iter().map(|row| {
        let cell = |place: usize| shortened(row.cells.get(place).map_or("", |cell| cell));
        (row.line, places.map(cell))
    });
    let table: Vec<(usize, [&str; N])> = table.collect();
    let mut dates = table
        .iter()
        .flat_map(|(_, cells)| days.iter().map(|&day| cells[day]));
    let first = dates.find_map(dates::which_first);

    let (mut lines, mut mistakes) = (Vec::new(), Vec::new());
    for (line, cells) in table {
        match read_line(cells, first) {
            Ok(read) => lines.push(read),
            Err(why) => mistakes.push(format!("Line {line}: {why}")),
        }
    }
    let more = mistakes.len().saturating_sub(MOST_MISTAKES);
    if more > 0 {
        mistakes.truncate(MOST_MISTAKES);
        mistakes.push(format!("And {more} more lines that make no sense"));
    }
    if mistakes.is_empty() {
        Ok(lines)
    } else {
        Err(mistakes)
    }
}

/// Large or small letters, and also "Color".
pub fn is_same(one: &str, other: &str) -> bool {
    let simple = |text: &str| text.to_lowercase().replace("colour", "color");
    simple(one) == simple(other)
}

/// Without its end quote, a cell goes on until the end of the file.
fn shortened(cell: &str) -> &str {
    let end = cell.char_indices().nth(40);
    end.map_or(cell, |(end, _)| &cell[..end])
}

/// Which one of the names in the factory file that is. `what`: "model".
pub fn one_of(what: &str, known: &[&str], said: &str) -> Result<usize, String> {
    let place = known.iter().position(|name| is_same(name, said));
    place.ok_or_else(|| {
        let known = known.join(", ");
        format!("the factory has no {what} “{said}”. It has {known}")
    })
}

/// The cells as one line of such a file.
pub fn line_of(cells: &[String]) -> String {
    cells.join(",") + "\n"
}
