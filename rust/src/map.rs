//! Where everything stands in the hall, and how far it is from one thing to another (D-036).
//!
//! The map is a drawing: one text per row, one sign per square, with spaces between them. `#` is
//! a wall and `.` an aisle. A step has a letter, here W: `W3` is its third machine and `w` its
//! waiting area. Frames come in at the door `IN` and finished bikes leave at the door `OUT`.

use std::collections::VecDeque;
use std::ops::Range;

const WALL: &str = "#";
const AISLE: &str = ".";
const ENTRANCE: &str = "IN";
const EXIT: &str = "OUT";

/// What the factory file says about the map. Names are only here to explain what is wrong.
#[derive(Clone)]
#[cfg_attr(feature = "python", derive(pyo3::FromPyObject), pyo3(from_item_all))]
pub struct Drawing {
    pub rows: Vec<String>,
    pub metres_per_square: u64,
    /// The capital letter and the name of each step.
    pub steps: Vec<(String, String)>,
    /// The name of each machine and its step, as a place in `steps`.
    pub machines: Vec<(String, usize)>,
}

/// Row and column, from 0.
type Square = (usize, usize);

/// Something that stands on one square, and that carts drive to: a machine, a waiting area or a
/// door.
struct Thing {
    sign: String,
    name: String,
}

/// A map without mistakes: everything is there once, and can be reached.
pub struct FloorMap {
    /// The machines as in the factory file, then the waiting area of each step, then IN and OUT.
    pub signs: Vec<String>,
    machines: usize,
    /// `metres[from][to]` between any two of them, along the aisles.
    pub metres: Vec<Vec<u64>>,
    /// The drawing, and where each of them is on it: to find the ways again.
    rows: Vec<String>,
    squares: Vec<Square>,
}

/// What is wrong with a map. `sign`: what nobody can reach. Else it is about the drawing.
#[derive(Debug)]
pub struct WrongMap {
    pub sign: Option<String>,
    pub sentence: String,
}

impl From<String> for WrongMap {
    fn from(sentence: String) -> WrongMap {
        let sign = None;
        WrongMap { sign, sentence }
    }
}

pub fn sentences(mistakes: Vec<WrongMap>) -> String {
    let sentences = mistakes.into_iter().map(|mistake| mistake.sentence);
    sentences.collect::<Vec<_>>().join("\n")
}

impl FloorMap {
    /// Or the mistakes, one for each. First those of the drawing itself, then what is missing or
    /// there twice, then what nobody can reach.
    pub fn new(drawing: &Drawing) -> Result<FloorMap, Vec<WrongMap>> {
        let things = things_of(drawing);
        let rows = signs_in(&drawing.rows);
        let mut mistakes = wrong_shape(&rows, &things);
        mistakes.extend(unknown_signs(&rows, &things));
        let about_the_drawing = |mistakes: Vec<String>| mistakes.into_iter().map(WrongMap::from);
        if !mistakes.is_empty() {
            // What is missing would only repeat them.
            return Err(about_the_drawing(mistakes).collect());
        }

        let mut squares = Vec::new();
        for thing in &things {
            // After a mistake `squares` is too short, but then we stop below.
            match the_one_square(&rows, thing) {
                Ok(square) => squares.push(square),
                Err(mistake) => mistakes.push(mistake),
            }
        }
        if !mistakes.is_empty() {
            return Err(about_the_drawing(mistakes).collect());
        }

        let entrance = squares[things.len() - 2];
        let mistakes = out_of_reach(&rows, &things, &squares, entrance);
        if !mistakes.is_empty() {
            return Err(mistakes);
        }
        let mut metres = Vec::new();
        for &from in &squares {
            let steps = steps_from(&rows, from);
            // All can be reached from the entrance, so all can be reached from each other.
            let to_each = squares
                .iter()
                .filter_map(|&(row, column)| steps[row][column]);
            metres.push(to_each.map(|n| n * drawing.metres_per_square).collect());
        }
        let signs = things.into_iter().map(|thing| thing.sign).collect();
        Ok(FloorMap {
            signs,
            machines: drawing.machines.len(),
            metres,
            rows: drawing.rows.clone(),
            squares,
        })
    }

