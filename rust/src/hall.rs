//! Makes the hall longer or wider, or smaller. What stands in it keeps its place: only the wall at the
//! right and the wall in front move, with the doors that are in them.

use crate::map::{Drawing, is_empty, signs_in};

/// The hall as near to the wanted size as it gets.
pub struct Hall {
    /// One text for each row, as in the file.
    pub squares: Vec<String>,
    /// Why it did not get smaller. One sentence for the boss.
    pub in_the_way: Option<String>,
}

/// `rows` and `columns`: how many squares, with the outer walls.
pub fn of_size(drawing: &Drawing, rows: usize, columns: usize) -> Hall {
    let mut squares = signs_in(&drawing.rows);
    // First the rows. Then it is turned on its side, and the same is done with the columns.
    let mut standing = Vec::new();
    for wanted in [rows, columns] {
        standing.extend(move_the_last_wall(&mut squares, wanted));
        squares = turned(&squares);
    }
    let in_the_way = (!standing.is_empty()).then(|| sentence(drawing, &standing));
    let squares = squares.iter().map(|row| row.join(" ")).collect();
    Hall {
        squares,
        in_the_way,
    }
}

/// Adds empty rows before the last one, which is the wall, or takes some away. The answer is what stands
/// in the row that can't go: nothing if there are now as many as wanted.
fn move_the_last_wall<'a>(squares: &mut Vec<Vec<&'a str>>, wanted: usize) -> Vec<&'a str> {
    while squares.len() < wanted {
        let columns = squares[0].len();
        let inside = |column| column > 0 && column + 1 < columns;
        let row = (0..columns).map(|column| if inside(column) { "." } else { "#" });
        squares.insert(squares.len() - 1, row.collect());
    }
    while squares.len() > wanted.max(3) {
        let last = squares.len() - 2;
        let standing = squares[last].iter().filter(|sign| !is_empty(sign));
        let standing: Vec<&str> = standing.copied().collect();
        if !standing.is_empty() {
            return standing;
        }
        squares.remove(last);
    }
    Vec::new()
}

/// The rows become the columns.
fn turned<'a>(squares: &[Vec<&'a str>]) -> Vec<Vec<&'a str>> {
    let columns = squares.iter().map(Vec::len).min().unwrap_or(0);
    let column = |column: usize| squares.iter().map(|row| row[column]).collect();
    (0..columns).map(column).collect()
}

fn sentence(drawing: &Drawing, standing: &[&str]) -> String {
    let name_of = |sign: &str| {
        let is_door = sign == "IN" || sign == "OUT";
        let step = |(letter, _): &&(String, String)| sign.to_uppercase().starts_with(&**letter);
        match drawing.steps.iter().find(step) {
            Some((letter, step)) if !is_door => match sign.strip_prefix(&**letter) {
                Some(number) => format!("{step} {number}"),
                None => format!("the waiting area of {step}"),
            },
            _ => "a door".into(),
        }
    };
    let first = name_of(standing[0]);
    match standing.len() {
        1 if first == "a door" => "There is a door at the end of the hall".into(),
        1 => format!("{first} stands at the end of the hall. Move it first"),
        2 => {
            let second = name_of(standing[1]);
            format!("{first} and {second} stand at the end of the hall. Move them first")
        }
        many => format!(
            "{first} and {} more stand at the end of the hall. Move them first",
            many - 1
        ),
    }
}
