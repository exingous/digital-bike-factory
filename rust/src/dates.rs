//! Days of the calendar, as people write them in a table.

use std::fmt;

const MONTHS: [&str; 12] = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
];

/// As the number of days since Monday, 3 January 2000. So `% 7` is the day of the week, from Monday on.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Date(pub u64);

/// In which order somebody writes 3/2/2026.
#[derive(Clone, Copy, PartialEq)]
pub enum First {
    Day,
    Month,
}

impl Date {
    /// `None`: there is no such day, or it is not in this century.
    pub fn new(year: u64, month: u64, day: u64) -> Option<Date> {
        if !(2000..2100).contains(&year) || !(1..=12).contains(&month) {
            return None;
        }
        if !(1..=days_in(year, month)).contains(&day) {
            return None;
        }
        let years: u64 = (2000..year).map(days_in_year).sum();
        let months: u64 = (1..month).map(|month| days_in(year, month)).sum();
        (years + months + day).checked_sub(3).map(Date)
    }

    /// From 0 for Monday to 6 for Sunday.
    pub fn weekday(self) -> u64 {
        self.0 % 7
    }

    fn parts(self) -> (u64, u64, u64) {
        let (mut year, mut month, mut day) = (2000, 1, self.0 + 3);
        while day > days_in_year(year) {
            day -= days_in_year(year);
            year += 1;
        }
        while day > days_in(year, month) {
            day -= days_in(year, month);
            month += 1;
        }
        (year, month, day)
    }

    /// "2 March to 20 March 2026", or both years if there are two.
    pub fn until(self, last: Date) -> String {
        let (year, month, day) = self.parts();
        if year == last.parts().0 {
            return format!("{day} {} to {last}", MONTHS[month as usize - 1]);
        }
        format!("{self} to {last}")
    }

    /// 2026-03-02
    pub fn in_numbers(self) -> String {
        let (year, month, day) = self.parts();
        format!("{year}-{month:02}-{day:02}")
    }
}

/// 2 March 2026
impl fmt::Display for Date {
    fn fmt(&self, out: &mut fmt::Formatter) -> fmt::Result {
        let (year, month, day) = self.parts();
        write!(out, "{day} {} {year}", MONTHS[month as usize - 1])
    }
}

fn days_in_year(year: u64) -> u64 {
    if days_in(year, 2) == 29 { 366 } else { 365 }
}

fn days_in(year: u64, month: u64) -> u64 {
    match month {
        2 if year.is_multiple_of(4) => 29, // also 2000, and 2100 is too far away
        2 => 28,
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

/// 2026-03-02, or 2.3.2026 with the day first. 3/2/2026 only tells it if one of the two is above 12, or
/// if another date of the same table does: `first`. The error says why it is no date.
pub fn read(text: &str, first: Option<First>) -> Result<Date, String> {
    let no_date = || format!("“{text}” is no date. Write it like 2026-03-02");
    let numbers = numbers_in(text).ok_or_else(no_date)?;
    let [one, two, three] = numbers;
    let date = if one > 31 {
        Date::new(one, two, three)
    } else if text.contains('.') {
        Date::new(three, two, one)
    } else {
        match first.or(which_first(text)) {
            Some(First::Day) => Date::new(three, two, one),
            Some(First::Month) => Date::new(three, one, two),
            None => {
                return Err(format!(
                    "“{text}” can be two days: nobody knows if the month comes first. Write it \
                     like 2026-03-02"
                ));
            }
        }
    };
    date.ok_or_else(no_date)
}

/// What a date like 13/2/2026 says about the others of its table.
pub fn which_first(text: &str) -> Option<First> {
    match numbers_in(text)? {
        [13..=31, 1..=12, _] => Some(First::Day),
        [1..=12, 13..=31, _] => Some(First::Month),
        _ => None,
    }
}

fn numbers_in(text: &str) -> Option<[u64; 3]> {
    let parts = text.split(['-', '/', '.']).map(|part| part.parse().ok());
    let numbers: Vec<u64> = parts.collect::<Option<_>>()?;
    numbers.try_into().ok()
}