    /// The squares of a shortest way, with both ends. It walks back down the numbers that `metres` is
    /// made of, so it is always as long as `metres` says. Of equal ways, one with few corners.
    pub fn way(&self, from: usize, to: usize) -> Vec<Square> {
        let rows = signs_in(&self.rows);
        let steps = steps_from(&rows, self.squares[from]);
        let mut here = self.squares[to];
        let mut way = vec![here];
        while let Some(left) = steps[here.0][here.1].filter(|&left| left > 0) {
            let closer = |&(r, c): &Square| {
                steps[r][c] == Some(left - 1) && (left == 1 || rows[r][c] == AISLE)
            };
            // Straight on, if that is one of them: in the same row or column as two squares ago.
            let before = way.iter().rev().nth(1);
            let turns = |&(r, c): &Square| before.is_some_and(|b| b.0 != r && b.1 != c);
            let Some(next) = neighbours(&rows, here).filter(closer).min_by_key(turns) else {
                break; // cannot happen: every number was reached from one that is 1 less
            };
            way.push(next);
            here = next;
        }
        way.reverse();
        way
    }

    /// The place in `metres` of the waiting area before a step. That of a machine is its place in the
    /// factory file.
    pub fn area(&self, step: usize) -> usize {
        self.machines + step
    }

    /// The places in `metres` of all the waiting areas.
    pub fn areas(&self) -> Range<usize> {
        self.area(0)..self.entrance()
    }

    /// The place in `metres` of the door where frames come in.
    pub fn entrance(&self) -> usize {
        self.signs.len() - 2
    }

    /// The place of a sign in `metres`.
    pub fn place(&self, sign: &str) -> Option<usize> {
        self.signs.iter().position(|known| known == sign)
    }
}

/// Nothing stands there: an aisle, or a piece of wall.
pub fn is_empty(sign: &str) -> bool {
    sign == AISLE || sign == WALL
}

pub fn signs_in(rows: &[String]) -> Vec<Vec<&str>> {
    let signs = |row| str::split_whitespace(row).collect();
    rows.iter().map(|row| signs(row)).collect()
}

/// All that must be on the map, in the order of `FloorMap::metres`.
fn things_of(drawing: &Drawing) -> Vec<Thing> {
    let mut things = Vec::new();
    let mut machines_so_far = vec![0; drawing.steps.len()];
    for (name, step) in &drawing.machines {
        machines_so_far[*step] += 1;
        let letter = &drawing.steps[*step].0;
        things.push(Thing {
            sign: format!("{letter}{}", machines_so_far[*step]),
            name: format!("machine {name}"),
        });
    }
    for (letter, name) in &drawing.steps {
        things.push(Thing {
            sign: letter.to_lowercase(),
            name: format!("the waiting area of {name}"),
        });
    }
    for door in [ENTRANCE, EXIT] {
        things.push(Thing {
            sign: door.to_string(),
            name: "the door".to_string(),
        });
    }
    things
}

/// The rows must be equally long, with walls and doors all around, and doors nowhere else.
fn wrong_shape(rows: &[Vec<&str>], things: &[Thing]) -> Vec<String> {
    let mut mistakes = Vec::new();
    for (r, row) in rows.iter().enumerate() {
        if row.len() != rows[0].len() {
            let (here, first) = (row.len(), rows[0].len());
            mistakes.push(format!(
                "row {} has {here} squares, but row 1 has {first}",
                r + 1
            ));
        }
        for (c, &sign) in row.iter().enumerate() {
            let at_the_edge = r == 0 || r + 1 == rows.len() || c == 0 || c + 1 == row.len();
            let is_door = sign == ENTRANCE || sign == EXIT;
            let place = place_name((r, c));
            if is_door && !at_the_edge {
                mistakes.push(format!(
                    "the door {sign} is at {place}, but a door must be in the outer wall"
                ));
            } else if at_the_edge && sign == AISLE {
                mistakes.push(format!("there is a hole in the outer wall at {place}"));
            } else if at_the_edge && !is_door {
                // A wall or an unknown sign is not a thing, so nothing is said about it here.
                if let Some(thing) = things.iter().find(|thing| thing.sign == sign) {
                    mistakes.push(format!("{} is outside the walls, at {place}", full(thing)));
                }
            }
        }
    }
    mistakes
}

fn unknown_signs(rows: &[Vec<&str>], things: &[Thing]) -> Vec<String> {
    let mut known = vec![WALL, AISLE];
    known.extend(things.iter().map(|thing| thing.sign.as_str()));
    let mut mistakes = Vec::new();
    for (r, row) in rows.iter().enumerate() {
        for (c, &sign) in row.iter().enumerate() {
            if known.contains(&sign) {
                continue;
            }
            let place = place_name((r, c));
            mistakes.push(match glued_together(sign, &known) {
                Some(both) => format!(
                    "{} are on the same square, at {place}. A square holds one thing, and there \
                     is a space between two squares",
                    both.join(" and ")
                ),
                None => format!(
                    "nothing in this factory has the sign '{sign}', at {place}. A machine is the \
                     letter of its step and its number, like C1"
                ),
            });
        }
    }
    mistakes
}

/// "C1W2" or "C1+W2" are two known signs. `None` if the text is anything else.
fn glued_together<'a>(text: &str, known: &[&'a str]) -> Option<Vec<&'a str>> {
    let mut found = Vec::new();
    let mut rest = text;
    while let Some(first) = rest.chars().next() {
        // The longest one: "C12" is not machine 1 and something else.
        let fitting = known.iter().filter(|sign| rest.starts_with(**sign));
        if let Some(sign) = fitting.max_by_key(|sign| sign.len()) {
            found.push(*sign);
            rest = &rest[sign.len()..];
        } else if first.is_alphanumeric() {
            return None;
        } else {
            rest = &rest[first.len_utf8()..]; // a "+" or "/" in between
        }
    }
    (found.len() > 1).then_some(found)
}

fn the_one_square(rows: &[Vec<&str>], thing: &Thing) -> Result<Square, String> {
    let mut squares = Vec::new();
    for (r, row) in rows.iter().enumerate() {
        for (c, &sign) in row.iter().enumerate() {
            if sign == thing.sign {
                squares.push((r, c));
            }
        }
    }
    match squares[..] {
        [square] => Ok(square),
        [] => Err(format!("{} is not on the map", full(thing))),
        _ => {
            let places: Vec<String> = squares.into_iter().map(place_name).collect();
            let places = places.join(" and at ");
            Err(format!(
                "{} is there more than once: at {places}",
                full(thing)
            ))
        }
    }
}

/// What nobody who comes in can walk to.
fn out_of_reach(
    rows: &[Vec<&str>],
    things: &[Thing],
    squares: &[Square],
    entrance: Square,
) -> Vec<WrongMap> {
    let has_aisle = |square| neighbours(rows, square).any(|(r, c)| rows[r][c] == AISLE);
    if !has_aisle(entrance) {
        let place = place_name(entrance);
        return vec![WrongMap {
            sign: Some(ENTRANCE.into()),
            sentence: format!("nobody can come in: no aisle beside the door IN, at {place}"),
        }];
    }
    let steps = steps_from(rows, entrance);
    let mut mistakes = Vec::new();
    for (thing, &square) in things.iter().zip(squares) {
        if steps[square.0][square.1].is_none() {
            let why = if has_aisle(square) {
                "the aisle beside it does not lead to the door IN"
            } else {
                "it has no aisle beside it"
            };
            let place = place_name(square);
            let sentence = format!("nobody can reach {}, at {place}: {why}", full(thing));
            let sign = Some(thing.sign.clone());
            mistakes.push(WrongMap { sign, sentence });
        }
    }
    mistakes
}

/// How many squares it is from here to every other one: `steps[row][column]`, `None` if there is no
/// way. The way starts and ends at any square, but between them it only uses aisles.
///
/// It spreads like water: first the squares 1 step away, then those 2 steps away, and so on. So
/// the first time it gets somewhere is the shortest way.
fn steps_from(rows: &[Vec<&str>], from: Square) -> Vec<Vec<Option<u64>>> {
    let mut steps: Vec<Vec<Option<u64>>> = rows.iter().map(|row| vec![None; row.len()]).collect();
    steps[from.0][from.1] = Some(0);
    let mut to_visit = VecDeque::from([(from, 0)]);
    while let Some((here, so_far)) = to_visit.pop_front() {
        for (r, c) in neighbours(rows, here) {
            // Two machines side by side: from one to the other, a cart still takes the aisle.
            let by_aisle = here != from || rows[r][c] == AISLE;
            if by_aisle && steps[r][c].is_none() {
                steps[r][c] = Some(so_far + 1);
                if rows[r][c] == AISLE {
                    to_visit.push_back(((r, c), so_far + 1));
                }
            }
        }
    }
    steps
}

/// Above, below, left and right, as far as the drawing goes. Nobody drives across a corner.
fn neighbours(rows: &[Vec<&str>], (r, c): Square) -> impl Iterator<Item = Square> {
    let (height, width) = (rows.len(), rows[r].len());
    // Below 0 there is no `usize`: `wrapping_sub` gives a huge number, which the filter drops.
    let around = [
        (r.wrapping_sub(1), c),
        (r + 1, c),
        (r, c.wrapping_sub(1)),
        (r, c + 1),
    ];
    around
        .into_iter()
        .filter(move |&(r, c)| r < height && c < width)
}

fn full(thing: &Thing) -> String {
    format!("{} ({})", thing.name, thing.sign)
}

/// As a person counts, from 1, with the outer walls.
fn place_name((row, column): Square) -> String {
    format!("row {}, column {}", row + 1, column + 1)
}
